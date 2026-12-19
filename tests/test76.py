import sys, os
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
P=p.MHPlayer
class W:
    def __init__(s): s.t=""; s.on=False; s.sh=None
    def setText(s,t): s.t=t
    def show(s): s.sh=True
    def hide(s): s.sh=False
    def setEnabled(s,v): s.on=v
q=P.__new__(P); q._d={"jump":W(),"jumpActions":W()}
P.__getitem__=lambda self,k: self._d[k]
sought=[]
class Seek:
    def seekTo(s,v): sought.append(v)
class Svc:
    def seek(s): return Seek()
class Nav:
    def getCurrentService(s): return Svc()
class Ses: nav=Nav()
q.session=Ses(); q.showOSD=lambda: None; q.jumpBuf=None
P.jumpToTime(q); assert q._d["jumpActions"].on and q._d["jump"].sh
for n in (1,5): P.jumpDigit(q,n)
assert "15_" in q._d["jump"].t
P.jumpErase(q); P.jumpDigit(q,2); assert q.jumpBuf=="12"
P.jumpOk(q); assert sought==[12*60*90000] and not q._d["jumpActions"].on and q._d["jump"].sh is False
P.jumpToTime(q); P.jumpDigit(q,3); P.jumpCancel(q); assert len(sought)==1 and q.jumpBuf is None
print("PASS minute entry inside the player: digits shown, OK seeks, cancel closes")
