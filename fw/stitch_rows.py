"""Stitch microscope pictures taken in a snake pattern: build the rows first, then fit the rows together.

The pictures are assumed to be taken row by row ("snake": row 1 in one direction, row 2 back in the other).
  1. Consecutive pictures are linked with phase correlation when the step is clearly sideways -> row pieces.
  2. Each row piece is joined into a strip. The strips are matched against each other (several peaks
     are tried, the one with the best correlation in the overlap wins). Turning steps (a clear step down)
     also link strips.
  3. The strips' positions are solved together (robust least squares). The overview picture (phone photo)
     is used as weak support for strips that got no link.
  4. Fine adjustment per picture with all overlaps.
The result is saved in the same format as stitch.py and rendered with --reuse.

Usage:
  python stitch_rows.py <picture folder> <overview picture> <output folder> --name bottom_rows --scale-ref 0.5998 \
      --rot PICA0534-PICA0578:180
  python stitch.py <picture folder> <output folder> --name bottom_rows --reuse --render 0.25
"""
import argparse
import json
import os
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stitch  # noqa: E402
from stitch_ref import PC, PC_S, FS, W0, H0, hp, rot_T, solve_translations  # noqa: E402

K_PC = PC_S / FS        # mosaic pixel (1/4) -> strip pixel (1/8)


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- strips
def composite(pc, members, rel):
    """Join a strip (1/8 scale). rel = the pictures' positions in mosaic pixels relative to the strip's origin."""
    pts = np.array([rel[i] for i in members]) * K_PC
    shapes = [pc.small[i].shape for i in members]
    x0 = min(p[0] for p in pts)
    y0 = min(p[1] for p in pts)
    W = int(max(p[0] + s[1] for p, s in zip(pts, shapes)) - x0) + 2
    H = int(max(p[1] + s[0] for p, s in zip(pts, shapes)) - y0) + 2
    acc = np.zeros((H, W), np.float32)
    cnt = np.zeros((H, W), np.float32)
    for i, p in zip(members, pts):
        a = pc.small[i]
        ox, oy = int(round(p[0] - x0)), int(round(p[1] - y0))
        acc[oy:oy + a.shape[0], ox:ox + a.shape[1]] += a
        cnt[oy:oy + a.shape[0], ox:ox + a.shape[1]] += 1
    img = acc / np.maximum(cnt, 1)
    mask = (cnt > 0).astype(np.float32)
    return img, mask, np.array([x0, y0]) / K_PC     # origin offset in mosaic pixels


def ncc_overlap(a, ma, b, mb, o):
    """NCC between strip a and strip b placed at o (strip pixels, b's origin in a's frame)."""
    ox, oy = int(round(o[0])), int(round(o[1]))
    ax0, ay0 = max(0, ox), max(0, oy)
    ax1 = min(a.shape[1], b.shape[1] + ox)
    ay1 = min(a.shape[0], b.shape[0] + oy)
    if ax1 - ax0 < 30 or ay1 - ay0 < 30:
        return -1.0, 0
    m = ma[ay0:ay1, ax0:ax1] * mb[ay0 - oy:ay1 - oy, ax0 - ox:ax1 - ox]
    cnt = int(m.sum())
    if cnt < 15000:
        return -1.0, cnt
    pa = a[ay0:ay1, ax0:ax1][m > 0]
    pb = b[ay0 - oy:ay1 - oy, ax0 - ox:ax1 - ox][m > 0]
    pa = pa - pa.mean()
    pb = pb - pb.mean()
    return float((pa * pb).sum() / (np.sqrt((pa * pa).sum() * (pb * pb).sum()) + 1e-9)), cnt


