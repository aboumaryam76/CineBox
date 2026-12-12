<p align="center">
  <img src="plugin/logo.png" width="110" alt="CineBox logo">
</p>

<h1 align="center">CineBox</h1>
<p align="center"><b>Your personal cinema on an Enigma2 receiver</b></p>

CineBox turns the movies, series and music stored on your receiver's hard disk into a modern poster library with a built-in player. It fetches posters and descriptions automatically, finds subtitles for you, remembers where you stopped, and comes in ten colour themes with an English, Arabic and French interface.

**بالعربية:** يحوّل CineBox الأفلام والمسلسلات والموسيقى الموجودة على القرص الصلب إلى مكتبة عصرية بملصقات، مع مشغّل مدمج، وجلب تلقائي للملصقات والوصف والترجمة، وحفظ مكان التوقف، و10 سكنات ألوان، وواجهة بالعربية والإنجليزية والفرنسية.

> Tested on **Octagon SF8008 · OpenATV 8.1 · Python 3 · Full HD · MetrixHD skin**.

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
1. Download `releases/enigma2-plugin-extensions-moviehdd_<version>_all.ipk`.
2. Copy it to `/tmp` on the receiver (SFTP, user `root`).
3. Run `opkg install --force-reinstall /tmp/enigma2-plugin-extensions-moviehdd_<version>_all.ipk`, or copy `install.sh` next to it and run `sh /tmp/install.sh`.
4. Restart the GUI completely. The splash screen shows the installed version.

Uninstall with `sh uninstall.sh`. Your settings and data are kept.

## First steps
- Open **Menu → Plugins → CineBox**.
- Press **MENU** inside the plugin for settings: language, theme, subtitles, TMDB key, PIN, backup.
- Colour keys on the main screen: **red** search, **green** subtitles, **yellow** series, **blue** sort.
- For posters, get a free API key from [themoviedb.org](https://www.themoviedb.org/) and enter it in **Settings → Posters and TMDB**. Subtitle keys (SubDL, OpenSubtitles) are optional.

## Build from source
```
python3 tools/build_ipk.py
```
The package is written to `dist/`. The version is read from `VERSION` in `plugin/plugin.py`.

## Notes
- Internal names (`moviehdd`, `/etc/enigma2/moviehdd.json`) are kept on purpose, so updates never reset your settings.
- Settings, resume and watched data live outside the plugin folder and survive updates.
- Never commit your API keys. `.gitignore` already excludes the settings and backup files.
- For bug reports, attach `/tmp/moviehdd_error.log`.
