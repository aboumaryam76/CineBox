<p align="center">
  <img src="assets/banner.png" width="720" alt="CineBox - Entertainment Plugin, Media Hub">
</p>

<h1 align="center">CineBox</h1>
<p align="center"><b>A poster-based media library and player for Enigma2 receivers</b></p>
<p align="center">
  <img alt="License: GPL-3.0" src="https://img.shields.io/badge/license-GPL--3.0-blue">
  <img alt="Platform: Enigma2" src="https://img.shields.io/badge/platform-Enigma2%20%2F%20OpenATV-orange">
  <img alt="Python 3" src="https://img.shields.io/badge/python-3-green">
</p>

CineBox is an Enigma2 plugin that scans the hard disk of your receiver and presents your movies, TV series and music as a browsable poster grid. A built-in player handles playback, subtitles and resume, so you can go from the library to the film without leaving the plugin.

- Posters, descriptions and ratings are downloaded from TMDB (needs your own free API key) and cached on the disk.
- Series are grouped automatically from file names (`S01E02`, `1x02`, series folders).
- Subtitles can be fetched from SubDL and OpenSubtitles (your own API keys), with the choice remembered per series.
- The interface is available in **English, Arabic and French**, with **10 colour themes**.

> Tested on **Octagon SF8008 - OpenATV 8.1 - Python 3 - Full HD - MetrixHD skin**. Other Enigma2 images and screen sizes are untested.

## Features
| | |
|---|---|
| **Library** | Poster grid for Movies, Series, Continue watching and Music, with search and A-Z / recent / rating / year sort |
| **Player** | Built-in player with a full info bar: resolution, video and audio codec, audio and subtitle tracks, rating, progress, remaining time |
| **Subtitles** | Automatic fetch, remembered choice per series, delay adjustment, size / colour / position settings |
| **Metadata** | Posters, descriptions and ratings from TMDB, in Arabic, English or French |
| **Resume** | Remembers the position of every file, marks watched titles automatically |
| **Music** | Music tab with favourites, playlists, repeat and shuffle |
| **Safety** | Parental PIN, sleep timer, settings backup and restore |
| **Search & filter** | One search box for movies, series and music together; genre filter (key 7) |
| **Updates** | Checks GitHub once a day and offers to install a new version (can be switched off) |
| **Help** | Built-in help screen (key 9) in English, Arabic and French |
| **Look** | 10 themes, intro splash screen, round colour buttons |

## Screenshots
![Player info bar](screenshots/infobar.png)
*Player info bar (preview render).*

![Themes](screenshots/themes.png)
*New themes: Sunset, Rose, Royal Blue, Graphite (preview render).*

## Themes
Midnight · Black & Gold · Emerald · Crimson · Purple · Ocean · Sunset · Rose · Royal Blue · Graphite

## Install

**One command from the receiver** (telnet or SSH, receiver online, repository public):
```
wget -q --no-check-certificate -O - https://raw.githubusercontent.com/aboumaryam76/CineBox/main/install.sh | sh
```
It downloads the latest package, installs it and restarts the GUI.

**Manual install**
1. Download `releases/enigma2-plugin-extensions-cinebox_<version>_all.ipk`.
2. Copy it to `/tmp` on the receiver (SFTP, user `root`).
3. Run `opkg install --force-reinstall /tmp/enigma2-plugin-extensions-cinebox_<version>_all.ipk`, or copy `install.sh` next to it and run `sh /tmp/install.sh`.
4. Restart the GUI completely. The splash screen shows the installed version.

Uninstall with `sh uninstall.sh`. Your settings and data are kept.

## First steps
- Open **Menu → Plugins → CineBox**.
- Press **MENU** inside the plugin for settings: language, theme, subtitles, TMDB key, PIN, backup.
- Colour keys on the main screen: **red** search, **green** subtitles, **yellow** next tab, **blue** sort. **7** genre filter, **9** help.
- For posters, get a free API key from [themoviedb.org](https://www.themoviedb.org/) and enter it in **Settings → Posters and TMDB**. Subtitle keys (SubDL, OpenSubtitles) are optional.

## Build from source
```
python3 tools/build_ipk.py
```
The package is written to `dist/`. The version is read from `VERSION` in `plugin/plugin.py`.

## Notes
- Tests: `python3 tests/run_all.py` (Python 3 and Pillow, no receiver needed). Contributions are welcome, see [CONTRIBUTING.md](CONTRIBUTING.md).
- Settings are stored in `/etc/enigma2/cinebox.json`. Upgrading from the old `moviehdd` package copies your settings and data to the new names automatically; the old files are left untouched as a backup.
- Settings, resume and watched data live outside the plugin folder and survive updates.
- Never commit your API keys. `.gitignore` already excludes the settings and backup files.
- For bug reports, open **Settings → Tools and help → Save error report** and attach the file it creates (`CineBox_error_report.txt` on the hard disk). API keys are removed from it.

## Developer
Developed and maintained by **Realmou76**. Issues and pull requests are welcome.

## License
CineBox is free software, released under the **GNU General Public License v3.0** (see [LICENSE](LICENSE)).
You may use, study, modify and share it. Modified versions you distribute must stay under the same license.

## Credits and legal
- Posters, descriptions and ratings come from [TMDB](https://www.themoviedb.org/). *This product uses the TMDB API but is not endorsed or certified by TMDB.*
- Subtitles come from [SubDL](https://subdl.com/) and [OpenSubtitles](https://www.opensubtitles.com/). You use your own free API keys and follow their terms.
- The Music tab can search and stream audio through public YouTube-compatible services. You are responsible for using it in line with the terms of those services and the copyright law of your country.
- CineBox does not include, host or link to any movies, series or music. It only plays the files you already have.

