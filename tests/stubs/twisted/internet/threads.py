class _D:
    def __init__(self, f, a):
        self.cbs=[]; self.ebs=[]
        try: self.res=f(*a); self.err=None
        except Exception as e: self.res=None; self.err=e
    def addCallback(self,c):
        if self.err is None: self.res=c(self.res)
        return self
    def addErrback(self,c):
        if self.err is not None:
            class F:
                def __init__(s,e): s.e=e
                def getErrorMessage(s): return str(s.e)
            c(F(self.err))
        return self
def deferToThread(f,*a): return _D(f,a)
