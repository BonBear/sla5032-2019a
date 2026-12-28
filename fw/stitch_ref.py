"""Stitch microscope pictures with an overview picture (e.g. a phone photo) as a map.

Used when the board has large areas without details (empty solder mask), where ordinary point matching
(stitch.py) does not find enough. Method:
  1. Each picture is placed directly on the overview picture with template matching (4 rotations).
     Certain hits become anchors.
  2. Consecutive pictures (photo order) are compared with phase correlation for the exact offset.
  3. Joint solution (least squares): neighbour edges weigh heavily, anchors lightly.
  4. Pictures that overlap according to the solution are compared too (also between rows), and the solution is redone.
  5. The placements are saved in the same format as stitch.py, which then renders (--reuse).

Usage:
  python stitch_ref.py <picture folder> <overview picture> <output folder> --name bottom --scale-ref 0.5998
  python stitch.py <picture folder> <output folder> --name bottom --reuse --render 0.25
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

FS = stitch.FEAT_SCALE          # mosaic coordinates in 1/4 resolution
W0, H0 = int(4608 * FS), int(3456 * FS)
PC_S = 0.125                    # phase correlation in 1/8 resolution


def log(*a):
    print(*a, flush=True)


def hp(g, s):
    g = g.astype(np.float32)
    g = g - cv2.GaussianBlur(g, (0, 0), s)
    return g / (cv2.GaussianBlur(np.abs(g), (0, 0), s * 4) + 2)


def rot_T(r, tx, ty):
    """2x3: original pixel (1/4 scale) -> mosaic, for np.rot90(img, r) placed at (tx, ty)."""
    W, H = W0 - 1, H0 - 1
    A = {0: [[1, 0, 0], [0, 1, 0]],
         1: [[0, 1, 0], [-1, 0, W]],
         2: [[-1, 0, W], [0, -1, H]],
         3: [[0, -1, H], [1, 0, 0]]}[r]
    A = np.array(A, float)
    A[0, 2] += tx
    A[1, 2] += ty
    return A


# ---------------------------------------------------------------- 1. anchors on the overview picture
def register_to_ref(paths, ref_gray, K, coarse=0.5):
    refc = hp(cv2.resize(ref_gray, None, fx=coarse, fy=coarse, interpolation=cv2.INTER_AREA), 6)
    out = []
    for n, p in enumerate(paths):
        g = cv2.cvtColor(stitch.read(p, FS), cv2.COLOR_BGR2GRAY)
        t = cv2.resize(g, None, fx=K * coarse, fy=K * coarse, interpolation=cv2.INTER_AREA)
        best = []
        for r in range(4):
            tc = hp(np.ascontiguousarray(np.rot90(t, r)), 6)
            res = cv2.matchTemplate(refc, tc, cv2.TM_CCOEFF_NORMED)
            _, mx, _, loc = cv2.minMaxLoc(res)
            r2 = res.copy()
            x, y = loc
            r2[max(0, y - 40):y + 40, max(0, x - 40):x + 40] = -1
            best.append(dict(score=float(mx), second=float(r2.max()), rot=r,
                             x=loc[0] / coarse / K, y=loc[1] / coarse / K))
        best.sort(key=lambda b: -b["score"])
        out.append(best)
        if n % 40 == 0:
            log(f"  map {n}/{len(paths)}")
    return out


def refine_on_ref(img_gray, ref_gray, K, r, pred, radius=120):
    """Local template matching around a predicted position (mosaic coordinates). Returns (x, y, score)."""
    t = cv2.resize(img_gray, None, fx=K, fy=K, interpolation=cv2.INTER_AREA)
    tc = hp(np.ascontiguousarray(np.rot90(t, r)), 8)
    px, py = pred[0] * K, pred[1] * K
    rr = radius * K
    x0, y0 = int(max(0, px - rr)), int(max(0, py - rr))
    x1 = int(min(ref_gray.shape[1], px + rr + tc.shape[1]))
    y1 = int(min(ref_gray.shape[0], py + rr + tc.shape[0]))
    if x1 - x0 <= tc.shape[1] or y1 - y0 <= tc.shape[0]:
        return None
    roi = hp(ref_gray[y0:y1, x0:x1], 8)
    res = cv2.matchTemplate(roi, tc, cv2.TM_CCOEFF_NORMED)
    _, mx, _, loc = cv2.minMaxLoc(res)
    return (x0 + loc[0]) / K, (y0 + loc[1]) / K, float(mx)


def ref_candidates(paths, ref_gray, K, rots, k=15, coarse=0.5):
    """The k best placements (local peaks) on the map for each picture, with a given rotation."""
    refc = hp(cv2.resize(ref_gray, None, fx=coarse, fy=coarse, interpolation=cv2.INTER_AREA), 6)
    out = []
    for n, (p, r) in enumerate(zip(paths, rots)):
        g = cv2.cvtColor(stitch.read(p, FS), cv2.COLOR_BGR2GRAY)
        t = cv2.resize(g, None, fx=K * coarse, fy=K * coarse, interpolation=cv2.INTER_AREA)
        tc = hp(np.ascontiguousarray(np.rot90(t, r)), 6)
        res = cv2.matchTemplate(refc, tc, cv2.TM_CCOEFF_NORMED)
        cands = []
        for _ in range(k):
            _, mx, _, loc = cv2.minMaxLoc(res)
            x, y = loc
            cands.append((x / coarse / K, y / coarse / K, float(mx)))
            res[max(0, y - 25):y + 25, max(0, x - 25):x + 25] = -1
        out.append(cands)
        if n % 40 == 0:
            log(f"  candidates {n}/{len(paths)}")
    return out


def viterbi(cands, seq_edges, sigma=30.0, w_score=20.0):
    """Choose one candidate per picture so that the sequence is consistent with the neighbour edges (photo order)."""
    n = len(cands)
    cost = [np.array([-w_score * c[2] for c in cands[0]])]
    back = []
    for i in range(1, n):
        A = np.array([c[:2] for c in cands[i - 1]])
        B = np.array([c[:2] for c in cands[i]])
        D = B[None, :, :] - A[:, None, :]                     # [prev, cur, 2]
        dist = np.linalg.norm(D, axis=2)
        e = seq_edges.get(i - 1)
        if e is not None:
            dev = np.linalg.norm(D - e[0][None, None, :], axis=2)
            tr = np.minimum((dev / sigma) ** 2, 9.0) * e[1] + (1 - e[1]) * 2.0
        else:
            tr = np.where((dist > 250) & (dist < 950), 0.0, 4.0)
        tr = tr + np.where(dist > 1200, 20.0, 0.0)
        tot = cost[-1][:, None] + tr
        back.append(np.argmin(tot, axis=0))
        cost.append(tot.min(axis=0) - w_score * np.array([c[2] for c in cands[i]]))
    path = [int(np.argmin(cost[-1]))]
    for b in reversed(back):
        path.append(int(b[path[-1]]))
    path.reverse()
    return path


# ---------------------------------------------------------------- 2. neighbour edges
class PC:
    def __init__(self, paths, rots):
        self.raw = [hp(cv2.cvtColor(stitch.read(p, PC_S), cv2.COLOR_BGR2GRAY), 3) for p in paths]
        self.set_rots(rots)
        h, w = self.small[0].shape[:2]
        self.pad = (2 * max(h, w), 2 * max(h, w))
        self.win = {}

    def set_rots(self, rots):
        self.rots = list(rots)
        self.small = [np.ascontiguousarray(np.rot90(g, r)) for g, r in zip(self.raw, self.rots)]

    def best_rot(self, i, j):
        """Which rotation of picture j fits best with picture i (in its present rotation)?"""
        keep = self.small[j]
        best = (-2.0, self.rots[j])
        for r in range(4):
            self.small[j] = np.ascontiguousarray(np.rot90(self.raw[j], r))
            dx, dy, _ = self.shift(i, j)
            q = self.ncc(i, j, (dx, dy))
            if np.hypot(dx, dy) > 100 and q > best[0]:
                best = (q, r)
        self.small[j] = keep
        return best

    def _padded(self, i):
        a = self.small[i]
        key = a.shape
        if key not in self.win:
            self.win[key] = cv2.createHanningWindow(a.shape[::-1], cv2.CV_32F)
        P = np.zeros(self.pad, np.float32)
        P[:a.shape[0], :a.shape[1]] = a * self.win[key]
        return P

    def shift(self, i, j):
        """Offset t_j - t_i in mosaic pixels (1/4 scale) and the peak value."""
        (dx, dy), resp = cv2.phaseCorrelate(self._padded(i), self._padded(j))
        k = FS / PC_S
        return -dx * k, -dy * k, float(resp)

    def ncc(self, i, j, d):
        """NCC in the overlap for a given offset d (mosaic pixels): a measure of quality."""
        k = PC_S / FS
        a, b = self.small[i], self.small[j]
        dx, dy = int(round(d[0] * k)), int(round(d[1] * k))
        ax0, ay0 = max(0, dx), max(0, dy)
        ax1, ay1 = min(a.shape[1], b.shape[1] + dx), min(a.shape[0], b.shape[0] + dy)
        if ax1 - ax0 < 20 or ay1 - ay0 < 20:
            return -1.0
        pa = a[ay0:ay1, ax0:ax1]
        pb = b[ay0 - dy:ay1 - dy, ax0 - dx:ax1 - dx]
        pa = pa - pa.mean()
        pb = pb - pb.mean()
        return float((pa * pb).sum() / (np.sqrt((pa * pa).sum() * (pb * pb).sum()) + 1e-9))


# ---------------------------------------------------------------- 3. solution
def solve_translations(n, edges, anchors, iters=12, c_edge=8.0, c_anchor=40.0, w_anchor=0.3):
    """Robust least squares (IRLS, Cauchy weights): wrong edges/anchors are weighted away automatically."""
    we = np.ones(len(edges))
    wa = {i: 1.0 for i in anchors}
    pos = None
    for _ in range(iters):
        rows, rhs = [], []
        for k, (i, j, d, w) in enumerate(edges):
            f = np.sqrt(w * we[k])
            for c in (0, 1):
                r = np.zeros(2 * n)
                r[2 * j + c] = f
                r[2 * i + c] = -f
                rows.append(r)
                rhs.append(d[c] * f)
        for i, (p, w) in anchors.items():
            f = np.sqrt(w_anchor * w * wa[i])
            for c in (0, 1):
                r = np.zeros(2 * n)
                r[2 * i + c] = f
                rows.append(r)
                rhs.append(p[c] * f)
        # weak pull towards the mean position so that pictures without anything stay in place
        for i in range(n):
            for c in (0, 1):
                r = np.zeros(2 * n)
                r[2 * i + c] = 1e-4
                rows.append(r)
                rhs.append(0.0)
        pos = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)[0].reshape(n, 2)
        res_e = np.array([np.linalg.norm(pos[j] - pos[i] - d) for i, j, d, w in edges])
        we = 1.0 / (1.0 + (res_e / c_edge) ** 2)
        wa = {i: 1.0 / (1.0 + (np.linalg.norm(pos[i] - p) / c_anchor) ** 2) for i, (p, w) in anchors.items()}
    return pos, we, wa


def groups(n, edges):
    parent = list(range(n))

    def f(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for e in edges:
        parent[f(e[0])] = f(e[1])
    out = {}
    for i in range(n):
        out.setdefault(f(i), []).append(i)
    return list(out.values())


def place_group(paths, rots, pos, comp, ref_gray, K, coarse=0.5, min_score=0.12):
    """Join the group's pictures (relative positions) and template match the whole against the map. Returns the offset."""
    s = K * coarse
    pts = np.array([pos[i] for i in comp])
    sizes = [((W0, H0) if rots[i] % 2 == 0 else (H0, W0)) for i in comp]
    x0, y0 = pts.min(0)
    x1 = max(p[0] + sz[0] for p, sz in zip(pts, sizes))
    y1 = max(p[1] + sz[1] for p, sz in zip(pts, sizes))
    Wc, Hc = int((x1 - x0) * s) + 2, int((y1 - y0) * s) + 2
    refc = hp(cv2.resize(ref_gray, None, fx=coarse, fy=coarse, interpolation=cv2.INTER_AREA), 6)
    if Wc >= refc.shape[1] or Hc >= refc.shape[0]:
        return None
    acc = np.zeros((Hc, Wc), np.float32)
    cnt = np.zeros((Hc, Wc), np.float32)
    for i in comp:
        g = cv2.cvtColor(stitch.read(paths[i], FS), cv2.COLOR_BGR2GRAY)
        t = np.rot90(cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), rots[i]).astype(np.float32)
        ox, oy = int((pos[i][0] - x0) * s), int((pos[i][1] - y0) * s)
        h, w = t.shape
        h, w = min(h, Hc - oy), min(w, Wc - ox)
        acc[oy:oy + h, ox:ox + w] += t[:h, :w]
        cnt[oy:oy + h, ox:ox + w] += 1
    comp_img = acc / np.maximum(cnt, 1)
    mask = (cnt > 0).astype(np.float32)
    tc = hp(comp_img, 6) * mask
    res = cv2.matchTemplate(refc, tc, cv2.TM_CCORR_NORMED, mask=mask)
    res = np.nan_to_num(res)
    _, mx, _, loc = cv2.minMaxLoc(res)
    if len(comp) < 3 and mx < 0.3 or mx < min_score:
        return None
    nx, ny = loc[0] / s, loc[1] / s
    return np.array([nx - x0, ny - y0])


