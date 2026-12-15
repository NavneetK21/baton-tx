import json, sys
import os as _os; CAD = _os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
sys.path.insert(0, CAD)
import shells as S
from layout import *
comps = {c["id"]: {k: v for k, v in c.items() if k != "poly"} for c in C}
top = {str(float(x)): float(S.frame_at(x, 10.0, 0.0)[0][1]) for x in [JACK_X, UD_X]}
bot = {str(float(UC_X)): float(S.frame_at(UC_X, -120.0, 0.0)[0][1])}
info = dict(GX=GX, GY=GY, G_OPEN_D=G_OPEN_D, G_FL=G_FL, OX=OX, OY=OY, POTS=[list(p) for p in POTS], PWR=list(PWR),
            JACK_X=JACK_X, JACK_Z=JACK_Z, UD_X=UD_X, UT_Z=UT_Z, UC_X=UC_X, UC_Z=UC_Z, XT_X=XT_X, XT_Y=XT_Y, XT_H=XT_H, PCB_Z_BACK=PCB_Z_BACK,
            bot_y=bot,
            CASE_SCREWS=CASE_SCREWS, BACK_Z=BACK_Z, Z_SPLIT=Z_SPLIT, top_y=top, comps=comps, KEY_X=KEY_X, KEY_Y=KEY_Y, SPK=list(SPK))
json.dump(info, open(_os.path.join(CAD, "out", "render_layout.json"), "w"), indent=1, default=lambda o: list(o) if hasattr(o, "__iter__") else float(o))
print("layout exported")
