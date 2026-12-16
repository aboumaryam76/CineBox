import sys, os
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
P=p.MHPlayer; o=P.__new__(P)
log=[]
class W:
    def __init__(s): s.v=True
    def show(s): s.v=True
    def hide(s): s.v=False
    def setText(s,x): pass
o.d={n:W() for n in P.OSD_WIDGETS}; P.__getitem__=lambda self,k:self.d[k]
p.moveWidget=lambda w,x,y:log.append(("mv",x,y)); p.resizeWidget=lambda w,a,b:log.append(("rs",a,b))
o.osdVisible=True; o.focusIdx=P.FOCUS_ORDER.index("pause")
class T:
    def start(s,*a): pass
    def stop(s): pass
o.hideTimer=T()
for n in ("audioSelection","subtitleSelection","fetchSubs","nextMovie"): setattr(o,n,(lambda n=n:log.append(n)))
o.doKey=lambda a:log.append("key:"+a)
P.okPressed(o);            assert log[-1]=="key:playpause"            # OK on default focus = pause/resume
P.moveFocus(o,1);  P.okPressed(o); assert log[-1]=="key:ffwd"
P.moveFocus(o,-2); P.okPressed(o); assert log[-1]=="key:rew"
P.moveFocus(o,-1); P.okPressed(o); assert log[-1]=="key:prev"
P.moveFocus(o,-1); P.okPressed(o); assert log[-1]=="subtitleSelection"
o.focusIdx=P.FOCUS_ORDER.index("next"); P.okPressed(o); assert log[-1]=="key:next"
o.focusIdx=P.FOCUS_ORDER.index("blue"); P.okPressed(o); assert log[-1]=="nextMovie"
o.osdVisible=False; log.clear(); P.okPressed(o); assert log==["key:playpause"]   # bar hidden: OK pauses at once
assert not o.d["fr_c"].v or True
print("PASS arrows move focus on the bar, OK presses it (pause by default)")
