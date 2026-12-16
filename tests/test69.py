import sys, os, tempfile
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib, xml.etree.ElementTree as ET
p=importlib.import_module("CineBox.plugin")
D=__import__("_env").PLUGIN + "/"
for f in ("osd6_panel","pframe_x","gcirc_red","gcirc_green","gcirc_yellow","gcirc_blue","badge","badge_gold","knob","ic_vid","ic_chip","ic_note","ic_wave","ic_sub","ic_vol","ic_rep"): assert os.path.isfile(D+f+".png")
# skin: every widget inside the screen, compact (not full screen), nothing but pills overlapping text
for th in p.THEME_ORDER:
    r=ET.fromstring(p.themed(p.MHPlayer.skin,th)); names={w.get("name") for w in r}
    need=set(p.MHPlayer.OSD_WIDGETS)
    assert need<=names,need-names
    for w in r:
        if w.get("name") in("subtext","fr_c","fr_p","rem") or not w.get("position"): continue
        x,y=[int(v) for v in w.get("position").split(",")]; ww,hh=[int(v) for v in w.get("size").split(",")]
        assert 0<=x and 0<=y and x+ww<=1280 and y+hh<=720,(w.get("name"),x,y,ww,hh)
    panel=[w for w in r if w.get("name")=="osdbg"][0]; pw,ph=[int(v) for v in panel.get("size").split(",")]
    assert pw<=1280 and ph<=310                       # panel stays below half of the screen
# helpers
assert p.resBadge(1080)=="1080p" and p.resBadge(2160)=="4K" and p.resBadge(720)=="720p" and p.resBadge(480)=="SD" and p.resBadge(0)==""
assert p.codecBadge(1)=="H.264" and p.codecBadge(7)=="H.265" and p.codecBadge(99)==""
assert p.cut("a  b\nc",10)=="a b c" and p.cut("x"*50,10).endswith("…") and len(p.cut("x"*50,10))==10
# player fills the chips from the library context
P=p.MHPlayer; o=P.__new__(P); texts={}
class W:
    def __init__(s,n): s.n=n; s.instance=None
    def setText(s,t): texts[s.n]=t
o.__dict__["_w"]={}
o.__getitem__=None
class PP(P):
    def __getitem__(s,k): return s._w.setdefault(k,W(k))
o=PP.__new__(PP); o._w={}
p.PLAY_CTX["fn"]=lambda path:{"poster":None,"overview":"Story "*80,"rating":7.34,"year":"2009","genre":"Thriller, Horror","kind":"Movies"} if path=="/m/a.mkv" else {}
o.fillInfo("/m/a.mkv")
assert texts["c_rate"]=="* 7.3 / 10" and texts["c_year"]=="2009" and texts["c_genre"]=="Thriller, Horror" and texts["ovv"].endswith("…") and "v"+p.VERSION in texts["ver"]
o.fillInfo("/m/none.mkv"); assert texts["c_rate"]=="-" and texts["c_year"]=="-" and texts["ovv"]==""
p.PLAY_CTX["fn"]=lambda path:1/0; o.fillInfo("/x"); assert texts["c_rate"]=="-"       # resolver errors never break playback
# library resolver
S=p.CineBoxScreen; l=S.__new__(S); l.cdir=tempfile.mkdtemp(); 
l.movies=[{"key":"k1","kind":"movie","path":"/m/a.mkv","title":"A","year":"2009","episodes":[]}]
l.series=[{"key":"k2","kind":"series","title":"S","episodes":[{"path":"/m/s/S.S01E01.mkv"}]}]
l.meta={"k1":{"rating":7.3,"year":"2009","overview":"Great"},"k2":{"rating":8.1,"year":"2015","overview":"Show"}}
c=l.playInfoFor("/m/a.mkv"); assert c["rating"]==7.3 and c["overview"]=="Great" and c["year"]=="2009"
c=l.playInfoFor("/m/s/S.S01E01.mkv"); assert c["rating"]==8.1 and c["kind"]==p.tr("series")
assert l.playInfoFor("/nope")=={}
print("PASS new info bar: compact skin, badges, chips, library context")
# physical size on a 32" 16:9 screen (70.8 x 39.9 cm): bar = 67.5 x 12 cm
r=ET.fromstring(p.themed(p.MHPlayer.skin,"midnight")); pn=[w for w in r if w.get("name")=="osdbg"][0]
pw,ph=[int(v) for v in pn.get("size").split(",")]
wcm=(pw-20)/1280*70.8; hcm=(ph-20)/720*39.9
assert abs(wcm-67.5)<0.3 and abs(hcm-12.0)<0.3,(wcm,hcm)
print("PASS bar is %.1f x %.1f cm on a 32-inch screen"%(wcm,hcm))
