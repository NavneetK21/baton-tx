import json, sys
import os as _os; CAD = _os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
sys.path.insert(0, CAD)
import shells as S
from layout import *
comps = {c["id"]: {k: v for k, v in c.items() if k != "poly"} for c in C}
# outer-wall y at each port: top edge (data USB-C) and bottom edge (rev J2: charge USB-C, microSD, jack)
top = {str(float(x)): float(S.frame_at(x, 10.0, 0.0)[0][1]) for x in [UD_X]}
bot = {str(float(x)): float(S.frame_at(x, -120.0, 0.0)[0][1]) for x in [UC_X, SD_X, JACK_X]}
info = dict(GX=GX, GY=GY, G_OPEN_D=G_OPEN_D, G_FL=G_FL, OX=OX, OY=OY, POTS=[list(p) for p in POTS], PWR=list(PWR),
            JACK_X=JACK_X, JACK_Z=JACK_Z, UD_X=UD_X, UT_Z=UT_Z, UC_X=UC_X, UC_Z=UC_Z, PCB_Z_BACK=PCB_Z_BACK,
            bot_y=bot,
            SD_X=SD_X, SD_Z=SD_Z, JACK_D=JACK_D,
            CASE_SCREWS=CASE_SCREWS, BACK_Z=BACK_Z, Z_SPLIT=Z_SPLIT, top_y=top, comps=comps, SPK=list(SPK),
            KEYS=[list(k) for k in KEYS], CY=float((OUTLINE.bounds[1] + OUTLINE.bounds[3]) / 2), TRIM5=[list(t) for t in TRIM5], LEDS=[list(l) for l in LEDS],
            DOOR_OPEN=list(DOOR_OPEN), GRILLE=list(GRILLE), O_W=O_W, O_H=O_H)
json.dump(info, open(_os.path.join(CAD, "out", "render_layout.json"), "w"), indent=1, default=lambda o: list(o) if hasattr(o, "__iter__") else float(o))
print("layout exported")
