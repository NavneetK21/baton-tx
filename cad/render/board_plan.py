"""Rev G board floor plan: front (SMT) side and back side of the inverted-T main board."""
import sys
import os as _os; CAD = _os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
sys.path.insert(0, CAD)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon as MPoly, FancyBboxPatch
import layout as L

C = {}
for d in L.C:
    C.setdefault(d["id"], d)
OUT = sys.argv[1] if len(sys.argv) > 1 else _os.path.join(CAD, "out", "render", "baton_board_plan.png")

FRONT = {
    "OLEDh": ("OLED hdr", "#8a6fd1"), "MCU": ("STM32H563", "#3b6fb6"), "USD": ("microSD", "#3b6fb6"),
    "ESP": ("ESP32-WROOM", "#3b6fb6"), "E28": ("E28 + U.FL", "#c0392b"), "PWRZ": ("charger +\nbucks", "#d68910"),
    "AUDZ": ("audio", "#d68910"), "USBT": ("USB-C", "#555"), "USBB": ("USB-C\n(down)", "#555"),
    "JACK": ("jack", "#555"), "PFL": ("pot", "#7f8c8d"), "PFR": ("pot", "#7f8c8d"),
    "WHEEL": ("wheel", "#e67e22"), "ENC": ("enc", "#e67e22"), "WCLK": ("clk", "#e67e22"),
    "PWRt": ("PWR", "#27ae60"), "PWRg": ("", "#2ecc71"), "PWRr": ("", "#e74c3c"),
    "SPK": ("spk", "#7f8c8d"), "ERM": ("ERM", "#7f8c8d"), "JGL": ("gimbal\nJST-SH", "#555"),
    "JGR": ("gimbal\nJST-SH", "#555"),
}
for k in list(C):
    if k[:1] == "K" and k[1:].isdigit():
        FRONT[k] = (f"K{k[1:]}", "#16a085")
    if k[:2] in ("TV", "TH"):
        FRONT[k] = ("", "#16a085")
BACK = {"HOLD": ("18650 dual holder\n78 x 40 x 15", "#b9770e"), "XT60": ("XT60PT-M", "#f1c40f")}
for k in ("JSB", "JSE", "JSA", "JSC", "JSF", "JSD"):
    BACK[k] = (f"XH\n{k[2]}", "#c0392b")
SHELL = ["SB", "SE", "SA", "SC", "SF", "SD"]


def rect(ax, d, col, label, mirror=False, alpha=0.85, ls="-", fs=6.5):
    x, y = d["c"][0], d["c"][1]
    if mirror:
        x = -x
    if d["kind"] == "cyl" and d.get("axis", "z") == "z":
        p = Circle((x, y), d["r"], fc=col, ec="k", lw=0.6, alpha=alpha, ls=ls)
    elif d["kind"] == "cyl":
        r, h = d["r"], d["h"]
        w, hh = (h, 2 * r) if d["axis"] == "x" else (2 * r, h)
        p = Rectangle((x - w / 2, y - hh / 2), w, hh, fc=col, ec="k", lw=0.6, alpha=alpha, ls=ls)
    else:
        w, hh = d["s"][0], d["s"][1]
        p = Rectangle((x - w / 2, y - hh / 2), w, hh, fc=col, ec="k", lw=0.6, alpha=alpha, ls=ls)
    ax.add_patch(p)
    if label:
        ax.text(x, y, label, ha="center", va="center", fontsize=fs, color="white" if col not in ("#f1c40f", "#2ecc71") else "k",
                fontweight="bold")


