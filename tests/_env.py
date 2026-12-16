"""Test helpers: paths to the plugin and the Enigma2 stubs, and a package root named CineBox."""
import os, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.join(os.path.dirname(HERE), "plugin")
STUBS = os.path.join(HERE, "stubs")
_root = []


def root():
    """A temporary folder holding a CineBox -> plugin/ link, so tests can `import CineBox.plugin`."""
    if not _root:
        d = tempfile.mkdtemp(prefix="cinebox_tests_")
        os.symlink(PLUGIN, os.path.join(d, "CineBox"))
        _root.append(d)
    return _root[0]