def match_strips(A, B, peaks=10):
    """Phase correlation between two strips with several peaks; the best NCC in the overlap wins.
    Returns (o, ncc, overlap) where o = B's origin in A's frame (strip pixels)."""
    a, ma = A
    b, mb = B
    H = cv2.getOptimalDFTSize(a.shape[0] + b.shape[0])
    W = cv2.getOptimalDFTSize(a.shape[1] + b.shape[1])

    def prep(img, m):
        f = cv2.distanceTransform((m > 0).astype(np.uint8), cv2.DIST_L2, 3)
        w = np.clip(f / 15.0, 0, 1)
        P = np.zeros((H, W), np.float32)
        P[:img.shape[0], :img.shape[1]] = img * w
        return np.fft.rfft2(P)
    Fa, Fb = prep(a, ma), prep(b, mb)
    R = Fa * np.conj(Fb)
    R /= np.abs(R) + 1e-6
    r = np.fft.irfft2(R, s=(H, W))
    r = cv2.GaussianBlur(r.astype(np.float32), (0, 0), 1.0)
    best = (-1.0, None, 0)
    for _ in range(peaks):
        _, _, _, (px, py) = cv2.minMaxLoc(r)
        r[max(0, py - 4):py + 5, max(0, px - 4):px + 5] = -1e9
        sx = px if px < W // 2 else px - W
        sy = py if py < H // 2 else py - H
        for o in ((sx, sy), (-sx, -sy)):
            q, cnt = ncc_overlap(a, ma, b, mb, o)
            if q > best[0]:
                best = (q, np.array(o, float), cnt)
    return best[1], best[0], best[2]


