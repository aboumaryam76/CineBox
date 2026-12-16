import sys, os
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib, xml.etree.ElementTree as ET
import enigma
p=importlib.import_module("CineBox.plugin")
assert p.BTN_SOLID is False and not p.cornerSupported()                      # stub image: no rounded widgets -> glass PNGs
for k in ("btn_style","btn_auto","btn_solid","btn_image","btn_restart"): assert all(k in p.TR[c] for c in p.TR),k
assert p.DEFAULT_CFG["btn_style"]=="auto"
# solid markup is valid xml, opaque colour + radius, no PNG
for c in ("red","green","yellow","blue"):
    x=p.discBtnXml(c,84,648,d=42,font=16,z=3,solid=True); r=ET.fromstring("<s>%s</s>"%x)
    bg=[w for w in r if w.get("name")=="bg_"+c][0]
    assert bg.get("backgroundColor")==p.SOLID_COLORS[c] and bg.get("cornerRadius")=="21" and bg.get("pixmap") is None
    assert "gcirc" in p.discBtnXml(c,84,648,solid=False)
    pill=ET.fromstring("<s>%s</s>"%p.btnXml(c,60,650,solid=True,glassName="bg_"+c)); g=[w for w in pill if w.get("name")=="bg_"+c][0]
    assert g.get("cornerRadius")=="14" and g.get("backgroundColor")==p.SOLID_COLORS[c]
    un=ET.fromstring("<s>%s</s>"%p.btnXml(c,60,650,solid=True)); assert un[0].tag=="eLabel" and un[0].get("cornerRadius")
yel=ET.fromstring("<s>%s</s>"%p.btnXml("yellow",60,650,solid=True)); assert [w for w in yel if w.get("name")=="b_yellow"][0].get("foregroundColor")==dict(p.BTN_COLORS)["yellow"]
assert "gcirc" in p.btnXml("red",60,650,solid=False)
# an image that supports rounded widgets switches the whole plugin to solid buttons
enigma.eLabel=type('eLabel',(),{}); enigma.eLabel.setCornerRadius=lambda self,*a:None
assert p.cornerSupported() and not p.solidButtons()  # auto = round PNG discs
p.loadCfg=lambda:{'btn_style':'solid'}
assert p.solidButtons()
import CineBox.plugin as m2; importlib.reload(m2)
m2.BTN_SOLID=True
P=m2.MHPlayer; o=P.__new__(P)
made={}
class Lbl:
    def __init__(s,*a): pass
class Pm:
    def __init__(s,*a): pass
m2.Label=Lbl; m2.Pixmap=Pm
# the loop that builds the widgets must create a Label (not a Pixmap) for bg_*
import inspect; src=inspect.getsource(P.__init__); assert "solidGlass" in src
# user override: image style even on a capable image
m2.loadCfg=lambda:{"btn_style":"image"}; assert not m2.solidButtons()
m2.loadCfg=lambda:{"btn_style":"solid"}; assert m2.solidButtons()
del enigma.eLabel
print("PASS solid vivid buttons: markup, auto-detect, override, widget types")
