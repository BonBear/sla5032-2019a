"""Stitch microscope pictures of a circuit board into one large picture.

The pictures may be taken in any order and rotation. The script:
  1. finds SIFT points in each picture (scaled down to 1/4),
  2. finds candidate neighbours through a shared search index and verifies them with RANSAC,
  3. solves position/rotation/scale of all pictures globally (least squares),
  4. evens out exposure/white balance between the pictures,
  5. renders an overview picture and saves the transforms as JSON.

The original pictures are never changed.

Usage:
  python stitch.py <picture folder> <output folder> [--name top] [--render 0.25] [--on-top PICA0252,PICA0253,...]
  python stitch.py <picture folder> <output folder> --name top --render 1.0 --crop x0,y0,x1,y1   (cut-out in full resolution,
                                                                                     coordinates in the overview picture)
"""
import argparse
import json
import os
import sys
import time

import cv2
import numpy as np

FEAT_SCALE = 0.25          # the pictures are analysed in 1/4 resolution
READ_FLAGS = {1.0: cv2.IMREAD_COLOR, 0.5: cv2.IMREAD_REDUCED_COLOR_2,
              0.25: cv2.IMREAD_REDUCED_COLOR_4, 0.125: cv2.IMREAD_REDUCED_COLOR_8}


def log(*a):
    print(*a, flush=True)


def read(path, scale):
    flag = READ_FLAGS.get(scale)
    if flag is not None:
        return cv2.imread(path, flag)
    im = cv2.imread(path, cv2.IMREAD_COLOR)
    return cv2.resize(im, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)


# ---------------------------------------------------------------- features
def features(paths):
    sift = cv2.SIFT_create(nfeatures=2500, contrastThreshold=0.02)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    kps, descs = [], []
    for k, p in enumerate(paths):
        g = cv2.cvtColor(read(p, FEAT_SCALE), cv2.COLOR_BGR2GRAY)
        g = clahe.apply(g)
        kp, d = sift.detectAndCompute(g, None)
        kps.append(np.float32([x.pt for x in kp]))
        descs.append(d if d is not None else np.zeros((0, 128), np.float32))
        if k % 25 == 0:
            log(f"  points {k}/{len(paths)}: {len(kp)}")
    return kps, descs


# ---------------------------------------------------------------- matching
def candidates(descs, per_image=14, only=None):
    """Vote for likely neighbours with one shared FLANN index."""
    all_d = np.vstack(descs).astype(np.float32)
    owner = np.concatenate([np.full(len(d), i) for i, d in enumerate(descs)])
    flann = cv2.flann_Index(all_d, dict(algorithm=1, trees=4))
    pairs = set()
    n = len(descs)
    for i, d in enumerate(descs):
        if only is not None and i not in only:
            continue
        if len(d) == 0:
            continue
        idx, _ = flann.knnSearch(d.astype(np.float32), 6, params=dict(checks=48))
        votes = np.bincount(owner[idx.ravel()], minlength=n).astype(float)
        votes[i] = 0
        for j in np.argsort(-votes)[:per_image]:
            if votes[j] > 0:
                pairs.add((min(i, j), max(i, j)))
    return sorted(pairs)


def verify(kps, descs, pairs, min_inl=25, min_ratio=0.15):
    matcher = cv2.FlannBasedMatcher(dict(algorithm=1, trees=4), dict(checks=64))
    edges = []
    for n_done, (i, j) in enumerate(pairs):
        if len(descs[i]) < 10 or len(descs[j]) < 10:
            continue
        m = matcher.knnMatch(descs[i], descs[j], k=2)
        good = [a for a, b in (x for x in m if len(x) == 2) if a.distance < 0.75 * b.distance]
        if len(good) < 20:
            continue
        pi = kps[i][[g.queryIdx for g in good]]
        pj = kps[j][[g.trainIdx for g in good]]
        M, inl = cv2.estimateAffinePartial2D(pj, pi, method=cv2.RANSAC,
                                             ransacReprojThreshold=3.0, maxIters=4000, confidence=0.999)
        if M is None:
            continue
        inl = inl.ravel().astype(bool)
        s = float(np.hypot(M[0, 0], M[1, 0]))
        if inl.sum() < min_inl or inl.mean() < min_ratio or not (0.95 < s < 1.05):
            continue
        edges.append(dict(i=i, j=j, n=int(inl.sum()), pi=pi[inl], pj=pj[inl], M=M))
        if n_done % 200 == 0:
            log(f"  pair {n_done}/{len(pairs)}, accepted edges {len(edges)}")
    return edges


