import sys, os, tempfile
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
assert p.escapeUrl("https://a/b?x=1%2C2&y=3")=="https%3a//a/b?x=1%252C2&y=3"
assert p.TAB_IDS==("movies","series","cont","music") and [h[0] for h in p.HEAD_ITEMS if h[0] in p.TAB_IDS]==list(p.TAB_IDS)
d=tempfile.mkdtemp(); os.makedirs(d+"/music/Fairuz")
open(d+"/music/Fairuz/Fairuz - Kifak.mp3","wb").write(b"x")
sg=p.songItems(d); assert len(sg)==1 and sg[0]["kind"]=="music" and sg[0]["artist"]=="Fairuz" and sg[0]["key"].startswith("m:")
assert p.itemSubText(sg[0],{},{})=="Fairuz"
cd=tempfile.mkdtemp(); p.cacheDir=lambda: cd
assert p.itemPoster(sg[0],{}) is None
try:
    from PIL import Image
    Image.new("RGB",(300,300),(200,10,10)).save(d+"/music/Fairuz/Fairuz - Kifak.jpg")
    out=p.musicCoverJob(sg[0],cd); assert out and Image.open(out).size==(400,600)
    assert p.itemPoster(sg[0],{})==out
    print("PIL card ok")
except ImportError:
    print("no PIL here")
# no local cover -> iTunes mock
os.remove(d+"/music/Fairuz/Fairuz - Kifak.jpg") if os.path.exists(d+"/music/Fairuz/Fairuz - Kifak.jpg") else None
sg2=dict(sg[0],path=d+"/music/Fairuz/Other.mp3",key="m:x")
called=[]
def fc(a,t,dest): called.append((a,t)); open(dest,"wb").write(b"notimg"); return dest
p.fetchCover=fc; r=p.musicCoverJob(sg2,cd); assert called and r
print("PASS music grid: tab ids, songs, covers, url escaping")
