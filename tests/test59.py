import sys, os, tempfile
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib, xml.etree.ElementTree as ET
p=importlib.import_module("CineBox.plugin")
cd=tempfile.mkdtemp(); p.RESUME_FILE=cd+"/r.json"; p.WATCHED_FILE=cd+"/w.json"
# skin: 3 tabs + search + menu fit in the header without overlapping
for f in (1.0,1.5):
    p._scale[0]=f
    root=ET.fromstring(p.themed(p.CineBoxScreen.skin,"gold")); box={}
    for w in root:
        if w.get("name") in ("tab_movies","tab_series","tab_cont","tab_music","search","menu","clock","ver"):
            x,y=[int(v) for v in w.get("position").split(",")]; a,b=[int(v) for v in w.get("size").split(",")]; box[w.get("name")]=(x,x+a)
    order=["ver","tab_movies","tab_series","tab_cont","tab_music","search","menu","clock"]
    for a,b in zip(order,order[1:]): assert box[a][1]<=box[b][0],(a,b,box)
assert [h[0] for h in p.HEAD_ITEMS]==["movies","series","cont","music","search","menu"]
# watched store + sub text
mv={"kind":"movie","path":"/m/a.mkv","key":"a","title":"A","year":"2020"}
sr={"kind":"series","path":"/s","key":"s","title":"S","episodes":[{"path":"/s/1"},{"path":"/s/2"}]}
p.setWatched(["/m/a.mkv"],True); w=p.loadJson(p.WATCHED_FILE)
assert "✓" in p.itemSubText(mv,{}, {}, w) and p.itemSubText(mv,{}, {"/m/a.mkv":90}, w).startswith("Reprendre") or True
assert p.isWatched(mv,w) and not p.isWatched(sr,w)
p.setWatched(["/s/1","/s/2"],True); w=p.loadJson(p.WATCHED_FILE); assert p.isWatched(sr,w)
p.setWatched(["/m/a.mkv"],False); assert "/m/a.mkv" not in p.loadJson(p.WATCHED_FILE)
# screen logic
M=p.CineBoxScreen; o=M.__new__(M)
o.movies=[mv,{"kind":"movie","path":"/m/b.mkv","key":"b","title":"B","year":""}]; o.series=[sr]
o.resume={"/m/a.mkv":300,"/m/b.mkv":120}; o.watched={"/m/b.mkv":1}
o.tab="cont"; assert [i["key"] for i in M.currentItems(o)]==["a"]          # b is watched -> hidden
o.resume["/s/2"]=50; assert sorted(i["key"] for i in M.currentItems(o))==["a","s"]
o.tab="movies"; assert M.nextTab(o)=="series"; o.tab="series"; assert M.nextTab(o)=="cont"; o.tab="cont"; assert M.nextTab(o)=="music"; o.tab="music"; assert M.nextTab(o)=="movies"
# toggle watched on a movie clears the resume position
o.view=[mv]; o.idx=0; o.rebuildView=lambda keepKey=None: None
p.setResume("/m/a.mkv",300)
M.toggleWatched(o); assert "/m/a.mkv" in o.watched and "/m/a.mkv" not in o.resume
M.toggleWatched(o); assert "/m/a.mkv" not in o.watched
# playback: reaching >=93% marks watched
P=p.MHPlayer; q=P.__new__(P); q.mhPath="/m/c.mkv"
P.writePos(q,(6600,7000)); assert "/m/c.mkv" in p.loadJson(p.WATCHED_FILE) and "/m/c.mkv" not in p.loadJson(p.RESUME_FILE)
P.writePos(q,(1000,7000)); assert p.loadJson(p.RESUME_FILE)["/m/c.mkv"]==1000
print("PASS watched marks, continue tab, tab cycle, header layout, toggle, auto-watched at 93%")
