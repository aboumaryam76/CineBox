# Contributing to CineBox

Thank you for helping. CineBox is a single Enigma2 plugin written in Python 3, GPL-3.0.

## Report a problem
1. In the plugin open **MENU → Tools and help → Save error report**. It writes `CineBox_error_report.txt` to the hard disk; your API keys are removed from it.
2. Open an [issue](../../issues/new/choose) and attach that file. Say which receiver and image you use (for example Octagon SF8008, OpenATV 8.1) and the plugin version shown on the splash screen.

## Suggest a feature
Open an issue with the *Feature request* template. Describe what you want to do, not only how.

## Send code
1. Fork the repository and create a branch.
2. The plugin source is in `plugin/`. Everything is in `plugin/plugin.py`; keep the style of the surrounding code.
3. Do not add API keys, passwords, personal paths or copyrighted material (posters, films, music).
4. Run the tests, they need only Python 3 and Pillow, no receiver:
   ```
   python3 tests/run_all.py
   ```
   The tests use small stand-ins for the Enigma2 modules (`tests/stubs`), so they check logic and skin XML, not how it looks on a TV.
5. Add or update a test for what you change, and a line in `CHANGELOG.md`.
6. Build and try the package on a receiver before you ask for a merge:
   ```
   python3 tools/build_ipk.py
   ```
   Say in the pull request what you tested on which device.

## Rules of thumb
- Never overwrite or delete the user's settings and data (`/etc/enigma2/cinebox.json`, the `.cinebox_*` files on the hard disk).
- Every text shown to the user goes through `tr()` with English, Arabic and French entries.
- The interface is designed at 1280x720 and scaled; test long titles and Arabic text.
