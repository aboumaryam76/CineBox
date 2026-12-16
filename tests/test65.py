import sys, os, json
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib, xml.etree.ElementTree as ET
p=importlib.import_module("CineBox.plugin")
for k in ("d_cast","d_play","d_no_key","d_loading"): assert all(k in p.TR[c] for c in p.TR),k
urls=[]
def hg(u,**k):
    urls.append(u)
    if "search/" in u: return json.dumps({"results":[{"id":99}]}).encode()
    return json.dumps({"runtime":112,"genres":[{"name":"Drama"},{"name":"Thriller"}],"tagline":"Run.",
      "credits":{"cast":[{"name":"A"},{"name":"B"}],"crew":[{"job":"Producer","name":"P"},{"job":"Director","name":"D"}]}}).encode()
p.httpGet=hg
mv={"kind":"movie","path":"/m/x.mkv","key":"/m/x.mkv","title":"X","episodes":[],"year":"2025"}
det=p.tmdbDetails("K",mv,0,"ar")                        # no id -> searches first
assert det=={"runtime":112,"genres":["Drama","Thriller"],"cast":["A","B"],"director":"D","tagline":"Run.","seasons":0} and "/movie/99" in urls[-1]
tv={"kind":"series","key":"s","title":"S","episodes":[{"path":"/s/1.mkv"}]}
p.httpGet=lambda u,**k: json.dumps({"episode_run_time":[45],"number_of_seasons":3,"created_by":[{"name":"C"}],"genres":[],"credits":{"cast":[],"crew":[]}}).encode()
d2=p.tmdbDetails("K",tv,5,"en-US"); assert d2["runtime"]==45 and d2["seasons"]==3 and d2["director"]=="C"
s=p.detailSummary(mv,{"year":"2025","rating":6.8,"overview":"Plot"},det,{"/m/x.mkv":125},{"/m/x.mkv":1},2)
assert s["meta"].startswith("2025   |   112") and "*6.8" in s["meta"] and "Drama, Thriller" in s["meta"]
assert s["cast"].endswith("A, B") and s["director"].endswith("D") and "2" in s["state"] and s["overview"]=="Plot" and s["tagline"]=="Run."
s2=p.detailSummary(tv,{},{},{},{},0); assert "1" in s2["state"] and s2["cast"]=="" and s2["meta"]==""
for th in p.THEME_ORDER:
    r=ET.fromstring(p.themed(p.DetailScreen.skin,th)); names={x.get("name") for x in r}
    assert {"poster","title","meta","overview","cast","director","state","b_red","bp_blue"}<=names
    sw,sh=[int(v) for v in r.get("size").split(",")]
    for w in r:
        if w.get("position"):
            x,y=[int(v) for v in w.get("position").split(",")]; ww,hh=[int(v) for v in w.get("size").split(",")]
            assert x>=0 and y>=0 and x+ww<=sw and y+hh<=sh,(w.get("name"),x,y,ww,hh)
print("PASS detail screen: tmdb details parse, summary, skin bounds")
# INFO key paths on the main screen
M=p.CineBoxScreen; o=M.__new__(M); calls=[]
o.details=lambda:calls.append(1); o.session=type("S",(),{"current_dialog":None})(); o.session.current_dialog=o
assert M.infoKeyHook(o,358,0)==1 and calls==[1]
assert M.infoKeyHook(o,358,1)==1 and calls==[1]          # key repeat/release ignored, still consumed
assert M.infoKeyHook(o,28,0)==0                          # other keys untouched
o.session.current_dialog=object(); assert M.infoKeyHook(o,358,0)==0   # another screen on top
# detail screen opens through the main screen with the right arguments
o2=M.__new__(M); o2.cdir="/c"; o2.meta={}; o2.resume={}; o2.watched={}
it={"kind":"movie","path":"/m/x.mkv","key":"/m/x.mkv","title":"X","episodes":[]}; o2.curItem=lambda:it
seen=[]; o2.session=type("S",(),{"openWithCallback":lambda s,cb,cls,*a:seen.append((cls.__name__,a))})()
M.details(o2); assert seen[0][0]=="DetailScreen" and seen[0][1][0] is it
o2.ok=lambda:seen.append("ok"); o2.subsKey=lambda:seen.append("subs"); o2.toggleWatched=lambda:seen.append("w")
for a in ("play","subs","watch",None): M.detailDone(o2,a)
assert seen[1:]==["ok","subs","w"]
print("PASS info key hook + detail wiring")