def rescue(paths, missing, members, window=20, min_inl=20):
    """More careful matching for pictures that were left out: 5000 points, compared with neighbours in photo order."""
    sift = cv2.SIFT_create(nfeatures=5000, contrastThreshold=0.01)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    cache = {}

    def F(k):
        if k not in cache:
            g = clahe.apply(cv2.cvtColor(read(paths[k], FEAT_SCALE), cv2.COLOR_BGR2GRAY))
            kp, d = sift.detectAndCompute(g, None)
            cache[k] = (np.float32([x.pt for x in kp]), d)
        return cache[k]
    matcher = cv2.FlannBasedMatcher(dict(algorithm=1, trees=4), dict(checks=96))
    mem = set(members)
    edges = []
    for q in missing:
        kq, dq = F(q)
        if dq is None or len(dq) < 10:
            continue
        for n in range(max(0, q - window), min(len(paths), q + window + 1)):
            if n == q or (n not in mem and n not in missing):
                continue
            k, d = F(n)
            if d is None or len(d) < 10:
                continue
            good = [a for a, b in (x for x in matcher.knnMatch(dq, d, k=2) if len(x) == 2)
                    if a.distance < 0.8 * b.distance]
            if len(good) < min_inl:
                continue
            pq = kq[[g.queryIdx for g in good]]
            pn = k[[g.trainIdx for g in good]]
            M, inl = cv2.estimateAffinePartial2D(pn, pq, method=cv2.RANSAC, ransacReprojThreshold=3.0,
                                                 maxIters=4000, confidence=0.999)
            if M is None:
                continue
            inl = inl.ravel().astype(bool)
            sc = float(np.hypot(M[0, 0], M[1, 0]))
            if inl.sum() >= min_inl and 0.97 < sc < 1.03:
                edges.append(dict(i=q, j=n, n=int(inl.sum()), pi=pq[inl], pj=pn[inl], M=M))
    return edges


