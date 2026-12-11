# CineBox — Enigma2 plugin

**EN** · Your personal cinema on your satellite receiver: movies, series and music from your HDD with a poster grid, built-in player, smart subtitles, TMDB metadata, 10 colour themes and an English / Arabic / French interface.

**AR** · سينماك الخاصة على جهاز الاستقبال: أفلام ومسلسلات وموسيقى من القرص الصلب بواجهة ملصقات، مشغّل مدمج، ترجمة ذكية، معلومات TMDB، 10 سكنات ألوان وواجهة بالعربية والإنجليزية والفرنسية.

Tested on: Octagon SF8008 · OpenATV 8.1 · Python 3 · MetrixHD skin · Full HD.

## Features
- Poster grid for movies, series, "continue watching" and music, with search and A-Z sort
- Built-in player with a full info bar (resolution, codecs, audio, subtitles, rating, progress)
- Smart subtitles: automatic fetch, remembered choice per series, delay adjustment
- TMDB posters and descriptions (Arabic / English / French)
- Resume position, watched marks, parental PIN, sleep timer
- 10 themes: Midnight, Black & Gold, Emerald, Crimson, Purple, Ocean, Sunset, Rose, Royal Blue, Graphite
- Settings backup and restore

## Install
Download the `.ipk` from the `releases/` folder, copy it to `/tmp` on the receiver, then:
```
opkg install --force-reinstall /tmp/enigma2-plugin-extensions-moviehdd_<version>_all.ipk
```
Restart the GUI completely. The splash screen shows the installed version.

Or copy the `.ipk` and `install.sh` to `/tmp` and run `sh /tmp/install.sh` (installs the newest `.ipk` and restarts the GUI). `sh uninstall.sh` removes the plugin and keeps your settings.

## Build from source
```
python3 tools/build_ipk.py
```
The package appears in `dist/`. The version is read from `VERSION` in `plugin/plugin.py`.

## Notes
- Internal names (`moviehdd`, `/etc/enigma2/moviehdd.json`) are kept so updates never reset user settings.
- Settings, resume and watched data are stored outside the plugin folder and survive updates.
- Add your own TMDB / subtitle API keys in the plugin settings. Never commit them.
- Error log for bug reports: `/tmp/moviehdd_error.log`

## Screenshots
![Info bar](screenshots/infobar.png)
![Themes](screenshots/themes.png)
