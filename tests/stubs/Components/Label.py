class _Inst:
    def __init__(self): self.pos=None; self.size=None
    def move(self,p): self.pos=(p.x,p.y)
    def resize(self,s): self.size=(s.w,s.h)
class Label:
    def __init__(self, t=""): self.t=t; self.visible=True; self.instance=_Inst()
    def setText(self,t): self.t=t
    def show(self): self.visible=True
    def hide(self): self.visible=False
