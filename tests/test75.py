import sys, os, tempfile
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
cd=tempfile.mkdtemp(); p.RESUME_FILE=cd+"/r.json"; p.WATCHED_FILE=cd+"/w.json"; p.LEN_FILE=cd+"/l.json"
P=p.MHPlayer
class Seek:
    def __init__(s,ready_after,length_ok=True): s.pos=0; s.calls=0; s.ready=ready_after; s.lok=length_ok
    def getPlayPosition(s): return (0,int(s.pos*90000))
    def getLength(s): return (0,7000*90000) if s.lok else (1,0)
    def seekTo(s,v):
        s.calls+=1
        if s.calls>=s.ready: s.pos=v/90000.0      # early seeks are ignored by the player
class Svc:
    def __init__(s,k): s.k=k
    def seek(s): return s.k
def player(k):
    q=P.__new__(P); q.mhPath="/m/x.mkv"; q.mhLast=None; q.mhStart=1080; q.mhTries=0; q.mhSent=0; q.mhSeeking=True
    class N:  # session.nav
        def getCurrentService(n): return Svc(k)
    class S: nav=N()
    q.session=S()
    class T:
        def stop(t): pass
    q.seekTimer=T(); return q
# the player ignores the first two seeks (not playing yet): the jump is repeated until confirmed
k=Seek(3); q=player(k)
for _ in range(40):
    if not q.mhSeeking: break
    P.trySeek(q)
assert not q.mhSeeking and k.pos==1080 and k.calls==3, (q.mhSeeking,k.pos,k.calls)
# saving works although the player cannot tell the length
k=Seek(1,length_ok=False); q=player(k); q.mhSeeking=False; k.pos=1080
P.savePos(q); assert p.loadJson(p.RESUME_FILE)["/m/x.mkv"]==1080
k.pos=1500; P.finalSave(q); assert p.loadJson(p.RESUME_FILE)["/m/x.mkv"]==1500
print("PASS resume jump retried until confirmed, position saved even without length")
# a jump that lands a little before the saved point (keyframes) must not block saving
k=Seek(1); q=player(k); q.mhSent=1; k.pos=1080-20
P.savePos(q); assert not q.mhSeeking
k.pos=1700; P.finalSave(q); assert p.loadJson(p.RESUME_FILE)["/m/x.mkv"]==1700
# exit while the jump is still unconfirmed far from the target saves nothing (would store 0)
k=Seek(99); q=player(k); k.pos=3; p.setResume("/m/x.mkv",1700)
P.finalSave(q); assert p.loadJson(p.RESUME_FILE)["/m/x.mkv"]==1700
print("PASS keyframe-early landing still saves; unconfirmed jump never overwrites")