def place_on_ref(strip, ref_c, s):
    """Template match a strip against the overview picture. s = strip pixel -> map (coarse) scale."""
    img, m = strip
    t = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    mm = (cv2.resize(m, None, fx=s, fy=s, interpolation=cv2.INTER_NEAREST) > 0).astype(np.float32)
    if t.shape[0] >= ref_c.shape[0] or t.shape[1] >= ref_c.shape[1]:
        return None
    res = np.nan_to_num(cv2.matchTemplate(ref_c, t * mm, cv2.TM_CCORR_NORMED, mask=mm))
    _, mx, _, loc = cv2.minMaxLoc(res)
    r2 = res.copy()
    r2[max(0, loc[1] - 25):loc[1] + 25, max(0, loc[0] - 25):loc[0] + 25] = 0
    return np.array(loc, float) / s, float(mx), float(r2.max())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("ref")
    ap.add_argument("out")
    ap.add_argument("--name", default="mosaic_rows")
    ap.add_argument("--scale-ref", type=float, required=True)
    ap.add_argument("--rot", action="append", default=[])
    ap.add_argument("--row-len", type=float, default=20.0, help="approximate number of pictures per row")
    ap.add_argument("--row-dy", type=float, default=400.0, help="approximate distance between rows in mosaic pixels")
    ap.add_argument("--window", type=int, default=50, help="largest distance in photo order between strips that are compared")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    names = sorted(f for f in os.listdir(a.src) if f.lower().endswith((".jpg", ".jpeg", ".png")))
    paths = [os.path.join(a.src, f) for f in names]
    n = len(paths)
    K = a.scale_ref
    t0 = time.time()

    rots = [0] * n
    for spec in a.rot:
        rng, deg = spec.split(":")
        lo, hi = (x.strip() for x in rng.split("-"))
        for i, nm in enumerate(names):
            if lo <= os.path.splitext(nm)[0] <= hi:
                rots[i] = (int(deg) // 90) % 4
    pc = PC(paths, rots)

    # ---- 1. steps in photo order and row pieces
    log("Step 1: steps between consecutive pictures")
    steps = []
    for i in range(n - 1):
        dx, dy, _ = pc.shift(i, i + 1)
        steps.append((np.array([dx, dy]), pc.ncc(i, i + 1, (dx, dy))))

    def horiz(st):
        return st[1] > 0.2 and abs(st[0][1]) < 150 and abs(st[0][0]) > 100

    def turn(st):
        return st[1] > 0.2 and abs(st[0][1]) > 250

    pieces, cur = [], [0]
    for i in range(n - 1):
        if horiz(steps[i]):
            cur.append(i + 1)
        else:
            pieces.append(cur)
            cur = [i + 1]
    pieces.append(cur)
    piece_of = {i: k for k, p in enumerate(pieces) for i in p}
    rel = {}
    for p in pieces:
        rel[p[0]] = np.zeros(2)
        for i in p[1:]:
            rel[i] = rel[i - 1] + steps[i - 1][0]
    log(f"  {len(pieces)} row pieces, lengths: {[len(p) for p in pieces]}")

    strips = []
    offs = []
    for p in pieces:
        img, m, o = composite(pc, p, rel)
        strips.append((img, m))
        offs.append(o)
    # the picture's position relative to the strip's (picture's) origin: rel[i] - offs[k]
    # ---- 2. strips against strips
    log("Step 2: fit the strips together")
    P = len(pieces)
    pedges = []     # (k, l, d, w): origo_l - origo_k = d (mosaic pixels)
    # turning steps
    for i in range(n - 1):
        if turn(steps[i]):
            k, l = piece_of[i], piece_of[i + 1]
            d = (rel[i] - offs[k]) + steps[i][0] - (rel[i + 1] - offs[l])
            pedges.append((k, l, d, min(1.0, steps[i][1] * 2)))
    log(f"  {len(pedges)} turning steps")
    tested = 0
    for k in range(P):
        for l in range(k + 1, P):
            if pieces[l][0] - pieces[k][-1] > a.window:
                break
            if len(pieces[k]) + len(pieces[l]) < 3:
                continue
            o, q, cnt = match_strips(strips[k], strips[l])
            tested += 1
            if o is None or q < 0.2:
                continue
            # the snake rule: later pictures are further down (~row_dy per row, ~row_len pictures per row)
            d = o / K_PC
            mid_k = np.mean([rel[i] - offs[k] for i in pieces[k]], axis=0)
            mid_l = np.mean([rel[i] - offs[l] for i in pieces[l]], axis=0)
            dy_img = d[1] + mid_l[1] - mid_k[1]
            gap = (np.mean(pieces[l]) - np.mean(pieces[k])) / a.row_len
            if abs(dy_img - gap * a.row_dy) > a.row_dy * 1.25:
                continue
            pedges.append((k, l, o / K_PC, min(1.0, q * 2) * min(1.0, cnt / 60000)))
        if k % 10 == 0:
            log(f"  strip {k}/{P}, {tested} pairs tried, {len(pedges)} links")

    # the snake pattern as a weak link between consecutive pieces: go on in the same direction,
    # or (when the direction turns) begin the next row straight below
    def direction(p):
        ds = [steps[i][0][0] for i in p[:-1]]
        return float(np.sign(np.median(ds))) if ds else 0.0
    dirs = [direction(p) for p in pieces]
    step_x = float(np.median([abs(st[0][0]) for st in steps if horiz(st)]))
    cur = next((d for d in dirs if d != 0), 1.0)
    for k in range(P - 1):
        if dirs[k] != 0:
            cur = dirs[k]
        i = pieces[k][-1]
        if turn(steps[i]):
            continue                      # already linked with a certain turning step
        nxt = dirs[k + 1]
        if nxt != 0 and nxt != cur:
            step = np.array([0.0, a.row_dy])          # turn
        else:
            step = np.array([cur * step_x, 0.0])      # go on in the row
        d = (rel[i] - offs[k]) + step - (rel[i + 1] - offs[k + 1])
        pedges.append((k, k + 1, d, 0.03))

    # ---- 3. support from the overview picture
    log("Step 3: the strips against the overview picture")
    ref = cv2.imread(a.ref, cv2.IMREAD_GRAYSCALE)
    coarse = 0.5
    ref_c = hp(cv2.resize(ref, None, fx=coarse, fy=coarse, interpolation=cv2.INTER_AREA), 6)
    s = K * coarse / K_PC
    anchors = {}
    for k, st in enumerate(strips):
        if len(pieces[k]) < 3:
            continue
        r = place_on_ref(st, ref_c, s)
        if r is None:
            continue
        loc, mx, m2 = r
        if mx - m2 > 0.01 and mx > 0.1:
            anchors[k] = (loc / K_PC, min(1.0, (mx - m2) * 20))
    log(f"  {len(anchors)} strips with support in the map")

    org, we, wa = solve_translations(P, pedges, anchors, c_edge=15.0, c_anchor=150.0, w_anchor=0.05)
    log(f"  strip links that agree: {int((we > 0.5).sum())}/{len(pedges)}, "
        f"map support that agrees: {sum(1 for v in wa.values() if v > 0.5)}/{len(anchors)}")

    # ---- 4. fine adjustment per picture
    log("Step 4: fine adjustment per picture")
    pos = np.array([org[piece_of[i]] + rel[i] - offs[piece_of[i]] for i in range(n)])
    edges = [(i, i + 1, steps[i][0], min(1.0, steps[i][1] * 2)) for i in range(n - 1) if horiz(steps[i])]
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 and horiz(steps[i]):
                continue
            d = pos[j] - pos[i]
            wi, hi = (W0, H0) if rots[i] % 2 == 0 else (H0, W0)
            if abs(d[0]) > 0.8 * wi or abs(d[1]) > 0.8 * hi:
                continue
            dx, dy, _ = pc.shift(i, j)
            if np.hypot(dx - d[0], dy - d[1]) > 40:
                continue
            q = pc.ncc(i, j, (dx, dy))
            if q > 0.2:
                edges.append((i, j, np.array([dx, dy]), min(1.0, q * 2)))
    keep = {i: (pos[i].copy(), 1.0) for i in range(n)}
    pos2, we2, _ = solve_translations(n, edges, keep, c_edge=8.0, c_anchor=60.0, w_anchor=0.05)
    res = np.array([np.linalg.norm(pos2[e[1]] - pos2[e[0]] - e[2]) for k, e in enumerate(edges) if we2[k] > 0.5])
    log(f"  {len(edges)} picture edges, accepted {len(res)}, residual median {np.median(res):.1f}px, "
        f"90% {np.percentile(res, 90):.1f}px")

    T = {i: rot_T(rots[i], *pos2[i]) for i in range(n)}
    log("Step 5: exposure")
    flat = stitch.flatfield(paths, list(range(n)))
    np.save(os.path.join(a.out, f"{a.name}_flat.npy"), flat)
    G = stitch.gains(paths, T, [dict(i=e[0], j=e[1]) for k, e in enumerate(edges) if we2[k] > 0.5],
                     list(range(n)), flat)
    json.dump(dict(feat_scale=FS, method="rows", ref=os.path.basename(a.ref), scale_ref=K,
                   images={names[i]: dict(T=T[i].tolist(), gain=G[i].tolist(), rot_deg=90.0 * rots[i],
                                          piece=int(piece_of[i])) for i in range(n)}, missing=[]),
              open(os.path.join(a.out, f"{a.name}_transforms.json"), "w"), indent=1)
    with open(os.path.join(a.out, f"{a.name}_report.txt"), "w", encoding="utf-8") as f:
        f.write(f"pictures: {n}, method: rows first, then the strips together\n")
        f.write(f"row pieces: {len(pieces)}\n")
        for k, p in enumerate(pieces):
            f.write(f"  piece {k:3d}: {names[p[0]]}..{names[p[-1]]} ({len(p)} st)  "
                    f"position {org[k].astype(int)}  map support {'yes' if k in anchors and wa[k] > 0.5 else '-'}\n")
    log(f"done ({time.time()-t0:.0f}s). Render with: stitch.py {a.src} {a.out} --name {a.name} --reuse")


if __name__ == "__main__":
    main()
