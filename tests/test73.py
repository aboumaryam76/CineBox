import os
# unified search, genre filter, updates, help
import sys, os, tempfile, hashlib, importlib, xml.etree.ElementTree as ET
os.environ["CINEBOX_RAISE"]="1"
S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,S+"/stubs"); sys.path.insert(0,__import__("_env").root())
p=importlib.import_module("CineBox.plugin")
for k in ("genre_filter","genre_all","genre_title","genre_none","genre_sync","genre_active","res_found","res_none","upd_check","upd_auto","upd_new","upd_latest","upd_fail","upd_dl","upd_restart","upd_err","help_full","help_page","help_close"):
    assert all(k in p.TR[c] for c in p.TR),k
# ---- unified search
mv={"kind":"movie","key":"a","title":"The Collector","path":"/m/a.mkv","year":"2025"}
mv2={"kind":"movie","key":"b","title":"Babygirl","path":"/m/b.mkv","year":""}
sr={"kind":"series","key":"s","title":"Collector Files","path":"/s","episodes":[]}
sg={"kind":"music","key":"m:/x.mp3","title":"Song","artist":"The Collectors","path":"/x.mp3","episodes":[]}
meta={"b":{"name":"بيبي جيرل","genre_ids":[18,10749],"id":5},"a":{"genre_ids":[27,53],"id":6},"s":{"genre_ids":[80,18],"id":7}}
assert p.matchQuery(mv,"collector",meta) and p.matchQuery(sr,"COLLECTOR",meta) and p.matchQuery(sg,"collector",meta)
assert p.matchQuery(mv2,"بيبي",meta) and not p.matchQuery(mv2,"collector",meta)
M=p.CineBoxScreen; o=M.__new__(M)
o.movies=[mv,mv2]; o.series=[sr]; o.songs=[sg]; o.meta=meta; o.cfg={"sort":"az"}; o.tab="movies"
o.resume={}; o.watched={}; o.genre=None; o.query="collector"
st=[]; o.drawPage=lambda: None; o.__dict__["_t"]=st
class L:
    def setText(s,t): st.append(t)