def base(ax, mirror, title):
    sx = -1 if mirror else 1
    ol = [(sx * x, y) for x, y in L.OUTLINE.exterior.coords]
    ax.add_patch(MPoly(ol, closed=True, fc="#f4f4f4", ec="#888", lw=1.0))
    polys = getattr(L.PCB_POLY, "geoms", [L.PCB_POLY])
    for pg in polys:
        ax.add_patch(MPoly([(sx * x, y) for x, y in pg.exterior.coords], closed=True, fc="#2e7d4f", ec="#174a2c", lw=1.2, alpha=0.9))
        for hole in pg.interiors:
            ax.add_patch(MPoly([(sx * x, y) for x, y in hole.coords], closed=True, fc="#f4f4f4", ec="#174a2c", lw=0.8))
    for g in ("GL", "GR"):
        d = C[g]
        x = sx * d["c"][0]
        ax.add_patch(FancyBboxPatch((x - 21 + 3, d["c"][1] - 17.5 + 3), 42 - 6, 35 - 6, boxstyle="round,pad=3",
                                    fc="none", ec="#555", lw=1.0, ls="--"))
        ax.text(x, d["c"][1], "gimbal\n(off board)", ha="center", va="center", fontsize=7, color="#555")
    for sx_, sy_ in L.CASE_SCREWS:
        ax.add_patch(Circle((sx * sx_, sy_), 1.6, fc="white", ec="k", lw=0.8))
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.set_aspect("equal")
    ax.set_xlim(-84, 84)
    ax.set_ylim(-104, 12)
    ax.axis("off")


fig, axs = plt.subplots(1, 2, figsize=(17, 6.4), dpi=150)
base(axs[0], False, "FRONT of board (all SMT) - seen from the face")
oled = C["OLED"]
axs[0].add_patch(Rectangle((oled["c"][0] - oled["s"][0] / 2, oled["c"][1] - oled["s"][1] / 2), oled["s"][0], oled["s"][1],
                           fc="none", ec="#8a6fd1", lw=1.4, ls="--"))
axs[0].text(0, -101, "purple dashed = OLED module sitting above the board (3.5 mm spacer); grey dots = shoulder switches in the shell, wired to the XH sockets", ha="center", fontsize=7.5, color="#333")
order = ["MCU", "USD", "ESP"] + [k for k in FRONT if k not in ("MCU", "USD", "ESP")]
for k in order:
    lab, col = FRONT[k]
    rect(axs[0], C[k], col, lab)
for k in SHELL:
    d = C[k]
    axs[0].add_patch(Circle((d["c"][0], d["c"][1]), 2.6, fc="#bbb", ec="#666", lw=0.6))
    axs[0].text(d["c"][0], d["c"][1] + 4.2, k, ha="center", fontsize=6.5, color="#444")
axs[0].text(-24.7, -27.5, "trims", fontsize=6.5, color="#0e6655", ha="center")
axs[0].text(24.7, -27.5, "trims", fontsize=6.5, color="#0e6655", ha="center")
axs[0].text(-52.1, -73.2, "trims", fontsize=6.5, color="#0e6655", ha="center")
axs[0].text(52.1, -73.2, "trims", fontsize=6.5, color="#0e6655", ha="center")
axs[0].annotate("U.FL T-antenna lead\n(no RF on the board)", xy=(L.UFL_XY[0], L.UFL_XY[1]), xytext=(6, 7),
                fontsize=6.5, color="#c0392b", arrowprops=dict(arrowstyle="->", color="#c0392b", lw=0.8))

base(axs[1], True, "BACK of board - seen from the back (mirrored)")
for k, (lab, col) in BACK.items():
    rect(axs[1], C[k], col, lab, mirror=True, alpha=0.9, fs=6.5 if k != "HOLD" else 8)
for k in ("B1", "B2"):
    rect(axs[1], C[k], "#e8c07a", "", mirror=True, alpha=0.35, ls="--")
axs[1].text(-C["XT60"]["c"][0], C["XT60"]["c"][1] - 7.5, "through back-shell hole", ha="center", fontsize=6.5, color="white")
axs[1].text(0, -101, "back side: only solder joints + holder, XT60 and 6 JST-XH sockets", ha="center", fontsize=7.5, color="#333")

area = L.PCB_POLY.area / 100
b = L.PCB_POLY.bounds
fig.suptitle(f"Baton TX rev G main board - inverted T, {b[2]-b[0]:.0f} x {b[3]-b[1]:.0f} mm, {area:.1f} cm²   "
             f"(white dots = 4 case screws)", fontsize=12)
plt.tight_layout(rect=(0, 0, 1, 0.95))
fig.savefig(OUT)
print("saved", OUT)
