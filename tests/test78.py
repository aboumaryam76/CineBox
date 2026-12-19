import re, os
# Enigma2 exec()s every onLayoutFinish/onFirstExecBegin entry that is not a bound method,
# so a lambda there crashes the whole box when the screen opens (CineBox 10.8/10.9).
src=open(os.path.join(__import__("_env").root(),"CineBox","plugin.py"),encoding="utf-8").read()
bad=re.findall(r"on(?:LayoutFinish|FirstExecBegin|Shown)\.append\(\s*lambda",src)
assert not bad, "lambda appended to a Screen hook: %r"%bad
print("PASS no lambda in onLayoutFinish / onFirstExecBegin / onShown")
