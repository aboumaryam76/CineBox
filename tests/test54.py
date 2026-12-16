import sys, os
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
P=p.MHPlayer; o=P.__new__(P)
log=[]
o.closing=False; o.session=type("S",(),{})(); o.session.current_dialog=o
o.SEEK_STATE_PLAY=1; o.SEEK_STATE_PAUSE=0; o.seekstate=1
for n in ("pauseService","unPauseService","seekFwd","seekBack","exit","nextMovie","prevMovie","showOSD","updateOSD"):
    setattr(o,n,(lambda n=n:log.append(n)))
def kh(k,f=0):
    log.clear(); r=o.keyHook(k,f); return r,list(log)
assert kh(119)==(1,["pauseService","showOSD","updateOSD"])
assert kh(207)[1][0]=="unPauseService"
o.seekstate=0                      # paused -> playpause resumes
assert kh(164)[1][0]=="unPauseService"
o.seekstate=1; assert kh(164)[1][0]=="pauseService"
assert kh(208)[1][0]=="seekFwd" and kh(168)[1][0]=="seekBack"
assert kh(128)[1]==["exit"] and kh(163)[1]==["nextMovie"] and kh(165)[1]==["prevMovie"]
assert kh(119,1)==(1,[])           # key release: consumed, no action
assert kh(116)==(0,[])             # other keys pass through
o.session.current_dialog=object(); assert kh(119)==(0,[])   # menu open on top: ignore
print("PASS remote keys play/pause/stop/ffwd/rew/next/prev")
