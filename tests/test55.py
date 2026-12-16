import sys, os, types, tempfile
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
tmp=tempfile.mkdtemp(); p.DELAY_FILE=os.path.join(tmp,"d.json")
P=p.MHPlayer; o=P.__new__(P)
class L:
    t=""
    def setText(s,x): s.t=x
o.d={"subtext":L()}; P.__getitem__=lambda self,k:self.d[k]
msgs=[]; o.showMsg=msgs.append
o.mhPath="/m/a.mkv"; o.subDelay=0.0; o.subIdx=0; o.subPreview=False; o.subLast=""
o.subCues=[(10.0,12.0,"hello")]
# delay +2s: the cue shows at pos 12..14
P.changeDelay(o,0.5); P.changeDelay(o,0.5); P.changeDelay(o,1.0)
assert o.subDelay==2.0 and "+2.0" in msgs[-1]
o.getPos=lambda:(11.0,100); P.tickSub(o); assert o.d["subtext"].t==""
o.getPos=lambda:(13.0,100); P.tickSub(o); assert o.d["subtext"].t=="hello"
assert p.loadJson(p.DELAY_FILE)["/m/a.mkv"]==2.0
P.changeDelay(o,None); assert o.subDelay==0.0 and "/m/a.mkv" not in p.loadJson(p.DELAY_FILE)
# aspect cycling with a fake config
class Opt:
    def __init__(s,v,ch): s.value=v; s.ch=ch
    def getChoices(s): return list(s.ch)
cfg=types.SimpleNamespace(av=types.SimpleNamespace(policy_169=Opt("letterbox",["letterbox","panscan","scale"]),policy_43=Opt("letterbox",["letterbox","panscan"])))
m=types.ModuleType("Components.config"); m.config=cfg; sys.modules["Components.config"]=m
o.origPolicy=None
P.cycleAspect(o); assert cfg.av.policy_169.value=="panscan" and cfg.av.policy_43.value=="panscan"
P.cycleAspect(o); assert cfg.av.policy_169.value=="scale" and cfg.av.policy_43.value=="panscan"
P.cycleAspect(o); assert cfg.av.policy_169.value=="letterbox"
P.cycleAspect(o); P.restoreAspect(o)
assert cfg.av.policy_169.value=="letterbox" and cfg.av.policy_43.value=="letterbox"
print("PASS subtitle delay (shift+persist+reset) and aspect cycle/restore")
