import json, numpy as np
d = json.load(open('bottom_px.json'))
s, xc, ylow = d['s'], d['xc'], d['ylow']
bot = np.array(d['bot']); side = np.array(d['side'])
X = lambda px: (px - xc) * s
H = lambda py: (ylow - py) * s                     # height above the lobe bottom, mm
pts = [(X(x), H(y)) for x, y in bot if X(x) <= 71.0]
pts += [(X(x), H(y)) for x, y in side[::-1] if 5.5 <= H(y) <= 19.5]
pts = np.array(sorted(pts, key=lambda p: (p[0] < 71.0 and -1 or 1, p[0] if p[0] < 71.0 else p[1])))
# keep the corner/side samples monotonic in height, smooth both coordinates (pixel steps are 0.27 mm)
k = 7
pad = np.vstack([np.repeat(pts[:1], k, 0), pts, np.repeat(pts[-1:], k, 0)])
ker = np.ones(2 * k + 1) / (2 * k + 1)
sm = np.column_stack([np.convolve(pad[:, i], ker, 'valid') for i in (0, 1)])
sm[:, 1] = np.where(sm[:, 0] < 33.0, sm[sm[:, 0] < 33.0, 1].mean(), sm[:, 1])   # the drawing's centre is dead flat
# resample along arc length to ~1.2 mm spacing
seg = np.r_[0, np.cumsum(np.hypot(*np.diff(sm, axis=0).T))]
n = int(seg[-1] / 1.2)
t = np.linspace(0, seg[-1], n)
rs = np.column_stack([np.interp(t, seg, sm[:, i]) for i in (0, 1)])
json.dump(dict(pts=rs.round(3).tolist(), side_x=77.5, flat_h=float(sm[0, 1])), open('bottom_mm.json', 'w'))
print('points', len(rs), 'flat height', round(sm[0, 1], 2), 'end', rs[-1].round(2), 'lowest at x', rs[rs[:, 1].argmin()].round(2))