def segments(n, edges, we):
    """Split the photo series where the neighbour edge in photo order is missing or was not accepted."""
    ok = {e[0] for k, e in enumerate(edges) if e[1] == e[0] + 1 and we[k] > 0.5}
    segs, cur = [], [0]
    for i in range(1, n):
        if i - 1 in ok:
            cur.append(i)
        else:
            segs.append(cur)
            cur = [i]
    segs.append(cur)
    return segs


def vote_segment(pc, pos, seg, n, window=45, q_min=0.25, tol=25.0):
    """Compare the section's pictures with all pictures outside it within +-window in photo order.
    Each good pair suggests how to move the section; the largest group that agrees wins."""
    S = set(seg)
    votes = []
    for i in seg:
        for j in range(max(0, min(seg) - window), min(n, max(seg) + window + 1)):
            if j in S:
                continue
            dx, dy, _ = pc.shift(i, j)
            if np.hypot(dx, dy) < 100:
                continue
            q = pc.ncc(i, j, (dx, dy))
            if q < q_min:
                continue
            o = pos[j] - np.array([dx, dy]) - pos[i]
            votes.append((o, i, j, np.array([dx, dy]), q))
    if len(votes) < 3:
        return None
    O = np.array([v[0] for v in votes])
    cnt = [(np.linalg.norm(O - o, axis=1) < tol).sum() for o in O]
    k = int(np.argmax(cnt))
    inl = np.linalg.norm(O - O[k], axis=1) < tol
    js = {votes[m][2] for m in np.where(inl)[0]}
    if inl.sum() < 2 or (inl.sum() < 3 and len(js) < 2):
        return None
    return O[inl].mean(0), [votes[m] for m in np.where(inl)[0]]


