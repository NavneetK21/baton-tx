"""Minimal ctypes driver for KiCad's bundled ngspice.dll."""
import ctypes, os
os.add_dll_directory(r"C:\Program Files\KiCad\10.0\bin")
_lib = ctypes.CDLL(r"C:\Program Files\KiCad\10.0\bin\ngspice.dll")
_out = []
SendChar = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
SendStat = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
CtrlExit = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)
_cbs = (SendChar(lambda s, i, p: _out.append(s.decode(errors='replace')) or 0),
        SendStat(lambda s, i, p: 0), CtrlExit(lambda *a: 0))
_lib.ngSpice_Init(_cbs[0], _cbs[1], _cbs[2], None, None, None, None)
class vecinfo(ctypes.Structure):
    _fields_ = [("v_name", ctypes.c_char_p), ("v_type", ctypes.c_int), ("v_flags", ctypes.c_short),
                ("v_realdata", ctypes.POINTER(ctypes.c_double)), ("v_compdata", ctypes.c_void_p), ("v_length", ctypes.c_int)]
_lib.ngGet_Vec_Info.restype = ctypes.POINTER(vecinfo)
def cmd(c): _lib.ngSpice_Command(c.encode())
def run(netlist):
    _out.clear(); cmd("destroy all"); cmd("remcirc")
    lines = (ctypes.c_char_p * (len(netlist)+1))(*[l.encode() for l in netlist], None)
    _lib.ngSpice_Circ(lines); cmd("run")
    return list(_out)
def vec(name):
    p = _lib.ngGet_Vec_Info(name.encode())
    if not p: return None
    v = p.contents; return [v.v_realdata[i] for i in range(v.v_length)]
