class MenuList:
    def __init__(self, l): self.l=l; self.i=0
    def setList(self,l): self.l=l; self.i=0
    def getSelectionIndex(self): return self.i
    def moveToIndex(self,i): self.i=i
    def up(self): self.i=max(0,self.i-1)
    def down(self): self.i=min(len(self.l)-1,self.i+1)
    pageUp=up; pageDown=down
