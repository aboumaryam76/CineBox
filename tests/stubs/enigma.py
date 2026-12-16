class eServiceReference:
    def __init__(self,*a): self.a=a
    def setName(self,n): self.n=n
class _Sig(list):
    def append(self,f): list.append(self,f)
class eTimer:
    def __init__(self): self.callback=_Sig(); self.running=False
    def start(self,ms,single=False): self.running=True
    def stop(self): self.running=False
class ePicLoad:
    class _P:
        def connect(self,f): return f
    PictureData=_P()
    def setPara(self,p): pass
    def startDecode(self,p): pass
class eSize:
    def __init__(self,w,h): self.w=w; self.h=h
class iPlayableService:
    evEOF=1

class ePoint:
    def __init__(self,x,y): self.x=x; self.y=y