# ---------------------------------------------------------------- global solve
def components(n, edges):
    parent = list(range(n))

    def f(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for e in edges:
        parent[f(e["i"])] = f(e["j"])
    comp = {}
    for k in range(n):
        comp.setdefault(f(k), []).append(k)
    return sorted(comp.values(), key=len, reverse=True)


def solve(n, edges, anchor, members, max_pts=40):
    """Similarity per picture: X = a*x - b*y + tx, Y = b*x + a*y + ty. Linear least squares problem."""
    idx = {m: k for k, m in enumerate(members)}
    rows, rhs = [], []
    nv = 4 * len(members)

    def put(r, img, x, y, sign, coord):
        base = 4 * idx[img]
        if coord == 0:
            r[base + 0] += sign * x
            r[base + 1] += -sign * y
            r[base + 2] += sign
        else:
            r[base + 0] += sign * y
            r[base + 1] += sign * x
            r[base + 3] += sign
    for e in edges:
        if e["i"] not in idx or e["j"] not in idx:
            continue
        sel = np.linspace(0, len(e["pi"]) - 1, min(max_pts, len(e["pi"]))).astype(int)
        w = np.sqrt(min(e["n"], 200) / len(sel))
        for (xi, yi), (xj, yj) in zip(e["pi"][sel], e["pj"][sel]):
            for c in (0, 1):
                r = np.zeros(nv)
                put(r, e["i"], xi, yi, 1, c)
                put(r, e["j"], xj, yj, -1, c)
                rows.append(r * w)
                rhs.append(0.0)
    # anchor: identity
    big = 1e4
    for k, val in enumerate((1.0, 0.0, 0.0, 0.0)):
        r = np.zeros(nv)
        r[4 * idx[anchor] + k] = big
        rows.append(r)
        rhs.append(val * big)
    A = np.array(rows)
    sol = np.linalg.lstsq(A, np.array(rhs), rcond=None)[0]
    T = {}
    for m in members:
        a, b, tx, ty = sol[4 * idx[m]: 4 * idx[m] + 4]
        T[m] = np.array([[a, -b, tx], [b, a, ty]])
    return T


def apply(T, p):
    return p @ T[:, :2].T + T[:, 2]


def edge_residual(T, e):
    return float(np.median(np.linalg.norm(apply(T[e["i"]], e["pi"]) - apply(T[e["j"]], e["pj"]), axis=1)))


# ---------------------------------------------------------------- exposure
def gains(paths, T, edges, members, flat):
    """Gain per picture and colour channel so that the overlaps get the same mean value."""
    sc = 0.125
    small = {m: (read(paths[m], sc).astype(np.float32) + 1) / flat for m in members}
    k = sc / FEAT_SCALE
    S = np.diag([k, k, 1.0])
    rows, rhs = [], []
    idx = {m: q for q, m in enumerate(members)}
    for e in edges:
        i, j = e["i"], e["j"]
        if i not in idx or j not in idx:
            continue
        Ti = np.vstack([T[i], [0, 0, 1]])
        Tj = np.vstack([T[j], [0, 0, 1]])
        R = (S @ np.linalg.inv(Ti) @ Tj @ np.linalg.inv(S))[:2]      # picture j -> picture i (small scale)
        h, w = small[i].shape[:2]
        wj = cv2.warpAffine(small[j], R, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
        mask = cv2.warpAffine(np.ones(small[j].shape[:2], np.uint8), R, (w, h)) > 0
        mask = cv2.erode(mask.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        if mask.sum() < 500:
            continue
        mi = np.log(small[i][mask].mean(0))
        mj = np.log(wj[mask].mean(0))
        r = np.zeros(len(members))
        r[idx[i]], r[idx[j]] = 1, -1
        rows.append(r)
        rhs.append(mj - mi)
    reg = 0.02
    A = np.vstack(rows + [np.eye(len(members)) * reg])
    B = np.vstack(rhs + [np.zeros((len(members), 3))])
    g = np.linalg.lstsq(A, B, rcond=None)[0]
    g -= np.median(g, axis=0)
    return {m: np.exp(g[idx[m]]) for m in members}


# ---------------------------------------------------------------- flat field
def flatfield(paths, members):
    """Mean of all pictures (normalised) = the microscope's light falloff towards the edges."""
    acc = None
    for m in members:
        im = read(paths[m], 0.125).astype(np.float32) + 1
        im /= im.mean((0, 1))
        acc = im if acc is None else acc + im
    acc = cv2.GaussianBlur(acc / len(members), (0, 0), 25)
    return acc / acc.max((0, 1))


def flat_at(flat, shape):
    return cv2.resize(flat, (shape[1], shape[0]), interpolation=cv2.INTER_LINEAR)


# ---------------------------------------------------------------- render
def feather(h, w):
    y = np.minimum(np.arange(h), np.arange(h)[::-1])[:, None]
    x = np.minimum(np.arange(w), np.arange(w)[::-1])[None, :]
    d = np.minimum(x / w, y / h).astype(np.float32)
    return np.clip(d / 0.12, 0, 1)


def render(paths, T, G, order, scale, flat, crop=None, top=(), glare=48.0, per_image_eq=True):
    """scale = render scale relative to the original pictures; mosaic coordinates are in FEAT_SCALE.

    Overlaps are blended as a weighted mean: the weight is highest in the middle of the picture (feather) and lower where
    the picture is bright (reflection/haze), so that the picture with the least reflection in a place counts the most.
    Pictures in `top` (e.g. the FPGA without its heat sink) are placed on top of the rest.
    """
    k = scale / FEAT_SCALE
    corners = {}
    for m in order:
        h, w = 3456 * FEAT_SCALE, 4608 * FEAT_SCALE
        corners[m] = apply(T[m], np.float32([[0, 0], [w, 0], [0, h], [w, h]]))
    allc = np.vstack(list(corners.values()))
    x0, y0 = allc.min(0)
    x1, y1 = allc.max(0)
    if crop is not None:
        x0, y0, x1, y1 = crop          # in overview coordinates (FEAT_SCALE, relative to the minimum corner)
        x0 += allc.min(0)[0]
        x1 += allc.min(0)[0]
        y0 += allc.min(0)[1]
        y1 += allc.min(0)[1]
    W, H = int(np.ceil((x1 - x0) * k)), int(np.ceil((y1 - y0) * k))
    log(f"  rendering {W}x{H} px")
    acc = {g: np.zeros((H, W, 3), np.float32) for g in ("base", "top")}
    wsum = {g: np.zeros((H, W), np.float32) for g in ("base", "top")}
    fsum_top = np.zeros((H, W), np.float32)
    off = np.array([[k, 0, -x0 * k], [0, k, -y0 * k], [0, 0, 1]])
    sig = max(1.0, 3.0 * scale / 0.25)
    target = None
    if per_image_eq:
        bgs = []
        for m in order:
            im = read(paths[m], 0.125).astype(np.float32)
            im = (im / flat_at(flat, im.shape) * G[m]).astype(np.float32)
            g, okk = bg_grid(im, np.ones(im.shape[:2], bool), 0.125)
            bgs.append(g[okk])
        target = np.median(np.vstack(bgs), axis=0)
        log(f"  background level (BGR): {np.round(target, 1)}")
    for n_done, m in enumerate(order):
        cc = (corners[m] - [x0, y0]) * k
        bx0, by0 = np.floor(cc.min(0)).astype(int)
        bx1, by1 = np.ceil(cc.max(0)).astype(int)
        bx0, by0 = max(bx0, 0), max(by0, 0)
        bx1, by1 = min(bx1, W), min(by1, H)
        if bx1 <= bx0 or by1 <= by0:
            continue
        img = read(paths[m], scale).astype(np.float32)
        img = (img / flat_at(flat, img.shape) * G[m]).astype(np.float32)
        if per_image_eq:
            img = equalize(img, np.ones(img.shape[:2], bool), scale, target).astype(np.float32)
        h, w = img.shape[:2]
        lum = cv2.GaussianBlur(cv2.cvtColor(np.clip(img, 0, 255), cv2.COLOR_BGR2GRAY), (0, 0), sig)
        fea = feather(h, w)
        wgt = fea * np.exp(-lum / glare)
        P = np.diag([FEAT_SCALE / scale, FEAT_SCALE / scale, 1.0])
        M = off @ np.vstack([T[m], [0, 0, 1]]) @ P
        M[0, 2] -= bx0
        M[1, 2] -= by0
        size = (bx1 - bx0, by1 - by0)
        wimg = cv2.warpAffine(img, M[:2], size, flags=cv2.INTER_LINEAR)
        ww = cv2.warpAffine(wgt, M[:2], size, flags=cv2.INTER_LINEAR)
        g = "top" if m in top else "base"
        acc[g][by0:by1, bx0:bx1] += wimg * ww[..., None]
        wsum[g][by0:by1, bx0:bx1] += ww
        if g == "top":
            fsum_top[by0:by1, bx0:bx1] += cv2.warpAffine(fea, M[:2], size, flags=cv2.INTER_LINEAR)
        if n_done % 25 == 0:
            log(f"  drawn {n_done}/{len(order)}")
    out = acc["base"] / np.maximum(wsum["base"], 1e-12)[..., None]
    if top:
        a = np.clip(fsum_top, 0, 1)[..., None]
        t_img = acc["top"] / np.maximum(wsum["top"], 1e-12)[..., None]
        out = out * (1 - a) + t_img * a
    valid = (wsum["base"] + wsum["top"]) > 0
    return out, valid


def bg_grid(img, valid, scale, pct=15):
    """Local background level (solder mask) per square of ~2 mm, as a percentile. Returns (grid, ok)."""
    f = 0.0625 / scale
    small = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    vs = cv2.resize(valid.astype(np.uint8), (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
    bs = 32
    gh, gw = int(np.ceil(small.shape[0] / bs)), int(np.ceil(small.shape[1] / bs))
    grid = np.full((gh, gw, 3), np.nan, np.float32)
    for gy in range(gh):
        for gx in range(gw):
            blk = small[gy * bs:(gy + 1) * bs, gx * bs:(gx + 1) * bs]
            mk = vs[gy * bs:(gy + 1) * bs, gx * bs:(gx + 1) * bs]
            if mk.sum() > 0.3 * mk.size:
                grid[gy, gx] = np.percentile(blk[mk], pct, axis=0)
    return grid, ~np.isnan(grid[..., 0])


def equalize(img, valid, scale, target=None, strength=1.0, pct=15):
    """Removes local reflection haze and light falloff in the finished mosaic.

    The background level (the solder mask) is estimated locally as the 30th percentile in squares of ~2 mm. Where it is too bright
    it is treated as a white haze (I = J*t + 255*(1-t)) and removed; where it is too dark the picture is amplified.
    """
    grid, ok = bg_grid(img, valid, scale, pct)
    if not ok.any():
        return img
    if target is None:
        target = np.median(grid[ok], axis=0)
    target = np.asarray(target, np.float32)
    # fill empty squares with the nearest valid value and smooth
    filled = grid.copy()
    wts = ok.astype(np.float32)
    g0 = np.where(ok[..., None], grid, 0)
    num = cv2.GaussianBlur(g0 * wts[..., None], (0, 0), 3)
    den = cv2.GaussianBlur(wts, (0, 0), 3)[..., None]
    est = num / np.maximum(den, 1e-6)
    filled = np.where(ok[..., None], grid, est)
    bg = cv2.GaussianBlur(filled, (0, 0), 1.0)
    bg = cv2.resize(bg, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
    bg = target + (bg - target) * strength
    out = np.empty_like(img)
    for c in range(3):
        b = np.clip(bg[..., c], 1, 254)
        tg = float(target[c])
        t = np.clip((255 - b) / (255 - tg), 0.45, 1.0)          # haze transmission (only where b > target)
        haze = (img[..., c] - 255 * (1 - t)) / t
        gain = img[..., c] * np.clip(tg / b, 1.0, 2.0)          # gain where b < target
        out[..., c] = np.where(b > tg, haze, gain)
    return out


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--name", default="mosaic")
    ap.add_argument("--render", type=float, default=0.25)
    ap.add_argument("--on-top", default="", help="picture names (without .jpg) to draw last, separated by commas")
    ap.add_argument("--crop", default=None)
    ap.add_argument("--reuse", action="store_true", help="reuse saved transforms (only render again)")
    ap.add_argument("--mosaic-equalize", action="store_true", help="extra equalising of the whole mosaic afterwards")
    ap.add_argument("--no-equalize", action="store_true", help="skip the local light equalising")
    ap.add_argument("--rotate", type=float, default=0, help="rotate the whole mosaic (degrees)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tfile = os.path.join(a.out, f"{a.name}_transforms.json")
    names = sorted(f for f in os.listdir(a.src) if f.lower().endswith((".jpg", ".jpeg", ".png")))
    paths = [os.path.join(a.src, f) for f in names]
    t0 = time.time()

    if os.path.exists(tfile) and (a.crop or a.reuse):
        data = json.load(open(tfile))
        T = {names.index(k): np.array(v["T"]) for k, v in data["images"].items()}
        G = {names.index(k): np.array(v["gain"]) for k, v in data["images"].items()}
        members = list(T)
        flat = np.load(os.path.join(a.out, f"{a.name}_flat.npy"))
    else:
        log(f"{len(paths)} pictures. Step 1: points")
        kps, descs = features(paths)
        log("Step 2: candidate pairs")
        pairs = candidates(descs)
        log(f"  {len(pairs)} candidate pairs")
        edges = verify(kps, descs, pairs)
        log(f"  {len(edges)} accepted edges ({time.time()-t0:.0f}s)")
        comps = components(len(paths), edges)
        members = comps[0]
        missing = [k for k in range(len(paths)) if k not in members]
        if missing:
            log(f"  second attempt for {len(missing)} pictures: more points, neighbours in photo order")
            more = rescue(paths, missing, members)
            log(f"  {len(more)} extra edges")
            edges += more
            comps = components(len(paths), edges)
            members = comps[0]
        anchor = max(members, key=lambda m: sum(e["n"] for e in edges if m in (e["i"], e["j"])))
        log("Step 3: global solution")
        for it in range(4):
            T = solve(len(paths), edges, anchor, members)
            res = [edge_residual(T, e) for e in edges if e["i"] in T and e["j"] in T]
            bad = [e for e in edges if e["i"] in T and e["j"] in T and edge_residual(T, e) > 4.0]
            log(f"  round {it}: median residual {np.median(res):.2f}px, max {max(res):.1f}px, bad edges {len(bad)}")
            if not bad:
                break
            worst = max(bad, key=lambda e: edge_residual(T, e))
            edges = [e for e in edges if e is not worst] if len(bad) < 3 else \
                [e for e in edges if e not in bad]
            comps = components(len(paths), edges)
            members = comps[0] if anchor in comps[0] else next(c for c in comps if anchor in c)
        if a.rotate:
            c, s_ = np.cos(np.radians(a.rotate)), np.sin(np.radians(a.rotate))
            Rm = np.array([[c, -s_], [s_, c]])
            T = {m: np.hstack([Rm @ T[m][:, :2], (Rm @ T[m][:, 2])[:, None]]) for m in T}
        log("Step 4: exposure")
        flat = flatfield(paths, members)
        np.save(os.path.join(a.out, f"{a.name}_flat.npy"), flat)
        G = gains(paths, T, edges, members, flat)
        rot = {m: float(np.degrees(np.arctan2(T[m][1, 0], T[m][0, 0]))) for m in members}
        json.dump(dict(feat_scale=FEAT_SCALE, anchor=names[anchor],
                       images={names[m]: dict(T=T[m].tolist(), gain=G[m].tolist(), rot_deg=rot[m]) for m in members},
                       missing=[names[k] for k in range(len(names)) if k not in members]),
                  open(tfile, "w"), indent=1)
        with open(os.path.join(a.out, f"{a.name}_report.txt"), "w", encoding="utf-8") as f:
            f.write(f"pictures: {len(names)}, in the mosaic: {len(members)}\n")
            f.write("missing (no certain match): " + ", ".join(names[k] for k in range(len(names)) if k not in members) + "\n")
            f.write(f"other groups: {[ [names[k] for k in c] for c in comps[1:] ]}\n\n")
            f.write("rotation per picture (degrees):\n")
            for m in sorted(members):
                f.write(f"  {names[m]}  {rot[m]:7.1f}\n")
        log(f"  in the mosaic: {len(members)}/{len(names)}")

    top = [names.index(n + ".jpg") for n in a.on_top.split(",") if n and n + ".jpg" in names]
    order = sorted(members)
    crop = tuple(float(v) for v in a.crop.split(",")) if a.crop else None
    log("Step 5: rendering")
    img, valid = render(paths, T, G, order, a.render, flat, crop, top=set(top), per_image_eq=not a.no_equalize)
    if a.mosaic_equalize:
        log("Step 6: light equalising of the whole mosaic")
        img = equalize(img, valid, a.render, strength=0.5)
    img = np.clip(img, 0, 255).astype(np.uint8)
    img[~valid] = 0
    suffix = f"_crop_{'_'.join(a.crop.split(','))}" if crop else ""
    outp = os.path.join(a.out, f"{a.name}_{a.render:g}{suffix}.jpg")
    cv2.imwrite(outp, img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    log(f"done: {outp} ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
