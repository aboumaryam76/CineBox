import sys, os
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
M=p.MinuteInput; m=M.__new__(M)
class L:
    def __init__(s): s.t=""
    def setText(s,t): s.t=t
m.digits=""; m.res=[]; m._d={"val":L()}
m.__getitem__=None
M.__getitem__=lambda self,k: self._d[k]
M.close=lambda self,v=None: self.res.append(v)
for n in (1,5): M.press(m,n)
assert m.digits=="15" and m._d["val"].t=="15_"
M.erase(m); assert m.digits=="1"; M.press(m,2); M.press(m,9); M.press(m,9); M.press(m,7)
assert m.digits=="1299"                      # max 4 digits
M.accept(m); assert m.res==["1299"]
m.digits=""; M.accept(m); assert m.res[-1] is None
print("PASS minute pad keeps every digit, erase, 4 digits max")
