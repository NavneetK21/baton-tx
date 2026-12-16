"""Move footprints in the RUNNING KiCad PCB editor (IPC API), one undo step each.
  python pcb/live_move.py REF X Y ROT      (body origin in mm, rotation in degrees)
  python pcb/live_move.py --check          (connection test)
"""
import sys
from kipy import KiCad
from kipy.geometry import Vector2, Angle

board = KiCad().get_board()
if sys.argv[1] == "--check":
    print("connected:", board.name, "|", len(board.get_footprints()), "footprints"); sys.exit()
ref, x, y, rot = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
fp = [f for f in board.get_footprints() if f.reference_field.text.value == ref][0]
was = (fp.position.x / 1e6, fp.position.y / 1e6, fp.orientation.degrees)
c = board.begin_commit()
fp.position = Vector2.from_xy_mm(x, y)
fp.orientation = Angle.from_degrees(rot)
board.update_items([fp])
board.push_commit(c, f"move {ref}")
print(f"{ref}: ({was[0]:.2f}, {was[1]:.2f}) rot {was[2]:.0f}  ->  ({x:.2f}, {y:.2f}) rot {rot:.0f}")
