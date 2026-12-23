# Changelog

## 10.16
- The intro screen now uses the chosen theme (it always showed the Midnight one).

## 10.15
- YouTube search: yt-dlp (kept up to date by its authors) is tried right after the quick web page, and when every method fails and yt-dlp is not installed (a new receiver or image) CineBox offers to install it and searches again. The log records which method found the results.

## 10.14
- Diagnostics for other images (OpenPLi): the log now says whether the intro picture decodes and the screen scale, and how long the first page of posters takes to appear.

## 10.13
- "Go to minute": the typed minute is applied automatically 3 seconds after the last digit, PLAY also confirms and STOP cancels (these keys always reach the player), and every key received is written to the log.

## 10.12
- "Go to minute": the jump now uses the same confirmed, repeated seek as the resume (one seekTo was ignored by the player), and is written to the log ("jump: asked for minute N" / "resume: jumped to ...").

## 10.11
- "Go to minute": small one-line box ("Minute: 15_"). While it is open, OK jumps, EXIT closes only the box (it no longer leaves the film), LEFT/RED erase. The keys are handled by the player's own key map instead of a second map that Enigma2 did not activate.

## 10.10
- Fixed a crash when opening the player (10.8 and 10.9): a hook that Enigma2 runs as text was given as a function. A test now guards against it.

## 10.9
- Player info bar, closer to E2iPlayer: the panel is tinted with a blurred picture of the film (Settings > Display > "Blurred info panel"), a clock sits above the panel (24 h / 12 h / off), and an optional full-screen picture of the film appears while paused ("Picture when paused", off by default). Nothing is downloaded; it is made from the poster already cached.

## 10.8
- "Go to minute" is now typed inside the player itself (no separate window): digits appear in the player's own label, OK jumps, LEFT/RED erase, BACK cancels.

## 10.7
- Fixed: the "Go to minute" pad did not appear (its refresh method was named show(), which replaced the screen's own show() and kept the window hidden).

## 10.6
- Player start is now timed in the log ("started after N s"). If no picture appears within 25 s a message says the receiver or the file is not responding, so a stall can be told apart from a plugin problem.

## 10.5
- Resume: the position is also saved when the player closes by any path, a jump that lands slightly before the saved point (video keyframes) no longer blocks saving, and the log records what the player opened with and the position about once a minute.

## 10.4
- "Go to minute" in the player: new number pad that keeps every digit (the old box accepted only one), shows what you typed, OK jumps, LEFT/RED erase.

## 10.3
- Resume fixed: the jump to the saved position is repeated until the player confirms it (it used to be sent once, often too early, so the film restarted from the beginning).
- The position is saved every 5 seconds and no longer depends on the player reporting the film length.

## 10.2
- Fixed: posters of series and some films disappeared after the 9.7 rename (stored paths pointed to the old cache folder). They are found again automatically, no re-download needed.
- The update check now runs every time the plugin opens and bypasses GitHub's cache, so a new release is offered immediately. Answering "No" is remembered for 6 hours only.
- Resume: the position is now written to the log (Settings > Tools and help > Save error report) to help trace any case where a film does not return to the last stop.

## 10.1
- The automatic update check runs at most once an hour instead of once a day, so a new release is offered the next time you open the plugin.

## 10.0
- New official logo: splash screen (all 10 themes), header logo and plugin icon.
- Settings and data are saved to `CineBox_backup_before_update.json` on the hard disk before an update is installed.
- Test suite added in `tests/` (`python3 tests/run_all.py`), plus CONTRIBUTING.md and issue templates.

## 9.9
- First start without a TMDB key: a one-time notice explains where to get the free key. The help screen lists the free keys (TMDB, SubDL, OpenSubtitles). No keys are included in the package.

## 9.8
- Unified search: the red key searches movies, series and music together (file title, TMDB name, artist).
- Genre filter (key 7) using TMDB genres, read in the background the first time. BACK clears it.
- Update check against GitHub once a day, with a confirmation before download and install (Settings: general / tools). The package checksum is verified.
- Built-in help screen (key 9, also in Tools and help) in English, Arabic and French.

## 9.7
- Internal name changed from `moviehdd` to `cinebox`: package `enigma2-plugin-extensions-cinebox`, folder `Extensions/CineBox`, settings `/etc/enigma2/cinebox.json`. Your settings, resume points, watched marks, music lists and cache are migrated automatically on first start (old files are kept as a backup). The old package is replaced on install.
- New: Settings, Tools and help, **Save error report**: writes `CineBox_error_report.txt` (version, system, safe settings, recent errors, keys removed) to the hard disk.

## 9.6
- Poster cards: progress bar and "Resume / Watched" line moved up so the selection frame no longer clips them.

## 9.5
- Movie titles under posters fit on two lines without overlapping the progress bar.
- Four new themes: Sunset, Rose, Royal Blue, Graphite (10 in total).

## 9.4
- Small round colour buttons with flat, vivid colours (main screen and player).

## 9.3
- Colour buttons are round PNG discs on every image (the solid style showed squares on some images).
- Setting `btn_style` (Display and language): auto / solid / image.

## 9.0 - 9.2
- New player info bar (67.5 x 12 cm on a 32" screen): poster, title, badges, video and audio details, progress.
- Round colour buttons in the player.

## 8.x
- Intro splash screen with the theme colours (setting `splash`).
- Smart subtitles: automatic fetch, remembered choice per series, tabbed settings.
- Music tab, favourites, playlists, YouTube search and download.
- Poster grid, continue watching, watched marks, parental PIN, sleep timer, backup and restore.