o.__dict__["_L"]=L(); M.__getitem__=lambda self,k: self._L
M.rebuildView(o)
assert [i["key"] for i in o.view]==["a","s","m:/x.mp3"] or sorted(i["key"] for i in o.view)==["a","m:/x.mp3","s"]   # all three kinds
assert "3" in st[-1] and "collector" in st[-1]
o.query="zzz"; M.rebuildView(o); assert o.view==[] and "zzz" in st[-1]
# ---- genre filter
o.query=""; o.tab="movies"; o.movies=[mv,mv2]; o.genre=18; M.rebuildView(o); assert [i["key"] for i in o.view]==["b"]
o.tab="series"; M.rebuildView(o); assert [i["key"] for i in o.view]==["s"]
o.genre=None; o.tab="movies"; M.rebuildView(o); assert len(o.view)==2
c=p.genreCounts([mv,mv2,sr,sg],meta); assert c[18]==2 and c[27]==1 and 99 not in c
p.setLang("ar"); assert p.genreName(27)=="رعب"; p.setLang("fr"); assert p.genreName(27)=="Horreur"; p.setLang("en"); assert p.genreName(27)=="Horror" and p.genreName(99999)=="99999"
assert "genre_ids" in open(p.__file__,encoding="utf-8").read().split("def tmdbItem")[1].split("return out")[0]
# genre sync keeps going and stores ids
o.gqueue=[mv,mv2]; o.gtotal=2; o.gbusy=True; o.gfail=0; o.gopen=False; o.cdir=tempfile.mkdtemp(); o.meta={"a":{"id":6},"b":{"id":5}}
o.pumpGenres=lambda: None
M.gotGenres(o,"a",[27]); assert o.meta["a"]["genre_ids"]==[27] and not o.gbusy
o.gbusy=True; M.genreFail(o,None); assert o.gfail==1 and not o.gbusy
# ---- updates
assert p.versionKey("9.10")>p.versionKey("9.9")>p.versionKey("9.7") and p.versionKey("10.0")>p.versionKey("9.99")
good="enigma2-plugin-extensions-cinebox_9.8_all.ipk"; sha="a"*64
i=p.parseLatest(good+"\n"+sha+"\n"); assert i=={"name":good,"version":"9.8","sha256":sha}
assert p.parseLatest(good+"\n")["sha256"]=="" and p.parseLatest("evil;rm -rf /\n") is None and p.parseLatest("../x_9.8_all.ipk") is None and p.parseLatest("") is None
assert p.updateAvailable({"version":"99.0"}) and not p.updateAvailable({"version":p.VERSION}) and not p.updateAvailable({"version":"9.0"})
pkg=b"!<arch>\n"+b"x"*5000; d=tempfile.mkdtemp()
calls=[]
def fake(url,**k): calls.append(url); return pkg
p.httpGet=fake
info={"name":good,"version":"9.8","sha256":hashlib.sha256(pkg).hexdigest()}
path=p.downloadUpdate(info,"http://h",d); assert open(path,"rb").read()==pkg and calls[-1]=="http://h/releases/"+good
try: p.downloadUpdate(dict(info,sha256="b"*64),"http://h",d); assert False
except ValueError as e: assert "checksum" in str(e)
p.httpGet=lambda *a,**k: b"<html>not a package"
try: p.downloadUpdate(dict(info,sha256=""),"http://h",d); assert False
except ValueError: pass
p.httpGet=lambda *a,**k: (good+"\n").encode(); assert p.fetchLatest("http://h")["version"]=="9.8"
# ---- help screen
pages=p.helpPages(p.tr("help_full"),17); assert len(pages)>=2 and all(len(x.split("\n"))<=17 for x in pages)
assert "".join(pages).replace("\n","")==p.tr("help_full").replace("\n","")
root=ET.fromstring(p.themed(p.HelpScreen.skin,"gold")); names=[w.get("name") for w in root]
assert {"text","page","hint","head","logo"}<=set(names)
for w in root:
    if w.get("position"):
        x,y=[int(v) for v in w.get("position").split(",")]; a,b=[int(v) for v in w.get("size").split(",")]; assert x+a<=1280 and y+b<=720,w.get("name")
h=p.HelpScreen(None); assert h.n==0 and len(h.pages)==len(pages)
# keys wired
src=open(p.__file__,encoding="utf-8").read()
assert '"7": self.genreKey, "9": self.helpKey' in src and '"_update"' in src and '"auto_update"' in src and "self.autoUpdate" in src
assert p.DEFAULT_CFG["auto_update"]=="1"
print("PASS unified search, genre filter+sync, updates (parse/verify/download), help pages")
# first-run key notice: once, only without a TMDB key
o2=M.__new__(M); o2.cdir=tempfile.mkdtemp(); shown=[]
class Sess:
    def open(s,*a,**k): shown.append(a)
o2.session=Sess()
p.loadCfg=lambda: {"tmdb_key":""}
M.firstRunNotice(o2); M.firstRunNotice(o2); assert len(shown)==1
o3=M.__new__(M); o3.cdir=tempfile.mkdtemp(); o3.session=Sess(); p.loadCfg=lambda: {"tmdb_key":"abc"}
n=len(shown); M.firstRunNotice(o3); assert len(shown)==n
print("PASS first-run key notice shown once, never with a key")
assert "makeBackup(PRE_UPDATE_BACKUP)" in open(p.__file__,encoding="utf-8").read() and p.PRE_UPDATE_BACKUP.endswith("before_update.json")
print("PASS settings backed up before an update")
assert p.UPDATE_EVERY==3600 and "< UPDATE_EVERY" in open(p.__file__,encoding="utf-8").read()
print("PASS update check throttle is one hour")
