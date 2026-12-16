import sys, os
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib, xml.etree.ElementTree as ET
p=importlib.import_module("CineBox.plugin")
for f in (1.0,1.5):
    p._scale[0]=f
    root=ET.fromstring(p.themed(p.MHPlayer.skin,"gold"))
    names={w.get("name"):w for w in root}
    for n in p.MHPlayer.OSD_WIDGETS: assert n in names, n
    for n in ("subtext",): assert n in names
    sw,sh=[int(x) for x in root.get("size").split(",")]
    for n,w in names.items():
        x,y=[int(v) for v in w.get("position").split(",")]; ww,hh=[int(v) for v in w.get("size").split(",")]
        assert x>=0 and y>=0 and x+ww<=sw and y+hh<=sh,(n,x,y,ww,hh)
print("PASS player skin complete and inside the screen at 1.0x/1.5x")
# time labels + play/pause icon switching
P=p.MHPlayer; o=P.__new__(P)
class L:
    t="";v=True
    def setText(s,x): s.t=x
    def show(s): s.v=True
    def hide(s): s.v=False
o.d={n:L() for n in P.OSD_WIDGETS+("subtext",)}; P.__getitem__=lambda self,k:self.d[k]
o.osdVisible=True; o.mhPath="/x/Sirat_2025.ts"; o.SEEK_STATE_PAUSE=0; o.SEEK_STATE_PLAY=1; o.seekstate=1
o.getPos=lambda:(3661.0,7000.0)
p.resizeWidget=lambda *a:None
P.updateOSD(o)
assert o.d["pos"].t=="1:01:01" or o.d["pos"].t.endswith("01:01"), o.d["pos"].t
assert o.d["rem"].t.startswith("-") and o.d["info"].t=="TS"
assert o.d["ic_pause"].v and not o.d["ic_play"].v
o.seekstate=0; P.updateOSD(o); assert o.d["ic_play"].v and not o.d["ic_pause"].v
print("PASS time labels, remaining, info line, play/pause icon")
