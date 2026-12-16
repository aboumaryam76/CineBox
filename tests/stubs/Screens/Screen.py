class Screen(dict):
    def __init__(self, session):
        dict.__init__(self); self.session=session; self.onLayoutFinish=[]; self.onFirstExecBegin=[]; self.onClose=[]; self.closed=False; self.closeValue=None
    def close(self, *a):
        self.closed=True; self.closeValue=a[0] if a else None
