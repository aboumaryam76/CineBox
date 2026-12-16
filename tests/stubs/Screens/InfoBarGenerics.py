class InfoBarSeek:
    SEEK_STATE_PLAY=1; SEEK_STATE_PAUSE=2
    def __init__(self, actionmap=""): self.seekstate=self.SEEK_STATE_PLAY
    def doSeekRelative(self, pts): self.sought=pts
    def checkSkipShowHideLock(self):
        self.unlockShow(); self.lockShow()
class InfoBarAudioSelection:
    def __init__(self): pass
    def audioSelection(self): pass
class InfoBarSubtitleSupport:
    def __init__(self): pass
    def subtitleSelection(self): pass
class InfoBarNotifications:
    def __init__(self): pass
