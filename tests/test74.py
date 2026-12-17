import sys, os, tempfile, time, json
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
cd=tempfile.mkdtemp(); p.RESUME_FILE=cd+"/r.json"; p.WATCHED_FILE=cd+"/w.json"; p.LEN_FILE=cd+"/l.json"

# 1) resume keeps moving forward over several sessions
P=p.MHPlayer
def session(startPos, endPos, length=7000):
    q=P.__new__(P); q.mhPath="/m/x.mkv"; q.mhSeeking=False; q.mhStart=startPos; q.mhLast=None
    pos={"v":(endPos,length)}
    q.getPos=lambda: pos["v"]; q.getPosLoose=lambda: pos["v"]
    q.savePos=lambda: P.savePos(q)
    P.savePos(q)              # periodic save
    P.finalSave(q)            # exit
p.setResume("/m/x.mkv",1800)
session(1800,3000); assert p.loadJson(p.RESUME_FILE)["/m/x.mkv"]==3000
session(3000,4200); assert p.loadJson(p.RESUME_FILE)["/m/x.mkv"]==4200
# 2) stale poster path (cache folder renamed) is found again by file name
cdir=tempfile.mkdtemp(); os.makedirs(cdir+"/posters")
open(cdir+"/posters/abc.jpg","wb").write(b"x")
meta={"k":{"poster":"/media/hdd/.moviehdd/posters/abc.jpg"}}
assert p.repairPosterPaths(meta,cdir) and meta["k"]["poster"]==cdir+"/posters/abc.jpg"
assert p.fixPosterPath("")=="" and p.fixPosterPath("/nonexistent/zzz.jpg",cdir)==""
# 3) automatic update check has no waiting period and "No" is only remembered for hours
assert p.UPDATE_EVERY==0 and p.SKIP_FOR<=12*3600
print("PASS resume advances each session, stale poster paths repaired, update check every start")
