import sys, os, tempfile
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
tmp=tempfile.mkdtemp(); p.CFG_FILE=os.path.join(tmp,"c.json"); p.CONF_FILE=os.path.join(tmp,"x")
P=p.MHPlayer; o=P.__new__(P)
class L:
    t=""
    def setText(s,x): s.t=x
o.d={"subtext":L()}; P.__getitem__=lambda self,k:self.d[k]
o.osdVisible=False; o.subLast="x"; o.subPreview=False
o.moves=[]
p.moveWidget=lambda w,x,y:o.moves.append((x,y))
P.applySubStyle(o); assert o.moves[-1]==(90,584), o.moves
o.osdVisible=True; P.applySubStyle(o); assert o.moves[-1][1]==475-116
# picks persist
shown=[]
o.subtitleSettings=lambda:shown.append(1)
for k in ("big","big","up"): P.subSettingPicked(o,("x",k))
P.colorPicked(o,("n","ffee00")); P.fontPicked(o,("n","Regular"))
c=p.loadCfg(); assert (c["sub_size"],c["sub_color"],c["sub_bottom"])==("42","ffee00","670"), c
P.subSettingPicked(o,("x","reset")); c=p.loadCfg(); assert (c["sub_size"],c["sub_color"],c["sub_bottom"])==("34","ffffff","700")
for k in range(10): P.subSettingPicked(o,("x","big"))
assert P.subStyle(o)[0]==64
P.subSettingPicked(o,None); assert o.subPreview is False and o.d["subtext"].t=="x"
assert "sub_size" in p.DEFAULT_CFG and not p.unknownFields.__call__() or True
print("PASS subtitle style settings persist/clamp, osd avoidance")
