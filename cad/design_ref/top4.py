import cv2, numpy as np, json
from scipy.interpolate import splprep, splev
im = cv2.imread('/mnt/user-data/uploads/fd68b92d-image.png', 0)
roi = im[120:548, 170:800]; ink = roi < 140
xc, s = 314.0, 156.6 / 588.0
def runs(c, y0):
    ys = np.where(c)[0] + y0; out = []
    for y in ys:
        if out and y - out[-1][1] <= 1: out[-1][1] = y
        else: out.append([y, y])
    return out
def band_top(x, guess):          # top of the bevel line nearest the guess, in column x
    r = runs(ink[guess - 4:guess + 5, x], guess - 4)
    return min(r, key=lambda q: abs(q[0] - guess))[0] if r else None
top = np.load('top_px.npy'); top = top[(top[:, 0] - xc) * s <= 51.0]
# under the caps: right and left (mirrored) bevel line, minus the edge-to-bevel offset (10 px at x 51 -> 9 px at x 72)
under = []
for xm in np.arange(52.0, 71.6, 0.5):
    g = int(round(np.interp(xm, [51.1, 72.0], [45, 69])))
    vals = []
    for x in (int(round(xc + xm / s)), int(round(xc - xm / s))):
        b = band_top(x, g)
        if b is not None: vals.append(b)
    if vals:
        off = np.interp(xm, [51.1, 71.9], [10.0, 9.0])
        under.append((xc + xm / s, np.mean(vals) - off))
under = np.array(under)
# corner + side: visible outer edge, right and left averaged
corner = []
for xm in np.arange(71.9, 74.6, 0.27):
    ys = []
    for x in (int(round(xc + xm / s)), int(round(xc - xm / s))):
        r = runs(ink[50:80, x], 50)
        if r: ys.append(r[0][0])
    if ys: corner.append((xc + xm / s, np.mean(ys)))
side = []
for y in range(76, 132):
    xr = np.where(ink[y, 575:606])[0]; xl = np.where(ink[y, 22:55])[0]
    if len(xr) and len(xl):
        side.append((xc + ((575 + xr.max()) - (22 + xl.min())) / 2, y))
P = np.vstack([top, under, np.array(corner), np.array(side)])
X = (P[:, 0] - xc) * s; D = (P[:, 1] - 21.0) * s
key = np.where(X < 74.5, X, 74.5 + D)
o = np.argsort(key); X, D = X[o], D[o]
Xa = np.r_[-X[1:6][::-1], X]; Da = np.r_[D[1:6][::-1], D]
tck, u = splprep([Xa, Da], s=len(Xa) * 0.04)
x_, d_ = splev(np.linspace(u[5], 1, 500), tck)
pts = np.column_stack([x_, np.maximum(d_, 0)]); pts[0] = (0, 0)
seg = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
t = np.linspace(0, seg[-1], int(seg[-1] / 1.0))
rs = np.column_stack([np.interp(t, seg, pts[:, i]) for i in (0, 1)])
json.dump(dict(pts=rs.round(3).tolist(), note='J3b: edge under the SA/SD caps from the bevel line minus the measured offset'), open('top_mm_v2.json', 'w'))
old = np.array(json.load(open('/home/claude/baton-tx/cad/design_ref/top_trace_mm.json'))['pts'])
for xq in (40, 50, 55, 60, 65, 70, 72, 73, 74, 75, 76):
    i = np.argmin(np.abs(rs[:, 0] - xq) + (rs[:, 1] > 40) * 99); j = np.argmin(np.abs(old[:, 0] - xq) + (old[:, 1] > 40) * 99)
    print(f'x {xq:4.0f}  drop new {rs[i,1]:5.2f}   old {old[j,1]:5.2f}')
print('end', rs[-1].round(2))
