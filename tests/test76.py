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
q=P.__new__(P); q._d={"jump":W()}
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
class T:
    def start(s,*a): pass
    def stop(s): pass
q.seekTimer=T(); q.mhTries=0; q.mhSent=0; q.mhSeeking=False; q.mhStart=0
P.jumpToTime(q); assert q._d["jump"].sh
for n in (1,5): P.jumpDigit(q,n)
assert "15_" in q._d["jump"].t
P.jumpErase(q); P.jumpDigit(q,2); assert q.jumpBuf=="12"
P.jumpOk(q); assert sought==[] and q.mhStart==720 and q.mhSeeking and q._d["jump"].sh is False
P.jumpToTime(q); P.jumpDigit(q,3); P.jumpCancel(q); assert sought==[] and q.jumpBuf is None
print("PASS minute entry inside the player: digits shown, OK seeks, cancel closes")
# OK / EXIT / LEFT / RED are routed to the minute entry while it is open, and only then
calls=[]
q.jumpBuf=None
q.okPressed=lambda: calls.append("ok"); q.exit=lambda: calls.append("exit")
q.audioSelection=lambda: calls.append("audio"); q.moveFocus=lambda d: calls.append("focus")
P.okKey(q); P.cancelKey(q); P.redKey(q); P.leftKey(q)
assert calls==["ok","exit","audio","focus"], calls
calls[:]=[]; P.jumpToTime(q); P.jumpDigit(q,7)
P.leftKey(q); assert q.jumpBuf==""; P.cancelKey(q); assert q.jumpBuf is None and calls==[]   # EXIT only closes the entry
print("PASS keys go to the minute entry while it is open (EXIT does not leave the film)")
# PLAY confirms, STOP cancels while typing; the minute is also applied by the 3 s timer (no OK needed)
started=[]
class Tm:
    def start(s,ms,single=False): started.append((ms,single))
    def stop(s): started.append("stop")
q.jumpTimer=Tm(); q.mhSeeking=False
P.jumpToTime(q); P.jumpDigit(q,2); P.jumpDigit(q,2)
assert started[-1]==(3000,True) and q.jumpBuf=="22"
P.doKey(q,"play"); assert q.jumpBuf is None and q.mhStart==1320 and q.mhSeeking
P.jumpToTime(q); P.jumpDigit(q,5); P.doKey(q,"stop"); assert q.jumpBuf is None and q.mhStart==1320
P.jumpToTime(q); P.jumpDigit(q,9); P.jumpOk(q); P.jumpOk(q)       # the timer firing after OK is harmless
assert q.mhStart==540
print("PASS PLAY confirms, STOP cancels, 3 s timer applies the minute")
