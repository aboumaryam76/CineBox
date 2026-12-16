import sys, os, tempfile
os.environ["CINEBOX_RAISE"]="1"
sys.path.insert(0,__import__("_env").STUBS); sys.path.insert(0,__import__("_env").root())
import importlib
p=importlib.import_module("CineBox.plugin")
srt='﻿1\n00:00:16,208 --> 00:00:20,208\n"مهرجان"\n<font color="#1da1f2">X:</font> @Nizar\n\n2\n00:01:04,726 --> 00:01:07,156\nثاني\n'
c=p.parseSubs(srt.lstrip("﻿"))
assert len(c)==2 and c[0][2]=='"مهرجان"\nX: @Nizar' and abs(c[1][0]-64.726)<1e-6, c
ass="Dialogue: 0,0:00:01.00,0:00:03.50,Default,,0,0,0,,{\\i1}Hello\\Nworld"
a=p.parseSubs(ass,".ass"); assert a==[(1.0,3.5,"Hello\nworld")], a
d=tempfile.mkdtemp(); m=os.path.join(d,"Sirat (2025).mkv"); open(m,"wb").write(b"x")
open(os.path.join(d,"Sirat (2025).ar.srt"),"w",encoding="utf-8").write(srt)
f=p.findSubFiles(m); assert len(f)==1 and f[0].endswith(".ar.srt"), f
P=p.MHPlayer; o=P.__new__(P)
class L:
    t=""
    def setText(s,x): s.t=x
o.d={"subtext":L()}
o.__class__.__getitem__=lambda self,k: self.d[k]
o.subDelay=0.0; o.subPreview=False; o.mhPath=m; o.subCues=[]; o.subFile=None; o.subLast=""; o.subIdx=0
P.useBestSub(o,None); assert len(o.subCues)==2
for t,exp in ((10,""),(17,'"مهرجان"\nX: @Nizar'),(21,""),(65,"ثاني"),(18,'"مهرجان"\nX: @Nizar')):
    o.getPos=lambda t=t:(t,7000); P.tickSub(o)
    assert o.d["subtext"].t==exp,(t,o.d["subtext"].t)
print("PASS overlay subtitles parse/find/tick incl. seek back")
