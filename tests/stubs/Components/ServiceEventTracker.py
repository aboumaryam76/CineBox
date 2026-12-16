class ServiceEventTracker:
    active=[]
    def __init__(self, screen=None, eventmap=None): self.eventmap=eventmap
    @staticmethod
    def setActiveInfoBar(a,b,c): ServiceEventTracker.active.append(a)
    @staticmethod
    def popActiveInfoBar(): ServiceEventTracker.active.pop()