def sift_edge(paths, rots, i, j, cache):
    """Point matching between two pictures -> offset t_j - t_i (in the map's orientation) or None."""
    sift = cache.setdefault("_sift", cv2.SIFT_create(nfeatures=5000, contrastThreshold=0.01))
    clahe = cache.setdefault("_clahe", cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)))
    for k in (i, j):
        if k not in cache:
            g = clahe.apply(cv2.cvtColor(stitch.read(paths[k], FS), cv2.COLOR_BGR2GRAY))
            kp, d = sift.detectAndCompute(g, None)
            cache[k] = (np.float32([x.pt for x in kp]), d)
    (ki, di), (kj, dj) = cache[i], cache[j]
    if di is None or dj is None or len(di) < 20 or len(dj) < 20:
        return None
    m = cv2.FlannBasedMatcher(dict(algorithm=1, trees=4), dict(checks=64)).knnMatch(di, dj, k=2)
    good = [a for a, b in (x for x in m if len(x) == 2) if a.distance < 0.8 * b.distance]
    if len(good) < 15:
        return None
    pi = ki[[g.queryIdx for g in good]]
    pj = kj[[g.trainIdx for g in good]]
    Ti, Tj = rot_T(rots[i], 0, 0), rot_T(rots[j], 0, 0)
    qi = pi @ Ti[:, :2].T + Ti[:, 2]
    qj = pj @ Tj[:, :2].T + Tj[:, 2]
    # pure translation in the map's orientation: RANSAC on the difference
    diff = qi - qj
    best, bestn = None, 0
    rng = np.random.default_rng(0)
    for _ in range(200):
        c = diff[rng.integers(len(diff))]
        inl = np.linalg.norm(diff - c, axis=1) < 4
        if inl.sum() > bestn:
            bestn, best = inl.sum(), inl
    if bestn < 15:
        return None
    return diff[best].mean(0), int(bestn)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("ref")
    ap.add_argument("out")
    ap.add_argument("--name", default="mosaic")
    ap.add_argument("--scale-ref", type=float, required=True,
                    help="the overview picture's pixels per mosaic pixel (1/4 scale)")
    ap.add_argument("--prior", default=None,
                    help="transforms.json from another run; its neighbour positions become weak links")
    ap.add_argument("--prior-weight", type=float, default=0.05)
    ap.add_argument("--rot", action="append", default=[],
                    help="lock the rotation for a range, e.g. PICA0534-PICA0578:180 (can be repeated)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    names = sorted(f for f in os.listdir(a.src) if f.lower().endswith((".jpg", ".jpeg", ".png")))
    paths = [os.path.join(a.src, f) for f in names]
    n = len(paths)
    K = a.scale_ref
    ref = cv2.imread(a.ref, cv2.IMREAD_GRAYSCALE)
    t0 = time.time()

    cache = os.path.join(a.out, f"{a.name}_refreg.json")
    if os.path.exists(cache):
        reg = json.load(open(cache))
    else:
        log("Step 1: place each picture on the overview picture")
        reg = register_to_ref(paths, ref, K)
        json.dump(reg, open(cache, "w"))
    rel = [b[0]["score"] > 0.2 and b[0]["score"] - b[0]["second"] > 0.05 for b in reg]
    log(f"  certain anchors: {sum(rel)}/{n}")
    rots = []
    for i in range(n):
        c = [reg[j][0]["rot"] for j in range(max(0, i - 5), min(n, i + 6)) if rel[j]]
        rots.append(max(set(c), key=c.count) if c else 0)
    locked = set()
    for spec in a.rot:
        rng, deg = spec.split(":")
        lo, hi = (x.strip() for x in rng.split("-"))
        for i, nm in enumerate(names):
            stem = os.path.splitext(nm)[0]
            if lo <= stem <= hi:
                rots[i] = (int(deg) // 90) % 4
                locked.add(i)
    if locked:
        log(f"  rotation locked for {len(locked)} pictures")
    anchors = {i: (np.array([reg[i][0]["x"], reg[i][0]["y"]]), 1.0)
               for i in range(n) if rel[i] and reg[i][0]["rot"] == rots[i]}

    log("Step 2: neighbours in photo order (phase correlation)")
    pc = PC(paths, rots)
    # rotation for pictures without a certain hit on the map: the one that fits best with the previous picture
    fixed = [(rel[i] and reg[i][0]["rot"] == rots[i]) or i in locked for i in range(n)]
    changed = 0
    for i in range(1, n):
        if fixed[i]:
            continue
        q, r = pc.best_rot(i - 1, i)
        if q > 0.2 and r != rots[i]:
            rots[i] = r
            pc.set_rots(rots)
            changed += 1
    log(f"  rotation changed for {changed} pictures")
    edges = []
    for i in range(n - 1):
        dx, dy, _ = pc.shift(i, i + 1)
        q = pc.ncc(i, i + 1, (dx, dy))
        if q > 0.15 and np.hypot(dx, dy) > 100:
            edges.append((i, i + 1, np.array([dx, dy]), min(1.0, q * 2)))
    log(f"  {len(edges)} edges of {n-1}")

    if a.prior:
        P = json.load(open(a.prior))["images"]
        prot = [int(P[nm]["rot_deg"]) // 90 % 4 for nm in names]
        ppos = np.array([np.array(P[nm]["T"])[:, 2] - rot_T(r, 0, 0)[:, 2] for nm, r in zip(names, prot)])
        cnt = 0
        for i in range(n):
            for j in range(i + 1, n):
                if prot[i] != rots[i] or prot[j] != rots[j]:
                    continue
                d = ppos[j] - ppos[i]
                wi, hi = (W0, H0) if rots[i] % 2 == 0 else (H0, W0)
                if abs(d[0]) < 0.8 * wi and abs(d[1]) < 0.8 * hi:
                    edges.append((i, j, d, a.prior_weight))
                    cnt += 1
        log(f"  {cnt} weak links from {os.path.basename(a.prior)}")

    scache = {}
    tried = {(e[0], e[1]) for e in edges}
    for rnd in range(3):
        pos, we, wa = solve_translations(n, edges, anchors)
        good_e = int((we > 0.5).sum())
        good_a = sum(1 for v in wa.values() if v > 0.5)
        log(f"Step 3.{rnd}: {good_e}/{len(edges)} edges and {good_a}/{len(anchors)} anchors agree")
        added = 0
        for i in range(n):
            for j in range(i + 1, n):
                if (i, j) in tried:
                    continue
                d = pos[j] - pos[i]
                wi, hi = (W0, H0) if rots[i] % 2 == 0 else (H0, W0)
                if abs(d[0]) > 0.8 * wi or abs(d[1]) > 0.8 * hi:
                    continue
                tried.add((i, j))
                dx, dy, _ = pc.shift(i, j)
                q = pc.ncc(i, j, (dx, dy))
                if q > 0.25:
                    edges.append((i, j, np.array([dx, dy]), min(1.0, q * 2)))
                    added += 1
                se = sift_edge(paths, rots, i, j, scache)
                if se is not None:
                    edges.append((i, j, se[0], min(1.0, se[1] / 40)))
                    added += 1
        log(f"  {added} new edges (overlap, phase correlation + point matching)")
        if added == 0:
            break

    # row linking: each section in photo order votes on its placement against nearby rows
    for rnd in range(3):
        pos, we, wa = solve_translations(n, edges, anchors)
        moved = 0
        for seg in segments(n, edges, we):
            v = vote_segment(pc, pos, seg, n)
            if v is None:
                continue
            off, inl = v
            new = 0
            for (o, i, j, d, q) in inl:
                key = (min(i, j), max(i, j))
                if key in tried and np.linalg.norm(off) < 25:
                    continue
                tried.add(key)
                if i < j:
                    edges.append((i, j, d, min(1.0, q * 2)))
                else:
                    edges.append((j, i, -d, min(1.0, q * 2)))
                new += 1
            if np.linalg.norm(off) > 25:
                for i in seg:
                    anchors[i] = (pos[i] + off, 3.0)
                moved += 1
                log(f"  section {names[seg[0]]}..{names[seg[-1]]} moved by {off.astype(int)} "
                    f"({len(inl)} votes, {new} new edges)")
        if not moved:
            break

    # weak "go on in the same direction" links where the photo series has no accepted neighbour edge
    pos, we, wa = solve_translations(n, edges, anchors)
    okseq = {e[0]: e[2] for k, e in enumerate(edges) if e[1] == e[0] + 1 and we[k] > 0.5}
    weak = 0
    for i in range(n - 1):
        if i in okseq:
            continue
        near = [okseq[k] for k in range(max(0, i - 4), min(n - 1, i + 5))
                if k in okseq and abs(okseq[k][1]) < 200]
        if len(near) < 2:
            continue
        # the same direction as the nearest accepted step (before, otherwise after)
        prev = [okseq[k] for k in range(i - 1, max(-1, i - 5), -1) if k in okseq and abs(okseq[k][1]) < 200]
        nxt = [okseq[k] for k in range(i + 1, min(n - 1, i + 5)) if k in okseq and abs(okseq[k][1]) < 200]
        ref_step = prev[0] if prev else nxt[0]
        same = [d for d in near if np.sign(d[0]) == np.sign(ref_step[0])]
        d = np.median(np.array(same), axis=0)
        edges.append((i, i + 1, d, 0.05))
        weak += 1
    log(f"  {weak} weak direction links")

    # floating groups (no anchors that agree): place the whole group on the map
    for rnd in range(2):
        pos, we, wa = solve_translations(n, edges, anchors)
        comps = groups(n, [e for k, e in enumerate(edges) if we[k] > 0.5])
        moved = 0
        for comp in comps:
            if any(i in anchors and wa[i] > 0.5 for i in comp):
                continue
            off = place_group(paths, rots, pos, comp, ref, K)
            if off is None:
                continue
            for i in comp:
                anchors[i] = (pos[i] + off, 1.0)
            moved += 1
            log(f"  group of {len(comp)} pictures ({names[min(comp)]}..{names[max(comp)]}) placed on the map")
        if not moved:
            break
        pos, we, wa = solve_translations(n, edges, anchors)
        added = 0
        for i in range(n):
            for j in range(i + 1, n):
                if (i, j) in tried:
                    continue
                d = pos[j] - pos[i]
                wi, hi = (W0, H0) if rots[i] % 2 == 0 else (H0, W0)
                if abs(d[0]) > 0.8 * wi or abs(d[1]) > 0.8 * hi:
                    continue
                tried.add((i, j))
                dx, dy, _ = pc.shift(i, j)
                q = pc.ncc(i, j, (dx, dy))
                if q > 0.25:
                    edges.append((i, j, np.array([dx, dy]), min(1.0, q * 2)))
                    added += 1
                se = sift_edge(paths, rots, i, j, scache)
                if se is not None:
                    edges.append((i, j, se[0], min(1.0, se[1] / 40)))
                    added += 1
        log(f"  {added} new edges after placing the groups")

    pos, we, wa = solve_translations(n, edges, anchors)
    deg = np.zeros(n, int)
    for k, e in enumerate(edges):
        if we[k] > 0.5:
            deg[e[0]] += 1
            deg[e[1]] += 1
    T = {i: rot_T(rots[i], *pos[i]) for i in range(n)}
    res = np.array([np.linalg.norm(pos[e[1]] - pos[e[0]] - e[2]) for k, e in enumerate(edges) if we[k] > 0.5])
    log(f"  accepted edges: {len(res)}, residual median {np.median(res):.1f}px, 90% {np.percentile(res, 90):.1f}px")

    log("Step 4: exposure")
    members = list(range(n))
    flat = stitch.flatfield(paths, members)
    np.save(os.path.join(a.out, f"{a.name}_flat.npy"), flat)
    G = stitch.gains(paths, T, [dict(i=e[0], j=e[1]) for k, e in enumerate(edges) if we[k] > 0.5], members, flat)
    json.dump(dict(feat_scale=FS, method="ref", ref=os.path.basename(a.ref), scale_ref=K,
                   images={names[i]: dict(T=T[i].tolist(), gain=G[i].tolist(), rot_deg=90.0 * rots[i],
                                          edges=int(deg[i]), anchor=bool(i in anchors and wa[i] > 0.5))
                           for i in range(n)},
                   missing=[]),
              open(os.path.join(a.out, f"{a.name}_transforms.json"), "w"), indent=1)
    with open(os.path.join(a.out, f"{a.name}_report.txt"), "w", encoding="utf-8") as f:
        f.write(f"pictures: {n}, method: map ({os.path.basename(a.ref)}) + neighbour edges, robust solution\n")
        f.write(f"accepted edges: {len(res)}, anchors that agree: {sum(1 for v in wa.values() if v > 0.5)}\n")
        f.write("pictures without an accepted neighbour edge (uncertain placement): "
                + ", ".join(names[i] for i in range(n) if deg[i] == 0) + "\n\n")
        for i in range(n):
            f.write(f"  {names[i]}  rot {90*rots[i]:3d}  edges {deg[i]:2d}  "
                    f"anchor {'ja' if i in anchors and wa[i] > 0.5 else '-'}\n")
    log(f"done ({time.time()-t0:.0f}s). Render with: stitch.py {a.src} {a.out} --name {a.name} --reuse")


if __name__ == "__main__":
    main()
