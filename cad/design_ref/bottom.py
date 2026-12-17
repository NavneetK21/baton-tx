import cv2, numpy as np, json
im = cv2.imread('/mnt/user-data/uploads/fd68b92d-image.png', 0)
x0, y0 = 170, 120
roi = im[y0:548, x0:800]
ink = roi < 140
# dimension extension lines: columns inked over y 300..427 continuously
ext = [x for x in range(roi.shape[1]) if ink[300:427, x].sum() > 120]
xl, xr = min(ext), max(ext)
xl = max(e for e in ext if e < 300); xr = min(e for e in ext if e > 300)
s = 156.6 / (xr - xl); xc = (xl + xr) / 2
print('extension lines', xl, xr, 'mm/px', round(s, 4), 'xc', xc)
# right half bottom edge: lowest ink row (outer edge) per column, above the dimension text
bot = []
for x in range(int(xc), xr - 2):
    ys = np.where(ink[250:418, x])[0]
    if len(ys): bot.append((x, 250 + ys.max()))
bot = np.array(bot, float)
ylow = bot[:, 1].max(); xlow = bot[bot[:, 1].argmax(), 0]
print('lowest', xlow, ylow, '-> x mm', round((xlow - xc) * s, 1))
# right side edge: outermost ink column per row, inside the extension line
side = []
for y in range(60, int(ylow) + 1):
    xs = np.where(ink[y, int(xc):xr - 2])[0]
    if len(xs): side.append((int(xc) + xs.max(), y))
side = np.array(side, float)
json.dump(dict(s=s, xc=xc, ylow=ylow, bot=bot.tolist(), side=side.tolist()), open('bottom_px.json', 'w'))
for y in range(60, int(ylow) + 1, 20):
    r = side[side[:, 1] == y]
    if len(r): print('side row', y, 'x mm', round((r[0, 0] - xc) * s, 2), 'y above lobe mm', round((ylow - y) * s, 2))
for x in range(int(xc), xr - 2, 15):
    r = bot[bot[:, 0] == x]
    if len(r): print('bottom x mm', round((x - xc) * s, 1), 'height above lobe mm', round((ylow - r[0, 1]) * s, 2))
