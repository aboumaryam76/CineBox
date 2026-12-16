import sys, os
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib, xml.etree.ElementTree as ET
p=importlib.import_module("CineBox.plugin")
assert "splash" in p.TR["en"] and all("splash" in p.TR[c] for c in p.TR) and p.DEFAULT_CFG["splash"]=="1"
for th in p.THEME_ORDER:
    assert os.path.isfile(__import__("_env").PLUGIN + "/splash_%s.jpg"%th)
    r=ET.fromstring(p.themed(p.SplashScreen.skin,th)); names={x.get("name") for x in r}
    assert {"fill","ver"}<=names
    sw,sh=[int(v) for v in r.get("size").split(",")]
    for w in r:
        if w.get("position"):
            x,y=[int(v) for v in w.get("position").split(",")]; ww,hh=[int(v) for v in w.get("size").split(",")]
            assert x>=0 and y>=0 and x+ww<=sw and y+hh<=sh
# flow: splash then main screen; disabled -> straight to main
opened=[]
class Ses:
    def openWithCallback(self,cb,cls,*a,**k): opened.append((cls.__name__,cb))
ses=Ses()
p.loadCfg=lambda:{"splash":"1"}; p.main(ses); assert opened[-1][0]=="SplashScreen"
opened[-1][1](); assert opened[-1][0]=="CineBoxScreen"
opened.clear(); p.loadCfg=lambda:{"splash":"0"}; p.main(ses); assert opened[-1][0]=="CineBoxScreen"
# splash finishes once, skip works
S=p.SplashScreen; o=S.__new__(S); closed=[]; o.t0=0; o.done=False; o.close=lambda:closed.append(1)
o.timer=type("T",(),{"stop":lambda s:None})(); o.step=0; o.STEPS=3
o.finish(); o.finish(); assert closed==[1]
import time
o.done=False; closed.clear(); o.t0=time.time(); o.skip(); assert closed==[]      # too early: ignored
o.t0=time.time()-2; o.skip(); assert closed==[1]
print("PASS splash: skins per theme, flow, skip, off switch")
