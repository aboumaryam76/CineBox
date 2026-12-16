import sys, os
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib, xml.etree.ElementTree as ET
p=importlib.import_module("CineBox.plugin")
assert p.PER_PAGE==10
for f in (1.0,1.5):
    p._scale[0]=f
    root=ET.fromstring(p.themed(p.CineBoxScreen.skin,"gold"))
    sw,sh=[int(x) for x in root.get("size").split(",")]
    box={}
    for w in root:
        if w.get("position") and w.get("name"):
            x,y=[int(v) for v in w.get("position").split(",")]; a,b=[int(v) for v in w.get("size").split(",")]
            box[w.get("name")]=(x,y,x+a,y+b)
            assert x+a<=sw and y+b<=sh,(w.get("name"),x,y,a,b)
    for n in ("ver","ip_bg","ip_title","ip_meta","ip_over"): assert n in box,n
    ip=box["ip_bg"]
    for i in range(p.PER_PAGE):
        c=box["cb%d"%i]; assert c[2]<=ip[0],"cell %d overlaps panel"%i
    assert box["ver"][2]<=box["hsel"][0]+0 or box["ver"][2]<=440*f,"ver overlaps tabs"
print("PASS main skin: 10 cells + info panel + version inside screen, no overlap")
P=p.CineBoxScreen; o=P.__new__(P)
class L:
    t=""
    def setText(s,x): s.t=x
o.d={n:L() for n in ("ip_title","ip_meta","ip_over")}; P.__getitem__=lambda self,k:self.d[k]
o.meta={"k":{"name":"سيرات","year":"2025","rating":6.8,"overview":"وصف "*400}}; o.resume={"/m":1200}
it={"kind":"movie","title":"Sirat","key":"k","path":"/m","year":"2025"}
P.updateInfo(o,it)
assert o.d["ip_title"].t=="سيرات" and "2025" in o.d["ip_meta"].t and "6.8" in o.d["ip_meta"].t and "0:20:00" in o.d["ip_meta"].t
assert len(o.d["ip_over"].t)<=630 and o.d["ip_over"].t.endswith("...")
P.updateInfo(o,None); assert o.d["ip_title"].t==""
print("PASS info panel text")
