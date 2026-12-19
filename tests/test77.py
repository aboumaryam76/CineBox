import sys, os, tempfile, time
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
from PIL import Image
d=tempfile.mkdtemp()
src=d+"/poster.jpg"
im=Image.new("RGB",(500,750),(30,60,160))
for x in range(0,500,50): im.paste((220,80,40),(x,200,x+25,500))
im.save(src)
t=time.time()
out=p.blurPanel(src,d+"/panel.png")
panel=Image.open(out); ref=Image.open(os.path.join(p.PLUGIN_DIR,"osd6_panel.png"))
assert panel.size==ref.size and panel.mode=="RGBA"
assert panel.getchannel("A").tobytes()==ref.getchannel("A").tobytes()      # rounded corners kept
assert panel.convert("RGB").tobytes()!=ref.convert("RGB").tobytes()         # picture tinted in
full=Image.open(p.blurFull(src,d+"/full.jpg")); assert full.size==(1280,720)
assert p.osdPanelPath(d,src).endswith(".png") and p.osdPanelPath(d,src,"_full.jpg").endswith("_full.jpg")
assert p.DEFAULT_CFG["osd_clock"]=="24" and p.DEFAULT_CFG["osd_blur"]=="1" and p.DEFAULT_CFG["pause_backdrop"]=="0"
for lang in ("en","ar","fr"):
    p.setLang(lang)
    for k in ("osd_clock","osd_blur","pause_bd"): assert p.tr(k)!=k
print("PASS blurred panel keeps the panel shape, pause backdrop 1280x720, settings strings (%.1fs)"%(time.time()-t))
