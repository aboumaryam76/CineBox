import sys, os, json, tempfile
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib, xml.etree.ElementTree as ET
p=importlib.import_module("CineBox.plugin")
d=tempfile.mkdtemp(); p.MUSIC_FILE=d+"/m.json"; p.LEN_FILE=d+"/l.json"
# --- i18n complete for new keys
for k in ("m_fav","pl_add","fav_btn","queue_added","pl_exists","music_menu"):
    assert all(k in p.TR[c] for c in p.TR),k
# --- favourites
t1={"path":"/m/a.mp3","title":"A","artist":"X"}; t2={"vid":"abcdefghijk","title":"Y","artist":"Z"}
assert not p.musicIsFav(t1) and p.musicToggleFav(t1) is True and p.musicIsFav(t1)
assert p.musicToggleFav(t2) is True and len(p.loadMusic()["fav"])==2
assert p.musicToggleFav(t1) is False and [x.get("vid") for x in p.loadMusic()["fav"]]==["abcdefghijk"]
# --- recent (dedupe, newest first, capped)
for i in range(60): p.musicPushRecent({"path":"/m/%d.mp3"%i,"title":str(i),"artist":""})
p.musicPushRecent({"path":"/m/5.mp3","title":"5","artist":""})
r=p.loadMusic()["recent"]; assert len(r)==p.RECENT_MAX and r[0]["path"]=="/m/5.mp3" and len({x["path"] for x in r})==len(r)
p.musicClearRecent(); assert p.loadMusic()["recent"]==[]
# --- playlists
assert p.musicNewList("  Road trip ")=="Road trip"
for bad in ("","Road trip"):
    try: p.musicNewList(bad); assert 0
    except ValueError: pass
p.musicAddToList("Road trip",t1); p.musicAddToList("Road trip",t1); p.musicAddToList("Road trip",t2)
assert len(p.loadMusic()["lists"]["Road trip"])==2
p.musicRenameList("Road trip","Gym"); assert list(p.loadMusic()["lists"])==["Gym"]
p.musicNewList("B")
try: p.musicRenameList("Gym","B"); assert 0
except ValueError: pass
p.musicRemoveFrom("list","Gym",t1); assert [trackKey for trackKey in [x.get("vid") for x in p.loadMusic()["lists"]["Gym"]]]==["abcdefghijk"]
p.musicDeleteList("Gym"); assert "Gym" not in p.loadMusic()["lists"]
assert p.loadMusic()["fav"]==p.loadMusic()["fav"]
# --- progress bars
w={}; res={"/a.mkv":600,"/b.mkv":10}; ln={"/a.mkv":6000,"/b.mkv":6000}
mv=lambda path:{"kind":"movie","path":path,"key":path,"title":"t","episodes":[]}
f,k=p.progressOf(mv("/a.mkv"),res,ln,w); assert k=="part" and abs(f-0.1)<1e-6
assert p.progressOf(mv("/b.mkv"),res,ln,w)[0]==0.03             # tiny but visible
assert p.progressOf(mv("/c.mkv"),res,ln,w)==(0.0,None)
assert p.progressOf(mv("/a.mkv"),{"/a.mkv":10},{},w)==(0.0,None)  # length unknown -> no bar
assert p.progressOf(mv("/a.mkv"),{"/a.mkv":6000},{"/a.mkv":6000},w)[0]==0.97
w2={"/d.mkv":1}; assert p.progressOf(mv("/d.mkv"),{},{},w2)==(1.0,"done")
p.setLength("/a.mkv",5400); p.setLength("/a.mkv",5402); assert p.loadJson(p.LEN_FILE)=={"/a.mkv":5400}   # tiny change not rewritten
# --- skins
for th in p.THEME_ORDER:
    r=ET.fromstring(p.themed(p.MusicScreen.skin,th)); names={x.get("name") for x in r}
    assert {"side","list","cover","b_green"}<=names
r=ET.fromstring(p.themed(p.buildMainSkin(),"midnight")); names={x.get("name") for x in r}
assert all("%s%d"%(n,i) in names for n in ("cg","cf","cw") for i in range(p.PER_PAGE))
# --- MusicScreen logic with stubbed widgets
M=p.MusicScreen; o=M.__new__(M)
class L:
    t=""; rows=[]
    def setText(s,x): s.t=x
    def setList(s,r): s.rows=r
    def hide(s): pass
    def show(s): pass
    def getCurrent(s): return s.rows[0] if s.rows else None
    def moveToIndex(s,i): pass
    instance=None
M.__getitem__=lambda self,k:self.d[k]
o.d={n:L() for n in ("title","status","list","side","mtitle","martist","b_green","b_yellow","b_blue","cover")}
o.allTracks=[{"path":"/nonexistent/%d.mp3"%i,"title":"t%d"%i,"artist":"a"} for i in range(3)]
o.source=("all",); o.playing=None; o.nowTrack=None; o.queue=[]; o.tracks=[]; o.cur=-1
o.selSettled=lambda:None; o.focusTrack=lambda: o.tracks[0] if o.tracks else None
p.musicNewList("Mix"); p.musicAddToList("Mix",t2); p.musicAddToList("Mix",{"path":"/nonexistent/gone.mp3","title":"g","artist":""})
M.refreshSide(o); labels=[r[0] for r in o.d["side"].rows]
assert "(1)" in labels[0] and any("Mix" in l for l in labels) and labels[-1].startswith("+")
M.setSource(o,("all",)); assert len(o.tracks)==3
M.setSource(o,("fav",)); assert [t.get("vid") for t in o.tracks]==["abcdefghijk"]
M.setSource(o,("list","Mix")); assert len(o.tracks)==1                   # missing local file is hidden
M.setSource(o,("recent",)); assert o.tracks==[] and o.d["status"].t==p.tr("empty_list")
o.source=("all",); M.setSource(o,("all",))
played=[]; o.playTrack=lambda t,i: played.append((t["title"],i)); o.playIndex=lambda i: played.append(("idx",i))
o.queue=[{"title":"Q1","path":"/q1"},{"title":"Q2","path":"/q2"}]
M.next(o); assert played[-1]==("Q1",-1) and len(o.queue)==1
o.closing=False; o.playing={"x":1}; o.repeat="all"; M.onEOF(o); assert played[-1]==("Q2",-1)
o.repeat="one"; o.nowTrack={"title":"N","path":"/n"}; o.cur=1; M.onEOF(o); assert played[-1]==("N",1)
M.refreshButtons(o); assert o.d["b_blue"].t==p.tr("queue")
o.queue=[{"title":"Q"}]; o.selectedTrack=lambda:{"title":"S","path":"/s"}; M.queueAdd(o); assert len(o.queue)==2 and "2" in o.d["status"].t
print("PASS music: favourites, recent, playlists, queue, sources; progress bars")
