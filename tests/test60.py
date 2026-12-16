import sys, os, json, tempfile, types
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib, xml.etree.ElementTree as ET
p=importlib.import_module("CineBox.plugin")
# skin inside screen at both scales
for f in (1.0,1.5):
    p._scale[0]=f
    root=ET.fromstring(p.themed(p.MusicScreen.skin,"gold")); sw,sh=[int(x) for x in root.get("size").split(",")]
    names=set()
    for w in root:
        if w.get("position"):
            x,y=[int(v) for v in w.get("position").split(",")]; a,b=[int(v) for v in w.get("size").split(",")]
            assert x+a<=sw and y+b<=sh,(w.get("name"),x,y,a,b)
            names.add(w.get("name"))
    for n in ("list","cover","mtitle","mfill","bp_red","b_blue","status"): assert n in names,n
# library scan
d=tempfile.mkdtemp(); os.makedirs(d+"/music/Fairuz"); os.makedirs(d+"/Movies")
for f in ("music/Fairuz/Fairuz - Kifak Inta.mp3","music/Song.flac","music/readme.txt","Movies/a.mkv"): open(os.path.join(d,f),"wb").write(b"x")
dirs=p.musicDirs(d); assert dirs==[d+"/music"],dirs
tr_=p.scanMusic(dirs); assert [(t["artist"],t["title"]) for t in tr_]==[("Fairuz","Kifak Inta"),("music","Song")],tr_
assert p.musicSaveDir(d)==d+"/music"
# yt-dlp wrappers (mocked process)
calls=[]
def fake(args,timeout=120):
    calls.append(args)
    if args[0].startswith("ytsearch"):
        return json.dumps({"entries":[{"id":"abc","title":"Song A","channel":"Chan","duration":215},None,{"id":"def","title":"Song B","uploader":"Up","duration":None},{"title":"noid"}]})
    if args[0]=="-g": return "https://rr1.googlevideo.com/x?y=1\n"
    return "junk\n/media/hdd/music/Song A.m4a\n"
p.ytRun=fake
_w=p.ytSearchWeb
def _bad(q,n): raise IOError("blocked")
_c=p.ytCmd; p.ytSearchWeb=_bad; p.ytCmd=lambda:["x"]
r=p.ytSearch("fairuz"); assert [x["id"] for x in r]==["abc","def"] and r[0]["duration"]==215 and r[1]["channel"]=="Up"
assert calls[-1][0]=="ytsearch15:fairuz" and "--flat-playlist" in calls[-1]
assert p.ytStreamUrl("abc").startswith("https://rr1") and any("bestaudio[ext=m4a]/bestaudio" in a for a in calls[-1])
assert p.ytDownload("abc",d+"/music")=="/media/hdd/music/Song A.m4a" and "--no-playlist" in calls[-1] and calls[-1][-1].endswith("v=abc")
p.ytSearchWeb=_w; p.ytCmd=_c
assert p.fmtDur(215)=="3:35" and p.fmtDur(4000)=="1:06:40"
# no yt-dlp available -> None
p.YTDLP="/nonexistent/yt-dlp"; p.YTSRC="/nonexistent"; import shutil; real=shutil.which; shutil.which=lambda n:None; assert p.ytCmd() is None; shutil.which=real
# player logic
M=p.MusicScreen; o=M.__new__(M)
class L:
    t=""
    def setText(s,x): s.t=x
    def hide(s): pass
    def show(s): pass
    instance=None
o.d={n:L() for n in ("mtitle","martist","mmode","status","mtime","mfill","ic_pause","ic_play","cover","fr_c")}; M.__getitem__=lambda self,k:self.d[k]
o.tracks=[{"path":"/m/%d.mp3"%i,"title":"t%d"%i,"artist":"a"} for i in range(3)]
o.queue=[]; o.nowTrack=o.tracks[1]
played=[]; o.playTrack=lambda t,i:played.append(i); o.playIndex=lambda i:(played.append(i), setattr(o,"cur",i))
o.cur=0; o.shuffle=False; o.repeat="all"; o.closing=False; o.playing={"title":"x"}; o.paused=False
M.next(o); assert played[-1]==1
M.prev(o); assert played[-1]==0
o.cur=2; M.onEOF(o); assert played[-1]==0                       # repeat all wraps
o.repeat="one"; o.cur=1; M.onEOF(o); assert played[-1]==1
o.repeat="off"; o.cur=2; o.playing={"title":"x"}; n=len(played); M.onEOF(o); assert len(played)==n and o.playing is None   # last track, no repeat -> stop
o.repeat="off"; o.cur=0; o.playing={"title":"x"}; M.onEOF(o); assert played[-1]==1
o.shuffle=True; o.cur=0; assert 0<=M.nextIndex(o,1)<3
M.cycleRepeat.__func__ if hasattr(M.cycleRepeat,"__func__") else None
o.d.update({n:L() for n in ("b_green","b_yellow","b_blue")}); o.repeat="off"; M.cycleRepeat(o); assert o.repeat=="all"; M.cycleRepeat(o); M.cycleRepeat(o); assert o.repeat=="off"
print("PASS music: skin bounds, scan, yt-dlp search/stream/download parsing, repeat/shuffle/next/prev/EOF")
