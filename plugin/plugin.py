# -*- coding: utf-8 -*-
# CineBox - HDD movie, series & music player for Enigma2 (OpenATV 8.x / Python 3)
#
# Copyright (C) 2026 Realmou76 and CineBox contributors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
# This product uses the TMDB API but is not endorsed or certified by TMDB.
#
#  - Poster grid UI (7x2) with Movies / Series tabs
#  - Series grouped from file names (S01E02 / 1x02 / "Series" folders)
#  - Built-in player: progress bar, audio, subtitles, resume, auto next
#  - Subtitle download from OpenSubtitles / SubDL
#  - Posters + ratings from TMDB, cached in the background
#  - Interface language: English (default) / Arabic / French  (MENU)
import hashlib
import importlib
import io
import glob
import json
import os
import re
import struct
import sys
import time
import traceback
import zipfile

from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Screens.ChoiceBox import ChoiceBox
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Components.MenuList import MenuList
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.ServiceEventTracker import ServiceEventTracker
from enigma import (eServiceReference, eTimer, ePicLoad, eSize, ePoint,
                    iPlayableService)
from twisted.internet import threads

try:
    from enigma import getDesktop
except Exception:
    getDesktop = None

try:
    from enigma import gFont, gRGB
except Exception:
    gFont = gRGB = None
try:
    from enigma import addFont
except Exception:
    addFont = None
try:
    from enigma import eLabel
except Exception:
    eLabel = None
try:
    from enigma import eActionMap
except Exception:
    eActionMap = None
try:
    from enigma import iServiceInformation
except Exception:
    iServiceInformation = None

try:
    from Components.AVSwitch import AVSwitch
except Exception:
    AVSwitch = None

VERSION = "10.16"
PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(PLUGIN_DIR, "logo.png")
PLACEHOLDER = os.path.join(PLUGIN_DIR, "noposter.png")
RAISE = bool(os.environ.get("CINEBOX_RAISE"))   # used by tests only


# ------------------------------------------------- InfoBar class discovery
def _findClass(name, modules=("Screens.InfoBarGenerics", "Screens.InfoBar",
                              "Screens.InfoBarBase", "Screens.InfoBarSupport")):
    for m in modules:
        try:
            cls = getattr(importlib.import_module(m), name, None)
            if cls is not None:
                return cls
        except Exception:
            pass
    return None


class _NoAudio(object):
    def __init__(self, *a, **k):
        pass

    def audioSelection(self):
        pass


class _NoSubs(object):
    def __init__(self, *a, **k):
        pass

    def subtitleSelection(self):
        pass


class _NoNotif(object):
    def __init__(self, *a, **k):
        pass


InfoBarSeek = _findClass("InfoBarSeek")
InfoBarAudioSelection = _findClass("InfoBarAudioSelection") or _NoAudio
InfoBarSubtitleSupport = _findClass("InfoBarSubtitleSupport") or _NoSubs
InfoBarNotifications = _findClass("InfoBarNotifications") or _NoNotif
InfoBarBase = _findClass("InfoBarBase")

if InfoBarSeek is None:
    raise ImportError("InfoBarSeek not found in this image")

if InfoBarBase is None:
    class InfoBarBase(object):
        def __init__(self, steal_current_service=False):
            try:
                ServiceEventTracker.setActiveInfoBar(self, None, None)
                self.onClose.append(ServiceEventTracker.popActiveInfoBar)
            except Exception:
                pass


# ------------------------------------------------------------ crash guard
_lastErr = [0.0]


def logError_text(msg):
    try:
        with open("/tmp/cinebox_error.log", "a", encoding="utf-8") as f:
            f.write("--- %s ---\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def logError():
    try:
        with open("/tmp/cinebox_error.log", "a", encoding="utf-8") as f:
            f.write("--- %s ---\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
            f.write(traceback.format_exc())
    except Exception:
        pass


def _guard(fn):
    def wrapper(self, *a, **k):
        try:
            return fn(self, *a, **k)
        except Exception:
            if RAISE:
                raise
            logError()
            now = time.time()
            if now - _lastErr[0] > 5:
                _lastErr[0] = now
                try:
                    last = traceback.format_exc().strip().splitlines()[-1]
                    self.session.open(
                        MessageBox, "CineBox error:\n%s\n(/tmp/cinebox_error.log)"
                        % last, MessageBox.TYPE_ERROR, timeout=8)
                except Exception:
                    pass
    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper


def protect(cls):
    """Wrap every public method so a bug shows a message instead of crashing."""
    for name, val in list(cls.__dict__.items()):
        if name.startswith("__") or not callable(val):
            continue
        if isinstance(val, (staticmethod, classmethod, type)):
            continue
        setattr(cls, name, _guard(val))
    return cls


# ------------------------------------------------------------- languages
LANGS = [("en", "English"), ("ar", "العربية"), ("fr", "Français")]

TR = {
    "en": {
        "yt_install": "Install yt-dlp (needed to play/download)",
        "music": "Music",
        "tracks": "tracks",
        "no_tracks": "No music found. Put audio files in /media/hdd/music or press Red for YouTube.",
        "shuffle": "Shuffle",
        "repeat": "Repeat",
        "rep_off": "off",
        "rep_all": "all",
        "rep_one": "one",
        "searching": "Searching...",
        "no_results": "No results",
        "yt_missing": "YouTube needs the free yt-dlp tool.\nDownload and install it now (about 3 MB)?",
        "yt_search": "Search YouTube",
        "yt_update": "Update yt-dlp",
        "yt_installing": "Installing yt-dlp...",
        "yt_installed": "yt-dlp ready (version %s)",
        "yt_fail": "YouTube error: %s",
        "yt_nostream": "The stream did not start. Try again or use Download (saves to the disk, then plays instantly).",
        "yt_results": "YouTube results",
        "yt_play": "Play (stream)",
        "yt_download": "Download to the music folder",
        "yt_connecting": "Connecting...",
        "yt_downloading": "Downloading: %s",
        "yt_done": "Saved: %s",
        "cont": "Continue",
        "watched": "Watched",
        "mark_watched": "Mark watched / unwatched",
        "none_cont": "Nothing in progress yet",
        "del_item": "Delete selected from disk...",
        "del_movie_q": "Delete this movie from the disk?\n\n%s\n\nThe file and its subtitles will be removed. This cannot be undone.",
        "del_series_q": "Delete the whole series from the disk?\n\n%s\n%d episodes will be removed. This cannot be undone.",
        "del_done": "Deleted: %s",
        "del_fail": "Could not delete: %s",
        "del_none": "Nothing selected",
        "player_menu": "Player menu",
        "ss_delay_plus": "Subtitles later (+0.5s)",
        "ss_delay_minus": "Subtitles earlier (-0.5s)",
        "ss_delay_reset": "Subtitle delay: reset",
        "ss_delay": "Subtitle delay",
        "aspect": "Aspect ratio",
        "aspect_now": "Aspect ratio",
        "audio_tracks": "Audio tracks",
        "meta_lang": "Info / poster language", "meta_auto": "Interface language",
        "no_match": "No TMDB match for:",
        "ss_font": "Font type", "ss_pickfont": "Font",
        "sub_settings": "Subtitle settings",
        "ss_bigger": "Font bigger",
        "ss_smaller": "Font smaller",
        "ss_color": "Font colour",
        "ss_up": "Move up",
        "ss_down": "Move down",
        "ss_reset": "Reset",
        "ss_sample": "Sample subtitle text",
        "test_tmdb": "Test TMDB connection",
        "no_sub_files": "No subtitle file next to this movie.\nPress Yellow to download one.", "sub_off": "Subtitles off",
        "movies": "Movies", "series": "Series", "search": "Search",
        "subs": "Subtitles", "sort": "Sort", "settings": "Settings",
        "scanning": "Scanning library ...", "empty": "No items found",
        "no_hdd": "HDD not found (/media/hdd)", "resume": "Resume",
        "episodes": "episodes", "episode": "episode", "audio": "Audio",
        "sub_menu": "Subtitle tracks", "get_subs": "Get subtitles",
        "next": "Next", "playing": "Playing", "paused": "Paused",
        "seeking": "Seeking", "az": "A-Z", "recent": "Recently added",
        "rating": "Top rated", "year": "Year",
        "ask_resume": "Resume from %s ?\n(Yes = resume, No = from start)",
        "last_item": "This is the last item", "reloaded":
        "Reloaded. Pick the subtitle track with the green button.",
        "no_sub_key": "No subtitle key.\nPress MENU and enter a SubDL or "
                      "OpenSubtitles key (both are free).",
        "searching_subs": "Searching subtitles ...",
        "downloading_subs": "Downloading subtitle ...",
        "no_subs_found": "No subtitles found for this title",
        "pick_sub": "Choose subtitle (* = exact match)",
        "sub_saved": "Subtitle saved:\n%s", "sub_fail": "Subtitle failed:\n%s",
        "enter_key": "Enter the subtitle key from MENU",
        "need_tmdb": "Enter your TMDB key in MENU to load posters.",
        "language": "Interface language", "tmdb_key": "TMDB key (posters)",
        "subdl_key": "SubDL key (subtitles)",
        "os_key": "OpenSubtitles key (subtitles)",
        "os_user": "OpenSubtitles user (optional)",
        "os_pass": "OpenSubtitles password (optional)",
        "sub_langs": "Subtitle languages (e.g. ar,en)",
        "auto_posters": "Auto-load posters", "on": "ON", "off": "OFF",
        "rescan": "Rescan library", "fetch_info": "Fetch info for selected",
        "help": "Keys help", "enter_value": "Enter value",
        "settings_title": "Settings - choose an item",
        "net_err": "Poster download stopped (network error)",
        "theme": "Theme (colors)", "menu_btn": "Menu",
        "diagnostics": "Diagnostics (check keys)",
        "cfg_bad": "Settings file is not valid JSON (a backup .bak is kept).",
        "cfg_unknown": "%d unknown field name(s) in the settings file.\n"
                       "Names must be tmdb_key, subdl_key, os_key, os_user, "
                       "os_pass - the key goes in the value.\n"
                       "See Settings > Diagnostics.",
        "details_none": "No description yet.", "subs_count": "Subtitle files: %d",
        "season": "Season", "eps_title": "Episodes",
        "help_text": "OK: open/play   INFO: details\n1 / 2 / 3 / Yellow: Movies/Series/Continue\n5: mark watched   0: delete from disk\n"
                     "Red: search   Green: subtitles   Blue: sort\n"
                     "CH+/CH-: next/prev page   MENU: settings\n"
                     "In player: Red audio, Green subtitle tracks,\n"
                     "Yellow get subtitles, Blue next",
        "watched_to": "Stopped at %s", "page": "Page",
    },
    "ar": {
        "yt_install": "تثبيت yt-dlp (مطلوبة للتشغيل والتحميل)",
        "music": "الموسيقى",
        "tracks": "مقطع",
        "no_tracks": "لا توجد موسيقى. ضع ملفات صوتية في /media/hdd/music أو اضغط الأحمر لليوتيوب.",
        "shuffle": "عشوائي",
        "repeat": "تكرار",
        "rep_off": "إيقاف",
        "rep_all": "الكل",
        "rep_one": "واحد",
        "searching": "جارٍ البحث...",
        "no_results": "لا توجد نتائج",
        "yt_missing": "اليوتيوب يحتاج أداة yt-dlp المجانية.\nتحميلها وتثبيتها الآن (حوالي 3 ميغا)؟",
        "yt_search": "بحث في يوتيوب",
        "yt_update": "تحديث yt-dlp",
        "yt_installing": "جارٍ تثبيت yt-dlp...",
        "yt_installed": "yt-dlp جاهزة (الإصدار %s)",
        "yt_fail": "خطأ يوتيوب: %s",
        "yt_nostream": "لم يبدأ البث. أعد المحاولة أو اختر تحميل (يُحفظ على القرص ثم يعمل فوراً).",
        "yt_results": "نتائج يوتيوب",
        "yt_play": "تشغيل مباشر",
        "yt_download": "تحميل إلى مجلد الموسيقى",
        "yt_connecting": "جارٍ الاتصال...",
        "yt_downloading": "جارٍ التحميل: %s",
        "yt_done": "تم الحفظ: %s",
        "cont": "تابع المشاهدة",
        "watched": "تمت المشاهدة",
        "mark_watched": "تعليم كمشاهد / غير مشاهد",
        "none_cont": "لا يوجد شيء قيد المشاهدة",
        "del_item": "حذف المحدد من القرص...",
        "del_movie_q": "حذف هذا الفيلم من القرص؟\n\n%s\n\nسيُحذف الملف مع ترجماته ولا يمكن التراجع.",
        "del_series_q": "حذف المسلسل كاملاً من القرص؟\n\n%s\nسيُحذف %d حلقة ولا يمكن التراجع.",
        "del_done": "تم الحذف: %s",
        "del_fail": "تعذّر الحذف: %s",
        "del_none": "لا يوجد عنصر محدد",
        "player_menu": "قائمة المشغّل",
        "ss_delay_plus": "تأخير الترجمة (+0.5 ث)",
        "ss_delay_minus": "تقديم الترجمة (-0.5 ث)",
        "ss_delay_reset": "إعادة ضبط توقيت الترجمة",
        "ss_delay": "توقيت الترجمة",
        "aspect": "أبعاد الصورة",
        "aspect_now": "أبعاد الصورة",
        "audio_tracks": "مسارات الصوت",
        "meta_lang": "لغة المعلومات والبوسترات", "meta_auto": "لغة الواجهة",
        "no_match": "لا توجد نتيجة في TMDB لـ:",
        "ss_font": "نوع الخط", "ss_pickfont": "الخط",
        "sub_settings": "إعدادات الترجمة",
        "ss_bigger": "تكبير الخط",
        "ss_smaller": "تصغير الخط",
        "ss_color": "لون الخط",
        "ss_up": "رفع للأعلى",
        "ss_down": "خفض للأسفل",
        "ss_reset": "إعادة الضبط",
        "ss_sample": "نص تجريبي للترجمة",
        "test_tmdb": "اختبار اتصال TMDB",
        "no_sub_files": "لا يوجد ملف ترجمة لهذا الفيلم.\nاضغط الأصفر لتحميل ترجمة.", "sub_off": "إيقاف الترجمة",
        "movies": "أفلام", "series": "مسلسلات", "search": "بحث",
        "subs": "ترجمة", "sort": "ترتيب", "settings": "الإعدادات",
        "scanning": "جاري فحص المكتبة ...", "empty": "لا توجد عناصر",
        "no_hdd": "لم يتم العثور على القرص (/media/hdd)", "resume": "متابعة",
        "episodes": "حلقة", "episode": "حلقة", "audio": "الصوت",
        "sub_menu": "قائمة الترجمة", "get_subs": "جلب ترجمة",
        "next": "التالي", "playing": "تشغيل", "paused": "إيقاف مؤقت",
        "seeking": "بحث سريع", "az": "أبجدي", "recent": "الأحدث",
        "rating": "الأعلى تقييماً", "year": "السنة",
        "ask_resume": "متابعة المشاهدة من %s ؟\n(نعم = متابعة ، لا = من البداية)",
        "last_item": "هذا آخر عنصر في القائمة",
        "reloaded": "تمت إعادة التحميل. اختر الترجمة من الزر الأخضر.",
        "no_sub_key": "لا يوجد مفتاح للترجمة.\nاضغط MENU وأدخل مفتاح SubDL أو "
                      "OpenSubtitles (مجانيان).",
        "searching_subs": "جاري البحث عن الترجمة ...",
        "downloading_subs": "جاري تنزيل الترجمة ...",
        "no_subs_found": "لم يتم العثور على ترجمة",
        "pick_sub": "اختر الترجمة (* = مطابقة تامة)",
        "sub_saved": "تم حفظ الترجمة:\n%s", "sub_fail": "فشل جلب الترجمة:\n%s",
        "enter_key": "أدخل مفتاح الترجمة من MENU",
        "need_tmdb": "أدخل مفتاح TMDB من MENU لتحميل البوسترات.",
        "language": "لغة الواجهة", "tmdb_key": "مفتاح TMDB (البوسترات)",
        "subdl_key": "مفتاح SubDL (الترجمة)",
        "os_key": "مفتاح OpenSubtitles (الترجمة)",
        "os_user": "مستخدم OpenSubtitles (اختياري)",
        "os_pass": "كلمة مرور OpenSubtitles (اختياري)",
        "sub_langs": "لغات الترجمة (مثال: ar,en)",
        "auto_posters": "تحميل البوسترات تلقائياً", "on": "مفعّل",
        "off": "متوقف", "rescan": "إعادة فحص المكتبة",
        "fetch_info": "جلب معلومات العنصر المحدد", "help": "شرح الأزرار",
        "enter_value": "أدخل القيمة",
        "settings_title": "الإعدادات - اختر عنصراً",
        "net_err": "توقف تحميل البوسترات (خطأ في الشبكة)",
        "theme": "السمة (الألوان)", "menu_btn": "القائمة",
        "diagnostics": "تشخيص (فحص المفاتيح)",
        "cfg_bad": "ملف الإعدادات ليس JSON سليماً (تُحفظ نسخة .bak).",
        "cfg_unknown": "%d اسم حقل غير معروف في ملف الإعدادات.\n"
                       "يجب أن تكون الأسماء tmdb_key و subdl_key و os_key و "
                       "os_user و os_pass، والمفتاح يوضع في القيمة.\n"
                       "راجع الإعدادات > تشخيص.",
        "details_none": "لا يوجد وصف بعد.", "subs_count": "ملفات الترجمة: %d",
        "season": "الموسم", "eps_title": "الحلقات",
        "help_text": "OK: فتح/تشغيل   INFO: تفاصيل\n1 / 2 / 3 / الأصفر: أفلام/مسلسلات/تابع\n5: تعليم كمشاهد   0: حذف من القرص\n"
                     "الأحمر: بحث   الأخضر: ترجمة   الأزرق: ترتيب\n"
                     "CH+/CH-: الصفحة التالية/السابقة   MENU: الإعدادات\n"
                     "في المشغّل: الأحمر الصوت، الأخضر قائمة الترجمة،\n"
                     "الأصفر جلب ترجمة، الأزرق التالي",
        "watched_to": "توقفت عند %s", "page": "صفحة",
    },
    "fr": {
        "yt_install": "Installer yt-dlp (requis pour lire/télécharger)",
        "music": "Musique",
        "tracks": "titres",
        "no_tracks": "Aucune musique. Mettez des fichiers audio dans /media/hdd/music ou appuyez sur Rouge pour YouTube.",
        "shuffle": "Aléatoire",
        "repeat": "Répéter",
        "rep_off": "non",
        "rep_all": "tout",
        "rep_one": "un",
        "searching": "Recherche...",
        "no_results": "Aucun résultat",
        "yt_missing": "YouTube nécessite l'outil gratuit yt-dlp.\nLe télécharger et l'installer maintenant (environ 3 Mo) ?",
        "yt_search": "Rechercher sur YouTube",
        "yt_update": "Mettre à jour yt-dlp",
        "yt_installing": "Installation de yt-dlp...",
        "yt_installed": "yt-dlp prêt (version %s)",
        "yt_fail": "Erreur YouTube : %s",
        "yt_nostream": "Le flux n'a pas démarré. Réessayez ou choisissez Télécharger.",
        "yt_results": "Résultats YouTube",
        "yt_play": "Lire (streaming)",
        "yt_download": "Télécharger dans le dossier musique",
        "yt_connecting": "Connexion...",
        "yt_downloading": "Téléchargement : %s",
        "yt_done": "Enregistré : %s",
        "cont": "En cours",
        "watched": "Vu",
        "mark_watched": "Marquer vu / non vu",
        "none_cont": "Rien en cours",
        "del_item": "Supprimer la sélection du disque...",
        "del_movie_q": "Supprimer ce film du disque ?\n\n%s\n\nLe fichier et ses sous-titres seront effacés. Action irréversible.",
        "del_series_q": "Supprimer toute la série du disque ?\n\n%s\n%d épisodes seront effacés. Action irréversible.",
        "del_done": "Supprimé : %s",
        "del_fail": "Échec de suppression : %s",
        "del_none": "Aucune sélection",
        "player_menu": "Menu du lecteur",
        "ss_delay_plus": "Sous-titres plus tard (+0,5 s)",
        "ss_delay_minus": "Sous-titres plus tôt (-0,5 s)",
        "ss_delay_reset": "Décalage ST : réinitialiser",
        "ss_delay": "Décalage ST",
        "aspect": "Format d'image",
        "aspect_now": "Format d'image",
        "audio_tracks": "Pistes audio",
        "meta_lang": "Langue infos / affiches", "meta_auto": "Langue de l'interface",
        "no_match": "Aucun résultat TMDB pour :",
        "ss_font": "Type de police", "ss_pickfont": "Police",
        "sub_settings": "Réglages des sous-titres",
        "ss_bigger": "Police plus grande",
        "ss_smaller": "Police plus petite",
        "ss_color": "Couleur de police",
        "ss_up": "Monter",
        "ss_down": "Descendre",
        "ss_reset": "Réinitialiser",
        "ss_sample": "Exemple de sous-titre",
        "test_tmdb": "Tester la connexion TMDB",
        "no_sub_files": "Aucun fichier de sous-titres pour ce film.\nAppuyez sur Jaune pour en télécharger.", "sub_off": "Sous-titres désactivés",
        "movies": "Films", "series": "Séries", "search": "Recherche",
        "subs": "Sous-titres", "sort": "Tri", "settings": "Réglages",
        "scanning": "Analyse de la bibliothèque ...",
        "empty": "Aucun élément", "no_hdd": "Disque introuvable (/media/hdd)",
        "resume": "Reprendre", "episodes": "épisodes", "episode": "épisode",
        "audio": "Audio", "sub_menu": "Pistes de sous-titres",
        "get_subs": "Télécharger ST", "next": "Suivant",
        "playing": "Lecture", "paused": "Pause", "seeking": "Recherche",
        "az": "A-Z", "recent": "Récents", "rating": "Mieux notés",
        "year": "Année",
        "ask_resume": "Reprendre à %s ?\n(Oui = reprendre, Non = depuis le début)",
        "last_item": "Dernier élément de la liste",
        "reloaded": "Rechargé. Choisissez la piste avec le bouton vert.",
        "no_sub_key": "Pas de clé de sous-titres.\nAppuyez sur MENU et saisissez "
                      "une clé SubDL ou OpenSubtitles (gratuites).",
        "searching_subs": "Recherche des sous-titres ...",
        "downloading_subs": "Téléchargement du sous-titre ...",
        "no_subs_found": "Aucun sous-titre trouvé",
        "pick_sub": "Choisir le sous-titre (* = correspondance exacte)",
        "sub_saved": "Sous-titre enregistré :\n%s",
        "sub_fail": "Échec des sous-titres :\n%s",
        "enter_key": "Saisissez la clé de sous-titres dans MENU",
        "need_tmdb": "Saisissez votre clé TMDB dans MENU pour les affiches.",
        "language": "Langue de l'interface", "tmdb_key": "Clé TMDB (affiches)",
        "subdl_key": "Clé SubDL (sous-titres)",
        "os_key": "Clé OpenSubtitles (sous-titres)",
        "os_user": "Utilisateur OpenSubtitles (optionnel)",
        "os_pass": "Mot de passe OpenSubtitles (optionnel)",
        "sub_langs": "Langues des sous-titres (ex. fr,en)",
        "auto_posters": "Affiches automatiques", "on": "OUI", "off": "NON",
        "rescan": "Réanalyser la bibliothèque",
        "fetch_info": "Infos de l'élément sélectionné",
        "help": "Aide des touches", "enter_value": "Saisir la valeur",
        "settings_title": "Réglages - choisissez un élément",
        "net_err": "Téléchargement des affiches arrêté (réseau)",
        "theme": "Thème (couleurs)", "menu_btn": "Menu",
        "diagnostics": "Diagnostic (vérifier les clés)",
        "cfg_bad": "Le fichier de réglages n'est pas un JSON valide (copie .bak).",
        "cfg_unknown": "%d nom(s) de champ inconnu(s) dans le fichier de réglages.\n"
                       "Les noms doivent être tmdb_key, subdl_key, os_key, "
                       "os_user, os_pass - la clé va dans la valeur.\n"
                       "Voir Réglages > Diagnostic.",
        "details_none": "Pas encore de description.",
        "subs_count": "Fichiers de sous-titres : %d",
        "season": "Saison", "eps_title": "Épisodes",
        "help_text": "OK : ouvrir/lire   INFO : détails\n1 / 2 / 3 / Jaune : Films/Séries/En cours\n5 : marquer vu   0 : supprimer du disque\n"
                     "Rouge : recherche   Vert : sous-titres   Bleu : tri\n"
                     "CH+/CH- : page suivante/précédente   MENU : réglages\n"
                     "Lecteur : Rouge audio, Vert pistes ST,\n"
                     "Jaune télécharger ST, Bleu suivant",
        "watched_to": "Arrêté à %s", "page": "Page",
    },
}

# ----------------------------------------------- screen scaling + colour themes
DESIGN_W = 1280.0
_scale = [None]
_theme = ["midnight"]


def scaleFactor():
    """Skins are designed at 1280x720; scale to the real desktop width."""
    if _scale[0] is None:
        f = 1.0
        try:
            f = getDesktop(0).size().width() / DESIGN_W
        except Exception:
            pass
        if f < 0.5 or f > 4.0:
            f = 1.0
        _scale[0] = f
    return _scale[0]


# colours used by the default (midnight) design -> replaced per theme
PAL = {
    "bg": "0a0d16", "panel": "111726", "card": "151b2b", "card2": "121827",
    "field": "1b2236", "accent": "ff9f1a", "pill": "e58a00",
    "muted": "98a3bf", "muted2": "8791ad", "status": "c8d0e6",
    "summary": "dde3f2", "track": "2c3550", "rating": "ffd24a",
}
THEMES = {
    "midnight": ("Midnight", {}),
    "gold": ("Black & Gold", {
        "bg": "000000", "panel": "0b0b0b", "card": "141414", "card2": "101010",
        "field": "1c1c1c", "accent": "d4af37", "pill": "a67c00",
        "muted": "b8a468", "muted2": "9c8d5b", "status": "d9cfa3",
        "summary": "e6dfc2", "track": "3a3326", "rating": "f5d76e"}),
    "emerald": ("Emerald", {
        "bg": "07130f", "panel": "0c1f18", "card": "0f2820", "card2": "0d221b",
        "field": "143528", "accent": "2ecc71", "pill": "1e9d57",
        "muted": "86c9a6", "muted2": "6fae8e", "status": "bfe8d2",
        "summary": "d3f0e0", "track": "24493a", "rating": "f1e05a"}),
    "crimson": ("Crimson", {
        "bg": "120808", "panel": "1f0d0d", "card": "271010", "card2": "220e0e",
        "field": "341515", "accent": "e74c3c", "pill": "b83227",
        "muted": "d49a94", "muted2": "b57f79", "status": "ecc7c3",
        "summary": "f3d9d6", "track": "4a2424", "rating": "ffc857"}),
    "purple": ("Purple", {
        "bg": "100a1c", "panel": "1a1030", "card": "1f1438", "card2": "1b1131",
        "field": "2a1c4a", "accent": "b57cff", "pill": "8a4fe0",
        "muted": "b7a3e0", "muted2": "9a87c4", "status": "d6c9f0",
        "summary": "e4dcf6", "track": "3d2f66", "rating": "ffd24a"}),
    "ocean": ("Ocean", {
        "bg": "061a26", "panel": "0a2a3d", "card": "0c3248", "card2": "0a2c40",
        "field": "11425e", "accent": "1fb6d6", "pill": "1587a1",
        "muted": "8ec6d8", "muted2": "72a9bb", "status": "c3e4ef",
        "summary": "d7eef6", "track": "1d4a63", "rating": "ffd24a"}),
    "sunset": ("Sunset", {
        "bg": "150a04", "panel": "231107", "card": "2c1609", "card2": "261308",
        "field": "3b1f0d", "accent": "ff8a1f", "pill": "d96a00",
        "muted": "e0b48c", "muted2": "c49a74", "status": "f2d6bb",
        "summary": "f7e4d2", "track": "523119", "rating": "ffd24a"}),
    "rose": ("Rose", {
        "bg": "170812", "panel": "26101e", "card": "2e1426", "card2": "281120",
        "field": "3d1a31", "accent": "ff5fa8", "pill": "d63b86",
        "muted": "e3a6c6", "muted2": "c68aa9", "status": "f3cfe2",
        "summary": "f8e0ed", "track": "532645", "rating": "ffd24a"}),
    "royal": ("Royal Blue", {
        "bg": "060b1f", "panel": "0b1433", "card": "0e1a42", "card2": "0c163a",
        "field": "152558", "accent": "4d8dff", "pill": "2f68e0",
        "muted": "9db6ee", "muted2": "8099cf", "status": "c9d7f6",
        "summary": "dce6fa", "track": "233a73", "rating": "ffd24a"}),
    "graphite": ("Graphite", {
        "bg": "0d0f12", "panel": "181b20", "card": "1f2329", "card2": "1b1f24",
        "field": "2a2f37", "accent": "c9d1dc", "pill": "8d97a6",
        "muted": "a9b1bd", "muted2": "8f97a3", "status": "d5dae2",
        "summary": "e6e9ee", "track": "3a404a", "rating": "ffd24a"}),
}
THEME_ORDER = ("midnight", "gold", "emerald", "crimson", "purple", "ocean",
               "sunset", "rose", "royal", "graphite")


def setTheme(name):
    _theme[0] = name if name in THEMES else "midnight"


def setActive(actionMap, on):
    """Switch an ActionMap on/off on every image (setEnabled, else execBegin/execEnd)."""
    try:
        actionMap.setEnabled(on)
        return
    except Exception:
        pass
    try:
        actionMap.execBegin() if on else actionMap.execEnd()
    except Exception:
        pass


def themed(xml, theme=None):
    """Apply the colour theme and the screen scale to a skin string."""
    tname = theme if theme in THEMES else (_theme[0] if _theme[0] in THEMES else "midnight")
    xml = xml.replace("@BGPIX@", BGPIX).replace("@THEME@", tname)
    over = THEMES[tname][1]
    if over:
        mapping = {PAL[k].lower(): v for k, v in over.items() if k in PAL}

        def recolor(m):
            h = m.group(1).lower()
            if len(h) == 8:
                rgb = h[2:]
                return "#" + h[:2] + mapping.get(rgb, rgb)
            return "#" + mapping.get(h, h)
        xml = re.sub(r"#([0-9a-fA-F]{8}|[0-9a-fA-F]{6})\b", recolor, xml)
    f = scaleFactor()
    if abs(f - 1.0) > 0.01:
        def pair(m):
            return '%s="%d,%d"' % (m.group(1), round(int(m.group(2)) * f),
                                   round(int(m.group(3)) * f))
        xml = re.sub(r'\b(position|size)="(-?\d+),(-?\d+)"', pair, xml)
        xml = re.sub(r'font="(\w+);(\d+)"',
                     lambda m: 'font="%s;%d"' % (m.group(1),
                                                 max(8, round(int(m.group(2)) * f))),
                     xml)
        xml = re.sub(r'itemHeight="(\d+)"',
                     lambda m: 'itemHeight="%d"' % round(int(m.group(1)) * f), xml)
    return xml


_PRO = {
    "en": {"btn_style": "Colour buttons", "btn_auto": "Auto", "btn_solid": "Solid (vivid)", "btn_image": "Glass image", "btn_restart": "Restart the GUI to apply the new button style.", "o_video": "Video", "o_vcodec": "Video codec", "o_audio": "Audio", "o_acodec": "Audio codec", "o_subs": "Subtitles", "o_off": "Off", "splash": "Intro screen", "sub_auto": "Subtitles (%s) fetched automatically", "sett_general": "General", "sett_display": "Display and language", "sett_subs": "Subtitles", "sett_tmdb": "Posters and TMDB", "sett_security": "Security and backup", "sett_tools": "Tools and help", "sett_back": "<< Back to sections", "sett_sub_prefs": "Reset remembered subtitle choices", "sett_sub_reset_ok": "Remembered subtitle choices cleared",
           "jump_short": "Minute", "osd_clock": "Player clock", "osd_blur": "Blurred info panel", "pause_bd": "Picture when paused", "player_slow": "The receiver is not starting this file (25 s). Check the hard disk and the file, or try another film.", "jump_time": "Jump to minute...", "jump_q": "Go to minute (number)",
           "episode_list": "Episodes / playlist", "sleep": "Sleep timer",
           "sleep_off": "Sleep timer off", "sleep_set": "Playback will stop in %d min",
           "sleep_end": "Sleep timer: stopping playback", "min": "min",
           "pin_ask": "Enter PIN", "pin_wrong": "Wrong PIN", "pin": "Parental PIN",
           "pin_set": "Set / change PIN (empty = off)", "backup": "Backup settings",
           "restore": "Restore settings", "backup_ok": "Backup saved:\n%s",
           "restore_ok": "Settings restored. Restart the plugin.",
           "key_notice": "To show posters and descriptions, CineBox needs a free TMDB key.\nGet it at themoviedb.org (account > Settings > API), then enter it in MENU > Posters and TMDB.\nPress 9 for the full help.", "help_page": "page", "help_close": "close", "errlog": "Save error report", "errlog_ok": "Error report saved:\n%s\nSend this file when you report a problem.", "errlog_empty": "(no errors logged)", "genre_filter": "Genre filter", "genre_all": "All genres", "genre_title": "Filter by genre", "genre_none": "No genre data yet. Add a TMDB key and fetch posters first.", "genre_sync": "Reading genres %d/%d ...", "genre_active": "Genre: %s  (BACK to clear)", "res_found": "%d results for \"%s\"", "res_none": "No results for \"%s\"", "upd_check": "Check for updates", "upd_auto": "Check for updates at start", "upd_new": "A new version %s is available (installed: %s).\nDownload and install it now?", "upd_latest": "You have the latest version (%s).", "upd_fail": "Could not check for updates. Check the internet connection and that the project page is public.", "upd_dl": "Downloading the update ...", "upd_restart": "Version installed. Restart the GUI now?", "upd_err": "Update failed:\n%s", "help_full": "OPEN A TITLE\nOK: play (asks to resume if you stopped before)\nINFO or 6: details, cast, genres\n5: mark watched / unwatched\n0: delete a file\n\nTABS\n1 Movies   2 Series   3 Continue   4 Music\nYELLOW: next tab\nLEFT / RIGHT at the edge: next / previous page\nCH+ / CH-: page up / down\n\nFIND\nRED: search. It looks in movies, series and music together (title, TMDB name, artist). BACK clears it.\n7: filter by genre. The first time, genres are read from TMDB in the background.\nBLUE: change the sort order (A-Z, recent, rating, year)\n\nSUBTITLES\nGREEN or SUBT: choose or download subtitles\nIn the player: the colour keys and the menu change audio, subtitles, delay, aspect\n\nOTHER\nMENU: settings (language, theme, keys, backup, updates)\n9: this help\n\nFREE API KEYS (kept only on your receiver)\nTMDB, for posters and descriptions: themoviedb.org > account > Settings > API\nSubDL: subdl.com > account > API\nOpenSubtitles: opensubtitles.com > account > API consumers\nEnter them in MENU > Posters and TMDB, and MENU > Subtitles.\n\nNEED HELP?\nSettings > Tools and help > Save error report, then send the file.", "backup_none": "No backup file found", "rename": "Rename file",
           "rename_ok": "Renamed", "rename_fail": "Rename failed: %s",
           "about": "About CineBox", "about_text": "CineBox %s\nMovies, series and music from your disk.",
           "m_fav": "Favorites", "m_recent": "Recently played", "m_all": "All songs",
           "pl_new": "New playlist...", "pl_name": "Playlist name", "pl_add": "Add to playlist",
           "fav_btn": "Favorite \u2665", "unfav_btn": "Unfavorite", "queue": "Queue",
           "queue_added": "Added to queue (%d)", "queue_empty": "The queue is empty",
           "queue_clear": "Clear the queue", "queue_view": "Show the queue",
           "pl_added": "Added to: %s", "pl_remove": "Remove from this list",
           "pl_removed": "Removed", "pl_delete": "Delete this playlist",
           "pl_rename": "Rename this playlist", "fav_on": "Added to favorites",
           "fav_off": "Removed from favorites", "recent_clear": "Clear recently played",
           "empty_list": "This list is empty", "music_menu": "Music menu",
           "no_track": "Select a song first", "pl_exists": "A playlist with this name exists",
           "d_cast": "Cast", "d_dir": "Director", "d_play": "Play", "d_resume": "Resume",
           "d_start": "From start", "d_min": "min", "d_mark": "Mark as seen",
           "d_unmark": "Mark unseen", "d_subs": "Subtitles", "d_back": "Back",
           "d_loading": "Loading details...", "d_seasons": "seasons", "d_no_key": "Add a TMDB key to see cast and genres"},
    "ar": {"btn_style": "الأزرار الملونة", "btn_auto": "تلقائي", "btn_solid": "مصمتة (ناصعة)", "btn_image": "صورة زجاجية", "btn_restart": "أعد تشغيل الواجهة لتطبيق شكل الأزرار الجديد.", "o_video": "الفيديو", "o_vcodec": "ترميز الفيديو", "o_audio": "الصوت", "o_acodec": "ترميز الصوت", "o_subs": "الترجمة", "o_off": "معطّلة", "splash": "شاشة البداية", "sub_auto": "تم جلب الترجمة (%s) تلقائياً", "sett_general": "عام", "sett_display": "العرض واللغة", "sett_subs": "الترجمة", "sett_tmdb": "الملصقات و TMDB", "sett_security": "الأمان والنسخ الاحتياطي", "sett_tools": "أدوات ومساعدة", "sett_back": "<< العودة إلى الأقسام", "sett_sub_prefs": "مسح اختيارات الترجمة المحفوظة", "sett_sub_reset_ok": "تم مسح اختيارات الترجمة المحفوظة",
           "jump_short": "الدقيقة", "osd_clock": "ساعة المشغّل", "osd_blur": "لوحة المعلومات بخلفية ضبابية", "pause_bd": "صورة عند الإيقاف", "player_slow": "الجهاز لا يبدأ تشغيل هذا الملف (25 ثانية). افحص القرص الصلب والملف أو جرّب فيلماً آخر.", "jump_time": "اذهب إلى الدقيقة...", "jump_q": "اذهب إلى الدقيقة (رقم)",
           "episode_list": "الحلقات / قائمة التشغيل", "sleep": "مؤقت النوم",
           "sleep_off": "تم إيقاف مؤقت النوم", "sleep_set": "سيتوقف التشغيل بعد %d دقيقة",
           "sleep_end": "مؤقت النوم: إيقاف التشغيل", "min": "د",
           "pin_ask": "أدخل الرمز السري", "pin_wrong": "رمز خاطئ", "pin": "رمز قفل الأطفال",
           "pin_set": "تعيين / تغيير الرمز (فارغ = إيقاف)", "backup": "نسخ احتياطي للإعدادات",
           "restore": "استعادة الإعدادات", "backup_ok": "تم حفظ النسخة:\n%s",
           "restore_ok": "تمت الاستعادة. أعد فتح البلوجين.",
           "key_notice": "لإظهار الملصقات والوصف يحتاج CineBox إلى مفتاح TMDB مجاني.\nاحصل عليه من themoviedb.org (الحساب > Settings > API) ثم أدخله من MENU > الملصقات و TMDB.\nاضغط 9 للمساعدة الكاملة.", "help_page": "صفحة", "help_close": "إغلاق", "errlog": "حفظ تقرير الأخطاء", "errlog_ok": "تم حفظ تقرير الأخطاء:\n%s\nأرسل هذا الملف عند الإبلاغ عن مشكلة.", "errlog_empty": "(لا توجد أخطاء مسجلة)", "genre_filter": "تصفية حسب النوع", "genre_all": "كل الأنواع", "genre_title": "تصفية حسب النوع", "genre_none": "لا توجد بيانات أنواع بعد. أضف مفتاح TMDB وحمّل الملصقات أولاً.", "genre_sync": "قراءة الأنواع %d/%d ...", "genre_active": "النوع: %s  (BACK للإلغاء)", "res_found": "%d نتيجة عن \"%s\"", "res_none": "لا نتائج عن \"%s\"", "upd_check": "البحث عن تحديث", "upd_auto": "البحث عن تحديث عند التشغيل", "upd_new": "يوجد إصدار جديد %s (المثبت: %s).\nتحميله وتثبيته الآن؟", "upd_latest": "لديك أحدث إصدار (%s).", "upd_fail": "تعذر البحث عن تحديث. تحقق من الإنترنت ومن أن صفحة المشروع عامة.", "upd_dl": "جارٍ تحميل التحديث ...", "upd_restart": "تم تثبيت الإصدار. إعادة تشغيل الواجهة الآن؟", "upd_err": "فشل التحديث:\n%s", "help_full": "فتح عنوان\nOK: تشغيل (يسأل عن المتابعة إن توقفت سابقاً)\nINFO أو 6: التفاصيل والممثلون والأنواع\n5: وضع علامة مشاهَد / غير مشاهَد\n0: حذف ملف\n\nالتبويبات\n1 أفلام   2 مسلسلات   3 متابعة   4 موسيقى\nالأصفر: التبويب التالي\nيمين / يسار عند الحافة: الصفحة التالية / السابقة\nCH+ / CH-: صفحة للأعلى / للأسفل\n\nالبحث\nالأحمر: بحث في الأفلام والمسلسلات والموسيقى معاً (العنوان أو اسم TMDB أو المغني). BACK يلغيه.\n7: تصفية حسب النوع. في أول مرة تُقرأ الأنواع من TMDB في الخلفية.\nالأزرق: تغيير الترتيب (أبجدي، الأحدث، التقييم، السنة)\n\nالترجمة\nالأخضر أو SUBT: اختيار الترجمة أو تحميلها\nفي المشغّل: أزرار الألوان والقائمة تغيّر الصوت والترجمة والتأخير ونسبة العرض\n\nأخرى\nMENU: الإعدادات (اللغة والسكن والمفاتيح والنسخ الاحتياطي والتحديث)\n9: هذه المساعدة\n\nمفاتيح API مجانية (تُحفظ على جهازك فقط)\nTMDB للملصقات والوصف: themoviedb.org > الحساب > Settings > API\nSubDL: subdl.com > الحساب > API\nOpenSubtitles: opensubtitles.com > الحساب > API consumers\nأدخلها من MENU > الملصقات و TMDB، و MENU > الترجمة.\n\nتحتاج مساعدة؟\nالإعدادات > أدوات ومساعدة > حفظ تقرير الأخطاء ثم أرسل الملف.", "backup_none": "لا توجد نسخة احتياطية", "rename": "إعادة تسمية الملف",
           "rename_ok": "تمت إعادة التسمية", "rename_fail": "فشلت إعادة التسمية: %s",
           "about": "حول CineBox", "about_text": "CineBox %s\nأفلام ومسلسلات وموسيقى من القرص.",
           "m_fav": "المفضلة", "m_recent": "شُغّلت مؤخراً", "m_all": "كل الأغاني",
           "pl_new": "قائمة جديدة...", "pl_name": "اسم القائمة", "pl_add": "إضافة إلى قائمة",
           "fav_btn": "مفضلة \u2665", "unfav_btn": "إزالة من المفضلة", "queue": "الطابور",
           "queue_added": "أُضيفت إلى الطابور (%d)", "queue_empty": "الطابور فارغ",
           "queue_clear": "تفريغ الطابور", "queue_view": "عرض الطابور",
           "pl_added": "أُضيفت إلى: %s", "pl_remove": "حذف من هذه القائمة",
           "pl_removed": "تم الحذف", "pl_delete": "حذف هذه القائمة",
           "pl_rename": "إعادة تسمية القائمة", "fav_on": "أُضيفت إلى المفضلة",
           "fav_off": "أُزيلت من المفضلة", "recent_clear": "مسح المشغّلة مؤخراً",
           "empty_list": "هذه القائمة فارغة", "music_menu": "قائمة الموسيقى",
           "no_track": "اختر أغنية أولاً", "pl_exists": "توجد قائمة بهذا الاسم",
           "d_cast": "الممثلون", "d_dir": "المخرج", "d_play": "تشغيل", "d_resume": "متابعة",
           "d_start": "من البداية", "d_min": "د", "d_mark": "تمت المشاهدة",
           "d_unmark": "غير مشاهد", "d_subs": "الترجمة", "d_back": "رجوع",
           "d_loading": "جارٍ تحميل التفاصيل...", "d_seasons": "مواسم", "d_no_key": "أضف مفتاح TMDB لعرض الممثلين والتصنيف"},
    "fr": {"btn_style": "Boutons de couleur", "btn_auto": "Auto", "btn_solid": "Pleins (vifs)", "btn_image": "Image verre", "btn_restart": "Redemarrez la GUI pour appliquer le style.", "o_video": "Vidéo", "o_vcodec": "Codec vidéo", "o_audio": "Audio", "o_acodec": "Codec audio", "o_subs": "Sous-titres", "o_off": "Désactivé", "splash": "Écran d'accueil", "sub_auto": "Sous-titres (%s) récupérés automatiquement", "sett_general": "Général", "sett_display": "Affichage et langue", "sett_subs": "Sous-titres", "sett_tmdb": "Affiches et TMDB", "sett_security": "Sécurité et sauvegarde", "sett_tools": "Outils et aide", "sett_back": "<< Retour aux sections", "sett_sub_prefs": "Effacer les choix de sous-titres mémorisés", "sett_sub_reset_ok": "Choix de sous-titres effacés",
           "jump_short": "Minute", "osd_clock": "Horloge du lecteur", "osd_blur": "Panneau info flouté", "pause_bd": "Image en pause", "player_slow": "Le récepteur ne démarre pas ce fichier (25 s). Vérifiez le disque dur et le fichier, ou essayez un autre film.", "jump_time": "Aller à la minute...", "jump_q": "Aller à la minute (nombre)",
           "episode_list": "Épisodes / liste", "sleep": "Minuteur de veille",
           "sleep_off": "Minuteur désactivé", "sleep_set": "Arrêt de la lecture dans %d min",
           "sleep_end": "Minuteur : arrêt de la lecture", "min": "min",
           "pin_ask": "Entrez le code PIN", "pin_wrong": "Code incorrect", "pin": "Code parental",
           "pin_set": "Définir / changer le code (vide = off)", "backup": "Sauvegarder les réglages",
           "restore": "Restaurer les réglages", "backup_ok": "Sauvegarde enregistrée :\n%s",
           "restore_ok": "Réglages restaurés. Rouvrez le plugin.",
           "key_notice": "Pour afficher affiches et descriptions, CineBox a besoin d'une cle TMDB gratuite.\nObtenez-la sur themoviedb.org (compte > Settings > API), puis saisissez-la dans MENU > Affiches et TMDB.\nAppuyez sur 9 pour l'aide complete.", "help_page": "page", "help_close": "fermer", "errlog": "Enregistrer le rapport d'erreurs", "errlog_ok": "Rapport enregistre :\n%s\nEnvoyez ce fichier pour signaler un probleme.", "errlog_empty": "(aucune erreur)", "genre_filter": "Filtre par genre", "genre_all": "Tous les genres", "genre_title": "Filtrer par genre", "genre_none": "Pas encore de genres. Ajoutez une cle TMDB et chargez les affiches.", "genre_sync": "Lecture des genres %d/%d ...", "genre_active": "Genre : %s  (BACK pour effacer)", "res_found": "%d resultats pour \"%s\"", "res_none": "Aucun resultat pour \"%s\"", "upd_check": "Rechercher une mise a jour", "upd_auto": "Rechercher une mise a jour au demarrage", "upd_new": "Une nouvelle version %s est disponible (installee : %s).\nLa telecharger et l'installer ?", "upd_latest": "Vous avez la derniere version (%s).", "upd_fail": "Impossible de verifier les mises a jour. Verifiez la connexion et que la page du projet est publique.", "upd_dl": "Telechargement de la mise a jour ...", "upd_restart": "Version installee. Redemarrer la GUI maintenant ?", "upd_err": "Echec de la mise a jour :\n%s", "help_full": "OUVRIR UN TITRE\nOK : lire (propose de reprendre)\nINFO ou 6 : details, casting, genres\n5 : marquer vu / non vu\n0 : supprimer un fichier\n\nONGLETS\n1 Films   2 Series   3 En cours   4 Musique\nJAUNE : onglet suivant\nGAUCHE / DROITE au bord : page suivante / precedente\nCH+ / CH- : page haut / bas\n\nTROUVER\nROUGE : recherche dans les films, series et musiques ensemble. BACK l'efface.\n7 : filtrer par genre (lecture des genres sur TMDB en arriere-plan la premiere fois)\nBLEU : changer le tri (A-Z, recent, note, annee)\n\nSOUS-TITRES\nVERT ou SUBT : choisir ou telecharger des sous-titres\n\nAUTRE\nMENU : reglages (langue, theme, cles, sauvegarde, mises a jour)\n9 : cette aide\n\nCLES API GRATUITES (gardees uniquement sur votre recepteur)\nTMDB, affiches et descriptions : themoviedb.org > compte > Settings > API\nSubDL : subdl.com > compte > API\nOpenSubtitles : opensubtitles.com > compte > API consumers\nSaisissez-les dans MENU > Affiches et TMDB, et MENU > Sous-titres.\n\nBESOIN D'AIDE ?\nReglages > Outils et aide > Enregistrer le rapport d'erreurs, puis envoyez le fichier.", "backup_none": "Aucune sauvegarde trouvée", "rename": "Renommer le fichier",
           "rename_ok": "Renommé", "rename_fail": "Échec du renommage : %s",
           "about": "À propos de CineBox", "about_text": "CineBox %s\nFilms, séries et musique de votre disque.",
           "m_fav": "Favoris", "m_recent": "Écoutés récemment", "m_all": "Tous les titres",
           "pl_new": "Nouvelle liste...", "pl_name": "Nom de la liste", "pl_add": "Ajouter à une liste",
           "fav_btn": "Favori \u2665", "unfav_btn": "Retirer des favoris", "queue": "File",
           "queue_added": "Ajouté à la file (%d)", "queue_empty": "La file est vide",
           "queue_clear": "Vider la file", "queue_view": "Voir la file",
           "pl_added": "Ajouté à : %s", "pl_remove": "Retirer de cette liste",
           "pl_removed": "Retiré", "pl_delete": "Supprimer cette liste",
           "pl_rename": "Renommer cette liste", "fav_on": "Ajouté aux favoris",
           "fav_off": "Retiré des favoris", "recent_clear": "Effacer l'historique",
           "empty_list": "Cette liste est vide", "music_menu": "Menu musique",
           "no_track": "Choisissez d'abord un titre", "pl_exists": "Une liste porte déjà ce nom",
           "d_cast": "Distribution", "d_dir": "Réalisateur", "d_play": "Lire", "d_resume": "Reprendre",
           "d_start": "Depuis le début", "d_min": "min", "d_mark": "Marquer comme vu",
           "d_unmark": "Marquer non vu", "d_subs": "Sous-titres", "d_back": "Retour",
           "d_loading": "Chargement des détails...", "d_seasons": "saisons", "d_no_key": "Ajoutez une clé TMDB pour la distribution"},
}
for _c in TR:
    TR[_c].update(_PRO.get(_c, _PRO["en"]))

_lang = ["en"]


def tr(key):
    return TR.get(_lang[0], TR["en"]).get(key) or TR["en"].get(key, key)


def setLang(code):
    _lang[0] = code if code in TR else "en"


def tmdbLang(code=None):
    """Language for posters/titles/overviews. Default Arabic ('auto' = the
    interface language)."""
    code = code or "ar"
    if code == "auto":
        code = _lang[0]
    return {"ar": "ar", "fr": "fr-FR"}.get(code, "en-US")


# --------------------------------------------------------------- constants
MOVIE_DIRS = ["/media/hdd/movie", "/media/hdd"]
EXTENSIONS = (".mp4", ".mkv", ".avi", ".ts", ".mov", ".m2ts",
              ".mpg", ".mpeg", ".wmv", ".flv")
IMG_EXT = (".jpg", ".jpeg", ".png")
SUB_EXT = (".srt", ".ass", ".ssa", ".sub")
SKIP_DIRS = ("lost+found", "timeshift", "trashcan")
SERIES_DIRS = ("series", "tv", "tvshows", "tv shows", "shows", "مسلسلات")

CFG_FILE = "/etc/enigma2/cinebox.json"
RESUME_FILE = "/media/hdd/.cinebox_resume.json"
LEN_FILE = "/media/hdd/.cinebox_lengths.json"
DELAY_FILE = "/media/hdd/.cinebox_subdelay.json"
WATCHED_FILE = "/media/hdd/.cinebox_watched.json"
UA = "CineBox v%s" % VERSION


# --- one-time migration from the old internal name (moviehdd) -----------------
LEGACY_FILES = (
    ("/etc/enigma2/moviehdd.json", "/etc/enigma2/cinebox.json"),
    ("/etc/enigma2/moviehdd.conf", "/etc/enigma2/cinebox.conf"),
    ("/media/hdd/.moviehdd_resume.json", "/media/hdd/.cinebox_resume.json"),
    ("/media/hdd/.moviehdd_lengths.json", "/media/hdd/.cinebox_lengths.json"),
    ("/media/hdd/.moviehdd_subdelay.json", "/media/hdd/.cinebox_subdelay.json"),
    ("/media/hdd/.moviehdd_watched.json", "/media/hdd/.cinebox_watched.json"),
    ("/media/hdd/.moviehdd_music.json", "/media/hdd/.cinebox_music.json"),
    ("/media/hdd/.moviehdd_subpref.json", "/media/hdd/.cinebox_subpref.json"),
)
LEGACY_DIRS = (("/media/hdd/.moviehdd", "/media/hdd/.cinebox"),)


def migrateLegacy():
    """Copy the user's old settings and data to the new file names (once).
    Old files are left in place as a backup; nothing is ever overwritten."""
    for old, new in LEGACY_FILES:
        try:
            if os.path.isfile(old) and not os.path.exists(new):
                import shutil
                shutil.copy2(old, new)
                logError_text("migrate: copied %s -> %s" % (old, new))
        except Exception:
            logError()
    for old, new in LEGACY_DIRS:
        try:
            if os.path.isdir(old) and not os.path.exists(new):
                os.rename(old, new)
                logError_text("migrate: moved %s -> %s" % (old, new))
        except Exception:
            logError()


migrateLegacy()

DEFAULT_CFG = {
    "tmdb_key": "", "subdl_key": "", "os_key": "", "os_user": "",
    "os_pass": "", "sub_langs": "ar,en", "lang": "en", "sort": "az",
    "auto_posters": "1", "theme": "midnight",
    "sub_size": "34", "sub_color": "ffffff", "sub_bottom": "700",
    "sub_font": "Regular", "meta_lang": "ar", "pin": "", "splash": "1", "btn_style": "auto", "auto_update": "1",
    "osd_clock": "24", "osd_blur": "1", "pause_backdrop": "0",
}
TEXT_FIELDS = ("tmdb_key", "subdl_key", "os_key", "os_user", "os_pass",
               "sub_langs", "sub_size", "sub_color", "sub_bottom", "sub_font")
SECRET_FIELDS = ("os_pass",)
SORTS = ("az", "recent", "rating", "year")

LANG_NAMES = {
    "arabic": "ar", "english": "en", "french": "fr", "spanish": "es",
    "turkish": "tr", "german": "de", "italian": "it", "persian": "fa",
    "farsi": "fa", "portuguese": "pt", "russian": "ru", "kurdish": "ku",
}

EP_RE = re.compile(r"(?i)(?<![a-z0-9])s(\d{1,2})[ ._-]*e(\d{1,3})(?![0-9])")
EP2_RE = re.compile(r"(?<![0-9])(\d{1,2})x(\d{2,3})(?![0-9])")
YEAR_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")


# ------------------------------------------------------------ general utils
def loadJson(path):
    try:
        # utf-8-sig: files saved by Windows editors start with a BOM
        with open(path, "r", encoding="utf-8-sig") as f:
            d = json.load(f)
        if isinstance(d, dict):
            return d
    except Exception:
        pass
    return {}


def saveJson(path, data, private=False):
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        if private:
            try:
                os.chmod(tmp, 0o600)
            except Exception:
                pass
        os.replace(tmp, path)
    except Exception:
        pass


CONF_FILE = "/etc/enigma2/cinebox.conf"   # optional: simple key=value lines


def cfgState():
    """('missing' | 'ok' | 'invalid', message) for the JSON settings file."""
    if not os.path.exists(CFG_FILE):
        return "missing", ""
    try:
        with open(CFG_FILE, "r", encoding="utf-8-sig") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            return "invalid", "not a JSON object"
        return "ok", ""
    except Exception as e:
        return "invalid", str(e)


def parseConf(path):
    """key=value lines (comments with #). Easy to write with echo / by hand."""
    out = {}
    try:
        with open(path, "r", encoding="utf-8-sig", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    except Exception:
        pass
    return out


def _clean(v):
    return str(v).strip().strip("\"'").strip()


def loadCfg():
    cfg = dict(DEFAULT_CFG)
    cfg.update(loadJson(CFG_FILE))
    conf = parseConf(CONF_FILE)
    for k, v in conf.items():          # the .conf file only fills empty fields
        if k in DEFAULT_CFG and v and not str(cfg.get(k, "")).strip():
            cfg[k] = v
    for k in TEXT_FIELDS:
        cfg[k] = _clean(cfg.get(k, ""))
    return cfg


def saveCfg(cfg):
    if cfgState()[0] == "invalid":     # never destroy a hand-edited file
        try:
            import shutil
            shutil.copyfile(CFG_FILE, CFG_FILE + ".bak")
        except Exception:
            pass
    saveJson(CFG_FILE, cfg, private=True)


def updateCfg(**kv):
    """Re-read the file, change only the given keys, save. Never writes back a
    stale in-memory copy, so keys added from telnet/FTP are not lost."""
    cfg = loadCfg()
    cfg.update(kv)
    saveCfg(cfg)
    return cfg


def unknownFields():
    """Field names that are not settings - typically a key pasted as a name."""
    return [k for k in loadJson(CFG_FILE) if k not in DEFAULT_CFG]


def diagnosticsText():
    st, msg = cfgState()
    lines = ["File: %s" % CFG_FILE,
             "State: %s%s" % (st, (" - " + msg) if msg else "")]
    if os.path.exists(CONF_FILE):
        lines.append("Also reading: %s" % CONF_FILE)
    cfg = loadCfg()
    for k in ("tmdb_key", "subdl_key", "os_key", "os_user", "os_pass"):
        v = cfg.get(k, "")
        if not v:
            shown = "EMPTY"
        elif k in SECRET_FIELDS:
            shown = "set (%d chars)" % len(v)
        else:
            shown = "set (%d chars: %s...%s)" % (len(v), v[:2], v[-2:])
        lines.append("%s: %s" % (k, shown))
    for k in unknownFields():
        lines.append("UNKNOWN FIELD NAME: %s... (%d chars)" % (k[:3], len(k)))
    if unknownFields():
        lines.append("-> names must be exactly: tmdb_key, subdl_key, os_key,"
                     " os_user, os_pass (the key goes in the VALUE)")
    lines.append("Sub languages: %s" % cfg.get("sub_langs"))
    lines.append("HDD: %s" % (baseDir() or "not found"))
    return "\n".join(lines)


def setResume(path, sec):
    d = loadJson(RESUME_FILE)
    if sec is None:
        d.pop(path, None)
    else:
        d[path] = int(sec)
    saveJson(RESUME_FILE, d)


MUSIC_FILE = "/media/hdd/.cinebox_music.json"
RECENT_MAX = 50


def loadMusic():
    d = loadJson(MUSIC_FILE)
    if not isinstance(d.get("fav"), list):
        d["fav"] = []
    if not isinstance(d.get("recent"), list):
        d["recent"] = []
    if not isinstance(d.get("lists"), dict):
        d["lists"] = {}
    return d


def trackKey(t):
    return t.get("path") or ("yt:" + str(t.get("vid", "")))


def slimTrack(t):
    out = {"title": t.get("title", ""), "artist": t.get("artist", "")}
    if t.get("vid"):
        out["vid"] = t["vid"]
    else:
        out["path"] = t.get("path", "")
    return out


def musicIsFav(t):
    k = trackKey(t)
    return any(trackKey(x) == k for x in loadMusic()["fav"])


def musicToggleFav(t):
    """Returns True when the track is a favourite afterwards."""
    d = loadMusic()
    k = trackKey(t)
    keep = [x for x in d["fav"] if trackKey(x) != k]
    on = len(keep) == len(d["fav"])
    if on:
        keep.append(slimTrack(t))
    d["fav"] = keep
    saveJson(MUSIC_FILE, d)
    return on


def musicPushRecent(t):
    d = loadMusic()
    k = trackKey(t)
    d["recent"] = [slimTrack(t)] + [x for x in d["recent"] if trackKey(x) != k]
    d["recent"] = d["recent"][:RECENT_MAX]
    saveJson(MUSIC_FILE, d)


def musicClearRecent():
    d = loadMusic()
    d["recent"] = []
    saveJson(MUSIC_FILE, d)


def musicNewList(name):
    name = (name or "").strip()[:40]
    if not name:
        raise ValueError("empty")
    d = loadMusic()
    if name in d["lists"]:
        raise ValueError("exists")
    d["lists"][name] = []
    saveJson(MUSIC_FILE, d)
    return name


def musicAddToList(name, t):
    d = loadMusic()
    lst = d["lists"].setdefault(name, [])
    if not any(trackKey(x) == trackKey(t) for x in lst):
        lst.append(slimTrack(t))
    saveJson(MUSIC_FILE, d)


def musicRemoveFrom(kind, name, t):
    d = loadMusic()
    k = trackKey(t)
    if kind == "list":
        d["lists"][name] = [x for x in d["lists"].get(name, []) if trackKey(x) != k]
    elif kind in ("fav", "recent"):
        d[kind] = [x for x in d[kind] if trackKey(x) != k]
    saveJson(MUSIC_FILE, d)


def musicDeleteList(name):
    d = loadMusic()
    d["lists"].pop(name, None)
    saveJson(MUSIC_FILE, d)


def musicRenameList(old, new):
    new = (new or "").strip()[:40]
    d = loadMusic()
    if not new or old not in d["lists"]:
        raise ValueError("bad name")
    if new != old and new in d["lists"]:
        raise ValueError("exists")
    d["lists"] = {(new if k == old else k): v for k, v in d["lists"].items()}
    saveJson(MUSIC_FILE, d)


def setLength(path, length):
    try:
        length = int(length)
        d = loadJson(LEN_FILE)
        if length > 0 and abs(int(d.get(path, 0)) - length) > 5:
            d[path] = length
            saveJson(LEN_FILE, d)
    except Exception:
        pass


def progressOf(item, resume, lengths, watched):
    """(fraction 0..1, kind) for the bar under a poster; kind is None, "part"
    or "done"."""
    if item["kind"] == "music":
        return 0.0, None
    if isWatched(item, watched or {}):
        return 1.0, "done"
    if item["kind"] == "movie":
        pos = resume.get(item["path"])
        ln = (lengths or {}).get(item["path"])
        if pos and ln:
            try:
                return max(0.03, min(0.97, float(pos) / float(ln))), "part"
            except (ValueError, ZeroDivisionError):
                pass
    return 0.0, None


def setWatched(paths, flag):
    d = loadJson(WATCHED_FILE)
    for pth in paths:
        if flag:
            d[pth] = int(time.time())
        else:
            d.pop(pth, None)
    saveJson(WATCHED_FILE, d)


def fmtTime(sec):
    sec = max(0, int(sec))
    return "%d:%02d:%02d" % (sec // 3600, (sec % 3600) // 60, sec % 60)


BACKUP_FILE = "/media/hdd/CineBox_backup.json"
PRE_UPDATE_BACKUP = "/media/hdd/CineBox_backup_before_update.json"


ERROR_LOG = "/tmp/cinebox_error.log"


def redactSecrets(text):
    """Remove API keys, tokens and passwords from text that will be shared."""
    text = re.sub(r"(?i)((?:api_?key|key|token|pass(?:word)?|pwd)=)[^&\s\"']+", r"\1***", text)
    text = re.sub(r"\b[0-9a-fA-F]{32}\b", "***", text)
    return text


def makeErrorReport(path=None):
    """Write a shareable report (version, system, safe settings, recent errors)."""
    if path is None:
        base = "/media/hdd" if os.path.isdir("/media/hdd") else "/tmp"
        path = os.path.join(base, "CineBox_error_report.txt")
    lines = ["CineBox error report", "Version: %s" % VERSION, "Time: %s" % time.strftime("%Y-%m-%d %H:%M:%S"),
             "Python: %s" % sys.version.split()[0]]
    for f in ("/etc/image-version", "/etc/issue"):
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                lines.append("%s: %s" % (f, " | ".join(x.strip() for x in fh.read().splitlines() if x.strip())[:300]))
            break
        except Exception:
            pass
    try:
        c = loadCfg()
        safe = ("lang", "theme", "sort", "meta_lang", "splash", "btn_style", "auto_posters", "sub_langs")
        lines.append("Settings: " + ", ".join("%s=%s" % (k, c.get(k)) for k in safe))
        lines.append("Keys set: tmdb=%s subdl=%s opensubtitles=%s" % (
            bool(c.get("tmdb_key")), bool(c.get("subdl_key")), bool(c.get("os_key"))))
    except Exception:
        pass
    lines.append("")
    lines.append("---- recent errors ----")
    try:
        with open(ERROR_LOG, encoding="utf-8", errors="replace") as fh:
            log = fh.read().splitlines()[-300:]
        lines.extend(log if log else [tr("errlog_empty")])
    except Exception:
        lines.append(tr("errlog_empty"))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(redactSecrets("\n".join(lines)) + "\n")
    return path


def makeBackup(path=BACKUP_FILE):
    data = {"cfg": loadCfg(), "resume": loadJson(RESUME_FILE),
            "watched": loadJson(WATCHED_FILE), "subdelay": loadJson(DELAY_FILE),
            "lengths": loadJson(LEN_FILE), "music": loadJson(MUSIC_FILE),
            "subpref": loadJson(SUBPREF_FILE)}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    return path


def restoreBackup(path=BACKUP_FILE):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data.get("cfg"), dict):
        saveCfg(dict(DEFAULT_CFG, **data["cfg"]))
    for key, fn in (("resume", RESUME_FILE), ("watched", WATCHED_FILE),
                    ("subdelay", DELAY_FILE), ("lengths", LEN_FILE),
                    ("music", MUSIC_FILE), ("subpref", SUBPREF_FILE)):
        if isinstance(data.get(key), dict):
            saveJson(fn, data[key])
    return True


def safeFileName(name):
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", name or "").strip(" .")
    return name[:120]


def renameMediaFile(path, newBase):
    """Rename a media file and its sidecars (subtitles, cuts, poster...)."""
    newBase = safeFileName(newBase)
    if not newBase:
        raise ValueError("empty name")
    d, fn = os.path.split(path)
    stem, ext = os.path.splitext(fn)
    if os.path.exists(os.path.join(d, newBase + ext)):
        raise ValueError("exists")
    moved = []
    for f in os.listdir(d):
        if f == fn or f.startswith(fn + "."):
            tail = f[len(stem):]
        elif f.startswith(stem + ".") and f != fn:
            tail = f[len(stem):]
        else:
            continue
        os.rename(os.path.join(d, f), os.path.join(d, newBase + tail))
        moved.append(f)
    for fname in (RESUME_FILE, DELAY_FILE, WATCHED_FILE, LEN_FILE):
        try:
            dd = loadJson(fname)
            if path in dd:
                dd[os.path.join(d, newBase + ext)] = dd.pop(path)
                saveJson(fname, dd)
        except Exception:
            pass
    return os.path.join(d, newBase + ext)


class Tmr(object):
    def __init__(self, cb):
        self.t = eTimer()
        self.conn = None
        try:
            self.t.callback.append(cb)
        except AttributeError:
            self.conn = self.t.timeout.connect(cb)

    def start(self, ms, single=False):
        self.t.start(ms, single)

    def stop(self):
        self.t.stop()


def baseDir():
    for d in MOVIE_DIRS:
        if os.path.isdir(d):
            return d
    return None


def cacheDir():
    base = "/media/hdd" if os.path.isdir("/media/hdd") else "/tmp"
    d = os.path.join(base, ".cinebox")
    try:
        os.makedirs(os.path.join(d, "posters"), exist_ok=True)
    except Exception:
        d = "/tmp/.cinebox"
        try:
            os.makedirs(os.path.join(d, "posters"), exist_ok=True)
        except Exception:
            pass
    return d


def movieTitle(path):
    name = os.path.splitext(os.path.basename(path))[0]
    try:
        with open(path + ".meta", "r", encoding="utf-8", errors="ignore") as f:
            lines = f.read().splitlines()
        if len(lines) > 1 and lines[1].strip():
            return lines[1].strip()
    except Exception:
        pass
    return name


def cleanName(n):
    orig = n
    n = re.sub(r"[\[\(].*?[\]\)]", " ", n)
    n = re.sub(r"[._]", " ", n)
    n = re.sub(r"\b(19|20)\d{2}\b.*", "", n)
    n = re.sub(r"\b\d{3,4}x\d{3,4}\b.*", "", n)
    n = re.sub(r"\b(1080p|720p|2160p|4k|bluray|brrip|webrip|web-dl|hdrip|"
               r"x264|x265|hevc|dvdrip)\b.*", "", n, flags=re.I)
    n = re.sub(r"\s+", " ", n).strip(" -")
    return n or orig


def findPoster(path, isdir=False):
    cands = []
    if isdir:
        folder = path
    else:
        b = os.path.splitext(path)[0]
        for ext in IMG_EXT:
            cands.append(b + ext)
        folder = os.path.dirname(path)
    shared = (not isdir) and os.path.normpath(folder) in \
        [os.path.normpath(d) for d in MOVIE_DIRS]
    for n in (() if shared else ("poster", "folder", "cover")):
        for ext in IMG_EXT:
            cands.append(os.path.join(folder, n + ext))
    for c in cands:
        if os.path.isfile(c):
            return c
    return None


def readSummary(path):
    b = os.path.splitext(path)[0]
    try:
        with open(b + ".txt", "r", encoding="utf-8", errors="ignore") as f:
            return f.read().strip()[:900]
    except Exception:
        pass
    try:
        with open(b + ".nfo", "r", encoding="utf-8", errors="ignore") as f:
            m = re.search(r"<plot>(.*?)</plot>", f.read(), re.S | re.I)
        if m:
            return m.group(1).strip()[:900]
    except Exception:
        pass
    return ""


def listSubs(path):
    folder = os.path.dirname(path)
    stem = os.path.splitext(os.path.basename(path))[0]
    out = []
    try:
        for n in os.listdir(folder):
            if n.startswith(stem) and n.lower().endswith(SUB_EXT):
                out.append(n)
    except OSError:
        pass
    return out


# ------------------------------------------------------------- the library
def songItems(base):
    out = []
    try:
        for t in scanMusic(musicDirs(base)):
            out.append({"kind": "music", "key": "m:" + t["path"], "title": t["title"],
                        "artist": t["artist"], "path": t["path"], "episodes": [],
                        "year": "", "mtime": 0})
    except Exception:
        logError()
    return out


def scanLibrary(base):
    """Returns (movies, series). Items are dicts."""
    movies, shows = [], {}
    for root, dnames, fnames in os.walk(base):
        dnames[:] = [d for d in dnames
                     if not d.startswith(".") and d.lower() not in SKIP_DIRS]
        rel = os.path.relpath(root, base)
        parts = [] if rel == "." else rel.split(os.sep)
        inSeriesDir = any(p.lower() in SERIES_DIRS for p in parts)
        for f in fnames:
            if f.startswith(".") or not f.lower().endswith(EXTENSIONS):
                continue
            path = os.path.join(root, f)
            stem = os.path.splitext(f)[0]
            try:
                mtime = os.path.getmtime(path)
            except OSError:
                mtime = 0
            m = EP_RE.search(stem) or EP2_RE.search(stem)
            if m or inSeriesDir:
                if m:
                    s, e = int(m.group(1)), int(m.group(2))
                    raw = stem[:m.start()]
                    name = cleanName(raw) if raw.strip(" ._-") else ""
                    ept = cleanName(stem[m.end():]) \
                        if stem[m.end():].strip(" ._-") else ""
                    if not name:
                        name = parts[-1] if parts else cleanName(stem)
                else:
                    s, e = 0, 0
                    parent = os.path.basename(root)
                    name = parent if parts and parent.lower() not in SERIES_DIRS \
                        else cleanName(stem)
                    ept = cleanName(stem)
                key = "tv:" + name.lower()
                sh = shows.get(key)
                if not sh:
                    sh = {"kind": "series", "title": name, "key": key,
                          "episodes": [], "mtime": 0, "year": ""}
                    shows[key] = sh
                label = ("S%02dE%02d" % (s, e)) if (s or e) else ""
                sh["episodes"].append({
                    "s": s, "e": e, "path": path,
                    "title": (label + "  " + ept).strip() or cleanName(stem)})
                sh["mtime"] = max(sh["mtime"], mtime)
            else:
                ym = YEAR_RE.search(stem)
                movies.append({
                    "kind": "movie", "title": cleanName(movieTitle(path)),
                    "key": path, "path": path, "mtime": mtime,
                    "year": ym.group(1) if ym else ""})
    series = list(shows.values())
    for sh in series:
        sh["episodes"].sort(key=lambda x: (x["s"], x["e"], x["title"].lower()))
    return movies, series


def fixPosterPath(p, cdir=None):
    """Poster paths are stored absolutely; after the cache folder was renamed
    (.moviehdd -> .cinebox) they pointed nowhere.  Find the file by its name."""
    if p and os.path.isfile(p):
        return p
    if not p:
        return ""
    bn = os.path.basename(p)
    cdir = cdir or cacheDir()
    new = os.path.join(cdir, "posters", bn)
    if os.path.isfile(new):
        return new
    for old in ("/media/hdd/.moviehdd", "/tmp/.moviehdd"):
        cand = os.path.join(old, "posters", bn)
        if os.path.isfile(cand):
            try:
                import shutil
                shutil.copy2(cand, new)
                return new
            except Exception:
                return cand
    return ""


def repairPosterPaths(meta, cdir):
    """Point every stored poster path at the file that really exists. True if changed."""
    changed = False
    for m in meta.values():
        try:
            p = m.get("poster")
            if p and not os.path.isfile(p):
                q = fixPosterPath(p, cdir)
                if q:
                    m["poster"] = q
                    changed = True
        except Exception:
            pass
    return changed


def itemPoster(item, meta):
    m = meta.get(item["key"]) or {}
    p = fixPosterPath(m.get("poster"))
    if p:
        return p
    if item["kind"] == "music":
        g = gridCoverPath(cacheDir(), item["path"])
        return g if os.path.isfile(g) and os.path.getsize(g) > 0 else None
    if item["kind"] == "movie":
        return findPoster(item["path"])
    if item["episodes"]:
        return findPoster(os.path.dirname(item["episodes"][0]["path"]), True)
    return None


def itemSummary(item, meta):
    if item["kind"] == "music":
        return item["path"]
    m = meta.get(item["key"]) or {}
    if m.get("overview"):
        return m["overview"]
    if item["kind"] == "movie":
        return readSummary(item["path"])
    return ""


def isWatched(item, watched):
    if item["kind"] == "movie":
        return item["path"] in watched
    return bool(item["episodes"]) and all(e["path"] in watched for e in item["episodes"])


def itemSubText(item, meta, resume, watched=None):
    watched = watched or {}
    if item["kind"] == "music":
        return item.get("artist", "")
    if item["kind"] == "movie":
        pos = resume.get(item["path"])
        if pos:
            return "%s %s" % (tr("resume"), fmtTime(pos))
        if isWatched(item, watched):
            return "\u2713 " + tr("watched")
        m = meta.get(item["key"]) or {}
        return str(m.get("year") or item.get("year") or "")
    n = len(item["episodes"])
    txt = "%d %s" % (n, tr("episodes") if n != 1 else tr("episode"))
    return ("\u2713 " + txt) if isWatched(item, watched) else txt


# ------------------------------------------------ genres, search, updates
GENRES = {
    28: ("Action", "أكشن", "Action"), 12: ("Adventure", "مغامرة", "Aventure"),
    16: ("Animation", "رسوم متحركة", "Animation"), 35: ("Comedy", "كوميديا", "Comédie"),
    80: ("Crime", "جريمة", "Crime"), 99: ("Documentary", "وثائقي", "Documentaire"),
    18: ("Drama", "دراما", "Drame"), 10751: ("Family", "عائلي", "Famille"),
    14: ("Fantasy", "فانتازيا", "Fantastique"), 36: ("History", "تاريخ", "Histoire"),
    27: ("Horror", "رعب", "Horreur"), 10402: ("Music", "موسيقى", "Musique"),
    9648: ("Mystery", "غموض", "Mystère"), 10749: ("Romance", "رومانسي", "Romance"),
    878: ("Science Fiction", "خيال علمي", "Science-fiction"),
    10770: ("TV Movie", "فيلم تلفزيوني", "Téléfilm"), 53: ("Thriller", "إثارة", "Thriller"),
    10752: ("War", "حرب", "Guerre"), 37: ("Western", "غربي", "Western"),
    10759: ("Action & Adventure", "أكشن ومغامرة", "Action et aventure"),
    10762: ("Kids", "أطفال", "Enfants"), 10763: ("News", "أخبار", "Actualités"),
    10764: ("Reality", "واقعي", "Réalité"),
    10765: ("Sci-Fi & Fantasy", "خيال علمي وفانتازيا", "SF et fantastique"),
    10766: ("Soap", "دراما يومية", "Feuilleton"), 10767: ("Talk", "حواري", "Talk-show"),
    10768: ("War & Politics", "حرب وسياسة", "Guerre et politique"),
}


def genreName(gid):
    names = GENRES.get(gid)
    if not names:
        return str(gid)
    i = {"en": 0, "ar": 1, "fr": 2}.get(_lang[0], 0)
    return names[i]


def itemGenres(it, meta):
    return list((meta.get(it["key"]) or {}).get("genre_ids") or [])


def matchQuery(it, q, meta):
    """Title (file name or TMDB name) or artist contains the text."""
    q = q.lower()
    m = meta.get(it["key"]) or {}
    return (q in it["title"].lower() or q in str(m.get("name") or "").lower()
            or q in str(it.get("artist") or "").lower())


def genreCounts(items, meta):
    """{genre id: number of titles} for movies and series."""
    out = {}
    for it in items:
        if it.get("kind") not in ("movie", "series"):
            continue
        for g in itemGenres(it, meta):
            out[g] = out.get(g, 0) + 1
    return out


def tmdbGenreIds(key, kind, mid):
    """Genre ids of one title (worker thread)."""
    ep = "tv" if kind == "series" else "movie"
    d = json.loads(httpGet("https://api.themoviedb.org/3/%s/%s?api_key=%s&language=en-US"
                           % (ep, mid, key), timeout=15).decode("utf-8"))
    return [g.get("id") for g in d.get("genres", []) if g.get("id")]


UPDATE_BASE = "https://raw.githubusercontent.com/aboumaryam76/CineBox/main"
UPDATE_EVERY = 0             # automatic check at every start (the request is a 100-byte text file)
SKIP_FOR = 6 * 3600          # after answering "No", do not ask again about that version for 6 hours


def versionKey(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v)))


def parseLatest(text):
    """releases/latest.txt: line 1 = package file name, line 2 (optional) = sha256."""
    lines = [l.strip() for l in str(text).splitlines() if l.strip()]
    if not lines:
        return None
    m = re.match(r"^enigma2-plugin-extensions-cinebox_([0-9][0-9.]*)_all\.ipk$", lines[0])
    if not m:
        return None
    sha = lines[1].lower() if len(lines) > 1 and re.match(r"^[0-9a-fA-F]{64}$", lines[1]) else ""
    return {"name": lines[0], "version": m.group(1), "sha256": sha}


def fetchLatest(base=None):
    raw = httpGet((base or UPDATE_BASE) + "/releases/latest.txt?t=%d" % int(time.time()),
                  headers={"Cache-Control": "no-cache"}, timeout=12, lax=True)
    info = parseLatest(raw.decode("utf-8", "replace"))
    if not info:
        raise ValueError("bad latest.txt")
    return info


def updateAvailable(info):
    return versionKey(info["version"]) > versionKey(VERSION)


def downloadUpdate(info, base=None, dest="/tmp"):
    data = httpGet((base or UPDATE_BASE) + "/releases/" + info["name"], timeout=180, lax=True)
    if not data.startswith(b"!<arch>"):
        raise ValueError("not a package")
    if info.get("sha256") and hashlib.sha256(data).hexdigest() != info["sha256"]:
        raise ValueError("checksum mismatch")
    path = os.path.join(dest, info["name"])
    with open(path, "wb") as f:
        f.write(data)
    return path


def installPackage(path):
    import subprocess
    r = subprocess.run(["opkg", "install", "--force-reinstall", path],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True, timeout=300)
    return r.returncode, (r.stdout or "")[-400:]


def sortItems(items, mode, meta):
    def year(it):
        m = meta.get(it["key"]) or {}
        try:
            return int(m.get("year") or it.get("year") or 0)
        except ValueError:
            return 0

    def rating(it):
        try:
            return float((meta.get(it["key"]) or {}).get("rating") or 0)
        except ValueError:
            return 0.0
    if mode == "recent":
        return sorted(items, key=lambda i: -i.get("mtime", 0))
    if mode == "rating":
        return sorted(items, key=lambda i: (-rating(i), i["title"].lower()))
    if mode == "year":
        return sorted(items, key=lambda i: (-year(i), i["title"].lower()))
    return sorted(items, key=lambda i: i["title"].lower())


# ------------------------------------------------------------------ network
def httpGet(url, headers=None, data=None, timeout=20, lax=False):
    from urllib.request import Request, urlopen
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    req = Request(url, data=data, headers=h)
    try:
        return urlopen(req, timeout=timeout).read()
    except Exception as e:
        if not lax or ("SSL" not in str(e) and "CERTIFICATE" not in str(e).upper()):
            raise
        import ssl                       # old boxes lack current root certificates
        ctx = ssl._create_unverified_context()
        return urlopen(req, timeout=timeout, context=ctx).read()


def translateText(text, target):
    """English -> target language through Google's public translate endpoint.
    Returns None when it cannot be done (the caller keeps the English text)."""
    from urllib.parse import quote
    try:
        out = []
        parts = re.findall(r"[^.!?]+[.!?]*\s*", text)
        chunk = ""
        chunks = []
        for sentence in parts:
            if len(chunk) + len(sentence) > 800 and chunk:
                chunks.append(chunk)
                chunk = ""
            chunk += sentence
        if chunk:
            chunks.append(chunk)
        for c in chunks:
            raw = httpGet("https://translate.googleapis.com/translate_a/single?client=gtx"
                          "&sl=en&tl=%s&dt=t&q=%s" % (target, quote(c)),
                          headers={"User-Agent": WEB_UA}, timeout=15, lax=True)
            data = json.loads(raw.decode("utf-8"))
            out.append("".join(seg[0] for seg in data[0] if seg and seg[0]))
        res = "".join(out).strip()
        return res or None
    except Exception:
        return None


def tmdbItem(key, item, lang, cdir):
    """Runs in a worker thread. Returns a meta dict (never raises for 'not
    found'; raises on network errors so the caller can stop the queue)."""
    from urllib.parse import quote
    series = item["kind"] == "series"
    ep = "search/tv" if series else "search/movie"
    q = item["title"]
    year = item.get("year") or ""
    datekey = "first_air_date" if series else "release_date"

    def search(lg, with_year):
        url = ("https://api.themoviedb.org/3/%s?api_key=%s&language=%s&query=%s"
               % (ep, key, lg, quote(q)))
        if with_year and year:
            url += "&year=" + year if not series else "&first_air_date_year=" + year
        d = json.loads(httpGet(url, timeout=15).decode("utf-8"))
        res = d.get("results") or []
        if year and res:                    # prefer the right year
            for r in res:
                y = (r.get(datekey) or "")[:4]
                if y.isdigit() and abs(int(y) - int(year)) <= 1:
                    return r
        return res[0] if res else None

    found = None
    for with_year in ((True, False) if year else (False,)):
        found = search(lang, with_year) or search("en-US", with_year)
        if found:
            break
    if not found:
        return {"miss": True, "lang": lang, "ts": int(time.time())}
    if not found.get("overview") and lang != "en-US":   # fill from English
        try:
            en = search("en-US", False)
            if en and en.get("id") == found.get("id") and en.get("overview"):
                found["overview"] = translateText(en["overview"], lang[:2]) or en["overview"]
        except Exception:
            pass
    date = found.get("first_air_date" if series else "release_date") or ""
    out = {
        "rating": round(float(found.get("vote_average") or 0), 1),
        "year": date[:4],
        "overview": found.get("overview") or "",
        "name": found.get("name" if series else "title") or "",
        "id": found.get("id") or 0,
        "genre_ids": [g for g in (found.get("genre_ids") or []) if g],
        "poster": "",
        "ovv": 2,
        "lang": lang,
        "ts": int(time.time()),
    }
    pp = found.get("poster_path")
    if pp:
        fn = hashlib.md5(item["key"].encode("utf-8")).hexdigest() + ".jpg"
        full = os.path.join(cdir, "posters", fn)
        img = downloadTmdbImage(pp)
        with open(full, "wb") as f:
            f.write(img)
        out["poster"] = full
    return out


def tmdbDetails(key, item, mid, lang):
    """Runtime, genres, cast, director, tagline of one title (worker thread)."""
    from urllib.parse import quote
    series = item["kind"] == "series"
    kind = "tv" if series else "movie"
    if not mid:                                         # old cache entry without an id
        ep = "search/tv" if series else "search/movie"
        d = json.loads(httpGet("https://api.themoviedb.org/3/%s?api_key=%s&language=%s&query=%s"
                               % (ep, key, lang, quote(item["title"])), timeout=15).decode("utf-8"))
        res = d.get("results") or []
        if not res:
            return {}
        mid = res[0].get("id")
    d = json.loads(httpGet("https://api.themoviedb.org/3/%s/%s?api_key=%s&language=%s"
                           "&append_to_response=credits" % (kind, mid, key, lang),
                           timeout=15).decode("utf-8"))
    cast = [c.get("name") for c in (d.get("credits") or {}).get("cast", [])[:8] if c.get("name")]
    crew = (d.get("credits") or {}).get("crew", [])
    directors = [c.get("name") for c in crew if c.get("job") == "Director"][:2]
    if series and not directors:
        directors = [c.get("name") for c in (d.get("created_by") or [])][:2]
    runtime = d.get("runtime") or ((d.get("episode_run_time") or [0])[0] if series else 0)
    return {"runtime": int(runtime or 0),
            "genres": [g.get("name") for g in d.get("genres", []) if g.get("name")][:4],
            "cast": cast, "director": ", ".join(x for x in directors if x),
            "tagline": d.get("tagline") or "",
            "seasons": int(d.get("number_of_seasons") or 0)}


def detailSummary(item, m, det, resume, watched, nsubs):
    """Plain strings for the detail screen (pure function, easy to test)."""
    m, det = m or {}, det or {}
    title = m.get("name") or item["title"]
    bits = []
    year = m.get("year") or item.get("year")
    if year:
        bits.append(str(year))
    if det.get("runtime"):
        bits.append("%d %s" % (det["runtime"], tr("d_min")))
    if det.get("seasons"):
        bits.append("%d %s" % (det["seasons"], tr("d_seasons")))
    if m.get("rating"):
        bits.append("*%.1f" % float(m["rating"]))
    if det.get("genres"):
        bits.append(", ".join(det["genres"]))
    state = []
    if item["kind"] == "movie":
        pos = resume.get(item["path"])
        if pos:
            state.append("%s %s" % (tr("resume"), fmtTime(pos)))
    else:
        state.append("%d %s" % (len(item["episodes"]), tr("episodes")))
    if isWatched(item, watched or {}):
        state.append("\u2713 " + tr("watched"))
    if nsubs:
        state.append(tr("subs_count") % nsubs)
    return {"title": title, "meta": "   |   ".join(bits),
            "tagline": det.get("tagline", ""),
            "overview": (m.get("overview") or itemSummary(item, {}) or tr("details_none"))[:800],
            "cast": ("%s: %s" % (tr("d_cast"), ", ".join(det["cast"]))) if det.get("cast") else "",
            "director": ("%s: %s" % (tr("d_dir"), det["director"])) if det.get("director") else "",
            "state": "   |   ".join(state)}


def downloadTmdbImage(pp, sizes=("w342", "w500", "w185")):
    """Poster bytes: tries several sizes and both TMDB image hosts."""
    last = "no source"
    for host in ("https://image.tmdb.org/t/p/", "https://www.themoviedb.org/t/p/"):
        for size in sizes:
            try:
                img = httpGet(host + size + pp, timeout=20, lax=True)
                if img[:2] == b"\xff\xd8" or img[:8] == b"\x89PNG\r\n\x1a\n":
                    return img
                last = "not an image"
            except Exception as e:
                last = str(e)
    raise IOError("poster download failed: %s" % last)


# ---------------------------------------------------------------- subtitles
def movieHash(path):
    try:
        bs = 65536
        size = os.path.getsize(path)
        if size < bs * 2:
            return None
        h = size
        with open(path, "rb") as f:
            for _ in range(bs // 8):
                h = (h + struct.unpack("<Q", f.read(8))[0]) & 0xFFFFFFFFFFFFFFFF
            f.seek(max(0, size - bs))
            for _ in range(bs // 8):
                h = (h + struct.unpack("<Q", f.read(8))[0]) & 0xFFFFFFFFFFFFFFFF
        return "%016x" % h
    except Exception:
        return None


def parseLangs(cfg):
    langs = [x.strip().lower() for x in str(cfg.get("sub_langs", "ar,en")).split(",")]
    langs = [x for x in langs if x]
    return langs or ["ar", "en"]


def langCode(v):
    v = (v or "").strip().lower()
    if v in LANG_NAMES:
        return LANG_NAMES[v]
    return v[:2] if v else "xx"


def osSearch(cfg, title, path, langs):
    from urllib.parse import urlencode
    base = "https://api.opensubtitles.com/api/v1/subtitles"
    hdr = {"Api-Key": cfg["os_key"], "Accept": "application/json"}
    queries = []
    mh = movieHash(path)
    if mh:
        queries.append((True, {"moviehash": mh, "languages": ",".join(langs)}))
    queries.append((False, {"query": cleanName(title),
                            "languages": ",".join(langs)}))
    out, errs, seen = [], [], set()
    for byHash, params in queries:
        url = base + "?" + urlencode(sorted(params.items()))
        try:
            d = json.loads(httpGet(url, hdr).decode("utf-8"))
        except Exception as e:
            errs.append("OpenSubtitles: %s" % e)
            continue
        for item in d.get("data", []):
            at = item.get("attributes", {})
            files = at.get("files") or []
            if not files:
                continue
            fid = files[0].get("file_id")
            if fid is None or fid in seen:
                continue
            seen.add(fid)
            lang = langCode(at.get("language"))
            out.append({
                "src": "os", "file_id": fid, "lang": lang, "hash": byHash,
                "score": int(at.get("download_count") or 0),
                "label": "%s[OS] %s  %s" % (
                    "* " if byHash else "", lang,
                    (at.get("release") or files[0].get("file_name") or "")[:60]),
            })
    return out, errs


def subdlSearch(cfg, title, langs):
    from urllib.parse import urlencode
    params = {
        "api_key": cfg["subdl_key"], "film_name": cleanName(title),
        "languages": ",".join(x.upper() for x in langs),
        "type": "movie", "subs_per_page": 30,
    }
    url = "https://api.subdl.com/api/v1/subtitles?" + urlencode(params)
    out = []
    try:
        d = json.loads(httpGet(url).decode("utf-8"))
    except Exception as e:
        return out, ["SubDL: %s" % e]
    for s in d.get("subtitles") or []:
        u = s.get("url")
        if not u:
            continue
        lang = langCode(s.get("lang") or s.get("language"))
        name = s.get("release_name") or s.get("name") or ""
        out.append({"src": "subdl", "url": u, "lang": lang, "hash": False,
                    "score": 0,
                    "label": "[SubDL] %s  %s" % (lang, name[:60])})
    return out, []


def searchSubs(cfg, title, path):
    langs = parseLangs(cfg)
    cands, errs, tried = [], [], 0
    if cfg.get("os_key"):
        tried += 1
        c, e = osSearch(cfg, title, path, langs)
        cands += c
        errs += e
    if cfg.get("subdl_key"):
        tried += 1
        c, e = subdlSearch(cfg, title, langs)
        cands += c
        errs += e
    if tried == 0:
        raise ValueError("NOKEYS")
    if not cands and errs:
        raise ValueError("\n".join(errs))

    def rank(c):
        try:
            li = langs.index(c["lang"])
        except ValueError:
            li = 99
        return (0 if c["hash"] else 1, li, -c["score"])
    cands.sort(key=rank)
    return cands[:40]


def decodeText(raw, langs):
    try:
        return raw.decode("utf-8-sig")
    except Exception:
        pass
    order = ["cp1256", "cp1252"] if "ar" in langs or "fa" in langs \
        else ["cp1252", "cp1256"]
    for enc in order:
        try:
            return raw.decode(enc)
        except Exception:
            pass
    return raw.decode("latin-1", "replace")


def downloadSub(cfg, cand, path):
    ext = ".srt"
    if cand["src"] == "os":
        token = None
        if cfg.get("os_user") and cfg.get("os_pass"):
            try:
                body = json.dumps({"username": cfg["os_user"],
                                   "password": cfg["os_pass"]}).encode()
                r = httpGet("https://api.opensubtitles.com/api/v1/login",
                            {"Api-Key": cfg["os_key"],
                             "Content-Type": "application/json",
                             "Accept": "application/json"}, data=body)
                token = json.loads(r.decode("utf-8")).get("token")
            except Exception:
                token = None
        hdr = {"Api-Key": cfg["os_key"], "Content-Type": "application/json",
               "Accept": "application/json"}
        if token:
            hdr["Authorization"] = "Bearer " + token
        body = json.dumps({"file_id": cand["file_id"]}).encode()
        r = json.loads(httpGet("https://api.opensubtitles.com/api/v1/download",
                               hdr, data=body).decode("utf-8"))
        link = r.get("link")
        if not link:
            raise ValueError(r.get("message") or "no download link")
        fn = (r.get("file_name") or "").lower()
        for e in SUB_EXT:
            if fn.endswith(e):
                ext = e
        raw = httpGet(link, timeout=30)
    else:
        u = cand["url"]
        if not u.startswith("http"):
            u = "https://dl.subdl.com" + u
        raw = httpGet(u, timeout=40)
        if raw[:2] == b"PK":
            zf = zipfile.ZipFile(io.BytesIO(raw))
            names = [n for n in zf.namelist() if n.lower().endswith(SUB_EXT)]
            if not names:
                raise ValueError("archive has no subtitle file")
            names.sort(key=lambda n: (not n.lower().endswith(".srt"), n))
            ext = os.path.splitext(names[0])[1].lower()
            raw = zf.read(names[0])
    text = decodeText(raw, parseLangs(cfg))
    base = os.path.splitext(path)[0]
    target = "%s.%s%s" % (base, cand["lang"], ext)
    with open(target, "w", encoding="utf-8") as f:
        f.write(text)
    return os.path.basename(target)


def subtitleFlow(session, title, path, onDone=None):
    cfg = loadCfg()
    if not cfg.get("os_key") and not cfg.get("subdl_key"):
        session.open(MessageBox, tr("no_sub_key"), MessageBox.TYPE_INFO,
                     timeout=8)
        return
    session.open(MessageBox, tr("searching_subs"), MessageBox.TYPE_INFO,
                 timeout=2)

    def found(cands):
        if not cands:
            session.open(MessageBox, tr("no_subs_found"),
                         MessageBox.TYPE_INFO, timeout=6)
            return
        choices = [(c["label"], c) for c in cands]

        def chosen(sel):
            if not sel:
                return
            session.open(MessageBox, tr("downloading_subs"),
                         MessageBox.TYPE_INFO, timeout=2)
            d2 = threads.deferToThread(downloadSub, cfg, sel[1], path)
            d2.addCallback(saved)
            d2.addErrback(failed)

        session.openWithCallback(chosen, ChoiceBox, title=tr("pick_sub"),
                                 list=choices)

    def saved(fname):
        session.open(MessageBox, tr("sub_saved") % fname,
                     MessageBox.TYPE_INFO, timeout=4)
        if onDone:
            try:
                onDone(fname)
            except TypeError:
                onDone()

    def failed(failure):
        try:
            err = failure.getErrorMessage()
        except Exception:
            err = "?"
        if err == "NOKEYS":
            err = tr("enter_key")
        session.open(MessageBox, tr("sub_fail") % err,
                     MessageBox.TYPE_ERROR, timeout=8)

    d = threads.deferToThread(searchSubs, cfg, title, path)
    d.addCallback(found)
    d.addErrback(failed)


# -------------------------------------------------------- resume + playback
BTN_COLORS = (("red", "#ffffff"), ("green", "#ffffff"),
              ("yellow", "#ffffff"), ("blue", "#ffffff"))
SOLID_COLORS = {"red": "#e8002a", "green": "#00b83c", "yellow": "#f7c600", "blue": "#0a62ff"}


def cornerSupported():
    """True when this image can draw rounded skin widgets (cornerRadius)."""
    try:
        from enigma import eLabel
        return hasattr(eLabel, "setCornerRadius")
    except Exception:
        return False


def solidButtons():
    """Colour buttons drawn by the skin itself (always opaque, always vivid) instead
    of translucent PNG glass.  'auto' = whenever the image supports rounded widgets."""
    try:
        style = str(loadCfg().get("btn_style", "auto"))
    except Exception:
        style = "auto"
    return style == "solid"      # auto = round PNG discs (always round on every image)


BTN_SOLID = solidButtons()
BTN_W, BTN_H, BTN_GAP = 190, 34, 24      # ring icon + label, evenly spaced
BTN_X0 = int((1280 - (4 * BTN_W + 3 * BTN_GAP)) / 2)


BTN_D = 28      # small round colour button (diameter)


def btnXml(color, x, y, w=BTN_W, h=BTN_H, font=21, z=1, glassName=None, solid=None):
    """Medium round colour button (vivid disc) with its label (b_<color>) at its right.
    bp_<color> stays an invisible 1x1 so the shared widget names exist."""
    fg = dict(BTN_COLORS)[color]
    if solid is None:
        solid = BTN_SOLID
    d = BTN_D
    y0 = y + (h - d) // 2
    nm = ('name="%s"' % glassName) if glassName else ""
    if solid:
        disc = ('<widget %s position="%d,%d" size="%d,%d" backgroundColor="%s" cornerRadius="%d" zPosition="%d" />'
                if glassName else
                '<eLabel position="%d,%d" size="%d,%d" backgroundColor="%s" cornerRadius="%d" zPosition="%d" />')
        args = (x, y0, d, d, SOLID_COLORS[color], d // 2, z)
        if glassName:
            args = (nm,) + args
        disc = disc % args
    else:
        pm = os.path.join(PLUGIN_DIR, "gcirc_%s.png" % color)
        if glassName:
            disc = ('<widget %s pixmap="%s" position="%d,%d" size="%d,%d" scale="1" alphatest="blend" zPosition="%d" />'
                    % (nm, pm, x, y0, d, d, z))
        else:
            disc = ('<ePixmap pixmap="%s" position="%d,%d" size="%d,%d" scale="1" alphatest="blend" zPosition="%d" />'
                    % (pm, x, y0, d, d, z))
    return disc + ('<widget name="bp_%s" position="0,0" size="1,1" alphatest="blend" scale="1" zPosition="0" />'
            '<widget name="b_%s" position="%d,%d" size="%d,%d" font="Regular;%d" '
            'halign="left" valign="center" foregroundColor="%s" '
            'backgroundColor="#000000" transparent="1" zPosition="%d" />'
            % (color, color, x + d + 8, y, max(20, w - d - 8), h, font, fg, z + 1))


def discBtnXml(color, x, y, d=30, font=17, z=3, solid=None):
    """Glossy round colour button (bg_<color>) with its label (b_<color>) at its right.
    bp_<color> stays as an invisible 1x1 so the shared widget names exist."""
    if solid is None:
        solid = BTN_SOLID
    disc = ('<widget name="bg_%s" position="%d,%d" size="%d,%d" backgroundColor="%s" '
            'cornerRadius="%d" zPosition="%d" />'
            % (color, x, y, d, d, SOLID_COLORS[color], d // 2, z)) if solid else (
            '<widget name="bg_%s" pixmap="%s/gcirc_%s.png" position="%d,%d" size="%d,%d" '
            'scale="1" alphatest="blend" zPosition="%d" />'
            % (color, PLUGIN_DIR, color, x, y, d, d, z))
    return (disc + '<widget name="bp_%s" position="0,0" size="1,1" alphatest="blend" scale="1" zPosition="0" />'
            '<widget name="b_%s" position="%d,%d" size="%d,%d" font="Regular;%d" '
            'halign="left" valign="center" foregroundColor="#ffffff" '
            'backgroundColor="#0c1630" transparent="1" zPosition="%d" />'
            % (color, color, x + d + 10, y, 200, d, font, z + 1))


def btnRow(y, z=1, font=17):
    return "\n".join(btnXml(c, BTN_X0 + i * (BTN_W + BTN_GAP), y, z=z, font=font)
                     for i, (c, _fg) in enumerate(BTN_COLORS))


def playWithResume(session, playlist, idx, resume, callback):
    """playlist = [(title, path)]. Asks to resume when a position is saved."""
    path = playlist[idx][1]
    pos = resume.get(path, 0)
    logError_text("resume: opening %s, saved position %ss" % (os.path.basename(path), pos))

    def start(startPos):
        session.openWithCallback(callback, MHPlayer, playlist, idx, startPos)

    if pos >= 60:
        session.openWithCallback(
            lambda ans: start(pos if ans else 0), MessageBox,
            tr("ask_resume") % fmtTime(pos), MessageBox.TYPE_YESNO)
    else:
        start(0)



# ------------------------------------------------- own subtitle renderer
def _tsec(t):
    t = t.strip().replace(",", ".")
    parts = t.split(":")
    sec = 0.0
    for x in parts:
        sec = sec * 60 + float(x)
    return sec


def _cleanSub(t):
    t = re.sub(r"\{[^}]*\}", "", t)            # ASS override codes
    t = re.sub(r"<[^>]+>", "", t)                # <i> <font ...>
    t = t.replace("\\N", "\n").replace("\\n", "\n")
    return "\n".join(x.strip() for x in t.splitlines() if x.strip())


def parseSubs(text, ext=".srt"):
    """-> sorted list of (start, end, text) in seconds. SRT and basic ASS/SSA."""
    cues = []
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if ext in (".ass", ".ssa"):
        for line in text.split("\n"):
            if line.startswith("Dialogue:"):
                f = line[9:].split(",", 9)
                if len(f) == 10:
                    try:
                        cues.append((_tsec(f[1]), _tsec(f[2]), _cleanSub(f[9])))
                    except Exception:
                        pass
    else:
        for block in re.split(r"\n\s*\n", text.strip()):
            lines = block.strip().split("\n")
            for i, ln in enumerate(lines):
                if "-->" in ln:
                    try:
                        a, b = ln.split("-->")
                        cues.append((_tsec(a), _tsec(b.split()[0]),
                                     _cleanSub("\n".join(lines[i + 1:]))))
                    except Exception:
                        pass
                    break
    cues = [c for c in cues if c[2]]
    cues.sort(key=lambda c: c[0])
    return cues


def findSubFiles(path):
    stem = os.path.splitext(path)[0]
    out = []
    for e in SUB_EXT:
        if e == ".sub":
            continue
        for f in glob.glob(glob.escape(stem) + ".*" + e) + [stem + e]:
            if os.path.isfile(f) and f not in out:
                out.append(f)
    return sorted(out)


SUBPREF_FILE = "/media/hdd/.cinebox_subpref.json"


def seriesGroup(path):
    """Key shared by all episodes of one series (None for a plain movie)."""
    try:
        base = os.path.splitext(os.path.basename(path or ""))[0]
        m = EP_RE.search(base) or EP2_RE.search(base)
        if not m:
            return None
        name = re.sub(r"[^a-z0-9\u0600-\u06ff]+", " ", base[:m.start()].lower()).strip()
        return "%s|%s" % (os.path.dirname(path), name)
    except Exception:
        return None


def subLang(fname):
    """'Movie.2020.ar.srt' -> 'ar' ('' when the name carries no language)."""
    try:
        parts = os.path.basename(fname).rsplit(".", 2)
        return parts[1].lower() if len(parts) == 3 else ""
    except Exception:
        return ""


def loadPref(path):
    """Subtitle preference for this file: its series, else the global one."""
    d = loadJson(SUBPREF_FILE)
    g = seriesGroup(path)
    pref = dict(d.get("*") or {})
    pref.pop("off", None)
    pref.pop("delay", None)
    if g and isinstance(d.get(g), dict):
        pref.update(d[g])
    return pref


def savePref(path, **kw):
    try:
        d = loadJson(SUBPREF_FILE)
        g = seriesGroup(path)
        if kw.get("lang"):
            d.setdefault("*", {})["lang"] = kw["lang"]
        if g:
            d.setdefault(g, {}).update(kw)
        saveJson(SUBPREF_FILE, d)
    except Exception:
        logError()


def chooseSubFile(files, fname, pref):
    """Explicit file name > 'off' > remembered language > Arabic > first."""
    if not files:
        return None
    if fname:
        for f in files:
            if os.path.basename(f) == fname:
                return f
    if pref.get("off"):
        return None
    lang = pref.get("lang")
    if lang:
        for f in files:
            if subLang(f) == lang:
                return f
    for f in files:
        if ".ar." in f.lower():
            return f
    return files[0]


def loadSubFile(f):
    with open(f, "rb") as fh:
        raw = fh.read()
    return parseSubs(decodeText(raw, ["ar", "en"]), os.path.splitext(f)[1].lower())

# ---------------------------------------------------------------- the player
PLAY_CTX = {"fn": None}          # set by the library screen: path -> info about the title
AUDIO_LANGS = {"eng": "English", "fra": "Fran\u00e7ais", "fre": "Fran\u00e7ais",
               "ara": "\u0627\u0644\u0639\u0631\u0628\u064a\u0629", "spa": "Espa\u00f1ol",
               "deu": "Deutsch", "ger": "Deutsch", "ita": "Italiano", "tur": "T\u00fcrk\u00e7e",
               "por": "Portugu\u00eas", "rus": "\u0420\u0443\u0441\u0441\u043a\u0438\u0439"}


def playContext(path):
    try:
        fn = PLAY_CTX.get("fn")
        return (fn(path) if fn else None) or {}
    except Exception:
        return {}


def resBadge(h):
    if not h:
        return ""
    return "4K" if h >= 2000 else "1080p" if h >= 1000 else "720p" if h >= 700 \
        else "576p" if h >= 540 else "SD"


def codecBadge(vtype):
    return {0: "MPEG2", 1: "H.264", 2: "MPEG4", 3: "VC1", 4: "MPEG4", 5: "VC1",
            6: "MPEG1", 7: "H.265", 16: "AVS"}.get(vtype, "")


def fmtRuntime(sec):
    m = int(sec // 60)
    if m <= 0:
        return ""
    return "%dh %02dm" % (m // 60, m % 60) if m >= 60 else "%d min" % m


def fmtFps(fr):
    """frame rate from the service (milli-fps) -> '23.976' / '25'."""
    if not fr or fr <= 0:
        return ""
    return ("%.3f" % (fr / 1000.0)).rstrip("0").rstrip(".")


def resLabel(w, h):
    """-> ('FHD', '1080p') from the picture size (width decides: scope films are 800 high)."""
    if not w and not h:
        return "", ""
    w = w or int((h or 0) * 16 / 9)
    if w >= 3600:
        return "UHD", "2160p"
    if w >= 1800:
        return "FHD", "1080p"
    if w >= 1200:
        return "HD", "720p"
    return "SD", "576p" if (h or 0) >= 500 else "480p"


CODEC_LABELS = {0: ("MPEG2", ""), 1: ("H.264", "AVC"), 2: ("MPEG4", ""), 3: ("VC1", ""),
                4: ("MPEG4", ""), 5: ("VC1", ""), 6: ("MPEG1", ""), 7: ("H.265", "HEVC"),
                16: ("AVS", "")}
SUB_LANGS = dict(AUDIO_LANGS, ar="\u0627\u0644\u0639\u0631\u0628\u064a\u0629", en="English",
                 fr="Fran\u00e7ais", es="Espa\u00f1ol", de="Deutsch", it="Italiano")


def cut(text, n):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[:n - 1].rstrip() + "\u2026"


PILL_W, PILL_H, PILL_Y = 30, 30, 654       # round colour buttons (disc diameter)
PILL_X = (84, 384, 684, 984)


@protect
class MHPlayer(Screen, InfoBarBase, InfoBarSeek, InfoBarAudioSelection,
               InfoBarSubtitleSupport, InfoBarNotifications):
    # compact info bar, design size 1280x720 (scaled at run time)
    FOCUS = {          # name -> (x, y, w, h, ring)  ring: "c" circle / "p" pill
        "red": (PILL_X[0], PILL_Y, PILL_W, PILL_H, "c"),
        "green": (PILL_X[1], PILL_Y, PILL_W, PILL_H, "c"),
        "prev": (784, 494, 30, 30, "c"),
        "rew": (820, 494, 30, 30, "c"),
        "pause": (858, 487, 44, 44, "c"),
        "fwd": (910, 494, 30, 30, "c"),
        "next": (946, 494, 30, 30, "c"),
        "yellow": (PILL_X[2], PILL_Y, PILL_W, PILL_H, "c"),
        "blue": (PILL_X[3], PILL_Y, PILL_W, PILL_H, "c"),
    }
    FOCUS_ORDER = ("red", "green", "prev", "rew", "pause", "fwd", "next", "yellow", "blue")
    skin = """
    <screen name="MHPlayer" position="0,0" size="1280,720" flags="wfNoBorder" backgroundColor="transparent">
        <widget name="subtext" position="90,359" size="1100,116" font="Regular;34" halign="center" valign="bottom" foregroundColor="#ffffff" backgroundColor="#000000" transparent="1" shadowColor="#000000" shadowOffset="-2,-2" zPosition="10" />
        <widget name="osdbg" pixmap="@DIR@/osd6_panel.png" position="20,479" size="1240,237" alphatest="blend" scale="1" zPosition="0" />
        <widget name="poster" position="52,497" size="82,123" alphatest="off" scale="1" zPosition="2" />
        <widget name="pframe" pixmap="@DIR@/pframe_x.png" position="44,489" size="98,139" alphatest="blend" scale="1" zPosition="4" />
        <widget name="title" position="152,493" size="424,32" font="Regular;25" halign="left" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="imdb" position="586,496" size="112,26" font="Regular;16" halign="center" valign="center" foregroundColor="#101010" backgroundColor="#f5c518" zPosition="3" />
        <widget name="c_meta" position="152,527" size="600,22" font="Regular;16" halign="left" valign="center" foregroundColor="#cfd8ee" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="bx_1" pixmap="@DIR@/badge_gold.png" position="152,554" size="50,30" alphatest="blend" scale="1" zPosition="2" />
        <widget name="t_1" position="152,554" size="50,30" font="Regular;15" halign="center" valign="center" foregroundColor="#ffd24a" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="bx_2" pixmap="@DIR@/badge.png" position="208,554" size="78,30" alphatest="blend" scale="1" zPosition="2" />
        <widget name="t_2" position="208,554" size="78,30" font="Regular;15" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="bx_3" pixmap="@DIR@/badge.png" position="292,554" size="78,30" alphatest="blend" scale="1" zPosition="2" />
        <widget name="t_3" position="292,554" size="78,30" font="Regular;15" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="bx_4" pixmap="@DIR@/badge.png" position="376,554" size="98,30" alphatest="blend" scale="1" zPosition="2" />
        <widget name="t_4" position="376,554" size="98,30" font="Regular;15" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="bx_5" pixmap="@DIR@/badge.png" position="480,554" size="58,30" alphatest="blend" scale="1" zPosition="2" />
        <widget name="t_5" position="480,554" size="58,30" font="Regular;15" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="s_cod" position="292,585" size="78,14" font="Regular;11" halign="center" valign="center" foregroundColor="#aeb9d6" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="s_fps" position="376,585" size="98,14" font="Regular;11" halign="center" valign="center" foregroundColor="#aeb9d6" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="ic_prev" pixmap="@DIR@/ic_prev.png" position="784,494" size="30,30" alphatest="blend" scale="1" zPosition="3" />
        <widget name="ic_rew" pixmap="@DIR@/ic_rew.png" position="820,494" size="30,30" alphatest="blend" scale="1" zPosition="3" />
        <widget name="ic_pause" pixmap="@DIR@/ic_pause.png" position="858,487" size="44,44" alphatest="blend" scale="1" zPosition="3" />
        <widget name="ic_play" pixmap="@DIR@/ic_play.png" position="858,487" size="44,44" alphatest="blend" scale="1" zPosition="3" />
        <widget name="ic_fwd" pixmap="@DIR@/ic_fwd.png" position="910,494" size="30,30" alphatest="blend" scale="1" zPosition="3" />
        <widget name="ic_next" pixmap="@DIR@/ic_next.png" position="946,494" size="30,30" alphatest="blend" scale="1" zPosition="3" />
        <widget name="ic_sub" pixmap="@DIR@/ic_sub.png" position="1000,497" size="24,24" alphatest="blend" scale="1" zPosition="3" />
        <widget name="ic_vol" pixmap="@DIR@/ic_vol.png" position="1032,497" size="24,24" alphatest="blend" scale="1" zPosition="3" />
        <widget name="ic_rep" pixmap="@DIR@/ic_rep.png" position="1064,497" size="24,24" alphatest="blend" scale="1" zPosition="3" />
        <widget name="ver" position="1090,492" size="144,30" font="Regular;14" halign="right" valign="center" foregroundColor="#9fb0d8" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="pos" position="784,540" size="88,28" font="Regular;18" halign="left" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="track" position="876,552" size="262,6" backgroundColor="#33415f" zPosition="2" />
        <widget name="fill" position="876,552" size="0,6" backgroundColor="#ff9f1a" zPosition="3" />
        <widget name="knob" pixmap="@DIR@/knob.png" position="868,547" size="16,16" alphatest="blend" scale="1" zPosition="4" />
        <widget name="dur" position="1144,540" size="90,28" font="Regular;18" halign="right" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="rem" position="1110,572" size="124,18" font="Regular;13" halign="right" valign="center" foregroundColor="#9fb0d8" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="info" position="784,572" size="322,18" font="Regular;13" halign="left" valign="center" foregroundColor="#9fb0d8" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="st_1" pixmap="@DIR@/ic_vid.png" position="162,610" size="22,22" alphatest="blend" scale="1" zPosition="3" />
        <widget name="s_1" position="190,606" size="172,30" font="Regular;13" halign="left" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="st_2" pixmap="@DIR@/ic_chip.png" position="378,610" size="22,22" alphatest="blend" scale="1" zPosition="3" />
        <widget name="s_2" position="406,606" size="172,30" font="Regular;13" halign="left" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="st_3" pixmap="@DIR@/ic_note.png" position="594,610" size="22,22" alphatest="blend" scale="1" zPosition="3" />
        <widget name="s_3" position="622,606" size="172,30" font="Regular;13" halign="left" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="st_4" pixmap="@DIR@/ic_wave.png" position="810,610" size="22,22" alphatest="blend" scale="1" zPosition="3" />
        <widget name="s_4" position="838,606" size="172,30" font="Regular;13" halign="left" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="st_5" pixmap="@DIR@/ic_sub.png" position="1026,610" size="22,22" alphatest="blend" scale="1" zPosition="3" />
        <widget name="s_5" position="1054,606" size="172,30" font="Regular;13" halign="left" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" transparent="1" zPosition="3" />
        <widget name="jump" position="450,330" size="380,64" font="Regular;34" halign="center" valign="center" foregroundColor="#ffd75e" backgroundColor="#0c1630" zPosition="10" />
        <widget name="clock" position="1150,446" size="110,28" font="Regular;20" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#0c1630" zPosition="5" />
        <widget name="pbd" position="0,0" size="1280,720" zPosition="-5" scale="1" />
        <widget name="state" position="0,0" size="1,1" font="Regular;10" foregroundColor="#0c1630" backgroundColor="#0c1630" transparent="1" zPosition="0" />
        <widget name="ovv" position="0,0" size="1,1" font="Regular;10" foregroundColor="#0c1630" backgroundColor="#0c1630" transparent="1" zPosition="0" />
        <widget name="c_rate" position="0,0" size="1,1" font="Regular;10" foregroundColor="#0c1630" backgroundColor="#0c1630" transparent="1" zPosition="0" />
        <widget name="c_year" position="0,0" size="1,1" font="Regular;10" foregroundColor="#0c1630" backgroundColor="#0c1630" transparent="1" zPosition="0" />
        <widget name="c_genre" position="0,0" size="1,1" font="Regular;10" foregroundColor="#0c1630" backgroundColor="#0c1630" transparent="1" zPosition="0" />
        <widget name="c_lang" position="0,0" size="1,1" font="Regular;10" foregroundColor="#0c1630" backgroundColor="#0c1630" transparent="1" zPosition="0" />
        <widget name="c_res" position="0,0" size="1,1" font="Regular;10" foregroundColor="#0c1630" backgroundColor="#0c1630" transparent="1" zPosition="0" />
        <widget name="c_codec" position="0,0" size="1,1" font="Regular;10" foregroundColor="#0c1630" backgroundColor="#0c1630" transparent="1" zPosition="0" />
        <widget name="cb_1" position="0,0" size="1,1" alphatest="blend" scale="1" zPosition="0" />
        <widget name="cb_2" position="0,0" size="1,1" alphatest="blend" scale="1" zPosition="0" />
        <widget name="cb_3" position="0,0" size="1,1" alphatest="blend" scale="1" zPosition="0" />
        <widget name="cb_4" position="0,0" size="1,1" alphatest="blend" scale="1" zPosition="0" />
        <widget name="bd_1" position="0,0" size="1,1" alphatest="blend" scale="1" zPosition="0" />
        <widget name="bd_2" position="0,0" size="1,1" alphatest="blend" scale="1" zPosition="0" />
        <widget name="logo" position="0,0" size="1,1" alphatest="blend" scale="1" zPosition="0" />
        @BUTTONS@
        <widget name="fr_c" pixmap="@DIR@/fr_c.png" position="0,0" size="64,64" alphatest="blend" scale="1" zPosition="6" />
        <widget name="fr_p" pixmap="@DIR@/fr_p.png" position="0,0" size="192,40" alphatest="blend" scale="1" zPosition="6" />
    </screen>""".replace("@DIR@", PLUGIN_DIR).replace("@BUTTONS@", "\n".join(
        discBtnXml(c, x, PILL_Y, d=PILL_W, font=16, z=3)
        for (c, _fg), x in zip(BTN_COLORS, PILL_X)))

    OSD_WIDGETS = ("osdbg", "logo", "title", "state", "pos", "dur", "rem",
                   "poster", "pframe", "ovv", "ver", "c_res", "c_codec", "c_rate",
                   "c_year", "c_genre", "c_lang", "c_meta", "bd_1", "bd_2",
                   "cb_1", "cb_2", "cb_3", "cb_4", "imdb", "knob",
                   "bx_1", "bx_2", "bx_3", "bx_4", "bx_5", "t_1", "t_2", "t_3", "t_4", "t_5",
                   "s_cod", "s_fps", "st_1", "st_2", "st_3", "st_4", "st_5",
                   "s_1", "s_2", "s_3", "s_4", "s_5",
                   "ic_prev", "ic_next", "ic_sub", "ic_vol", "ic_rep",
                   "track", "fill", "ic_rew", "ic_pause", "ic_play", "ic_fwd",
                   "fr_c", "fr_p", "info", "bp_red", "bp_green", "bp_yellow",
                   "bp_blue", "b_red", "b_green", "b_yellow", "b_blue",
                   "bg_red", "bg_green", "bg_yellow", "bg_blue", "clock")
    BAR_W = 262

    def __init__(self, session, playlist, index, startPos=0):
        self.skin = themed(type(self).skin)
        Screen.__init__(self, session)
        InfoBarBase.__init__(self, steal_current_service=True)
        InfoBarNotifications.__init__(self)
        InfoBarSeek.__init__(self, actionmap="MediaPlayerSeekActions")
        InfoBarAudioSelection.__init__(self)
        InfoBarSubtitleSupport.__init__(self)

        self.lastservice = session.nav.getCurrentlyPlayingServiceOrGroup()
        self.playlist = playlist
        self.idx = index
        self.startPos = startPos
        self.mhPath = None
        self.mhSeeking = False
        self.mhStart = 0
        self.mhTries = 0
        self.mhLast = None
        self.osdVisible = True
        self.focusIdx = self.FOCUS_ORDER.index("pause")
        self.closing = False

        for n in self.OSD_WIDGETS:
            solidGlass = BTN_SOLID and n.startswith("bg_")       # rounded Label, not a PNG
            self[n] = Pixmap() if (not solidGlass and (n in ("logo", "osdbg", "poster", "pframe", "knob")
                                   or n.startswith(("bp_", "bg_", "ic_", "fr_", "cb_", "bd_", "bx_", "st_")))) else Label("")
        self["subtext"] = Label("")
        self["jump"] = Label("")
        self["clock"] = Label("")
        self["pbd"] = Pixmap()
        self.jumpBuf = None
        self.curPoster = None
        self.panelFor = None
        self.bdPaused = None
        self.clockMode = str(loadCfg().get("osd_clock", "24"))
        self.subCues, self.subFile, self.subLast, self.subIdx = [], None, "", 0
        self.subPreview = False
        self.subDelay = 0.0
        self.origPolicy = None
        self.ovTimer = Tmr(self.tickSub)
        self["b_red"].setText(tr("audio"))
        self["b_green"].setText(tr("sub_menu"))
        self["b_yellow"].setText(tr("get_subs"))
        self["b_blue"].setText(tr("next"))

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions", "DirectionActions",
             "InfobarActions", "InfobarSubtitleSelectionActions", "MenuActions"],
            {
                "menu": self.playerMenu,
                "subtitleSelection": self.subtitleSettings,  # SUBT key
                "ok": self.okKey,
                "cancel": self.cancelKey,
                "red": self.redKey,
                "green": self.subtitleSelection,
                "yellow": self.fetchSubs,
                "blue": self.nextMovie,
                "left": self.leftKey,
                "right": lambda: self.moveFocus(1),
                "up": self.showOSD,
                "down": self.showOSD,
                "showMovies": self.prevMovie,
            }, -1)

        # digits only matter while the minute is being typed (jumpBuf is not None)
        self["numActions"] = ActionMap(
            ["NumberActions"], {str(n): (lambda n=n: self.jumpDigit(n)) for n in range(10)}, -1)

        self.jumpTimer = Tmr(self.jumpOk)
        self.seekTimer = Tmr(self.trySeek)
        self.saveTimer = Tmr(self.savePos)
        self.updTimer = Tmr(self.updateOSD)
        self.hideTimer = Tmr(self.hideOSD)
        self.subTimer = Tmr(self.autoSub)
        self.subWant = None
        self.subTries = 0

        try:
            self.__tracker = ServiceEventTracker(
                screen=self, eventmap={iPlayableService.evEOF: self.onEOF})
        except Exception:
            self.__tracker = None

        self.onFirstExecBegin.append(self.begin)
        self.onClose.append(self.cleanup)
        self.onLayoutFinish.append(self.hideExtras)

    # --- raw remote keys: play / pause / stop / ffwd / rew / next / prev.
    # Bound at the lowest level because the image's own seek keymap context
    # does not reach this screen.
    RAW_KEYS = {207: "play", 119: "pause", 164: "playpause", 128: "stop",
                208: "ffwd", 168: "rew", 163: "next", 165: "prev",
                375: "aspect"}

    def keyHook(self, key, flag):
        try:
            a = self.RAW_KEYS.get(key)
            if not a or self.closing or self.session.current_dialog is not self:
                return 0
            if flag == 0:
                self.doKey(a)
            return 1
        except Exception:
            logError()
            return 0

    def doKey(self, a):
        if getattr(self, "jumpBuf", None) is not None:   # typing a minute
            if a in ("play", "playpause", "pause"):
                logError_text("jump: PLAY received")
                self.jumpOk()
            elif a == "stop":
                self.jumpCancel()
            return
        playing = getattr(self, "SEEK_STATE_PLAY", None)
        try:
            normal = self.seekstate == playing
        except Exception:
            normal = True
        if a == "stop":
            self.exit()
            return
        if a == "aspect":
            self.cycleAspect()
            return
        if a == "next":
            self.nextMovie()
            return
        if a == "prev":
            self.prevMovie()
            return
        try:
            if a == "play" or (a == "playpause" and (self.isPaused() or not normal)):
                if hasattr(self, "unPauseService"):
                    self.unPauseService()
                else:
                    self.setSeekState(playing)
                if not normal and hasattr(self, "setSeekState"):
                    self.setSeekState(playing)
            elif a in ("pause", "playpause"):
                self.pauseService()
            elif a == "ffwd":
                self.seekFwd()
            elif a == "rew":
                self.seekBack()
        except Exception:
            logError()
            if a in ("ffwd", "rew"):
                self.skip(60 if a == "ffwd" else -60)
        self.showOSD()
        self.updateOSD()

    def okPause(self):
        self.doKey("playpause")

    def begin(self):
        try:
            self["logo"].instance.setPixmapFromFile(LOGO)
        except Exception:
            pass
        try:
            if eActionMap:
                eActionMap.getInstance().bindAction("", -0x7FFFFFFF, self.keyHook)
        except Exception:
            logError()
        self.playItem(self.idx, self.startPos)
        self.saveTimer.start(5000, False)
        self.updTimer.start(1000, False)
        self.ovTimer.start(250, False)
        self.applySubStyle()

    def cleanup(self):
        if not self.closing:               # closed by some other path than exit()
            try:
                self.finalSave()
            except Exception:
                logError()
        self.restoreAspect()
        try:
            if eActionMap:
                eActionMap.getInstance().unbindAction("", self.keyHook)
        except Exception:
            pass
        self.seekTimer.stop()
        self.saveTimer.stop()
        self.updTimer.stop()
        self.hideTimer.stop()
        self.subTimer.stop()
        self.ovTimer.stop()

    def exit(self):
        if self.closing:
            return
        self.closing = True
        self.finalSave()
        try:
            self.session.nav.playService(self.lastservice)
        except Exception:
            pass
        self.close()

    def playItem(self, i, startPos=0):
        if i < 0 or i >= len(self.playlist):
            return
        self.idx = i
        title, path = self.playlist[i]
        self.mhPath = path
        self.mhLast = None
        ref = eServiceReference(4097, 0, path)
        ref.setName(title)
        self.session.nav.playService(ref)
        self.mhOpenAt = time.time()
        self.mhWarned = False
        logError_text("player: opening %s" % os.path.basename(path))
        self["title"].setText(cut(title, 24))
        self.fillInfo(path)
        self.beginSeek(startPos)
        self.showOSD()
        self.useBestSub(None)

    def fillInfo(self, path):
        """Poster, story and chips of the film now playing (from the library cache)."""
        c = playContext(path)
        rate = c.get("rating")
        self["c_rate"].setText(("* %.1f / 10" % float(rate)) if rate else "-")
        self["c_year"].setText(str(c.get("year") or "-"))
        self["c_genre"].setText(cut(c.get("genre") or c.get("kind") or "-", 18))
        self.hasRate = bool(rate)
        self["imdb"].setText(("TMDB %.1f" % float(rate)) if rate else "")
        if getattr(self, "osdVisible", False):
            (self["imdb"].show if rate else self["imdb"].hide)()
        self.metaParts = [c.get("kind") or "", None, str(c.get("year") or ""),
                          cut(c.get("genre") or "", 22)]
        self.runText = ""
        self.refreshMeta()
        self["ovv"].setText(cut(c.get("overview"), 190))
        self["ver"].setText("CineBox  v%s" % VERSION)
        self.lastBadges = None
        poster = c.get("poster")
        poster = poster if poster and os.path.isfile(poster) else PLACEHOLDER
        try:
            self["poster"].instance.setPixmapFromFile(poster)
        except Exception:
            pass
        self.curPoster = poster if poster != PLACEHOLDER else None
        self.bdPaused = None
        try:
            self["pbd"].hide()
        except Exception:
            pass
        self.applyPanel(self.curPoster)

    def applyPanel(self, poster):
        """Info panel: plain, or tinted with the blurred picture of the film."""
        default = os.path.join(PLUGIN_DIR, "osd6_panel.png")
        want = poster if (poster and str(loadCfg().get("osd_blur", "1")) == "1") else None
        self.panelFor = want
        try:
            if not want:
                self["osdbg"].instance.setPixmapFromFile(default)
                return
            dest = osdPanelPath(cacheDir(), want)
            if os.path.isfile(dest):
                self["osdbg"].instance.setPixmapFromFile(dest)
                return
            d = threads.deferToThread(blurPanel, want, dest)
            d.addCallback(lambda r: self.panelDone(want, r))
            d.addErrback(lambda f: None)
        except Exception:
            logError()

    def panelDone(self, want, dest):
        try:
            if dest and want == getattr(self, "panelFor", None) and not self.closing:
                self["osdbg"].instance.setPixmapFromFile(dest)
        except Exception:
            pass

    def syncBackdrop(self, paused):
        """Optional full-screen picture of the film while it is paused."""
        if paused == getattr(self, "bdPaused", None):
            return
        self.bdPaused = paused
        try:
            if not paused or not getattr(self, "curPoster", None) or str(loadCfg().get("pause_backdrop", "0")) != "1":
                self["pbd"].hide()
                return
            poster = self.curPoster
            dest = osdPanelPath(cacheDir(), poster, "_full.jpg")
            if os.path.isfile(dest):
                self["pbd"].instance.setPixmapFromFile(dest)
                self["pbd"].show()
                return

            def done(r):
                if r and getattr(self, "bdPaused", False) and poster == getattr(self, "curPoster", None) and not self.closing:
                    self["pbd"].instance.setPixmapFromFile(r)
                    self["pbd"].show()
            d = threads.deferToThread(blurFull, poster, dest)
            d.addCallback(done)
            d.addErrback(lambda f: None)
        except Exception:
            logError()

    def clockText(self):
        if getattr(self, "clockMode", "24") == "12":
            return time.strftime("%I:%M %p").lstrip("0")
        return time.strftime("%H:%M")

    def refreshMeta(self):
        parts = [getattr(self, "runText", "") if x is None else x
                 for x in getattr(self, "metaParts", [])]
        self["c_meta"].setText("  \u00b7  ".join(x for x in parts if x))

    def audioLang(self):
        try:
            svc = self.session.nav.getCurrentService()
            at = svc.audioTracks()
            cur = at.getCurrentTrack()
            lang = at.getTrackInfo(cur).getLanguage() or ""
            lang = lang.split("/")[0].strip().lower()
            return AUDIO_LANGS.get(lang, lang.upper())
        except Exception:
            return ""

    def beginSeek(self, startPos):
        self.mhStart = startPos
        self.mhTries = 0
        self.mhSent = 0
        self.mhSeeking = startPos > 0
        if self.mhSeeking:
            self.seekTimer.start(1000, False)

    def nextMovie(self):
        self.finalSave()
        if self.idx + 1 < len(self.playlist):
            self.playItem(self.idx + 1)
        else:
            self.showMsg(tr("last_item"))

    def prevMovie(self):
        self.finalSave()
        if self.idx > 0:
            self.playItem(self.idx - 1)

    def onEOF(self):
        if self.mhPath:
            setResume(self.mhPath, None)
            setWatched([self.mhPath], True)
        if self.idx + 1 < len(self.playlist):
            self.playItem(self.idx + 1)
        else:
            self.exit()

    def showMsg(self, text):
        self.session.open(MessageBox, text, MessageBox.TYPE_INFO, timeout=3)

    def getPos(self):
        try:
            service = self.session.nav.getCurrentService()
            seek = service and service.seek()
            if not seek:
                return None
            p = seek.getPlayPosition()
            ln = seek.getLength()
            if p[0] or ln[0]:
                return None
            return p[1] / 90000.0, ln[1] / 90000.0
        except Exception:
            return None

    def getPosLoose(self):
        """(position, length) in seconds.  Unlike getPos it works when the player
        cannot tell the length (length = 0) - saving must not depend on it."""
        try:
            service = self.session.nav.getCurrentService()
            seek = service and service.seek()
            if not seek:
                return None
            p = seek.getPlayPosition()
            if p[0]:
                return None
            ln = seek.getLength()
            length = 0.0 if ln[0] else ln[1] / 90000.0
            return p[1] / 90000.0, max(0.0, length)
        except Exception:
            return None

    def trySeek(self):
        """Jump to the saved position.  The player often ignores a seek sent before it
        is really playing, so the jump is repeated until the position confirms it."""
        self.mhTries += 1
        pl = self.getPosLoose()
        if pl and getattr(self, "mhSent", 0) and pl[0] >= self.mhStart - 30:
            self.mhSeeking = False
            self.seekTimer.stop()
            logError_text("resume: jumped to %ds, confirmed after %d tries" % (self.mhStart, self.mhTries))
            return
        if pl and (not getattr(self, "mhSent", 0) or self.mhTries - self.mhSent >= 3):
            try:
                service = self.session.nav.getCurrentService()
                service.seek().seekTo(int(self.mhStart * 90000))
                self.mhSent = self.mhTries
            except Exception:
                pass
        if self.mhTries > 40:
            self.mhSeeking = False
            self.seekTimer.stop()
            logError_text("resume: could not confirm the jump to %ds" % self.mhStart)

    def writePos(self, pl):
        if not self.mhPath:
            return
        pos, length = pl
        if length > 0 and (pos > length - 90 or pos >= 0.93 * length):
            setResume(self.mhPath, None)
            setWatched([self.mhPath], True)
        elif pos >= 20:
            setResume(self.mhPath, pos)
        if length > 0:
            setLength(self.mhPath, length)

    def watchStart(self, pl):
        """Tell the log (and the viewer) whether the receiver started the film in time."""
        t0 = getattr(self, "mhOpenAt", 0)
        if not t0:
            return
        took = time.time() - t0
        if pl:
            self.mhOpenAt = 0
            logError_text("player: started after %.1fs (%s)" % (took, os.path.basename(self.mhPath or "")))
        elif took > 25 and not getattr(self, "mhWarned", False):
            self.mhWarned = True
            logError_text("player: NO picture after %.0fs - the receiver or the file, not the plugin (%s)"
                          % (took, os.path.basename(self.mhPath or "")))
            self.showMsg(tr("player_slow"))

    def savePos(self):
        pl = self.getPosLoose()
        self.watchStart(pl)
        if self.mhSeeking:
            # the jump may already have worked without being confirmed yet
            if not (pl and getattr(self, "mhSent", 0) and pl[0] >= self.mhStart - 30):
                return
            self.mhSeeking = False
        if pl:
            self.mhLast = pl
            self.writePos(pl)
            self.mhTick = getattr(self, "mhTick", 0) + 1
            if self.mhTick % 12 == 1:                 # about once a minute in the log
                logError_text("resume: playing %ds of %ds (%s)" % (pl[0], pl[1], os.path.basename(self.mhPath or "")))

    def finalSave(self):
        if self.mhSeeking:
            logError_text("resume: exit while still seeking, nothing saved (%s)" % os.path.basename(self.mhPath or ""))
            return
        pl = self.getPosLoose() or self.mhLast
        if pl:
            self.writePos(pl)
            logError_text("resume: saved %ds of %ds, started at %ds (%s)"
                          % (pl[0], pl[1], self.mhStart, os.path.basename(self.mhPath or "")))
        else:
            logError_text("resume: no position available at exit (%s)" % os.path.basename(self.mhPath or ""))

    def skip(self, secs):
        self.showOSD()
        try:
            self.doSeekRelative(int(secs * 90000))
        except Exception:
            try:
                service = self.session.nav.getCurrentService()
                service.seek().seekRelative(1 if secs > 0 else -1,
                                            int(abs(secs) * 90000))
            except Exception:
                pass

    # InfoBarSeek calls these from the original InfoBarShowHide
    def lockShow(self):
        self.showOSD()

    def unlockShow(self):
        pass

    def doShow(self):
        self.showOSD()

    def doHide(self):
        self.hideOSD()

    def serviceStarted(self):
        pass

    def isPaused(self):
        try:
            return self.seekstate == self.SEEK_STATE_PAUSE
        except Exception:
            return False

    def videoStats(self):
        """(width, height, fps_milli, codec_type, progressive) of the current video."""
        try:
            info = self.session.nav.getCurrentService().info()
            return (info.getInfo(iServiceInformation.sVideoWidth),
                    info.getInfo(iServiceInformation.sVideoHeight),
                    info.getInfo(iServiceInformation.sFrameRate),
                    info.getInfo(iServiceInformation.sVideoType),
                    info.getInfo(iServiceInformation.sProgressive))
        except Exception:
            return (0, 0, 0, -1, -1)

    def videoInfo(self):
        w, h, fr, vt, prog = self.videoStats()
        parts = []
        if w and h:
            head = "%s %dx%d%s" % (CODEC_LABELS.get(vt, ("", ""))[1] or CODEC_LABELS.get(vt, ("", ""))[0],
                                   w, h, "p" if prog == 1 else "i" if prog == 0 else "")
            parts.append(head.strip())
        if fmtFps(fr):
            parts.append(fmtFps(fr) + "fps")
        if w and h:
            parts.append("%.2f" % (float(w) / h))
        ext = os.path.splitext(self.mhPath or "")[1].lstrip(".").upper()
        if ext:
            parts.append(ext)
        return ", ".join(parts)

    def audioStats(self):
        """(language name, codec) of the audio track now playing."""
        try:
            at = self.session.nav.getCurrentService().audioTracks()
            ti = at.getTrackInfo(at.getCurrentTrack())
            lang = (ti.getLanguage() or "").split("/")[0].strip().lower()
            codec = (ti.getDescription() or "").strip().upper()
            if lang in ("und", "unk", "zxx", "mis"):
                lang = ""
            return AUDIO_LANGS.get(lang, lang.upper()), codec
        except Exception:
            return "", ""

    def subState(self):
        sf = getattr(self, "subFile", None)
        if not sf:
            return tr("o_off")
        lang = subLang(sf)
        return SUB_LANGS.get(lang, lang.upper()) if lang else "ON"

    def updateBadges(self):
        w, h, fr, vt, prog = self.videoStats()
        lang, acodec = self.audioStats()
        sub = self.subState()
        now = (w, h, fr, vt, lang, acodec, sub)
        if now == getattr(self, "lastBadges", None):
            return
        self.lastBadges = now
        cls, pl = resLabel(w, h)
        vlabel, vsub = CODEC_LABELS.get(vt, ("", ""))
        self["t_1"].setText(cls)
        self["t_2"].setText(pl)
        self["t_3"].setText(vlabel)
        self["s_cod"].setText(vsub)
        self["t_4"].setText(fmtFps(fr))
        self["s_fps"].setText("FPS" if fr and fr > 0 else "")
        self["t_5"].setText(acodec)
        asp = (" (%.2f)" % (float(w) / h)) if w and h else ""
        self["s_1"].setText("%s: %s" % (tr("o_video"), ("%d\u00d7%d%s" % (w, h, asp)) if w and h else "-"))
        self["s_2"].setText("%s: %s" % (tr("o_vcodec"), (vlabel + (" (%s)" % vsub if vsub else "")) or "-"))
        self["s_3"].setText("%s: %s" % (tr("o_audio"), lang or acodec or "-"))
        self["s_4"].setText("%s: %s" % (tr("o_acodec"), acodec or "-"))
        self["s_5"].setText("%s: %s" % (tr("o_subs"), sub))
        self["c_res"].setText(pl)
        self["c_codec"].setText(vlabel)
        self["c_lang"].setText(lang or "-")
        self.lastLang = lang
        self.refreshMeta()

    def updateOSD(self):
        pl = self.getPos()
        if pl:
            pos, length = pl
            self["pos"].setText(fmtTime(pos))
            self["dur"].setText(fmtTime(length))
            self["rem"].setText("-" + fmtTime(max(0, length - pos)))
            w = 0
            if length > 0:
                w = int(self.BAR_W * min(1.0, max(0.0, pos / length)))
            resizeWidget(self["fill"], w, 6)
            moveWidget(self["knob"], 876 + w - 8, 547)
            run = fmtRuntime(length)
            if run != getattr(self, "runText", ""):
                self.runText = run
                self.refreshMeta()
        self["info"].setText(self.videoInfo())
        self.updateBadges()
        paused = self.isPaused()
        self.syncBackdrop(paused)
        if getattr(self, "clockMode", "24") in ("24", "12"):
            self["clock"].setText(self.clockText())
        if paused:
            self["state"].setText(tr("paused"))
        else:
            try:
                playing = self.seekstate == self.SEEK_STATE_PLAY
            except Exception:
                playing = True
            self["state"].setText(tr("playing") if playing else tr("seeking"))
        if self.osdVisible:
            if paused:
                self["ic_pause"].hide()
                self["ic_play"].show()
            else:
                self["ic_play"].hide()
                self["ic_pause"].show()

    # --- on-screen button focus: arrows move it, OK presses it
    def applyFocus(self):
        if not self.osdVisible:
            self["fr_c"].hide()
            self["fr_p"].hide()
            return
        name = self.FOCUS_ORDER[self.focusIdx]
        x, y, w, h, ring = self.FOCUS[name]
        pad = 4 if ring == "c" else 2
        on, off = ("fr_c", "fr_p") if ring == "c" else ("fr_p", "fr_c")
        self[off].hide()
        moveWidget(self[on], x - pad, y - pad)
        resizeWidget(self[on], w + 2 * pad, h + 2 * pad)
        self[on].show()

    def moveFocus(self, d):
        if not self.osdVisible:
            self.showOSD()
            return
        self.focusIdx = (self.focusIdx + d) % len(self.FOCUS_ORDER)
        self.applyFocus()
        self.hideTimer.start(6000, True)

    def okKey(self):
        if self.jumpBuf is not None:
            logError_text("jump: OK received")
            self.jumpOk()
        else:
            self.okPressed()

    def cancelKey(self):
        if self.jumpBuf is not None:
            self.jumpCancel()
        else:
            self.exit()

    def redKey(self):
        if self.jumpBuf is not None:
            self.jumpErase()
        else:
            self.audioSelection()

    def leftKey(self):
        if self.jumpBuf is not None:
            self.jumpErase()
        else:
            self.moveFocus(-1)

    def okPressed(self):
        if not self.osdVisible:
            self.doKey("playpause")        # OK = pause / resume
            return
        name = self.FOCUS_ORDER[self.focusIdx]
        {"red": self.audioSelection,
         "green": self.subtitleSelection,
         "prev": lambda: self.doKey("prev"),
         "rew": lambda: self.doKey("rew"),
         "pause": lambda: self.doKey("playpause"),
         "fwd": lambda: self.doKey("ffwd"),
         "next": lambda: self.doKey("next"),
         "yellow": self.fetchSubs,
         "blue": self.nextMovie}[name]()
        self.hideTimer.start(6000, True)

    def showOSD(self):
        for n in self.OSD_WIDGETS:
            self[n].show()
        if not getattr(self, "hasRate", False):
            self["imdb"].hide()
        self.clockMode = str(loadCfg().get("osd_clock", "24"))
        if self.clockMode not in ("24", "12"):
            self["clock"].hide()
        self.osdVisible = True
        self.applyFocus()
        self.applySubStyle()
        self.updateOSD()
        self.hideTimer.start(6000, True)

    def hideOSD(self):
        if self.isPaused():
            self.hideTimer.start(6000, True)
            return
        for n in self.OSD_WIDGETS:
            self[n].hide()
        self.osdVisible = False
        self.focusIdx = self.FOCUS_ORDER.index("pause")
        self.applySubStyle()

    def toggleOSD(self):
        if self.osdVisible:
            self.hideTimer.stop()
            for n in self.OSD_WIDGETS:
                self[n].hide()
            self.osdVisible = False
            self.applySubStyle()
        else:
            self.showOSD()

    def fetchSubs(self):
        if not self.mhPath:
            return
        title = self.playlist[self.idx][0]
        subtitleFlow(self.session, title, self.mhPath, self.reloadService)

    # --- subtitle overlay (works even when the image does not load sidecars)
    def useBestSub(self, fname):
        self.subCues, self.subFile, self.subLast, self.subIdx = [], None, "", 0
        path = self.mhPath or ""
        pref = loadPref(path)
        try:
            dl = loadJson(DELAY_FILE)
            if path in dl:
                self.subDelay = float(dl[path])
            else:
                self.subDelay = float(pref.get("delay", 0.0) or 0.0)
        except Exception:
            self.subDelay = 0.0
        self["subtext"].setText("")
        files = findSubFiles(path)
        if not files:
            self.autoFetchSub(pref)
            return
        pick = chooseSubFile(files, fname, pref)
        if fname and pick and os.path.basename(pick) == fname:
            savePref(path, lang=subLang(fname), off=False)
        if pick:
            self.setSubFile(pick)

    def autoFetchSub(self, pref):
        """Next episode without subtitles: silently fetch the remembered language."""
        try:
            path = self.mhPath or ""
            lang = pref.get("lang")
            if not lang or pref.get("off") or not seriesGroup(path):
                return
            tried = getattr(self, "autoTried", None)
            if tried is None:
                tried = self.autoTried = set()
            if path in tried:
                return
            tried.add(path)
            cfg = loadCfg()
            if not cfg.get("os_key") and not cfg.get("subdl_key"):
                return
            title = self.playlist[self.idx][0]

            def work():
                cfg2 = dict(cfg, sub_langs=lang)
                cands = [c for c in searchSubs(cfg2, title, path)
                         if c.get("lang") == lang]
                if not cands:
                    return None
                return downloadSub(cfg2, cands[0], path)

            def done(fn):
                if fn and (self.mhPath or "") == path:
                    self.useBestSub(fn)
                    self.showMsg(tr("sub_auto") % lang)
            d = threads.deferToThread(work)
            d.addCallback(done)
            d.addErrback(lambda f: None)
        except Exception:
            logError()

    def setSubFile(self, f):
        self.lastBadges = None
        self.subCues, self.subIdx, self.subLast = [], 0, ""
        self.subFile = f
        if f:
            try:
                self.subCues = loadSubFile(f)
            except Exception:
                logError()
        if not self.subCues:
            self["subtext"].setText("")

    def tickSub(self):
        if not self.subCues or self.subPreview:
            return
        pl = self.getPos()
        if not pl:
            return
        t = pl[0] - self.subDelay
        cues = self.subCues
        i = self.subIdx
        if i >= len(cues) or (i > 0 and cues[i][0] > t):
            lo, hi = 0, len(cues)            # user seeked: search again
            while lo < hi:
                mid = (lo + hi) // 2
                if cues[mid][0] <= t:
                    lo = mid + 1
                else:
                    hi = mid
            i = max(0, lo - 1)
        while i + 1 < len(cues) and cues[i + 1][0] <= t:
            i += 1
        self.subIdx = i
        txt = cues[i][2] if cues[i][0] <= t <= cues[i][1] + 0.2 else ""
        if txt != self.subLast:
            self.subLast = txt
            self["subtext"].setText(txt)

    SUB_COLORS = ("ffffff", "ffee00", "ffd700", "7cfc00", "00e5ff", "7aa7ff",
                  "ffa726", "ff7ad9", "ff6e6e", "c8c8c8")
    SUB_COLOR_NAMES = {"ffffff": "White", "ffee00": "Yellow", "ffd700": "Gold",
                       "7cfc00": "Green", "00e5ff": "Cyan", "7aa7ff": "Blue",
                       "ffa726": "Orange", "ff7ad9": "Pink", "ff6e6e": "Red",
                       "c8c8c8": "Gray"}
    _fonts = {}

    def fontList(self):
        """Regular + every .ttf found in the image's font folders."""
        if not self._fonts:
            found = {"Regular": None}
            for d in ("/usr/share/fonts", "/usr/lib/fonts",
                      os.path.dirname(os.path.abspath(__file__))):
                try:
                    for fn in sorted(os.listdir(d)):
                        if fn.lower().endswith((".ttf", ".otf")):
                            name = os.path.splitext(fn)[0]
                            found.setdefault(name, os.path.join(d, fn))
                except Exception:
                    pass
            MHPlayer._fonts = found
        return self._fonts

    def subStyle(self):
        c = loadCfg()

        def num(k, lo, hi, d):
            try:
                return max(lo, min(hi, int(float(c.get(k, d)))))
            except Exception:
                return d
        col = str(c.get("sub_color", "ffffff")).lstrip("#").lower()
        if col not in self.SUB_COLORS:
            col = "ffffff"
        font = str(c.get("sub_font", "Regular"))
        if font not in self.fontList():
            font = "Regular"
        return (num("sub_size", 20, 64, 34), col, num("sub_bottom", 300, 712, 700), font)

    def applySubStyle(self):
        size, col, bottom, font = self.subStyle()
        if self.osdVisible:
            bottom = min(bottom, 475)      # stay above the info bar
        w = self["subtext"]
        fam = "Regular"
        path = self.fontList().get(font)
        if path and addFont:
            try:
                addFont(path, "mh_" + font, 100, False)
                fam = "mh_" + font
            except Exception:
                fam = "Regular"
        try:
            w.instance.setFont(gFont(fam, int(round(size * scaleFactor()))))
            w.instance.setForegroundColor(gRGB(int(col, 16)))
        except Exception:
            pass
        moveWidget(w, 90, bottom - 116)

    def subtitleSettings(self):
        size, col, bottom, font = self.subStyle()
        self["subtext"].setText(tr("ss_sample"))
        self.subPreview = True
        self.applySubStyle()
        items = [("%s:  %s" % (tr("ss_font"), font), "font"),
                 ("%s:  %s" % (tr("ss_color"), self.SUB_COLOR_NAMES.get(col, col)), "color"),
                 ("%s  (%d)" % (tr("ss_bigger"), size), "big"),
                 ("%s  (%d)" % (tr("ss_smaller"), size), "small"),
                 (tr("ss_up"), "up"), (tr("ss_down"), "down"),
                 (tr("ss_delay_plus") + "   [%+.1fs]" % self.subDelay, "dplus"),
                 (tr("ss_delay_minus"), "dminus"),
                 (tr("ss_reset"), "reset")]
        self.session.openWithCallback(self.subSettingPicked, ChoiceBox,
                                      title=tr("sub_settings"), list=items)

    def subSettingPicked(self, sel):
        if not sel:
            self.subPreview = False
            self["subtext"].setText(self.subLast)
            self.applySubStyle()
            return
        size, col, bottom, font = self.subStyle()
        k = sel[1]
        if k in ("dplus", "dminus"):
            self.changeDelay(0.5 if k == "dplus" else -0.5)
            self.subtitleSettings()
            return
        if k == "font":
            self.session.openWithCallback(
                self.fontPicked, ChoiceBox, title=tr("ss_pickfont"),
                list=[(n, n) for n in self.fontList()])
            return
        if k == "big":
            size = min(64, size + 4)
        elif k == "small":
            size = max(20, size - 4)
        elif k == "color":
            self.session.openWithCallback(
                self.colorPicked, ChoiceBox, title=tr("ss_color"),
                list=[(self.SUB_COLOR_NAMES[c], c) for c in self.SUB_COLORS])
            return
        elif k == "up":
            bottom = max(300, bottom - 30)
        elif k == "down":
            bottom = min(712, bottom + 30)
        elif k == "reset":
            size, col, bottom, font = 34, "ffffff", 700, "Regular"
        updateCfg(sub_size=str(size), sub_color=col, sub_bottom=str(bottom),
                  sub_font=font)
        self.subtitleSettings()

    def colorPicked(self, sel):
        if sel:
            updateCfg(sub_color=sel[1])
        self.subtitleSettings()

    def fontPicked(self, sel):
        if sel:
            updateCfg(sub_font=sel[1])
        self.subtitleSettings()

    def changeDelay(self, step):
        self.subDelay = 0.0 if step is None else round(self.subDelay + step, 2)
        try:
            d = loadJson(DELAY_FILE)
            if self.subDelay:
                d[self.mhPath or ""] = self.subDelay
            else:
                d.pop(self.mhPath or "", None)
            saveJson(DELAY_FILE, d)
            savePref(self.mhPath or "", delay=self.subDelay)
        except Exception:
            logError()
        self.subIdx = 0
        self.showMsg("%s: %+.1fs" % (tr("ss_delay"), self.subDelay))

    def cycleAspect(self):
        """Cycle the video policy (letterbox / panscan / ...) of this image."""
        try:
            from Components.config import config
            pols = [config.av.policy_169]
            if getattr(config.av, "policy_43", None) is not None:
                pols.append(config.av.policy_43)
        except Exception:
            self.showMsg(tr("aspect") + ": n/a")
            return
        if self.origPolicy is None:
            self.origPolicy = [(x, x.value) for x in pols]
        main = pols[0]
        choices = list(main.getChoices())
        cur = choices.index(main.value) if main.value in choices else -1
        nxt = choices[(cur + 1) % len(choices)]
        for x in pols:
            try:
                if nxt in list(x.getChoices()):
                    x.value = nxt
            except Exception:
                pass
        self.showMsg("%s: %s" % (tr("aspect"), nxt))

    def restoreAspect(self):
        for x, v in (self.origPolicy or []):
            try:
                x.value = v
            except Exception:
                pass

    def playerMenu(self):
        items = [(tr("audio_tracks"), "audio"),
                 (tr("sub_menu"), "files"),
                 (tr("sub_settings"), "settings"),
                 (tr("ss_delay_plus") + "   [%+.1fs]" % self.subDelay, "dplus"),
                 (tr("ss_delay_minus"), "dminus"),
                 (tr("ss_delay_reset"), "dreset"),
                 (tr("aspect"), "aspect"),
                 (tr("jump_time"), "jump"),
                 (tr("sleep"), "sleep")]
        if len(self.playlist) > 1:
            items.insert(0, (tr("episode_list"), "episodes"))

        def picked(sel):
            if not sel:
                return
            k = sel[1]
            if k == "jump":
                self.jumpToTime()
                return
            if k == "sleep":
                self.sleepMenu()
                return
            if k == "episodes":
                self.episodeList()
                return
            if k == "audio":
                self.audioSelection()
            elif k == "files":
                self.subtitleSelection()
            elif k == "settings":
                self.subtitleSettings()
            elif k == "aspect":
                self.cycleAspect()
                return
            else:
                self.changeDelay({"dplus": 0.5, "dminus": -0.5, "dreset": None}[k])
                self.playerMenu()
        self.session.openWithCallback(picked, ChoiceBox, title=tr("player_menu"),
                                      list=items)

    def hideExtras(self):
        """Runs once the skin is built: hide the minute entry and the pause picture."""
        for n in ("jump", "pbd"):
            try:
                self[n].hide()
            except Exception:
                pass

    def jumpToTime(self):
        """Type the minute on the remote; it is shown inside the player itself."""
        self.jumpBuf = ""
        self.jumpShow()

    def jumpShow(self):
        self["jump"].setText("%s:  %s_" % (tr("jump_short"), self.jumpBuf or ""))
        self["jump"].show()

    def jumpArm(self):
        """Apply the typed minute 3 s after the last key (OK is optional)."""
        try:
            self.jumpTimer.start(3000, True)
        except Exception:
            pass

    def jumpDigit(self, n):
        if self.jumpBuf is None:
            return
        if len(self.jumpBuf) < 4:
            self.jumpBuf += str(n)
        logError_text("jump: key %s, typed '%s'" % (n, self.jumpBuf))
        self.jumpShow()
        self.jumpArm()

    def jumpErase(self):
        if self.jumpBuf is not None:
            self.jumpBuf = self.jumpBuf[:-1]
            self.jumpShow()
            self.jumpArm()

    def jumpClose(self):
        try:
            self.jumpTimer.stop()
        except Exception:
            pass
        self.jumpBuf = None
        self["jump"].hide()

    def jumpCancel(self):
        self.jumpClose()

    def jumpOk(self):
        if self.jumpBuf is None:
            return
        buf = self.jumpBuf or ""
        self.jumpClose()
        if not buf:
            return
        try:
            mins = int(buf)
            logError_text("jump: asked for minute %d" % mins)
            # same confirmed, repeated seek as the resume (a single seekTo is often ignored)
            self.beginSeek(mins * 60)
            self.showOSD()
        except Exception:
            logError()


    def episodeList(self):
        items = [((">> " if i == self.idx else "") + t, i)
                 for i, (t, _p) in enumerate(self.playlist)]

        def picked(sel):
            if sel and sel[1] != self.idx:
                self.finalSave()
                self.playItem(sel[1])
        self.session.openWithCallback(picked, ChoiceBox, title=tr("episode_list"),
                                      list=items)

    def sleepMenu(self):
        items = [("%d %s" % (m, tr("min")), m) for m in (15, 30, 45, 60, 90, 120)]
        items.append((tr("sleep_off"), 0))

        def picked(sel):
            if not sel:
                return
            if getattr(self, "sleepTmr", None):
                self.sleepTmr.stop()
            if sel[1] == 0:
                self.showMsg(tr("sleep_off"))
                return
            self.sleepTmr = Tmr(self.sleepDone)
            self.sleepTmr.start(sel[1] * 60000, True)
            self.showMsg(tr("sleep_set") % sel[1])
        self.session.openWithCallback(picked, ChoiceBox, title=tr("sleep"), list=items)

    def sleepDone(self):
        self.showMsg(tr("sleep_end"))
        self.exit()

    def subtitleSelection(self):
        files = findSubFiles(self.mhPath or "")
        if not files:
            self.showMsg(tr("no_sub_files"))
            return
        choices = [((">> " if f == self.subFile else "") + os.path.basename(f), f)
                   for f in files]
        choices.append((tr("sub_settings"), "_settings"))
        choices.append((tr("sub_off"), None))

        def chosen(sel):
            if sel and sel[1] == "_settings":
                self.subtitleSettings()
            elif sel:
                self.setSubFile(sel[1])
                if sel[1]:
                    savePref(self.mhPath or "", lang=subLang(sel[1]), off=False)
                else:
                    savePref(self.mhPath or "", off=True)

        self.session.openWithCallback(chosen, ChoiceBox, title=tr("sub_menu"),
                                      list=choices)

    def reloadService(self, fname=None):
        self.subWant = self.subLangOf(fname) or ""
        pl = self.getPos() or self.mhLast
        pos = pl[0] if pl else 0
        title, path = self.playlist[self.idx]
        ref = eServiceReference(4097, 0, path)
        ref.setName(title)
        self.session.nav.playService(ref)
        self.beginSeek(pos)
        self.useBestSub(fname)
        self.showMsg(tr("reloaded"))

    LANG3 = {"ar": ("ara", "ar"), "en": ("eng", "en"), "fr": ("fre", "fra", "fr"),
             "es": ("spa", "es"), "de": ("ger", "deu", "de"),
             "tr": ("tur", "tr"), "it": ("ita", "it")}

    def subLangOf(self, fname):
        # "Movie.2020.ar.srt" -> "ar"
        try:
            parts = os.path.basename(fname).rsplit(".", 2)
            return parts[1].lower() if len(parts) == 3 else ""
        except Exception:
            return ""

    def startAutoSub(self):
        self.subTries = 0
        self.subTimer.start(1000, False)

    def autoSub(self):
        # Turn on the freshly added subtitle track, otherwise nothing is shown
        self.subTries += 1
        if self.subTries > 12:
            self.subTimer.stop()
            return
        try:
            service = self.session.nav.getCurrentService()
            sub = service and service.subtitle()
            tracks = (sub and sub.getSubtitleList()) or []
        except Exception:
            tracks = []
        if not tracks:
            return
        self.subTimer.stop()
        want = self.LANG3.get(self.subWant, (self.subWant,)) if self.subWant else ()
        pick = None
        for t in tracks:
            lang = str(t[4] if len(t) > 4 else "").lower()
            if want and any(lang == w or lang.startswith(w) for w in want):
                pick = t
                break
        if pick is None:
            pick = tracks[-1]
        try:
            self.enableSubtitle(pick)
        except Exception:
            logError()


# ------------------------------------------------------------- poster cells
COLS, ROWS = 5, 2
PER_PAGE = COLS * ROWS
CELL_W, CELL_H = 160, 268
GAP_X, GAP_Y = 18, 12
X0, Y0 = 26, 84
POSTER_W, POSTER_H = 148, 194


def cellXY(i):
    r, c = divmod(i, COLS)
    return X0 + c * (CELL_W + GAP_X), Y0 + r * (CELL_H + GAP_Y)


BGPIX = ('<eLabel position="0,0" size="1280,720" backgroundColor="#0a0d16" zPosition="-11" />'
         '<ePixmap pixmap="%s/bg_@THEME@.jpg" position="0,0" size="1280,720" '
         'scale="1" zPosition="-10" />' % PLUGIN_DIR)


def themeName():
    return _theme[0] if _theme[0] in THEMES else "midnight"


def setPixFile(widget, kind, w, h):
    """Swap a stretched glass image for the exact-size one (current theme)."""
    f = os.path.join(PLUGIN_DIR, "%s_%s_%dx%d.png" % (kind, themeName(), w, h))
    try:
        if os.path.isfile(f):
            widget.instance.setPixmapFromFile(f)
    except Exception:
        pass


def buildMainSkin():
    s = ['<screen name="CineBoxScreen" position="0,0" size="1280,720" '
         'flags="wfNoBorder" backgroundColor="#0a0d16">',
         BGPIX,
         '<widget name="logo" position="20,10" size="52,52" alphatest="blend" scale="1" />',
         '<eLabel text="CineBox" position="84,12" size="340,46" font="Regular;32" '
         'foregroundColor="#ffffff" backgroundColor="#111726" transparent="1" />',
         '<widget name="ver" position="256,30" size="120,28" font="Regular;17" '
         'foregroundColor="#ff9f1a" backgroundColor="#111726" transparent="1" />',
         # remote-focus frame for the header items (drawn just behind them)
         '<widget name="hsel" pixmap="%s/hsel_@THEME@_110x46.png" position="0,0" size="110,46" '
         'scale="1" alphatest="blend" zPosition="1" />' % PLUGIN_DIR,
         '<widget name="pill" pixmap="%s/pill_@THEME@_104x40.png" position="392,16" size="104,40" '
         'scale="1" alphatest="blend" zPosition="1" />' % PLUGIN_DIR,
         '<widget name="tab_movies" position="392,16" size="104,40" font="Regular;20" '
         'halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#111726" '
         'transparent="1" zPosition="2" />',
         '<widget name="tab_series" position="502,16" size="104,40" font="Regular;20" '
         'halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#111726" '
         'transparent="1" zPosition="2" />',
         '<widget name="tab_cont" position="612,16" size="130,40" font="Regular;20" '
         'halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#111726" '
         'transparent="1" zPosition="2" />',
         '<widget name="tab_music" position="750,16" size="104,40" font="Regular;20" '
         'halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#111726" '
         'transparent="1" zPosition="2" />',
         '<widget name="search" position="876,16" size="140,40" font="Regular;20" valign="center" '
         'foregroundColor="#c8d0e6" backgroundColor="#111726" transparent="1" zPosition="2" />',
         '<widget name="menu" position="1026,16" size="132,40" font="Regular;20" halign="center" '
         'valign="center" foregroundColor="#c8d0e6" backgroundColor="#111726" transparent="1" zPosition="2" />',
         '<widget name="clock" position="1176,16" size="84,40" font="Regular;24" halign="right" '
         'valign="center" foregroundColor="#ffffff" backgroundColor="#111726" transparent="1" />',
         '<widget name="page" position="900,690" size="354,26" font="Regular;19" halign="right" '
         'foregroundColor="#98a3bf" backgroundColor="#0a0d16" transparent="1" />',
         '<widget name="sel" pixmap="%s/sel_@THEME@.png" position="0,0" size="%d,%d" '
         'scale="1" alphatest="blend" zPosition="1" />' % (PLUGIN_DIR, CELL_W + 6, CELL_H + 6)]
    for _n, hx, hy, hw, hh in HEAD_ITEMS:          # glass capsule behind every header item
        s.append('<ePixmap pixmap="%s/tabglass.png" position="%d,%d" size="%d,%d" scale="1" '
                 'alphatest="blend" zPosition="0" />' % (PLUGIN_DIR, hx, hy, hw, hh))
    for i in range(PER_PAGE):
        x, y = cellXY(i)
        s.append('<widget name="cb%d" pixmap="%s/card.png" position="%d,%d" size="%d,%d" '
                 'scale="1" alphatest="blend" zPosition="2" />' % (i, PLUGIN_DIR, x, y, CELL_W, CELL_H))
        s.append('<widget name="cp%d" position="%d,%d" size="%d,%d" alphatest="off" zPosition="3" />'
                 % (i, x + 6, y + 6, POSTER_W, POSTER_H))
        s.append('<widget name="cr%d" position="%d,%d" size="44,22" font="Regular;16" halign="center" '
                 'valign="center" foregroundColor="#ffd24a" backgroundColor="#0a0d16" zPosition="4" />'
                 % (i, x + 10, y + 10))
        s.append('<widget name="ct%d" position="%d,%d" size="152,40" font="Regular;15" halign="center" '
                 'valign="center" foregroundColor="#ffffff" backgroundColor="#151b2b" transparent="1" '
                 'zPosition="3" />' % (i, x + 4, y + 204))
        s.append('<widget name="cg%d" position="%d,%d" size="132,4" backgroundColor="#3c4260" zPosition="4" />'
                 % (i, x + 14, y + 245))
        s.append('<widget name="cf%d" position="%d,%d" size="132,4" backgroundColor="#ff9f1a" zPosition="5" />'
                 % (i, x + 14, y + 245))
        s.append('<widget name="cw%d" position="%d,%d" size="132,4" backgroundColor="#46c878" zPosition="5" />'
                 % (i, x + 14, y + 245))
        s.append('<widget name="cs%d" position="%d,%d" size="152,15" font="Regular;13" halign="center" '
                 'valign="center" foregroundColor="#8791ad" backgroundColor="#151b2b" transparent="1" '
                 'zPosition="3" />' % (i, x + 4, y + 247))
    px = X0 + COLS * (CELL_W + GAP_X) + 2
    pw, py, ph = 1254 - px, Y0, 2 * CELL_H + GAP_Y
    s += [
        '<widget name="ip_bg" pixmap="%s/ip_panel.png" position="%d,%d" size="%d,%d" '
        'scale="1" alphatest="blend" zPosition="1" />' % (PLUGIN_DIR, px, py, pw, ph),
        '<widget name="ip_title" position="%d,%d" size="%d,66" font="Regular;26" '
        'foregroundColor="#ffffff" backgroundColor="#151b2b" transparent="1" zPosition="2" />'
        % (px + 14, py + 12, pw - 28),
        '<widget name="ip_meta" position="%d,%d" size="%d,28" font="Regular;19" '
        'foregroundColor="#ffd24a" backgroundColor="#151b2b" transparent="1" zPosition="2" />'
        % (px + 14, py + 84, pw - 28),
        '<widget name="ip_over" position="%d,%d" size="%d,%d" font="Regular;18" '
        'valign="top" foregroundColor="#c8d0e6" backgroundColor="#151b2b" transparent="1" zPosition="2" />'
        % (px + 14, py + 122, pw - 28, ph - 134),
        btnRow(652),
        '<widget name="status" position="26,690" size="860,26" font="Regular;19" '
        'foregroundColor="#c8d0e6" backgroundColor="#0a0d16" transparent="1" />',
        '</screen>']
    return "\n".join(s)


def moveWidget(w, x, y):
    """x, y are in the 1280x720 design space; scaled to the real screen."""
    f = scaleFactor()
    try:
        w.instance.move(ePoint(int(round(x * f)), int(round(y * f))))
    except Exception:
        pass


def resizeWidget(w, ww, hh):
    f = scaleFactor()
    try:
        w.instance.resize(eSize(int(round(ww * f)), int(round(hh * f))))
    except Exception:
        pass


# header items reachable with the remote: (id, x, y, w, h) in design space
HEAD_ITEMS = (("movies", 392, 16, 104, 40), ("series", 502, 16, 104, 40),
              ("cont", 612, 16, 130, 40), ("music", 750, 16, 104, 40),
              ("search", 866, 16, 150, 40), ("menu", 1026, 16, 132, 40))
TAB_IDS = ("movies", "series", "cont", "music")


# ------------------------------------------------------------ detail screen
@protect
class DetailScreen(Screen):
    skin = """
    <screen name="MHDetailScreen" position="0,0" size="1280,720" flags="wfNoBorder" backgroundColor="#0a0d16">
        @BGPIX@
        <widget name="logo" position="20,10" size="52,52" alphatest="blend" scale="1" />
        <widget name="head" position="84,12" size="900,46" font="Regular;32" foregroundColor="#ffffff" backgroundColor="#0a0d16" transparent="1" />
        <eLabel position="52,92" size="316,468" backgroundColor="#151b2b" zPosition="-1" />
        <widget name="poster" position="60,100" size="300,452" alphatest="blend" scale="1" />
        <widget name="title" position="400,94" size="840,54" font="Regular;38" foregroundColor="#ffffff" backgroundColor="#0a0d16" transparent="1" />
        <widget name="meta" position="400,152" size="840,30" font="Regular;21" foregroundColor="#ffd24a" backgroundColor="#0a0d16" transparent="1" />
        <widget name="tagline" position="400,186" size="840,28" font="Regular;19" foregroundColor="#98a3bf" backgroundColor="#0a0d16" transparent="1" />
        <widget name="overview" position="400,224" size="840,216" font="Regular;21" foregroundColor="#dde3f2" backgroundColor="#0a0d16" transparent="1" />
        <widget name="cast" position="400,448" size="840,56" font="Regular;18" foregroundColor="#c8d0e6" backgroundColor="#0a0d16" transparent="1" />
        <widget name="director" position="400,508" size="840,28" font="Regular;18" foregroundColor="#c8d0e6" backgroundColor="#0a0d16" transparent="1" />
        <widget name="state" position="400,538" size="840,28" font="Regular;18" foregroundColor="#ff9f1a" backgroundColor="#0a0d16" transparent="1" />
        @BUTTONS@
        <widget name="status" position="26,690" size="1228,26" font="Regular;19" foregroundColor="#c8d0e6" backgroundColor="#0a0d16" transparent="1" />
    </screen>""".replace("@BUTTONS@", btnRow(652))

    def __init__(self, session, item, meta, resume, watched, cdir):
        self.skin = themed(type(self).skin)
        Screen.__init__(self, session)
        self.item, self.m = item, meta.get(item["key"]) or {}
        self.resume, self.watched, self.cdir = resume, watched, cdir
        self.poster = itemPoster(item, meta)
        self.nsubs = len(listSubs(item["path"])) if item["kind"] == "movie" else 0
        self.det = {}
        for n in ("logo", "poster"):
            self[n] = Pixmap()
        for n in ("head", "title", "meta", "tagline", "overview", "cast", "director",
                  "state", "status", "b_red", "b_green", "b_yellow", "b_blue"):
            self[n] = Label("")
        for c, _fg in BTN_COLORS:
            self["bp_" + c] = Pixmap()
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {"ok": lambda: self.close("play"), "red": lambda: self.close("play"),
             "green": lambda: self.close("subs"), "yellow": lambda: self.close("watch"),
             "blue": lambda: self.close(None), "cancel": lambda: self.close(None)}, -1)
        self.onLayoutFinish.append(self.start)

    def start(self):
        try:
            self["logo"].instance.setPixmapFromFile(LOGO)
        except Exception:
            pass
        self.showPoster()
        self["head"].setText("CineBox")
        resumeAt = self.item["kind"] == "movie" and self.resume.get(self.item["path"])
        self["b_red"].setText(tr("d_resume") if resumeAt else tr("d_play"))
        self["b_green"].setText(tr("d_subs"))
        self["b_yellow"].setText(tr("d_unmark") if isWatched(self.item, self.watched)
                                 else tr("d_mark"))
        self["b_blue"].setText(tr("d_back"))
        self.fill()
        cfg = loadCfg()
        key = (cfg.get("tmdb_key") or "").strip()
        if not key:
            self["status"].setText(tr("d_no_key"))
            return
        cache = loadJson(os.path.join(self.cdir, "details.json"))
        ck = "%s|%s" % (self.item["key"], tmdbLang(cfg.get("meta_lang")))
        if ck in cache:
            self.det = cache[ck]
            self.fill()
            return
        self["status"].setText(tr("d_loading"))
        d = threads.deferToThread(tmdbDetails, key, self.item, self.m.get("id"),
                                  tmdbLang(cfg.get("meta_lang")))
        d.addCallback(lambda det, c=ck: self.gotDetails(c, det))
        d.addErrback(lambda f: self["status"].setText(""))

    def showPoster(self):
        path = self.poster if self.poster and os.path.isfile(self.poster) else PLACEHOLDER
        try:
            self["poster"].instance.setPixmapFromFile(path)
        except Exception:
            logError()

    def gotDetails(self, ck, det):
        self["status"].setText("")
        self.det = det or {}
        if det:
            path = os.path.join(self.cdir, "details.json")
            cache = loadJson(path)
            cache[ck] = det
            saveJson(path, cache)
        self.fill()

    def fill(self):
        t = detailSummary(self.item, self.m, self.det, self.resume, self.watched, self.nsubs)
        for k in ("title", "meta", "tagline", "overview", "cast", "director", "state"):
            self[k].setText(t[k])


# ------------------------------------------------------- series (episodes)
@protect
class SeriesScreen(Screen):
    skin = """
    <screen name="MHSeriesScreen" position="0,0" size="1280,720" flags="wfNoBorder" backgroundColor="#0a0d16">
        @BGPIX@
        <widget name="logo" position="20,10" size="52,52" alphatest="blend" />
        <widget name="title" position="84,12" size="1150,46" font="Regular;32" foregroundColor="#ffffff" backgroundColor="#111726" transparent="1" />
        <eLabel position="36,96" size="700,540" backgroundColor="#121827" zPosition="-1" />
        <widget name="list" position="44,104" size="684,524" itemHeight="44" font="Regular;24" backgroundColor="#121827" foregroundColor="#ffffff" backgroundColorSelected="#ff9f1a" foregroundColorSelected="#101010" scrollbarMode="showOnDemand" />
        <widget name="poster" position="770,100" size="250,375" alphatest="off" />
        <widget name="summary" position="1040,100" size="220,520" font="Regular;18" foregroundColor="#dde3f2" backgroundColor="#0a0d16" transparent="1" />
        @BUTTONS@
        <widget name="status" position="340,654" size="900,32" font="Regular;19" foregroundColor="#c8d0e6" backgroundColor="#0a0d16" transparent="1" />
    </screen>""".replace("@BUTTONS@", btnXml("green", 60, 650))

    def __init__(self, session, item, meta, poster):
        self.skin = themed(type(self).skin)
        Screen.__init__(self, session)
        self.item = item
        self.meta = meta
        self.poster = poster
        self.resume = {}
        self.watched = {}
        self.lastIdx = 0
        self["logo"] = Pixmap()
        self["title"] = Label(item["title"])
        self["poster"] = Pixmap()
        self["summary"] = Label(itemSummary(item, meta) or tr("details_none"))
        self["list"] = MenuList([])
        self["b_green"] = Label(tr("subs"))
        self["bp_green"] = Pixmap()
        self["status"] = Label("")
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions", "DirectionActions",
             "InfobarSubtitleSelectionActions"],
            {"ok": self.ok, "cancel": self.close, "green": self.subs,
             "subtitleSelection": self.subs,
             "up": self["list"].up, "down": self["list"].down,
             "left": self["list"].pageUp, "right": self["list"].pageDown},
            -1)
        self.picload = ePicLoad()
        self.picConn = None
        try:
            self.picConn = self.picload.PictureData.connect(self.onPic)
        except Exception:
            self.picload.PictureData.get().append(self.onPic)
        self.onLayoutFinish.append(self.start)

    def start(self):
        try:
            self["logo"].instance.setPixmapFromFile(LOGO)
        except Exception:
            pass
        w, h, sc = 250, 375, (1, 1)
        try:
            size = self["poster"].instance.size()
            w, h = size.width(), size.height()
        except Exception:
            pass
        try:
            sc = AVSwitch().getFramebufferScale()
        except Exception:
            pass
        self.picload.setPara((w, h, sc[0], sc[1], 0, 1, "#00000000"))
        self.picload.startDecode(self.poster or PLACEHOLDER)
        self.refresh()

    def onPic(self, picInfo=None):
        try:
            ptr = self.picload.getData()
            if ptr and self["poster"].instance:
                self["poster"].instance.setPixmap(ptr)
        except Exception:
            pass

    def refresh(self, keep=None):
        self.resume = loadJson(RESUME_FILE)
        self.lengths = loadJson(LEN_FILE)
        self.watched = loadJson(WATCHED_FILE)
        rows = []
        for ep in self.item["episodes"]:
            mark = ("  *" if ep["path"] in self.resume else "") + ("  \u2713" if ep["path"] in self.watched else "")
            rows.append(ep["title"] + mark)
        self["list"].setList(rows)
        if keep is not None and rows:
            try:
                self["list"].moveToIndex(min(keep, len(rows) - 1))
            except Exception:
                pass
        n = len(self.item["episodes"])
        self["status"].setText("%d %s" % (n, tr("episodes")))

    def ok(self):
        idx = self["list"].getSelectionIndex()
        eps = self.item["episodes"]
        if idx is None or idx >= len(eps):
            return
        self.lastIdx = idx
        playlist = [(self.item["title"] + "  " + e["title"], e["path"])
                    for e in eps]
        playWithResume(self.session, playlist, idx, self.resume,
                       lambda *a: self.refresh(keep=self.lastIdx))

    def subs(self):
        idx = self["list"].getSelectionIndex()
        eps = self.item["episodes"]
        if idx is None or idx >= len(eps):
            return
        e = eps[idx]
        subtitleFlow(self.session, self.item["title"] + " " + e["title"][:6],
                     e["path"])


# ------------------------------------------------------------- main screen
# ------------------------------------------------------------------ music
AUDIO_EXT = (".mp3", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".wav", ".wma", ".mka")
YT_DIR = "/media/hdd/.cinebox"
YTDLP = os.path.join(YT_DIR, "yt-dlp")            # downloaded single file
YTSRC = os.path.join(YT_DIR, "ytsrc")             # same, unpacked (starts faster)
YTDLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp"
WEB_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
          "Chrome/124.0 Safari/537.36")
COVER_NAMES = ("cover", "folder", "poster", "front", "album")


def musicDirs(base=None):
    out = []
    for b in [base] + list(MOVIE_DIRS):
        if not b:
            continue
        for n in ("music", "Music", "MUSIC", "Musique", "موسيقى"):
            d = os.path.join(b, n)
            if os.path.isdir(d) and d not in out:
                out.append(d)
    return out


def musicSaveDir(base=None):
    for d in musicDirs(base):
        return d
    b = base or baseDir() or "/media/hdd"
    d = os.path.join(b, "music")
    os.makedirs(d, exist_ok=True)
    return d


def scanMusic(dirs):
    """-> sorted list of {path,title,artist}. Names like 'Artist - Title.mp3'."""
    out = []
    for d in dirs:
        for root, _dirs, files in os.walk(d):
            for fn in files:
                if fn.lower().endswith(AUDIO_EXT):
                    stem = os.path.splitext(fn)[0]
                    artist, title = "", stem
                    if " - " in stem:
                        artist, title = [x.strip() for x in stem.split(" - ", 1)]
                    out.append({"path": os.path.join(root, fn), "title": title,
                                "artist": artist or os.path.basename(root)})
    out.sort(key=lambda t: (t["artist"].lower(), t["title"].lower()))
    return out


def fmtDur(sec):
    try:
        sec = int(sec)
    except Exception:
        return ""
    return "%d:%02d" % (sec // 60, sec % 60) if sec < 3600 else fmtTime(sec)


# ---- covers: next to the file, in the folder, or looked up online (iTunes)
def cleanQuery(text):
    text = re.sub(r"[\(\[].*?[\)\]]", " ", text or "")
    text = re.split(r"\s[|/]\s|\s-\s(?=official|lyrics|video)", text, 1)[0]
    return re.sub(r"\s+", " ", text).strip()


def localCover(path):
    stem = os.path.splitext(path)[0]
    for e in (".jpg", ".jpeg", ".png"):
        if os.path.isfile(stem + e):
            return stem + e
    folder = os.path.dirname(path)
    for n in COVER_NAMES:
        for e in (".jpg", ".jpeg", ".png"):
            f = os.path.join(folder, n + e)
            if os.path.isfile(f):
                return f
    return None


def osdPanelPath(cdir, poster, suffix=".png"):
    import hashlib
    d = os.path.join(cdir, "osdpanels")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, hashlib.sha1(poster.encode("utf-8")).hexdigest() + suffix)


def _coverBlur(poster, w, h, radius):
    """Poster cropped to w x h and blurred (done small, then scaled up: fast on a receiver)."""
    from PIL import Image, ImageFilter
    im = Image.open(poster).convert("RGB")
    sw, sh = w // 4, h // 4
    r = max(float(sw) / im.size[0], float(sh) / im.size[1])
    im = im.resize((int(im.size[0] * r) + 1, int(im.size[1] * r) + 1))
    l, t = (im.size[0] - sw) // 2, (im.size[1] - sh) // 3
    im = im.crop((l, t, l + sw, t + sh)).filter(ImageFilter.GaussianBlur(radius))
    return im.resize((w, h), Image.BICUBIC)


def blurPanel(poster, dest):
    """The info panel with the film's own picture, blurred, tinted into it."""
    from PIL import Image
    panel = Image.open(os.path.join(PLUGIN_DIR, "osd6_panel.png")).convert("RGBA")
    w, h = panel.size
    bg = _coverBlur(poster, w, h, 5)
    out = Image.blend(panel.convert("RGB"), bg, 0.55)
    out = Image.blend(out, Image.new("RGB", (w, h), (12, 22, 48)), 0.35).convert("RGBA")
    out.putalpha(panel.getchannel("A"))
    out.save(dest, "PNG")
    return dest


def blurFull(poster, dest):
    """Full-screen backdrop for the paused film: blurred, darkened, sharp poster on the left."""
    from PIL import Image
    bg = _coverBlur(poster, 1280, 720, 6)
    bg = Image.blend(bg, Image.new("RGB", (1280, 720), (0, 0, 0)), 0.55)
    pic = Image.open(poster).convert("RGB")
    ph = 470
    pw = max(1, int(pic.size[0] * float(ph) / pic.size[1]))
    bg.paste(pic.resize((pw, ph)), (150, 125))
    bg.save(dest, "JPEG", quality=85)
    return dest


def coverCachePath(cdir, key):
    import hashlib
    d = os.path.join(cdir, "covers")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, hashlib.sha1(key.encode("utf-8")).hexdigest() + ".jpg")


def squareCrop(path):
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        w, h = im.size
        s = min(w, h)
        im = im.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2))
        im.resize((400, 400)).save(path, "JPEG", quality=88)
    except Exception:
        pass


def fetchCover(artist, title, dest):
    """Worker thread. iTunes search needs no key. Returns dest or None."""
    from urllib.parse import quote
    q = cleanQuery("%s %s" % (artist, title))
    if not q:
        return None
    d = json.loads(httpGet("https://itunes.apple.com/search?term=%s&entity=song&limit=3"
                           % quote(q), timeout=12).decode("utf-8"))
    for r in d.get("results") or []:
        art = r.get("artworkUrl100")
        if art:
            with open(dest, "wb") as f:
                f.write(httpGet(art.replace("100x100", "600x600"), timeout=15))
            return dest
    return None


def escapeUrl(url):
    """Stream URLs go inside a service reference: '%' first, then ':'."""
    return url.replace("%", "%25").replace(":", "%3a")


def gridCover(src, dest):
    """Portrait (2:3) card for the poster grid: square cover on a dark card."""
    try:
        from PIL import Image
        im = Image.open(src).convert("RGB")
        w, h = im.size
        s = min(w, h)
        im = im.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2)).resize((400, 400))
        card = Image.new("RGB", (400, 600), (20, 24, 49))
        card.paste(im, (0, 100))
        card.save(dest, "JPEG", quality=88)
        return dest
    except Exception:
        return src


def gridCoverPath(cdir, key):
    return coverCachePath(cdir, key)[:-4] + "_p.jpg"


def musicCoverJob(item, cdir):
    """Worker thread: local cover -> cache -> iTunes -> portrait card."""
    key = item["path"]
    dest = gridCoverPath(cdir, key)
    if os.path.isfile(dest) and os.path.getsize(dest) > 0:
        return dest
    src = localCover(key)
    cache = coverCachePath(cdir, key)
    if not src and os.path.isfile(cache) and os.path.getsize(cache) > 0:
        src = cache
    if not src:
        src = fetchCover(item.get("artist", ""), item["title"], cache)
    return gridCover(src, dest) if src else None


def fetchYtThumb(vid, dest):
    with open(dest, "wb") as f:
        f.write(httpGet("https://i.ytimg.com/vi/%s/hqdefault.jpg" % vid, timeout=12))
    squareCrop(dest)
    return dest


# ---- yt-dlp: only used for the audio stream / download
def ytCmd():
    """Command that runs yt-dlp, or None. The unpacked copy starts much faster
    than the zipped single file on a set-top box."""
    import shutil
    py = shutil.which("python3") or "python3"
    if os.path.isdir(os.path.join(YTSRC, "yt_dlp")):
        return [py, "-c", "import sys;sys.path.insert(0,%r);import yt_dlp;"
                          "yt_dlp.main()" % YTSRC]
    if os.path.isfile(YTDLP):
        return [py, YTDLP]
    exe = shutil.which("yt-dlp")
    return [exe] if exe else None


def ytInstall():
    """Download the latest yt-dlp and unpack it. Runs in a thread."""
    import zipfile
    import shutil
    os.makedirs(YT_DIR, exist_ok=True)
    data = httpGet(YTDLP_URL, timeout=180)
    if len(data) < 100000:
        raise IOError("bad download (%d bytes)" % len(data))
    tmp = YTDLP + ".new"
    with open(tmp, "wb") as f:
        f.write(data)
    os.chmod(tmp, 0o755)
    os.replace(tmp, YTDLP)
    try:
        shutil.rmtree(YTSRC, ignore_errors=True)
        with zipfile.ZipFile(YTDLP) as z:
            z.extractall(YTSRC)
    except Exception:
        shutil.rmtree(YTSRC, ignore_errors=True)       # fall back to the zip
    return ytVersion()


def ytVersion():
    import subprocess
    cmd = ytCmd()
    if not cmd:
        return ""
    r = subprocess.run(cmd + ["--version"], capture_output=True, text=True, timeout=90)
    return (r.stdout or "").strip()


def ytRun(args, timeout=120):
    import subprocess
    cmd = ytCmd()
    if not cmd:
        raise IOError("yt-dlp missing")
    r = subprocess.run(cmd + ["--socket-timeout", "15"] + args,
                       capture_output=True, timeout=timeout)
    if r.returncode != 0:
        err = (r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        raise IOError(err[-1] if err else "yt-dlp failed")
    return (r.stdout or b"").decode("utf-8", "replace")


YT_CLIENTS = ([], ["--extractor-args", "youtube:player_client=android_vr"],
              ["--extractor-args", "youtube:player_client=ios"],
              ["--extractor-args", "youtube:player_client=tv"])


def ytTry(args, timeout):
    """Run yt-dlp with each YouTube client until one works (they change)."""
    last = "yt-dlp failed"
    for extra in YT_CLIENTS:
        try:
            return ytRun(extra + args, timeout=timeout)
        except Exception as e:
            last = str(e)
    raise IOError(last)


def _walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            for x in _walk(v):
                yield x
    elif isinstance(o, list):
        for v in o:
            for x in _walk(v):
                yield x


def _secs(text):
    try:
        parts = [int(x) for x in str(text).split(":")]
    except ValueError:
        return 0
    n = 0
    for x in parts:
        n = n * 60 + x
    return n


def _parseYtData(data, n):
    res, seen = [], set()
    for d in _walk(data):
        v = d.get("videoRenderer")
        if not isinstance(v, dict) or not v.get("videoId") or v["videoId"] in seen:
            continue
        seen.add(v["videoId"])
        t = v.get("title") or {}
        title = "".join(r.get("text", "") for r in t.get("runs", [])) or t.get("simpleText", "")
        o = v.get("ownerText") or v.get("longBylineText") or {}
        chan = "".join(r.get("text", "") for r in o.get("runs", []))
        dur = _secs((v.get("lengthText") or {}).get("simpleText", ""))
        res.append({"id": v["videoId"], "title": title or v["videoId"],
                    "channel": chan, "duration": dur})
        if len(res) >= n:
            break
    return res


def _jsonAfter(html, marker):
    """Decode the JSON object that follows `marker` (no regex backtracking)."""
    i = html.find(marker)
    if i < 0:
        raise IOError("marker missing")
    i = html.find("{", i)
    obj, _end = json.JSONDecoder().raw_decode(html[i:])
    return obj


def ytSearchWeb(query, n=15):
    """Results page of youtube.com."""
    from urllib.parse import quote
    html = httpGet("https://www.youtube.com/results?search_query=%s&sp=EgIQAQ%%3D%%3D"
                   % quote(query),
                   headers={"User-Agent": WEB_UA, "Accept-Language": "en-US,en;q=0.9",
                            "Cookie": "CONSENT=YES+1; SOCS=CAI"},
                   timeout=15, lax=True).decode("utf-8", "replace")
    res = _parseYtData(_jsonAfter(html, "ytInitialData"), n)
    if not res:
        raise IOError("no results on page")
    return res


def ytSearchApi(query, n=15):
    """YouTube's own JSON search endpoint (what the website calls)."""
    body = json.dumps({"context": {"client": {"clientName": "WEB",
                                              "clientVersion": "2.20240726.00.00",
                                              "hl": "en"}},
                       "query": query, "params": "EgIQAQ%3D%3D"}).encode("utf-8")
    raw = httpGet("https://www.youtube.com/youtubei/v1/search?prettyPrint=false",
                  headers={"Content-Type": "application/json", "User-Agent": WEB_UA,
                           "Origin": "https://www.youtube.com"},
                  data=body, timeout=15, lax=True)
    res = _parseYtData(json.loads(raw.decode("utf-8")), n)
    if not res:
        raise IOError("no results from api")
    return res


PIPED = ("https://pipedapi.kavin.rocks", "https://pipedapi.adminforge.de",
         "https://api.piped.private.coffee")
INVIDIOUS = ("https://yewtu.be", "https://invidious.nerdvpn.de", "https://inv.nadeko.net")


def ytSearchMirror(query, n=15):
    """Public Piped / Invidious servers - work when youtube.com is blocked."""
    from urllib.parse import quote
    last = "no mirror"
    for base in PIPED:
        try:
            d = json.loads(httpGet("%s/search?q=%s&filter=videos" % (base, quote(query)),
                                   timeout=12, lax=True).decode("utf-8"))
            out = []
            for e in d.get("items") or []:
                m = re.search(r"v=([\w-]{11})", e.get("url") or "")
                if m:
                    out.append({"id": m.group(1), "title": e.get("title") or m.group(1),
                                "channel": e.get("uploaderName") or "",
                                "duration": e.get("duration") or 0})
            if out:
                return out[:n]
        except Exception as e:
            last = str(e)
    for base in INVIDIOUS:
        try:
            d = json.loads(httpGet("%s/api/v1/search?q=%s&type=video" % (base, quote(query)),
                                   timeout=12, lax=True).decode("utf-8"))
            out = [{"id": e["videoId"], "title": e.get("title") or e["videoId"],
                    "channel": e.get("author") or "",
                    "duration": e.get("lengthSeconds") or 0}
                   for e in d if isinstance(e, dict) and e.get("videoId")]
            if out:
                return out[:n]
        except Exception as e:
            last = str(e)
    raise IOError(last)


def ytSearchDlp(query, n=12):
    out = ytRun(["ytsearch%d:%s" % (n, query), "--flat-playlist", "-J",
                 "--no-warnings"], timeout=90)
    res = []
    for e in (json.loads(out).get("entries") or []):
        if e and e.get("id"):
            res.append({"id": e["id"], "title": e.get("title") or e["id"],
                        "channel": e.get("channel") or e.get("uploader") or "",
                        "duration": e.get("duration") or 0})
    return res


def ytSearch(query, n=15):
    errs = []
    # yt-dlp is updated whenever YouTube changes, so it goes right after the quick web page
    backends = [ytSearchWeb]
    if ytCmd():
        backends.append(ytSearchDlp)
    backends += [ytSearchApi, ytSearchMirror]
    for fn in backends:
        try:
            r = fn(query, n)
            if r:
                logError_text("youtube search: %d results via %s" % (len(r), fn.__name__[8:]))
                return r
            errs.append("%s: empty" % fn.__name__[8:])
        except Exception as e:
            errs.append("%s: %s" % (fn.__name__[8:], str(e)[:60]))
    logError_text("youtube search failed: " + " | ".join(errs))
    raise IOError(" | ".join(errs)[:200])


def _mimeRank(mime, br=0):
    mime = (mime or "").lower()
    return (0 if "mp4a" in mime or "m4a" in mime or "audio/mp4" in mime else 1, -int(br or 0))


def streamPiped(vid):
    from urllib.parse import quote
    last = "none"
    for base in PIPED:
        try:
            d = json.loads(httpGet("%s/streams/%s" % (base, quote(vid)),
                                   timeout=15, lax=True).decode("utf-8"))
            au = [a for a in d.get("audioStreams") or [] if a.get("url")]
            au.sort(key=lambda a: _mimeRank(a.get("mimeType"), a.get("bitrate")))
            if au:
                return [a["url"] for a in au[:3]]
        except Exception as e:
            last = str(e)
    raise IOError("piped: " + last[:50])


def streamInvidious(vid):
    last = "none"
    for base in INVIDIOUS:
        try:
            d = json.loads(httpGet("%s/api/v1/videos/%s?local=true" % (base, vid),
                                   timeout=15, lax=True).decode("utf-8"))
            au = [a for a in d.get("adaptiveFormats") or []
                  if str(a.get("type", "")).startswith("audio") and a.get("url")]
            au.sort(key=lambda a: _mimeRank(a.get("type"), a.get("bitrate")))
            if au:
                return [(base + a["url"]) if a["url"].startswith("/") else a["url"]
                        for a in au[:3]]
        except Exception as e:
            last = str(e)
    raise IOError("invidious: " + last[:50])


def streamInnerTube(vid):
    """Android client of YouTube's player API returns plain (unciphered) URLs."""
    ctxs = ({"clientName": "ANDROID", "clientVersion": "19.09.37", "androidSdkVersion": 30,
             "hl": "en"}, {"clientName": "IOS", "clientVersion": "19.09.3",
                           "deviceModel": "iPhone14,3", "hl": "en"})
    last = "none"
    for c in ctxs:
        try:
            body = json.dumps({"context": {"client": c}, "videoId": vid,
                               "contentCheckOk": True, "racyCheckOk": True}).encode("utf-8")
            ua = ("com.google.android.youtube/19.09.37 (Linux; U; Android 11) gzip"
                  if c["clientName"] == "ANDROID" else
                  "com.google.ios.youtube/19.09.3 (iPhone14,3; U; CPU iOS 15_6 like Mac OS X)")
            d = json.loads(httpGet("https://www.youtube.com/youtubei/v1/player?prettyPrint=false",
                                   headers={"Content-Type": "application/json",
                                            "User-Agent": ua}, data=body,
                                   timeout=15, lax=True).decode("utf-8"))
            fm = (d.get("streamingData") or {}).get("adaptiveFormats") or []
            au = [f for f in fm if str(f.get("mimeType", "")).startswith("audio") and f.get("url")]
            au.sort(key=lambda f: _mimeRank(f.get("mimeType"), f.get("bitrate")))
            if au:
                return [f["url"] for f in au[:3]]
            last = (d.get("playabilityStatus") or {}).get("reason") or "no audio"
        except Exception as e:
            last = str(e)
    raise IOError("innertube: " + str(last)[:50])


def streamDlp(vid):
    out = ytTry(["-g", "-f", "bestaudio[ext=m4a]/bestaudio/best", "--no-playlist",
                 "--no-warnings", "https://www.youtube.com/watch?v=" + vid], 70)
    urls = [x.strip() for x in out.splitlines() if x.strip().startswith("http")]
    if not urls:
        raise IOError("yt-dlp: no url")
    return urls


def ytStreamUrls(vid):
    """List of playable audio URLs from the first source that answers."""
    errs = []
    fns = [streamInnerTube, streamPiped, streamInvidious]
    if ytCmd():
        fns.insert(1, streamDlp)
    for fn in fns:
        try:
            r = fn(vid)
            if r:
                return r
        except Exception as e:
            errs.append(str(e)[:60])
    logError_text("youtube stream failed: " + " | ".join(errs))
    raise IOError(" | ".join(errs)[:200])


def fetchAudio(urls, dest, progress=None):
    """Download one audio stream in 1 MB ranges (what YouTube expects) to dest."""
    from urllib.request import Request, urlopen
    last = "no url"
    for url in urls:
        tmp = dest + ".part"
        try:
            pos, total = 0, None
            with open(tmp, "wb") as f:
                while total is None or pos < total:
                    req = Request(url, headers={
                        "User-Agent": "com.google.android.youtube/19.09.37 (Linux; U; Android 11) gzip",
                        "Range": "bytes=%d-%d" % (pos, pos + 1048575)})
                    try:
                        r = urlopen(req, timeout=20)
                    except Exception as e:
                        if "SSL" in str(e).upper():
                            import ssl
                            r = urlopen(req, timeout=20, context=ssl._create_unverified_context())
                        else:
                            raise
                    cr = r.headers.get("Content-Range", "")
                    if "/" in cr:
                        total = int(cr.rsplit("/", 1)[1])
                    data = r.read()
                    if not data:
                        break
                    f.write(data)
                    pos += len(data)
                    if total is None:            # server ignored Range: whole file
                        total = pos
                    if progress:
                        progress(pos, total)
            if pos > 50000:
                os.rename(tmp, dest)
                return dest
            last = "empty download"
        except Exception as e:
            last = str(e)[:80]
        try:
            os.remove(tmp)
        except Exception:
            pass
    raise IOError(last)


def ytCachedAudio(vid, cdir):
    """Audio of a YouTube video as a local file (downloaded once, then reused)."""
    d = os.path.join(cdir, "yt")
    os.makedirs(d, exist_ok=True)
    dest = os.path.join(d, vid + ".m4a")
    if os.path.isfile(dest) and os.path.getsize(dest) > 50000:
        return dest
    fetchAudio(ytStreamUrls(vid), dest)
    files = sorted((os.path.getmtime(os.path.join(d, x)), x) for x in os.listdir(d)
                   if x.endswith(".m4a"))
    for _t, x in files[:-15]:                      # keep the last 15 songs
        try:
            os.remove(os.path.join(d, x))
        except Exception:
            pass
    return dest


def ytStreamUrl(vid):
    return ytStreamUrls(vid)[0]


def ytDownload(vid, folder):
    """Audio only (m4a when available, no ffmpeg needed). Returns the file."""
    os.makedirs(folder, exist_ok=True)
    out = ytTry(["-f", "bestaudio[ext=m4a]/bestaudio/best", "--no-playlist",
                 "--no-warnings", "-o", os.path.join(folder, "%(title)s.%(ext)s"),
                 "--print", "after_move:filepath",
                 "https://www.youtube.com/watch?v=" + vid], 900)
    lines = [x for x in out.strip().splitlines() if x.strip()]
    path = lines[-1] if lines else ""
    if path and os.path.isfile(path):             # keep the thumbnail as cover
        try:
            fetchYtThumb(vid, os.path.splitext(path)[0] + ".jpg")
        except Exception:
            pass
    return path


@protect
class MusicScreen(Screen):
    BAR = ("prev", "rew", "pause", "stop", "fwd", "next")
    GEOM = {"prev": (836, 501, 38), "rew": (890, 501, 38), "pause": (944, 494, 52),
            "stop": (1012, 501, 38), "fwd": (1066, 501, 38), "next": (1120, 501, 38)}
    skin = """
    <screen name="MHMusicScreen" position="0,0" size="1280,720" flags="wfNoBorder" backgroundColor="#0a0d16">
        @BGPIX@
        <widget name="logo" position="20,10" size="52,52" alphatest="blend" scale="1" />
        <widget name="title" position="84,12" size="900,46" font="Regular;32" foregroundColor="#ffffff" backgroundColor="#111726" transparent="1" />
        <eLabel position="28,92" size="212,540" backgroundColor="#121827" zPosition="-1" />
        <widget name="side" position="32,100" size="204,524" itemHeight="40" font="Regular;18" backgroundColor="#121827" foregroundColor="#c8d0e6" backgroundColorSelected="#6b4a14" foregroundColorSelected="#ffffff" scrollbarMode="showNever" />
        <eLabel position="250,92" size="490,540" backgroundColor="#121827" zPosition="-1" />
        <widget name="list" position="256,100" size="476,524" itemHeight="42" font="Regular;20" backgroundColor="#121827" foregroundColor="#ffffff" backgroundColorSelected="#ff9f1a" foregroundColorSelected="#101010" scrollbarMode="showOnDemand" />
        <eLabel position="760,92" size="484,540" backgroundColor="#151b2b" zPosition="-1" />
        <widget name="cover" position="890,106" size="224,224" alphatest="blend" scale="1" />
        <widget name="mtitle" position="780,338" size="444,64" font="Regular;24" halign="center" foregroundColor="#ffffff" backgroundColor="#151b2b" transparent="1" />
        <widget name="martist" position="780,404" size="444,28" font="Regular;19" halign="center" foregroundColor="#ffd24a" backgroundColor="#151b2b" transparent="1" />
        <widget name="mtrack" position="790,446" size="424,6" backgroundColor="#4a5070" />
        <widget name="mfill" position="790,446" size="0,6" backgroundColor="#ff9f1a" zPosition="1" />
        <widget name="mtime" position="790,456" size="424,26" font="Regular;18" halign="center" foregroundColor="#c8d0e6" backgroundColor="#151b2b" transparent="1" />
        <widget name="ic_prev" pixmap="@DIR@/ic_prev.png" position="836,501" size="38,38" alphatest="blend" scale="1" zPosition="2" />
        <widget name="ic_rew" pixmap="@DIR@/ic_rew.png" position="890,501" size="38,38" alphatest="blend" scale="1" zPosition="2" />
        <widget name="ic_pause" pixmap="@DIR@/ic_pause.png" position="944,494" size="52,52" alphatest="blend" scale="1" zPosition="2" />
        <widget name="ic_play" pixmap="@DIR@/ic_play.png" position="944,494" size="52,52" alphatest="blend" scale="1" zPosition="2" />
        <widget name="ic_stop" pixmap="@DIR@/ic_stop.png" position="1012,501" size="38,38" alphatest="blend" scale="1" zPosition="2" />
        <widget name="ic_fwd" pixmap="@DIR@/ic_fwd.png" position="1066,501" size="38,38" alphatest="blend" scale="1" zPosition="2" />
        <widget name="ic_next" pixmap="@DIR@/ic_next.png" position="1120,501" size="38,38" alphatest="blend" scale="1" zPosition="2" />
        <widget name="fr_c" pixmap="@DIR@/fr_c.png" position="0,0" size="64,64" alphatest="blend" scale="1" zPosition="5" />
        <widget name="mmode" position="780,562" size="444,26" font="Regular;17" halign="center" foregroundColor="#98a3bf" backgroundColor="#151b2b" transparent="1" />
        @BUTTONS@
        <widget name="status" position="26,690" size="1228,26" font="Regular;19" foregroundColor="#c8d0e6" backgroundColor="#0a0d16" transparent="1" />
    </screen>""".replace("@DIR@", PLUGIN_DIR).replace("@BUTTONS@", btnRow(652))
    BAR_W = 424
    RAW_KEYS = {207: "play", 119: "pause", 164: "playpause", 128: "stop",
                163: "next", 165: "prev", 208: "ffwd", 168: "rew"}

    def __init__(self, session, base, tracks=None, start=-1):
        self.skin = themed(type(self).skin)
        Screen.__init__(self, session)
        self.base = base
        self.cdir = cacheDir()
        self.preTracks = tracks
        self.preStart = start
        self.tracks = []
        self.cur = -1                    # index of the playing track
        self.shuffle = False
        self.repeat = "all"              # off / all / one
        self.paused = False
        self.playing = None              # dict while something plays
        self.closing = False
        self.focus = "list"              # side / list / bar
        self.source = ("all",)           # all / fav / recent / ("list", name)
        self.allTracks = []
        self.queue = []
        self.nowTrack = None
        self.keepCur = False
        self.barIdx = self.BAR.index("pause")
        self.coverFor = None             # key of the cover being shown
        try:
            self.lastservice = session.nav.getCurrentlyPlayingServiceOrGroup()
        except Exception:
            self.lastservice = None
        for n in ("logo", "cover", "fr_c", "ic_prev", "ic_rew", "ic_pause",
                  "ic_play", "ic_stop", "ic_fwd", "ic_next"):
            self[n] = Pixmap()
        for n in ("title", "mtitle", "martist", "mtime", "mmode", "status",
                  "mtrack", "mfill", "b_red", "b_green", "b_yellow", "b_blue"):
            self[n] = Label("")
        for c, _fg in BTN_COLORS:
            self["bp_" + c] = Pixmap()
        self["list"] = MenuList([])
        self["side"] = MenuList([])
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions", "DirectionActions",
             "ChannelSelectBaseActions", "MenuActions"],
            {"ok": self.ok, "cancel": self.cancel,
             "red": self.ytMenu, "green": self.addToPlaylist,
             "yellow": self.toggleFavNow, "blue": self.queueAdd,
             "menu": self.musicMenu,
             "up": lambda: self.listMove(-1), "down": lambda: self.listMove(1),
             "left": self.leftKey, "right": self.rightKey,
             "nextBouquet": self.next, "prevBouquet": self.prev}, -1)
        self.progTimer = Tmr(self.tick)
        self.selTimer = Tmr(self.selSettled)
        self.onLayoutFinish.append(self.start)
        self.onClose.append(self.cleanup)
        try:
            self.__tracker = ServiceEventTracker(
                screen=self, eventmap={iPlayableService.evEOF: self.onEOF})
        except Exception:
            self.__tracker = None

    # ----------------------------------------------------------- lifecycle
    def start(self):
        try:
            self["logo"].instance.setPixmapFromFile(LOGO)
        except Exception:
            pass
        self.setCover(None)
        self["title"].setText("CineBox  -  " + tr("music"))
        self["b_red"].setText("YouTube")
        self.refreshSide()
        self.refreshButtons()
        self.updateMode()
        self.applyFocus()
        try:
            if eActionMap:
                eActionMap.getInstance().bindAction("", -0x7FFFFFFF, self.keyHook)
        except Exception:
            pass
        self.progTimer.start(1000, False)
        if self.preTracks:
            self.scanDone(self.preTracks)
            if 0 <= self.preStart < len(self.tracks):
                self["list"].moveToIndex(self.preStart)
                self.playIndex(self.preStart)
        else:
            self.rescan()

    def cleanup(self):
        self.progTimer.stop()
        self.selTimer.stop()
        try:
            if eActionMap:
                eActionMap.getInstance().unbindAction("", self.keyHook)
        except Exception:
            pass

    def exit(self):
        if self.closing:
            return
        self.closing = True
        try:
            self.session.nav.playService(self.lastservice)
        except Exception:
            pass
        self.close()

    def cancel(self):
        if self.focus in ("bar", "side"):
            self.focus = "list"
            self.applyFocus()
        else:
            self.exit()

    def keyHook(self, key, flag):
        try:
            a = self.RAW_KEYS.get(key)
            if not a or self.closing or self.session.current_dialog is not self:
                return 0
            if flag == 0:
                {"play": self.resumePlay, "pause": self.pausePlay,
                 "playpause": self.togglePause, "stop": self.stopPlay,
                 "next": self.next, "prev": self.prev,
                 "ffwd": lambda: self.seekBy(30), "rew": lambda: self.seekBy(-30)}[a]()
            return 1
        except Exception:
            logError()
            return 0

    # ----------------------------------------- focus: list rows / icon bar
    def applyFocus(self):
        try:                                   # list highlight only while it has focus
            self["list"].instance.setSelectionEnable(0 if self.focus == "side" else 1)
        except Exception:
            pass
        if self.focus != "bar":
            self["fr_c"].hide()
            return
        x, y, size = self.GEOM[self.BAR[self.barIdx]]
        moveWidget(self["fr_c"], x - 5, y - 5)
        resizeWidget(self["fr_c"], size + 10, size + 10)
        self["fr_c"].show()

    def barMove(self, d):
        if self.focus != "bar":            # first press only enters the bar
            self.focus = "bar"
        else:
            self.barIdx = max(0, min(len(self.BAR) - 1, self.barIdx + d))
        self.applyFocus()

    def leftKey(self):
        if self.focus == "bar":
            self.barMove(-1)
        elif self.focus == "list":
            self.focus = "side"
            self.applyFocus()

    def rightKey(self):
        if self.focus == "side":
            self.focus = "list"
            self.applyFocus()
        else:
            self.barMove(1)

    def listMove(self, d):
        if self.focus == "side":
            (self["side"].down if d > 0 else self["side"].up)()
            return
        self.focus = "list"
        self.applyFocus()
        (self["list"].down if d > 0 else self["list"].up)()
        self.selTimer.start(600, True)

    def ok(self):
        if self.focus == "side":
            self.chooseSource()
            return
        if self.focus == "bar":
            name = self.BAR[self.barIdx]
            {"prev": self.prev, "next": self.next, "stop": self.stopPlay,
             "rew": lambda: self.seekBy(-30), "fwd": lambda: self.seekBy(30),
             "pause": self.pauseOrStart}[name]()
            return
        i = self.selected()
        if i >= 0:
            self.playIndex(i)

    def pauseOrStart(self):
        if self.playing:
            self.togglePause()
        else:
            self.ok_list()

    def ok_list(self):
        i = self.selected()
        if i >= 0:
            self.playIndex(i)

    # -------------------------------------------------------------- library
    def rescan(self):
        self["status"].setText(tr("scanning"))
        d = threads.deferToThread(scanMusic, musicDirs(self.base))
        d.addCallback(self.scanDone)

    def scanDone(self, tracks):
        self.allTracks = tracks
        self.refreshSide()
        self.setSource(self.source)

    def sourceTracks(self, src):
        if src[0] == "all":
            return list(self.allTracks)
        d = loadMusic()
        if src[0] == "list":
            items = d["lists"].get(src[1], [])
        else:
            items = d.get(src[0], [])
        return [dict(t) for t in items
                if t.get("vid") or os.path.isfile(t.get("path", ""))]

    def sourceName(self, src=None):
        src = src or self.source
        return {"all": tr("m_all"), "fav": tr("m_fav"),
                "recent": tr("m_recent")}.get(src[0]) or src[-1]

    def setSource(self, src):
        self.source = src
        tracks = self.sourceTracks(src)
        self.tracks = tracks
        self.cur = -1
        if self.playing and self.nowTrack:
            k = trackKey(self.nowTrack)
            for i, t in enumerate(tracks):
                if trackKey(t) == k:
                    self.cur = i
        rows = [("%s  -  %s" % (t["artist"], t["title"]) if t.get("artist") else t["title"], i)
                for i, t in enumerate(tracks)]
        self["list"].setList(rows)
        self["title"].setText("CineBox  -  %s  -  %s" % (tr("music"), self.sourceName()))
        if tracks:
            self["status"].setText("%d  %s" % (len(tracks), tr("tracks")))
        else:
            self["status"].setText(tr("no_tracks") if src[0] == "all" else tr("empty_list"))
        self.selSettled()
        self.refreshButtons()

    def refreshSide(self):
        d = loadMusic()
        rows = [("\u2605  %s  (%d)" % (tr("m_fav"), len(d["fav"])), ("fav",)),
                ("\u21ba  %s  (%d)" % (tr("m_recent"), len(d["recent"])), ("recent",)),
                ("\u266a  %s  (%d)" % (tr("m_all"), len(self.allTracks)), ("all",))]
        for name, items in d["lists"].items():
            rows.append(("\u266b  %s  (%d)" % (name, len(items)), ("list", name)))
        rows.append(("+  " + tr("pl_new"), ("new",)))
        self["side"].setList(rows)
        for i, (_t, v) in enumerate(rows):
            if v == self.source:
                try:
                    self["side"].moveToIndex(i)
                except Exception:
                    pass

    def chooseSource(self):
        cur = self["side"].getCurrent()
        if not cur:
            return
        val = cur[1]
        if val[0] == "new":
            self.newPlaylist()
            return
        self.focus = "list"
        self.applyFocus()
        self.setSource(val)

    def newPlaylist(self, then=None):
        def got(text):
            if text is None or not text.strip():
                return
            try:
                name = musicNewList(text)
            except ValueError:
                self.info(tr("pl_exists"))
                return
            self.refreshSide()
            if then:
                then(name)
        self.session.openWithCallback(got, VirtualKeyBoard, title=tr("pl_name"), text="")

    def selectedTrack(self):
        i = self.selected()
        return self.tracks[i] if 0 <= i < len(self.tracks) else None

    def focusTrack(self):
        return self.nowTrack if (self.playing and self.nowTrack) else self.selectedTrack()

    def toggleFavNow(self):
        t = self.focusTrack()
        if not t:
            self["status"].setText(tr("no_track"))
            return
        on = musicToggleFav(t)
        self["status"].setText(tr("fav_on") if on else tr("fav_off"))
        self.refreshSide()
        if self.source[0] == "fav":
            self.setSource(self.source)
        self.refreshButtons()

    def addToPlaylist(self):
        t = self.focusTrack()
        if not t:
            self["status"].setText(tr("no_track"))
            return
        items = [(n, n) for n in loadMusic()["lists"]]
        items.append((tr("pl_new"), None))

        def done(name):
            musicAddToList(name, t)
            self.refreshSide()
            self["status"].setText(tr("pl_added") % name)

        def picked(sel):
            if not sel:
                return
            if sel[1] is None:
                self.newPlaylist(done)
            else:
                done(sel[1])
        self.session.openWithCallback(picked, ChoiceBox, title=tr("pl_add"), list=items)

    def queueAdd(self):
        t = self.selectedTrack()
        if not t:
            self["status"].setText(tr("no_track"))
            return
        self.queue.append(dict(t))
        self["status"].setText(tr("queue_added") % len(self.queue))
        self.refreshButtons()

    def queueView(self):
        if not self.queue:
            self.info(tr("queue_empty"))
            return
        items = [("%d.  %s" % (i + 1, t["title"]), i) for i, t in enumerate(self.queue)]
        items.append((tr("queue_clear"), -1))

        def picked(sel):
            if not sel:
                return
            if sel[1] < 0:
                self.queue = []
            elif sel[1] < len(self.queue):
                self.queue.pop(sel[1])
            self.refreshButtons()
        self.session.openWithCallback(picked, ChoiceBox, title=tr("queue"), list=items)

    def musicMenu(self):
        src = self.source
        items = [("YouTube", "yt"), (tr("queue_view"), "queue"),
                 ("%s: %s" % (tr("shuffle"), tr("on") if self.shuffle else tr("off")), "shuffle"),
                 ("%s: %s" % (tr("repeat"), tr("rep_" + self.repeat)), "repeat"),
                 (tr("rescan"), "rescan")]
        if src[0] != "all" and self.selectedTrack():
            items.append((tr("pl_remove"), "remove"))
        if src[0] == "list":
            items.append((tr("pl_rename"), "rename"))
            items.append((tr("pl_delete"), "delete"))
        if src[0] == "recent":
            items.append((tr("recent_clear"), "clear"))

        def picked(sel):
            if not sel:
                return
            k = sel[1]
            if k == "yt":
                self.ytMenu()
            elif k == "queue":
                self.queueView()
            elif k == "shuffle":
                self.toggleShuffle()
            elif k == "repeat":
                self.cycleRepeat()
            elif k == "rescan":
                self.rescan()
            elif k == "remove":
                musicRemoveFrom(src[0], src[-1], self.selectedTrack())
                self.refreshSide()
                self.setSource(src)
            elif k == "clear":
                musicClearRecent()
                self.refreshSide()
                self.setSource(src)
            elif k == "delete":
                musicDeleteList(src[1])
                self.refreshSide()
                self.setSource(("fav",))
            elif k == "rename":
                def got(text):
                    if not text or not text.strip():
                        return
                    try:
                        musicRenameList(src[1], text)
                    except ValueError:
                        self.info(tr("pl_exists"))
                        return
                    self.source = ("list", text.strip()[:40])
                    self.refreshSide()
                    self.setSource(self.source)
                self.session.openWithCallback(got, VirtualKeyBoard,
                                              title=tr("pl_rename"), text=src[1])
        self.session.openWithCallback(picked, ChoiceBox, title=tr("music_menu"), list=items)

    def refreshButtons(self):
        self["b_green"].setText(tr("pl_add"))
        t = self.focusTrack()
        self["b_yellow"].setText(tr("unfav_btn") if t and musicIsFav(t) else tr("fav_btn"))
        self["b_blue"].setText("%s (%d)" % (tr("queue"), len(self.queue))
                               if self.queue else tr("queue"))

    def toggleShuffle(self):
        self.shuffle = not self.shuffle
        self.refreshButtons()
        self.updateMode()

    def cycleRepeat(self):
        order = ("off", "all", "one")
        self.repeat = order[(order.index(self.repeat) + 1) % 3]
        self.refreshButtons()
        self.updateMode()

    # --------------------------------------------------------------- covers
    def setCover(self, path):
        try:
            self["cover"].instance.setPixmapFromFile(path or LOGO)
        except Exception:
            pass

    def selSettled(self):
        """Show the cover of the highlighted song while nothing is playing."""
        if self.playing:
            return
        i = self.selected()
        if 0 <= i < len(self.tracks):
            t = self.tracks[i]
            self["mtitle"].setText(t["title"])
            self["martist"].setText(t["artist"])
            self.showCoverFor(t)

    def showCoverFor(self, t):
        if t.get("vid"):
            self.ytThumb({"id": t["vid"]})
            return
        key = t["path"]
        self.coverFor = key
        loc = localCover(key)
        if loc:
            self.setCover(loc)
            return
        cache = coverCachePath(self.cdir, key)
        if os.path.isfile(cache) and os.path.getsize(cache) > 0:
            self.setCover(cache)
            return
        self.setCover(None)
        d = threads.deferToThread(fetchCover, t["artist"], t["title"], cache)
        d.addCallback(lambda p, k=key: self.coverDone(k, p))
        d.addErrback(lambda f: None)

    def coverDone(self, key, path):
        if path and key == self.coverFor and not self.closing:
            self.setCover(path)

    # -------------------------------------------------------------- playing
    def selected(self):
        cur = self["list"].getCurrent()
        return cur[1] if cur else -1

    def playIndex(self, i):
        if 0 <= i < len(self.tracks):
            self.playTrack(self.tracks[i], i)

    def playTrack(self, t, idx=-1):
        self.cur = idx
        self.nowTrack = t
        musicPushRecent(t)
        if t.get("vid"):
            self.keepCur = True
            self.ytPlay({"id": t["vid"], "title": t["title"], "channel": t.get("artist", "")})
        else:
            self.playRef(t["path"], t["title"], t.get("artist", ""))
            self.showCoverFor(t)
        self.refreshButtons()

    def playRef(self, path_or_url, title, artist):
        ref = eServiceReference(4097, 0, escapeUrl(path_or_url)
                                if path_or_url.startswith("http") else path_or_url)
        ref.setName(title)
        self.session.nav.playService(ref)
        self.paused = False
        self.startTs = time.time()
        self.gotPos = False
        self.streamWarned = False
        self.isStream = path_or_url.startswith("http")
        self.playing = {"title": title, "artist": artist}
        self["mtitle"].setText(title)
        self["martist"].setText(artist)
        self.updateMode()

    def updateMode(self):
        self["mmode"].setText("%s   |   %s: %s   |   %s: %s" % (
            tr("paused") if self.paused else tr("playing") if self.playing else "",
            tr("shuffle"), tr("on") if self.shuffle else tr("off"),
            tr("repeat"), tr("rep_" + self.repeat)))
        if self.playing and not self.paused:
            self["ic_play"].hide()
            self["ic_pause"].show()
        else:
            self["ic_pause"].hide()
            self["ic_play"].show()

    def nextIndex(self, step):
        n = len(self.tracks)
        if not n:
            return -1
        if self.shuffle:
            import random
            return random.randrange(n)
        return (self.cur + step) % n if self.cur >= 0 else 0

    def next(self):
        if self.queue:
            self.playTrack(self.queue.pop(0), -1)
            return
        i = self.nextIndex(1)
        if i >= 0:
            self.playIndex(i)

    def prev(self):
        i = self.nextIndex(-1)
        if i >= 0:
            self.playIndex(i)

    def onEOF(self):
        if self.closing or not self.playing:
            return
        if self.queue:
            self.next()
        elif self.repeat == "one" and self.nowTrack:
            self.playTrack(self.nowTrack, self.cur)
        elif self.repeat == "all" or (self.cur + 1 < len(self.tracks)):
            if self.cur >= 0:
                self.next()
            else:                    # a streamed YouTube track ended
                self.playing = None
                self.updateMode()
        else:
            self.playing = None
            self.updateMode()

    def svc(self):
        try:
            return self.session.nav.getCurrentService()
        except Exception:
            return None

    def pausePlay(self):
        s = self.svc()
        if s and not self.paused:
            s.pause().pause()
            self.paused = True
            self.updateMode()

    def resumePlay(self):
        s = self.svc()
        if s and self.paused:
            s.pause().unpause()
            self.paused = False
            self.updateMode()

    def togglePause(self):
        if self.paused:
            self.resumePlay()
        else:
            self.pausePlay()

    def stopPlay(self):
        self.playing = None
        try:
            self.session.nav.stopService()
        except Exception:
            pass
        self.paused = False
        self["mtime"].setText("")
        resizeWidget(self["mfill"], 0, 6)
        self.updateMode()
        self.selSettled()

    def seekBy(self, sec):
        s = self.svc()
        try:
            s.seek().seekRelative(1 if sec > 0 else -1, int(abs(sec) * 90000))
        except Exception:
            pass

    def streamStalled(self):
        if (self.playing and getattr(self, "isStream", False)
                and not getattr(self, "gotPos", True)
                and not getattr(self, "streamWarned", True)
                and time.time() - getattr(self, "startTs", time.time()) > 12):
            if getattr(self, "ytUrls", None) and getattr(self, "ytCur", None):
                r = self.ytCur                  # try the next stream address
                self.playRef(self.ytUrls.pop(0), r["title"], r["channel"])
                return
            self.streamWarned = True
            self.info(tr("yt_nostream"))

    def tick(self):
        s = self.svc()
        if not s or not self.playing:
            return
        try:
            seek = s.seek()
            ln = seek.getLength()
            ps = seek.getPlayPosition()
            if ps[0]:
                self.streamStalled()
                return
            pos = ps[1] / 90000.0
            length = ln[1] / 90000.0 if not ln[0] else 0
            self.gotPos = True
        except Exception:
            self.streamStalled()
            return
        if length <= 0:
            self["mtime"].setText(fmtDur(pos))
            resizeWidget(self["mfill"], 0, 6)
            return
        self["mtime"].setText("%s / %s" % (fmtDur(pos), fmtDur(length)))
        w = int(self.BAR_W * min(1.0, max(0.0, pos / length))) if length > 0 else 0
        resizeWidget(self["mfill"], w, 6)

    # -------------------------------------------------------------- YouTube
    def ytMenu(self):
        items = [(tr("yt_search"), "search")]
        if ytCmd():
            items.append((tr("yt_update"), "update"))
        else:
            items.append((tr("yt_install"), "update"))
        self.session.openWithCallback(self.ytMenuPicked, ChoiceBox,
                                      title="YouTube", list=items)

    def ytMenuPicked(self, sel):
        if not sel:
            return
        if sel[1] == "search":
            self.session.openWithCallback(self.ytQuery, VirtualKeyBoard,
                                          title=tr("yt_search"), text="")
        else:
            self.ytInstallNow()

    def ytInstallNow(self):
        self["status"].setText(tr("yt_installing"))
        d = threads.deferToThread(ytInstall)
        d.addCallback(lambda v: self.info(tr("yt_installed") % v))
        d.addErrback(lambda f: self.info(tr("yt_fail") % f.getErrorMessage()[:150]))

    def info(self, text):
        self["status"].setText(text[:120])
        self.session.open(MessageBox, text, MessageBox.TYPE_INFO, timeout=6)

    def ytQuery(self, text=None):
        if not text or not text.strip():
            return
        self["status"].setText(tr("searching"))
        d = threads.deferToThread(ytSearch, text.strip())
        d.addCallback(self.ytResults)
        d.addErrback(lambda f: self.ytSearchFailed(f, text.strip()))

    def ytSearchFailed(self, f, text):
        """The quick methods failed. Without yt-dlp (new receiver / image) offer to install it
        and search again - it is the method that keeps working when YouTube changes."""
        msg = f.getErrorMessage()[:150]
        if ytCmd():
            self.info(tr("yt_fail") % msg)
            return

        def asked(yes):
            if not yes:
                self.info(tr("yt_fail") % msg)
                return
            self["status"].setText(tr("yt_installing"))
            d = threads.deferToThread(ytInstall)
            d.addCallback(lambda v: self.ytQuery(text))
            d.addErrback(lambda e: self.info(tr("yt_fail") % e.getErrorMessage()[:150]))
        self.session.openWithCallback(asked, MessageBox, tr("yt_missing"), MessageBox.TYPE_YESNO)

    def ytResults(self, res):
        self["status"].setText("")
        if not res:
            logError_text("youtube search: empty result list")
            self.info(tr("no_results"))
            return
        items = [("%s  -  %s  [%s]" % (r["title"][:70], r["channel"][:24],
                                       fmtDur(r["duration"])), r) for r in res]
        self.session.openWithCallback(self.ytPicked, ChoiceBox,
                                      title=tr("yt_results"), list=items)

    def ytPicked(self, sel):
        if not sel:
            return
        r = sel[1]
        items = [(tr("yt_play"), ("play", r)), (tr("yt_download"), ("dl", r))]
        self.session.openWithCallback(self.ytAction, ChoiceBox,
                                      title=r["title"][:60], list=items)

    def needYt(self, then):
        """yt-dlp is needed for stream/download: offer to install it first."""
        if ytCmd():
            then()
            return
        self.session.openWithCallback(
            lambda ans: self.ytInstallNow() if ans else None,
            MessageBox, tr("yt_missing"), MessageBox.TYPE_YESNO)

    def ytAction(self, sel):
        if not sel:
            return
        act, r = sel[1]
        if act == "play":
            self.ytPlay(r)
        else:
            self.needYt(lambda: self.ytSave(r))

    def ytPlay(self, r):
        self["status"].setText(tr("yt_connecting"))
        self.ytThumb(r)
        self.ytCur = r
        if not self.keepCur:                   # played straight from search results
            self.nowTrack = {"title": r["title"], "artist": r["channel"], "vid": r["id"]}
            musicPushRecent(self.nowTrack)
        d = threads.deferToThread(ytCachedAudio, r["id"], self.cdir)
        d.addCallback(lambda f: self.ytStart([f], r))
        d.addErrback(self.ytPlayFailed)

    def ytPlayFailed(self, f):
        self.keepCur = False
        self.info(tr("yt_fail") % f.getErrorMessage()[:150])

    def ytSave(self, r):
        self["status"].setText(tr("yt_downloading") % r["title"][:50])
        d = threads.deferToThread(ytDownload, r["id"], musicSaveDir(self.base))
        d.addCallback(self.ytDownloaded)
        d.addErrback(lambda f: self.info(tr("yt_fail") % f.getErrorMessage()[:150]))

    def ytThumb(self, r):
        dest = coverCachePath(self.cdir, "yt:" + r["id"])
        self.coverFor = "yt:" + r["id"]
        if os.path.isfile(dest):
            self.setCover(dest)
            return
        d = threads.deferToThread(fetchYtThumb, r["id"], dest)
        d.addCallback(lambda p, k="yt:" + r["id"]: self.coverDone(k, p))
        d.addErrback(lambda f: None)

    def ytStart(self, urls, r):
        if isinstance(urls, str):
            urls = [urls]
        self.ytUrls = list(urls)
        if not self.keepCur:
            self.cur = -1
        self.keepCur = False
        self.playRef(self.ytUrls.pop(0), r["title"], r["channel"])
        self.refreshButtons()
        self["status"].setText("")

    def ytDownloaded(self, path):
        self.info(tr("yt_done") % os.path.basename(path or "?"))
        self.rescan()


@protect
class HelpScreen(Screen):
    skin = """
    <screen name="CineBoxHelp" position="0,0" size="1280,720" flags="wfNoBorder" backgroundColor="#0a0d16">
        @BGPIX@
        <widget name="logo" position="20,10" size="52,52" alphatest="blend" scale="1" />
        <widget name="head" position="84,12" size="900,46" font="Regular;32" foregroundColor="#ffffff" backgroundColor="#0a0d16" transparent="1" />
        <eLabel position="52,84" size="1176,556" backgroundColor="#151b2b" zPosition="-1" />
        <widget name="text" position="76,96" size="1128,532" font="Regular;23" foregroundColor="#dde3f2" backgroundColor="#151b2b" transparent="1" />
        <widget name="page" position="900,650" size="328,28" font="Regular;20" halign="right" foregroundColor="#98a3bf" backgroundColor="#0a0d16" transparent="1" />
        <widget name="hint" position="52,650" size="840,28" font="Regular;20" foregroundColor="#98a3bf" backgroundColor="#0a0d16" transparent="1" />
    </screen>"""
    LINES_PER_PAGE = 17

    def __init__(self, session):
        self.skin = themed(type(self).skin)
        Screen.__init__(self, session)
        self.pages = helpPages(tr("help_full"), self.LINES_PER_PAGE)
        self.n = 0
        self["logo"] = Pixmap()
        for n in ("head", "text", "page", "hint"):
            self[n] = Label("")
        self["actions"] = ActionMap(
            ["OkCancelActions", "DirectionActions"],
            {"cancel": self.close, "ok": self.close,
             "down": self.next, "right": self.next, "up": self.prev, "left": self.prev}, -1)
        self.onLayoutFinish.append(self.start)

    def start(self):
        try:
            self["logo"].instance.setPixmapFromFile(LOGO)
        except Exception:
            pass
        self["head"].setText("CineBox - %s" % tr("help"))
        self.show_()

    def show_(self):
        self["text"].setText(self.pages[self.n])
        self["page"].setText("%d / %d" % (self.n + 1, len(self.pages)))
        self["hint"].setText("UP / DOWN: %s     OK / BACK: %s" % (tr("help_page"), tr("help_close")))

    def next(self):
        self.n = (self.n + 1) % len(self.pages)
        self.show_()

    def prev(self):
        self.n = (self.n - 1) % len(self.pages)
        self.show_()


def helpPages(text, per):
    """Split the help text into pages of at most `per` lines, at blank lines when possible."""
    pages, cur = [], []
    for block in str(text).split("\n\n"):
        lines = block.split("\n")
        if cur and len(cur) + len(lines) + 1 > per:
            pages.append("\n".join(cur))
            cur = []
        if cur:
            cur.append("")
        cur.extend(lines)
    if cur:
        pages.append("\n".join(cur))
    return pages or [""]


class CineBoxScreen(Screen):
    skin = buildMainSkin()

    def __init__(self, session):
        self.tOpen = time.time()
        self.cfg = loadCfg()
        setLang(self.cfg.get("lang", "en"))
        setTheme(self.cfg.get("theme", "midnight"))
        self.skin = themed(type(self).skin)
        Screen.__init__(self, session)
        self.base = baseDir()
        self.cdir = cacheDir()
        self.meta = loadJson(os.path.join(self.cdir, "meta.json"))
        try:
            if repairPosterPaths(self.meta, self.cdir):
                saveJson(os.path.join(self.cdir, "meta.json"), self.meta)
        except Exception:
            logError()
        self.resume = {}
        self.watched = {}
        self.movies = []
        self.series = []
        self.songs = []
        self.coverQueue = []
        self.coverBusy = False
        self.coverMiss = set()
        self.tab = "movies"
        self.query = ""
        self.view = []
        self.genre = None
        self.gqueue, self.gbusy, self.gtotal, self.gopen, self.gfail = [], False, 0, False, 0
        self.idx = 0
        self.scanning = False
        self.queue = []
        self.fetching = False
        self.failures = 0
        self.errShown = False
        self.lastErr = ""
        self.lastIdx = 0
        self.focus = "grid"        # "grid" or "head" (top bar, via UP key)
        self.hidx = 0

        PLAY_CTX["fn"] = self.playInfoFor
        self["logo"] = Pixmap()
        self["hsel"] = Pixmap()
        self["pill"] = Pixmap()
        self["tab_movies"] = Label("")
        self["tab_series"] = Label("")
        self["tab_cont"] = Label("")
        self["tab_music"] = Label("")
        self["search"] = Label("")
        self["menu"] = Label("")
        self["page"] = Label("")
        self["clock"] = Label("")
        self["sel"] = Pixmap()
        self["ver"] = Label("")
        self["ip_bg"] = Pixmap()
        for n in ("ip_title", "ip_meta", "ip_over"):
            self[n] = Label("")
        for i in range(PER_PAGE):
            self["cb%d" % i] = Pixmap()
            self["cp%d" % i] = Pixmap()
            self["cr%d" % i] = Label("")
            self["cg%d" % i] = Label("")
            self["cf%d" % i] = Label("")
            self["cw%d" % i] = Label("")
            self["ct%d" % i] = Label("")
            self["cs%d" % i] = Label("")
        for n in ("b_red", "b_green", "b_yellow", "b_blue", "status"):
            self[n] = Label("")
        for c, _fg in BTN_COLORS:
            self["bp_" + c] = Pixmap()

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions", "DirectionActions",
             "MenuActions", "NumberActions", "ChannelSelectBaseActions",
             "InfobarActions", "InfobarSubtitleSelectionActions"],
            {
                "ok": self.ok, "cancel": self.cancel,
                "red": self.searchKey, "green": self.subsKey,
                "yellow": self.switchTab, "blue": self.cycleSort,
                "menu": self.settings, "info": self.details,
                "showEventInfo": self.details, "InfoPressed": self.details,
                "1": lambda: self.setTab("movies"),
                "2": lambda: self.setTab("series"),
                "3": lambda: self.setTab("cont"),
                "4": lambda: self.setTab("music"),
                "5": self.toggleWatched, "6": self.details,
                "0": self.deleteSelected,
                "7": self.genreKey, "9": self.helpKey,
                "left": self.left, "right": self.right,
                "up": self.up, "down": self.down,
                "nextBouquet": self.pageNext, "prevBouquet": self.pagePrev,
                "showEPGList": self.details,
                "subtitleSelection": self.subsKey,   # SUBT key on the remote
            }, -1)

        self.picloads = []
        self.picConns = []
        for i in range(PER_PAGE):
            pl = ePicLoad()
            cb = (lambda *a, i=i: self.onCellPic(i))
            try:
                self.picConns.append(pl.PictureData.connect(cb))
            except Exception:
                pl.PictureData.get().append(cb)
            self.picloads.append(pl)

        self.clockTimer = Tmr(self.tickClock)
        self.onLayoutFinish.append(self.start)
        self.onClose.append(self.cleanup)

    # ------------------------------------------------------------ lifecycle
    def _step(self, fn, *a):
        try:
            fn(*a)
        except Exception:
            if RAISE:
                raise
            logError()

    INFO_KEYS = (358, 365)               # KEY_INFO, KEY_EPG (some images eat the action)

    def infoKeyHook(self, key, flag):
        try:
            if key in self.INFO_KEYS and self.session.current_dialog is self:
                if flag == 0:
                    self.details()
                return 1
        except Exception:
            logError()
        return 0

    def start(self):
        try:
            if eActionMap:
                eActionMap.getInstance().bindAction("", -0x7FFFFFFF, self.infoKeyHook)
        except Exception:
            pass
        # UI first: every step is isolated so one failure cannot blank the screen
        try:
            self["logo"].instance.setPixmapFromFile(LOGO)
        except Exception:
            pass
        w, h, sc = POSTER_W, POSTER_H, (1, 1)
        try:
            size = self["cp0"].instance.size()
            w, h = size.width(), size.height()
        except Exception:
            pass
        try:
            sc = AVSwitch().getFramebufferScale()
        except Exception:
            pass
        for pl in self.picloads:
            self._step(pl.setPara, (w, h, sc[0], sc[1], 0, 1, "#00000000"))
        self._step(self.clockTimer.start, 20000, False)
        self._step(self["ver"].setText, "v" + VERSION)
        self._step(self.tickClock)
        self._step(self.applyLang)
        self._step(self.rescan)
        self._step(self.checkCfg)
        self._step(self.autoUpdate)
        self._step(self.firstRunNotice)

    def checkCfg(self):
        state, msg = cfgState()
        if state == "missing":
            saveCfg(self.cfg)
        elif state == "invalid":
            self.session.open(MessageBox, tr("cfg_bad") + "\n" + msg[:120],
                              MessageBox.TYPE_ERROR, timeout=10)
        elif unknownFields():
            self.session.open(MessageBox,
                              tr("cfg_unknown") % len(unknownFields()),
                              MessageBox.TYPE_ERROR, timeout=12)

    def cleanup(self):
        self.clockTimer.stop()
        self.queue = []
        try:
            if eActionMap:
                eActionMap.getInstance().unbindAction("", self.infoKeyHook)
        except Exception:
            pass

    def tickClock(self):
        self["clock"].setText(time.strftime("%H:%M"))

    def applyLang(self):
        self["tab_movies"].setText(tr("movies"))
        self["tab_series"].setText(tr("series"))
        self["tab_cont"].setText(tr("cont"))
        self["tab_music"].setText(tr("music"))
        self["b_red"].setText(tr("search"))
        self["b_green"].setText("YouTube" if self.tab == "music" else tr("subs"))
        self["b_yellow"].setText(tr(self.nextTab()))
        self["b_blue"].setText("%s: %s" % (tr("sort"),
                                           tr(self.cfg.get("sort", "az"))))
        self["menu"].setText(tr("settings"))
        self.updateTabs()
        self.updateSearchBox()

    def updateTabs(self):
        _n, x, _y, w, _h = HEAD_ITEMS[TAB_IDS.index(self.tab)]
        moveWidget(self["pill"], x, 16)
        resizeWidget(self["pill"], w, 40)
        setPixFile(self["pill"], "pill", w, 40)
        self.updateFocus()

    # ----------------------------------------- remote focus: grid <-> top bar
    def updateFocus(self):
        """Show the focus frame on the top-bar item, or on the grid cell."""
        if self.focus == "head":
            name, x, y, w, h = HEAD_ITEMS[self.hidx]
            moveWidget(self["hsel"], x - 3, y - 3)
            resizeWidget(self["hsel"], w + 6, h + 6)
            setPixFile(self["hsel"], "hsel", w + 6, h + 6)
            self["hsel"].show()
            self["sel"].hide()
        else:
            self["hsel"].hide()
            if self.curItem():
                self["sel"].show()

    def enterHead(self):
        self.focus = "head"
        self.hidx = TAB_IDS.index(self.tab)
        self.updateFocus()
        self["status"].setText("%s  /  %s  /  %s  /  %s" % (
            tr("movies"), tr("series"), tr("cont"), tr("music")))

    def leaveHead(self):
        self.focus = "grid"
        self.updateFocus()
        self.updateSelection()

    def headMove(self, d):
        self.hidx = max(0, min(len(HEAD_ITEMS) - 1, self.hidx + d))
        name = HEAD_ITEMS[self.hidx][0]
        if name in TAB_IDS:
            self.setTab(name)         # tabs switch as the focus moves
        self.updateFocus()

    def headOk(self):
        name = HEAD_ITEMS[self.hidx][0]
        if name in TAB_IDS:
            self.leaveHead()
        elif name == "search":
            self.searchKey()
        else:
            self.settings()

    def updateSearchBox(self):
        q = self.query
        self["search"].setText("  %s: %s" % (tr("search"), q) if q
                               else "  %s ..." % tr("search"))

    # ---------------------------------------------------------- the library
    def rescan(self):
        if self.scanning:
            return
        if not self.base:
            self.movies, self.series, self.songs = [], [], []
            self["status"].setText(tr("no_hdd"))
            self.rebuildView()
            return
        self.scanning = True
        self["status"].setText(tr("scanning"))
        base = self.base
        d = threads.deferToThread(lambda: scanLibrary(base) + (songItems(base),))
        d.addCallback(self.scanDone)
        d.addErrback(self.scanFail)

    def scanDone(self, res):
        self.scanning = False
        self.movies, self.series = res[0], res[1]
        self.songs = res[2] if len(res) > 2 else []
        self.resume = loadJson(RESUME_FILE)
        self.lengths = loadJson(LEN_FILE)
        self.watched = loadJson(WATCHED_FILE)
        self.rebuildView(keepKey=None)

    def scanFail(self, failure):
        self.scanning = False
        self["status"].setText("scan error")

    def continueItems(self):
        out = [m for m in self.movies
               if m["path"] in self.resume and m["path"] not in self.watched]
        out += [x for x in self.series
                if any(e["path"] in self.resume for e in x["episodes"])]
        return out

    def currentItems(self):
        if self.tab == "cont":
            return self.continueItems()
        if self.tab == "music":
            return self.songs
        return self.movies if self.tab == "movies" else self.series

    def rebuildView(self, keepKey=None):
        if self.query:                  # one search box for movies, series and music
            q = self.query
            pool = list(self.movies) + list(self.series) + list(self.songs)
            items = [i for i in pool if matchQuery(i, q, self.meta)]
        else:
            items = self.currentItems()
        if self.genre:
            items = [i for i in items if self.genre in itemGenres(i, self.meta)]
        self.view = sortItems(items, self.cfg.get("sort", "az"), self.meta)
        self.idx = 0
        if keepKey:
            for n, it in enumerate(self.view):
                if it["key"] == keepKey:
                    self.idx = n
                    break
        self.drawPage()
        if self.query:
            self["status"].setText((tr("res_found") if self.view else tr("res_none"))
                                   % ((len(self.view), self.query) if self.view else (self.query,)))
        elif self.genre:
            self["status"].setText(tr("genre_active") % genreName(self.genre))
        elif self.tab == "cont" and not self.view:
            self["status"].setText(tr("none_cont"))

    # ----------------------------------------------------------------- draw
    def openMusic(self):
        self.session.open(MusicScreen, self.base)

    def toggleWatched(self):
        it = self.curItem()
        if not it or it["kind"] == "music":
            return
        paths = [it["path"]] if it["kind"] == "movie" else \
            [e["path"] for e in it["episodes"]]
        flag = not isWatched(it, self.watched)
        setWatched(paths, flag)
        if flag:
            for pth in paths:
                setResume(pth, None)
        self.resume = loadJson(RESUME_FILE)
        self.lengths = loadJson(LEN_FILE)
        self.watched = loadJson(WATCHED_FILE)
        keep = it["key"]
        self.rebuildView(keepKey=keep)

    def deleteSelected(self):
        self.askPin(self.deleteConfirm)

    def deleteConfirm(self):
        it = self.curItem()
        if not it:
            self.session.open(MessageBox, tr("del_none"), MessageBox.TYPE_INFO, timeout=3)
            return
        if it["kind"] == "music":
            paths = [it["path"]]
            msg = tr("del_movie_q") % it["title"]
        elif it["kind"] == "series":
            paths = [e["path"] for e in it["episodes"]]
            msg = tr("del_series_q") % (it["title"], len(paths))
        else:
            paths = [it["path"]]
            msg = tr("del_movie_q") % it["title"]
        self.session.openWithCallback(
            lambda ans: self.doDelete(it, paths) if ans else None,
            MessageBox, msg, MessageBox.TYPE_YESNO, default=False)

    def doDelete(self, it, paths):
        base = os.path.realpath(self.base or "/nonexistent")
        failed = []
        for f in paths:
            real = os.path.realpath(f)
            if not real.startswith(base + os.sep):       # never leave the library
                failed.append(os.path.basename(f))
                continue
            stem = os.path.splitext(f)[0]
            related = [f, f + ".meta", f + ".cuts", f + ".ap", f + ".sc", f + ".eit"]
            related += findSubFiles(f)
            related += [stem + e for e in (".jpg", ".png", ".nfo", ".eit")]
            for g in related:
                try:
                    if os.path.isfile(g):
                        os.remove(g)
                except Exception:
                    if g == f:
                        failed.append(os.path.basename(f))
            for fn in (RESUME_FILE, DELAY_FILE):
                try:
                    d = loadJson(fn)
                    if d.pop(f, None) is not None:
                        saveJson(fn, d)
                except Exception:
                    pass
            folder = os.path.dirname(f)
            try:                       # remove the folder if it is now empty
                if os.path.realpath(folder) != base and not os.listdir(folder):
                    os.rmdir(folder)
            except Exception:
                pass
        try:
            m = self.meta.pop(it["key"], None)
            pf = (m or {}).get("poster")
            if pf and os.path.dirname(pf).startswith(self.cdir) and os.path.isfile(pf):
                os.remove(pf)
            saveJson(os.path.join(self.cdir, "meta.json"), self.meta)
        except Exception:
            pass
        self.rescan()
        self.session.open(MessageBox,
                          tr("del_fail") % ", ".join(failed) if failed
                          else tr("del_done") % it["title"],
                          MessageBox.TYPE_ERROR if failed else MessageBox.TYPE_INFO,
                          timeout=4)

    def curItem(self):
        if 0 <= self.idx < len(self.view):
            return self.view[self.idx]
        return None

    def pageOf(self, idx):
        return idx // PER_PAGE

    def drawPage(self):
        if not getattr(self, "firstDraw", False):
            self.firstDraw = True
            logError_text("library: first page drawn %.1fs after opening (%d items)"
                          % (time.time() - getattr(self, "tOpen", time.time()), len(getattr(self, "view", []) or [])))
        page = self.pageOf(self.idx)
        total = max(1, (len(self.view) + PER_PAGE - 1) // PER_PAGE)
        self["page"].setText("MENU: %s     %d / %d" % (tr("settings"),
                                                       page + 1, total))
        start = page * PER_PAGE
        self.queue = []
        self.coverQueue = []
        for i in range(PER_PAGE):
            self.drawCell(i, start + i)
            if start + i < len(self.view):
                it = self.view[start + i]
                if it["kind"] == "music":
                    if not itemPoster(it, self.meta) and it["path"] not in self.coverMiss:
                        self.coverQueue.append(it)
                    continue
                m = self.meta.get(it["key"]) or {}
                want = tmdbLang(self.cfg.get("meta_lang"))
                stale = (m.get("lang") != want or (
                    not m.get("miss") and m.get("ovv") != 2)) and not (
                    m.get("miss") and m.get("lang") == want)
                if stale and not (m.get("miss") and
                                  time.time() - m.get("ts", 0) < 86400
                                  and m.get("lang") == want):
                    self.queue.append(it)
        self.updateSelection()
        self.pumpQueue()

    def drawCell(self, i, absIdx):
        names = ("cb", "cp", "cr", "ct", "cs")
        bars = ("cg", "cf", "cw")
        if absIdx >= len(self.view):
            for n in names + bars:
                self["%s%d" % (n, i)].hide()
            return
        it = self.view[absIdx]
        for n in names:
            self["%s%d" % (n, i)].show()
        frac, kind = progressOf(it, self.resume, getattr(self, "lengths", {}), self.watched)
        for n in bars:
            self["%s%d" % (n, i)].hide()
        if kind:
            self["cg%d" % i].show()
            if kind == "done":
                self["cw%d" % i].show()
            else:
                resizeWidget(self["cf%d" % i], max(4, int(132 * frac)), 4)
                self["cf%d" % i].show()
        m = self.meta.get(it["key"]) or {}
        rating = m.get("rating")
        if rating:
            self["cr%d" % i].setText("%.1f" % float(rating))
            self["cr%d" % i].show()
        else:
            self["cr%d" % i].setText("")
            self["cr%d" % i].hide()
        self["ct%d" % i].setText(m.get("name") or it["title"])
        self["cs%d" % i].setText(itemSubText(it, self.meta, self.resume, self.watched))
        try:
            self.picloads[i].startDecode(itemPoster(it, self.meta) or PLACEHOLDER)
        except Exception:
            pass

    def onCellPic(self, i):
        try:
            ptr = self.picloads[i].getData()
            w = self["cp%d" % i]
            if ptr and w.instance:
                w.instance.setPixmap(ptr)
        except Exception:
            pass

    def setAlign(self, name, text):
        try:
            rtl = any("\u0600" <= ch <= "\u06ff" for ch in text)
            self[name].instance.setHAlign(eLabel.alignRight if rtl else eLabel.alignLeft)
        except Exception:
            pass

    def updateInfo(self, it):
        if not it:
            for n in ("ip_title", "ip_meta", "ip_over"):
                self[n].setText("")
            return
        m = self.meta.get(it["key"]) or {}
        title = m.get("name") or it["title"]
        bits = []
        year = m.get("year") or it.get("year")
        if year:
            bits.append(str(year))
        if m.get("rating"):
            bits.append("* %.1f" % float(m["rating"]))
        if it["kind"] == "music":
            if it.get("artist"):
                bits.append(it["artist"])
        elif it["kind"] == "series":
            n = len(it["episodes"])
            bits.append("%d %s" % (n, tr("episodes") if n != 1 else tr("episode")))
        else:
            rp = self.resume.get(it["path"])
            if rp:
                bits.append("%s %s" % (tr("resume"), fmtTime(rp)))
        over = (itemSummary(it, self.meta) or "").strip() or tr("details_none")
        if len(over) > 620:
            over = over[:620].rsplit(" ", 1)[0] + " ..."
        self["ip_title"].setText(title)
        self["ip_meta"].setText("   ".join(bits))
        self["ip_over"].setText(over)
        self.setAlign("ip_title", title)
        self.setAlign("ip_over", over)

    def updateSelection(self):
        it = self.curItem()
        self.updateInfo(it)
        if not it:
            self["sel"].hide()
            if self.scanning:
                pass
            elif self.base:
                self["status"].setText(tr("empty"))
            return
        pos = self.idx % PER_PAGE
        x, y = cellXY(pos)
        moveWidget(self["sel"], x - 3, y - 3)
        if self.focus == "head":
            self["sel"].hide()
        else:
            self["sel"].show()
        m = self.meta.get(it["key"]) or {}
        bits = [it["title"]]
        if m.get("year") or it.get("year"):
            bits.append(str(m.get("year") or it.get("year")))
        if m.get("rating"):
            bits.append("*%.1f" % float(m["rating"]))
        self["status"].setText("   |   ".join(bits))

    # ------------------------------------------------------------ navigation
    def moveTo(self, newIdx):
        n = len(self.view)
        if n == 0:
            return
        newIdx = max(0, min(n - 1, newIdx))
        if newIdx == self.idx:
            return
        oldPage = self.pageOf(self.idx)
        self.idx = newIdx
        if self.pageOf(newIdx) != oldPage:
            self.drawPage()
        else:
            self.updateSelection()

    def left(self):
        if self.focus == "head":
            self.headMove(-1)
        else:
            self.moveTo(self.idx - 1)

    def right(self):
        if self.focus == "head":
            self.headMove(1)
        else:
            self.moveTo(self.idx + 1)

    def up(self):
        if self.focus == "head":
            return
        if self.idx - COLS >= 0:
            self.moveTo(self.idx - COLS)
        else:
            self.enterHead()          # top row + UP -> top bar sections

    def down(self):
        if self.focus == "head":
            self.leaveHead()
            return
        n = len(self.view)
        if self.idx + COLS < n:
            self.moveTo(self.idx + COLS)
        elif (self.idx // COLS) < ((n - 1) // COLS):
            self.moveTo(n - 1)

    def pageNext(self):
        self.moveTo(min(len(self.view) - 1,
                        (self.pageOf(self.idx) + 1) * PER_PAGE))

    def pagePrev(self):
        self.moveTo(max(0, (self.pageOf(self.idx) - 1) * PER_PAGE))

    def cancel(self):
        if self.focus == "head":
            self.leaveHead()
        elif self.query:
            self.query = ""
            self.updateSearchBox()
            self.rebuildView()
        elif self.genre:
            self.genre = None
            self.rebuildView()
        else:
            self.close()

    # ------------------------------------------------------------- tabs/sort
    def setTab(self, tab):
        if tab == self.tab:
            return
        self.tab = tab
        self.applyLang()
        self.rebuildView()

    def nextTab(self):
        return TAB_IDS[(TAB_IDS.index(self.tab) + 1) % len(TAB_IDS)]

    def switchTab(self):
        self.setTab(self.nextTab())

    def cycleSort(self):
        cur = self.cfg.get("sort", "az")
        nxt = SORTS[(SORTS.index(cur) + 1) % len(SORTS)] if cur in SORTS else "az"
        self.cfg = updateCfg(sort=nxt)
        it = self.curItem()
        self.applyLang()
        self.rebuildView(keepKey=it["key"] if it else None)

    # ----------------------------------------------------------------- search
    def searchKey(self):
        self.session.openWithCallback(
            self.searchDone, VirtualKeyBoard, title=tr("search"),
            text=self.query)

    def searchDone(self, text=None):
        if text is None:
            return
        self.query = text.strip()
        self.updateSearchBox()
        self.rebuildView()

    # --------------------------------------------------------------- actions
    def ok(self):
        if self.focus == "head":
            self.headOk()
            return
        it = self.curItem()
        if not it:
            return
        self.lastIdx = self.idx
        if it["kind"] == "music":
            songs = [{"path": i["path"], "title": i["title"], "artist": i["artist"]}
                     for i in self.view if i["kind"] == "music"]
            start = 0
            for n, t in enumerate(songs):
                if t["path"] == it["path"]:
                    start = n
                    break
            self.session.openWithCallback(self.afterPlay, MusicScreen, self.base,
                                          songs, start)
        elif it["kind"] == "movie":
            playlist = [(i["title"], i["path"]) for i in self.view
                        if i["kind"] == "movie"]
            idx = 0
            for n, (t, p) in enumerate(playlist):
                if p == it["path"]:
                    idx = n
                    break
            playWithResume(self.session, playlist, idx, self.resume,
                           self.afterPlay)
        else:
            self.session.openWithCallback(
                self.afterPlay, SeriesScreen, it, self.meta,
                itemPoster(it, self.meta))

    def afterPlay(self, *args):
        self.resume = loadJson(RESUME_FILE)
        self.lengths = loadJson(LEN_FILE)
        self.watched = loadJson(WATCHED_FILE)
        self.drawPage()

    def subsKey(self):
        it = self.curItem()
        if self.tab == "music" and not it:
            self.openMusic()
            return
        if not it:
            return
        if it["kind"] == "music":
            self.openMusic()
            return
        if it["kind"] == "series":
            self.ok()
            return
        subtitleFlow(self.session, it["title"], it["path"])

    def details(self):
        it = self.curItem()
        if not it or it["kind"] == "music":
            return
        self.session.openWithCallback(self.detailDone, DetailScreen, it, self.meta,
                                      self.resume, self.watched, self.cdir)

    def detailDone(self, act=None):
        if act == "play":
            self.ok()
        elif act == "subs":
            self.subsKey()
        elif act == "watch":
            self.toggleWatched()

    # --------------------------------------------------- background posters
    def pumpCovers(self):
        if self.coverBusy or not self.coverQueue:
            return
        it = self.coverQueue.pop(0)
        self.coverBusy = True
        d = threads.deferToThread(musicCoverJob, it, self.cdir)
        d.addCallback(lambda res, k=it["key"], p=it["path"]: self.gotCover(k, p, res))
        d.addErrback(lambda f, p=it["path"]: self.gotCover(None, p, None))

    def gotCover(self, key, path, res):
        self.coverBusy = False
        if not res:
            self.coverMiss.add(path)
        if key:
            page = self.pageOf(self.idx)
            for i in range(PER_PAGE):
                a = page * PER_PAGE + i
                if a < len(self.view) and self.view[a]["key"] == key:
                    self.drawCell(i, a)
        self.pumpCovers()

    def pumpQueue(self):
        self.pumpCovers()
        if not self.fetching:
            self.cfg = loadCfg()      # keys edited from outside apply at once
        key = str(self.cfg.get("tmdb_key", "")).strip()
        if (self.fetching or not self.queue or not key
                or str(self.cfg.get("auto_posters", "1")) != "1"):
            return
        it = self.queue.pop(0)
        self.fetching = True
        item = {"kind": it["kind"], "title": it["title"], "key": it["key"],
                "year": it.get("year", "")}
        d = threads.deferToThread(tmdbItem, key, item,
                                  tmdbLang(self.cfg.get("meta_lang")), self.cdir)
        d.addCallback(lambda res, k=it["key"]: self.gotMeta(k, res))
        d.addErrback(self.metaFail)

    def gotMeta(self, key, res):
        self.fetching = False
        self.failures = 0
        self.meta[key] = res
        if res.get("miss"):
            self["status"].setText("%s %s" % (tr("no_match"), key.split("/")[-1][:50]))
        saveJson(os.path.join(self.cdir, "meta.json"), self.meta)
        page = self.pageOf(self.idx)
        start = page * PER_PAGE
        for i in range(PER_PAGE):
            a = start + i
            if a < len(self.view) and self.view[a]["key"] == key:
                self.drawCell(i, a)
        self.updateSelection()
        self.pumpQueue()

    def metaFail(self, failure):
        self.fetching = False
        self.failures += 1
        try:
            self.lastErr = failure.getErrorMessage()
        except Exception:
            self.lastErr = "?"
        if self.failures >= 3:
            self.queue = []
            if not self.errShown:
                self.errShown = True
                self["status"].setText("%s: %s" % (tr("net_err"), str(self.lastErr)[:70]))
        else:
            self.pumpQueue()

    def fetchSelected(self):
        self.cfg = loadCfg()
        it = self.curItem()
        key = str(self.cfg.get("tmdb_key", "")).strip()
        if not it:
            return
        if not key:
            self.session.open(MessageBox, tr("need_tmdb"),
                              MessageBox.TYPE_INFO, timeout=6)
            return
        (self.meta.get(it["key"]) or {}).pop("miss", None)
        self.meta.pop(it["key"], None)
        self.failures = 0
        self.errShown = False
        self.queue.insert(0, it)
        self.pumpQueue()

    # ----------------------------------------------------------------- genres
    def genreKey(self):
        key = str(loadCfg().get("tmdb_key", "")).strip()
        pool = [i for i in (list(self.movies) + list(self.series))]
        missing = [i for i in pool if (self.meta.get(i["key"]) or {}).get("id")
                   and "genre_ids" not in self.meta[i["key"]]]
        if missing and key and not self.gbusy:
            self.gqueue, self.gtotal, self.gopen, self.gfail = missing, len(missing), True, 0
            self.pumpGenres()
            return
        self.showGenres()

    def pumpGenres(self):
        key = str(loadCfg().get("tmdb_key", "")).strip()
        if self.gbusy:
            return
        if not self.gqueue:
            saveJson(os.path.join(self.cdir, "meta.json"), self.meta)
            if self.gopen:
                self.gopen = False
                self.showGenres()
            return
        it = self.gqueue.pop(0)
        self.gbusy = True
        self["status"].setText(tr("genre_sync") % (self.gtotal - len(self.gqueue), self.gtotal))
        mid = self.meta[it["key"]].get("id")
        d = threads.deferToThread(tmdbGenreIds, key, it["kind"], mid)
        d.addCallback(lambda ids, k=it["key"]: self.gotGenres(k, ids))
        d.addErrback(self.genreFail)

    def gotGenres(self, key, ids):
        self.gbusy = False
        self.gfail = 0
        if key in self.meta:
            self.meta[key]["genre_ids"] = ids
        if (self.gtotal - len(self.gqueue)) % 15 == 0:
            saveJson(os.path.join(self.cdir, "meta.json"), self.meta)
        self.pumpGenres()

    def genreFail(self, failure):
        self.gbusy = False
        self.gfail += 1
        if self.gfail >= 3:
            self.gqueue = []
            self.gopen = False
            saveJson(os.path.join(self.cdir, "meta.json"), self.meta)
            self["status"].setText(tr("net_err"))
        else:
            self.pumpGenres()

    def showGenres(self):
        pool = list(self.movies) + list(self.series)
        if self.tab == "movies":
            pool = list(self.movies)
        elif self.tab == "series":
            pool = list(self.series)
        counts = genreCounts(pool, self.meta)
        if not counts:
            self.session.open(MessageBox, tr("genre_none"), MessageBox.TYPE_INFO, timeout=8)
            return
        entries = [(tr("genre_all"), None)] + [
            ("%s  (%d)" % (genreName(g), n), g)
            for g, n in sorted(counts.items(), key=lambda kv: genreName(kv[0]).lower())]
        self.session.openWithCallback(self.genrePicked, ChoiceBox,
                                      title=tr("genre_title"), list=entries)

    def genrePicked(self, choice=None):
        if choice is None:
            return
        self.genre = choice[1]
        self.rebuildView()

    # ----------------------------------------------------------------- updates
    def updFile(self):
        return os.path.join(self.cdir, "update.json")

    def firstRunNotice(self):
        """Once: explain where to get the free TMDB key when none is set."""
        if str(loadCfg().get("tmdb_key", "")).strip():
            return
        f = os.path.join(self.cdir, "firstrun.json")
        if loadJson(f).get("key_notice"):
            return
        saveJson(f, {"key_notice": 1})
        self.session.open(MessageBox, tr("key_notice"), MessageBox.TYPE_INFO, timeout=0)

    def autoUpdate(self):
        if str(loadCfg().get("auto_update", "1")) != "1":
            return
        st = loadJson(self.updFile())
        if time.time() - float(st.get("ts", 0) or 0) < UPDATE_EVERY:
            return
        self.checkUpdate(manual=False)

    def checkUpdate(self, manual=True):
        d = threads.deferToThread(fetchLatest)
        d.addCallback(lambda info: self.gotLatest(info, manual))
        d.addErrback(lambda f: self.latestFail(f, manual))

    def latestFail(self, failure, manual):
        if manual:
            self.session.open(MessageBox, tr("upd_fail"), MessageBox.TYPE_INFO, timeout=10)

    def gotLatest(self, info, manual):
        st = loadJson(self.updFile())
        st["ts"] = time.time()
        saveJson(self.updFile(), st)
        skipped = (info["version"] == st.get("skip")
                   and time.time() - float(st.get("skip_ts", 0) or 0) < SKIP_FOR)
        if updateAvailable(info) and (manual or not skipped):
            self.session.openWithCallback(
                lambda ok, i=info: self.startUpdate(i) if ok else self.skipUpdate(i),
                MessageBox, tr("upd_new") % (info["version"], VERSION), MessageBox.TYPE_YESNO)
        elif manual:
            self.session.open(MessageBox, tr("upd_latest") % VERSION, MessageBox.TYPE_INFO, timeout=6)

    def skipUpdate(self, info):
        st = loadJson(self.updFile())
        st["skip"] = info["version"]
        st["skip_ts"] = time.time()
        saveJson(self.updFile(), st)

    def startUpdate(self, info):
        self["status"].setText(tr("upd_dl"))
        d = threads.deferToThread(self.doUpdate, info)
        d.addCallback(self.updateDone)
        d.addErrback(lambda f: self.session.open(MessageBox, tr("upd_err") % str(f.getErrorMessage())[:200],
                                                 MessageBox.TYPE_ERROR))

    def doUpdate(self, info):
        pkg = downloadUpdate(info)
        try:                       # safety copy of settings and data before replacing the plugin
            makeBackup(PRE_UPDATE_BACKUP)
        except Exception:
            logError()
        return installPackage(pkg)

    def updateDone(self, res):
        code, out = res
        if code == 0:
            self.session.openWithCallback(self.restartGui, MessageBox, tr("upd_restart"),
                                          MessageBox.TYPE_YESNO)
        else:
            self.session.open(MessageBox, tr("upd_err") % out[-200:], MessageBox.TYPE_ERROR)

    def restartGui(self, ok=False):
        if ok:
            from Screens.Standby import TryQuitMainloop
            self.session.open(TryQuitMainloop, 3)

    # -------------------------------------------------------------------- help
    def helpKey(self):
        self.session.open(HelpScreen)

    # -------------------------------------------------------------- settings
    def settings(self):
        self.settSection = None
        self.askPin(self.settingsMenu)

    SECTIONS = ("general", "display", "subs", "tmdb", "security", "tools")

    def playInfoFor(self, path):
        """What the player's info bar shows about a file (called from the player)."""
        for it in list(self.movies) + list(self.series):
            if it.get("path") == path or any(e.get("path") == path
                                             for e in (it.get("episodes") or [])):
                break
        else:
            return {}
        m = self.meta.get(it["key"]) or {}
        cfg = loadCfg()
        det = loadJson(os.path.join(self.cdir, "details.json")).get(
            "%s|%s" % (it["key"], tmdbLang(cfg.get("meta_lang")))) or {}
        return {"poster": itemPoster(it, self.meta),
                "overview": m.get("overview") or itemSummary(it, {}) or "",
                "rating": m.get("rating"), "year": m.get("year") or it.get("year"),
                "genre": ", ".join((det.get("genres") or [])[:2]),
                "kind": tr("movies") if it["kind"] == "movie" else tr("series")}

    def settingsMenu(self, section=None):
        """Top level = sections; each section opens its own short list."""
        self.cfg = loadCfg()          # pick up edits made from telnet/FTP
        if section is None:
            section = getattr(self, "settSection", None)
        self.settSection = section
        if not section:
            items = [(tr("sett_" + k), "_sec_" + k) for k in self.SECTIONS]
            self.session.openWithCallback(self.settingPicked, ChoiceBox,
                                          title=tr("settings_title"), list=items)
            return
        items = self.sectionItems(section)
        items.append((tr("sett_back"), "_sec_"))
        self.session.openWithCallback(self.settingPicked, ChoiceBox,
                                      title=tr("sett_" + section), list=items)

    def shownValue(self, key):
        val = str(self.cfg.get(key, ""))
        if key in SECRET_FIELDS and val:
            return "*" * min(len(val), 8)
        if len(val) > 14:
            return val[:6] + "..." + val[-4:]
        return val or "-"

    def sectionItems(self, section):
        c = self.cfg
        items = []
        if section == "general":
            items = [(tr("mark_watched"), "_watched"),
                     (tr("del_item"), "_delete"),
                     (tr("rename"), "_rename"),
                     (tr("rescan"), "_rescan"),
                     ("%s:  %s" % (tr("upd_auto"), tr("on") if str(c.get("auto_update", "1")) == "1"
                                   else tr("off")), "auto_update")]
        elif section == "display":
            items = [("%s:  %s" % (tr("language"), dict(LANGS).get(c.get("lang", "en"))),
                      "lang"),
                     ("%s:  %s" % (tr("theme"),
                                   THEMES.get(c.get("theme"), THEMES["midnight"])[0]),
                      "theme"),
                     ("%s:  %s" % (tr("splash"), tr("on") if str(c.get("splash", "1")) == "1"
                                   else tr("off")), "splash"),
                     ("%s:  %s" % (tr("btn_style"), tr("btn_" + str(c.get("btn_style", "auto")))),
                      "btn_style"),
                     ("%s:  %s" % (tr("osd_clock"), {"24": "24 h", "12": "12 h"}.get(
                         str(c.get("osd_clock", "24")), tr("off"))), "osd_clock"),
                     ("%s:  %s" % (tr("osd_blur"), tr("on") if str(c.get("osd_blur", "1")) == "1"
                                   else tr("off")), "osd_blur"),
                     ("%s:  %s" % (tr("pause_bd"), tr("on") if str(c.get("pause_backdrop", "0")) == "1"
                                   else tr("off")), "pause_backdrop")]
        elif section == "subs":
            for key in ("sub_langs", "subdl_key", "os_key", "os_user", "os_pass"):
                items.append(("%s:  %s" % (tr(key), self.shownValue(key)), key))
            items.append((tr("sett_sub_prefs"), "_subreset"))
        elif section == "tmdb":
            items.append(("%s:  %s" % (tr("tmdb_key"), self.shownValue("tmdb_key")),
                          "tmdb_key"))
            ml = str(c.get("meta_lang", "ar"))
            items.append(("%s:  %s" % (tr("meta_lang"),
                                       tr("meta_auto") if ml == "auto"
                                       else dict(LANGS).get(ml, ml)), "meta_lang"))
            on = str(c.get("auto_posters", "1")) == "1"
            items.append(("%s:  %s" % (tr("auto_posters"),
                                       tr("on") if on else tr("off")),
                          "auto_posters"))
            items.append((tr("fetch_info"), "_fetch"))
            items.append((tr("test_tmdb"), "_tmdbtest"))
        elif section == "security":
            items = [(tr("pin") + ":  " + ("***" if c.get("pin") else "-"), "_pin"),
                     (tr("backup"), "_backup"),
                     (tr("restore"), "_restore")]
        elif section == "tools":
            items = [(tr("upd_check"), "_update"),
                     (tr("diagnostics"), "_diag"),
                     (tr("errlog"), "_errlog"),
                     (tr("help"), "_help"),
                     (tr("about"), "_about")]
        return items

    def settingPicked(self, sel):
        if not sel:
            if getattr(self, "settSection", None):
                self.settSection = None
                self.settingsMenu()      # EXIT inside a section -> back to sections
            return
        key = sel[1]
        if key.startswith("_sec_"):
            self.settSection = key[5:] or None
            self.settingsMenu(self.settSection)
            return
        if key == "_subreset":
            try:
                saveJson(SUBPREF_FILE, {})
            except Exception:
                logError()
            self.session.open(MessageBox, tr("sett_sub_reset_ok"),
                              MessageBox.TYPE_INFO, timeout=2)
            self.settingsMenu()
            return
        if key == "_watched":
            self.toggleWatched()
        elif key == "_delete":
            self.deleteConfirm()
        elif key == "lang":
            self.session.openWithCallback(
                self.langPicked, ChoiceBox, title=tr("language"),
                list=[(name, code) for code, name in LANGS])
        elif key == "theme":
            self.session.openWithCallback(
                self.themePicked, ChoiceBox, title=tr("theme"),
                list=[(THEMES[k][0], k) for k in THEME_ORDER])
        elif key == "meta_lang":
            self.session.openWithCallback(
                self.metaLangPicked, ChoiceBox, title=tr("meta_lang"),
                list=[(n, c) for c, n in LANGS] + [(tr("meta_auto"), "auto")])
        elif key == "auto_posters":
            cur = str(loadCfg().get("auto_posters", "1")) == "1"
            self.cfg = updateCfg(auto_posters="0" if cur else "1")
            self.pumpQueue()
            self.settingsMenu()
        elif key == "btn_style":
            order = ("auto", "solid", "image")
            cur = str(loadCfg().get("btn_style", "auto"))
            nxt = order[(order.index(cur) + 1) % 3] if cur in order else "auto"
            self.cfg = updateCfg(btn_style=nxt)
            self.session.open(MessageBox, tr("btn_restart"), MessageBox.TYPE_INFO, timeout=4)
            self.settingsMenu()
        elif key == "osd_clock":
            order = ("24", "12", "0")
            cur = str(loadCfg().get("osd_clock", "24"))
            self.cfg = updateCfg(osd_clock=order[(order.index(cur) + 1) % 3] if cur in order else "24")
            self.settingsMenu()
        elif key in ("osd_blur", "pause_backdrop"):
            dflt = "1" if key == "osd_blur" else "0"
            cur = str(loadCfg().get(key, dflt)) == "1"
            self.cfg = updateCfg(**{key: "0" if cur else "1"})
            self.settingsMenu()
        elif key == "auto_update":
            cur = str(loadCfg().get("auto_update", "1")) == "1"
            self.cfg = updateCfg(auto_update="0" if cur else "1")
            self.settingsMenu()
        elif key == "_update":
            self.checkUpdate(manual=True)
        elif key == "splash":
            cur = str(loadCfg().get("splash", "1")) == "1"
            self.cfg = updateCfg(splash="0" if cur else "1")
            self.settingsMenu()
        elif key == "_diag":
            self.session.openWithCallback(
                lambda *a: self.settingsMenu(), MessageBox, diagnosticsText(),
                MessageBox.TYPE_INFO)
        elif key == "_tmdbtest":
            self.testTmdb()
        elif key == "_fetch":
            self.fetchSelected()
        elif key == "_rescan":
            self.rescan()
        elif key == "_help":
            self.session.open(HelpScreen)
        elif key == "_about":
            self.session.open(MessageBox, tr("about_text") % VERSION, MessageBox.TYPE_INFO)
        elif key == "_errlog":
            try:
                self.session.open(MessageBox, tr("errlog_ok") % makeErrorReport(),
                                  MessageBox.TYPE_INFO)
            except Exception as e:
                self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)
        elif key == "_backup":
            try:
                self.session.open(MessageBox, tr("backup_ok") % makeBackup(),
                                  MessageBox.TYPE_INFO)
            except Exception as e:
                self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)
        elif key == "_restore":
            try:
                restoreBackup()
                self.session.open(MessageBox, tr("restore_ok"), MessageBox.TYPE_INFO)
            except IOError:
                self.session.open(MessageBox, tr("backup_none"), MessageBox.TYPE_INFO)
            except Exception as e:
                self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)
        elif key == "_rename":
            self.renameSelected()
        elif key == "_pin":
            self.session.openWithCallback(
                lambda text: self.settingSaved("pin", "".join(ch for ch in (text or "")
                                                              if ch.isdigit()))
                if text is not None else None,
                VirtualKeyBoard, title=tr("pin_set"), text="")
        else:
            self.session.openWithCallback(
                lambda text, k=key: self.settingSaved(k, text),
                VirtualKeyBoard, title=tr("enter_value"),
                text=str(loadCfg().get(key, "")))

    def renameSelected(self):
        it = self.curItem()
        if not it or it["kind"] == "series":
            return
        path = it["path"]
        stem = os.path.splitext(os.path.basename(path))[0]

        def got(text):
            if not text or text == stem:
                return
            try:
                renameMediaFile(path, text)
                self.session.open(MessageBox, tr("rename_ok"), MessageBox.TYPE_INFO, timeout=2)
                self.rescan()
            except Exception as e:
                self.session.open(MessageBox, tr("rename_fail") % e, MessageBox.TYPE_ERROR)
        self.session.openWithCallback(got, VirtualKeyBoard, title=tr("rename"), text=stem)

    def askPin(self, then):
        """Run `then` at once, or after the parental PIN has been entered."""
        pin = str(loadCfg().get("pin", ""))
        if not pin:
            then()
            return
        from Screens.InputBox import InputBox
        from Components.Input import Input

        def got(val):
            if val is None:
                return
            if str(val).strip() == pin:
                then()
            else:
                self.session.open(MessageBox, tr("pin_wrong"), MessageBox.TYPE_ERROR, timeout=3)
        self.session.openWithCallback(got, InputBox, title=tr("pin_ask"), text="",
                                      maxSize=8, type=Input.PIN)

    def testTmdb(self):
        key = str(loadCfg().get("tmdb_key", "")).strip()
        if not key:
            self.session.open(MessageBox, tr("need_tmdb"), MessageBox.TYPE_INFO)
            return

        def work():
            out = []
            for name, url in (
                    ("api.themoviedb.org",
                     "https://api.themoviedb.org/3/search/movie?api_key=%s"
                     "&query=Inception" % key),
                    ("image.tmdb.org", None)):
                try:
                    if url is None:        # poster path taken from a real search result
                        res = json.loads(httpGet(
                            "https://api.themoviedb.org/3/search/movie?api_key=%s"
                            "&query=Inception" % key, timeout=15).decode("utf-8"))
                        pp = next(r["poster_path"] for r in res["results"]
                                  if r.get("poster_path"))
                        n = len(downloadTmdbImage(pp, ("w92",)))
                    else:
                        n = len(httpGet(url, timeout=15))
                    out.append("%s: OK (%d bytes)" % (name, n))
                except Exception as e:
                    out.append("%s: %s" % (name, e))
            return "\n".join(out)

        self.session.open(MessageBox, "TMDB ...", MessageBox.TYPE_INFO, timeout=2)
        d = threads.deferToThread(work)
        d.addCallback(lambda t: self.session.open(MessageBox, t,
                                                  MessageBox.TYPE_INFO))

    def metaLangPicked(self, sel):
        if sel:
            self.cfg = updateCfg(meta_lang=sel[1])
            self.drawPage()
        self.settingsMenu()

    def themePicked(self, sel):
        if not sel:
            self.settingsMenu()
            return
        self.cfg = updateCfg(theme=sel[1])
        setTheme(sel[1])
        self.close("reload")          # main() reopens the screen with new colours

    def langPicked(self, sel):
        if not sel:
            return
        self.cfg = updateCfg(lang=sel[1])
        setLang(sel[1])
        it = self.curItem()
        self.applyLang()
        self.rebuildView(keepKey=it["key"] if it else None)
        self.settingsMenu()

    def settingSaved(self, key, text):
        if text is None:
            return
        self.cfg = updateCfg(**{key: _clean(text)})
        if key == "tmdb_key":
            self.failures = 0
            self.errShown = False
            self.drawPage()
        self.settingsMenu()


class SplashScreen(Screen):
    """Short branded intro; any key skips it."""
    skin = """
    <screen name="MHSplash" position="0,0" size="1280,720" flags="wfNoBorder" backgroundColor="#0a0d16">
        <eLabel position="0,0" size="1280,720" backgroundColor="#0a0d16" zPosition="-11" />
        <ePixmap pixmap="@DIR@/splash_@THEME@.jpg" position="0,0" size="1280,720" scale="1" zPosition="-10" />
        <eLabel position="490,610" size="300,5" backgroundColor="#2c3550" zPosition="1" />
        <widget name="fill" position="490,610" size="0,5" backgroundColor="#ff9f1a" zPosition="2" />
        <widget name="ver" position="440,676" size="400,22" font="Regular;15" halign="center" foregroundColor="#8791ad" backgroundColor="#0a0d16" transparent="1" zPosition="2" />
    </screen>""".replace("@DIR@", PLUGIN_DIR)
    STEPS = 16

    def __init__(self, session):
        self.skin = themed(type(self).skin)
        Screen.__init__(self, session)
        self["fill"] = Label("")
        self["ver"] = Label("v%s" % VERSION)
        self.step = 0
        self.done = False
        self.t0 = time.time()
        # the OK press that launched the plugin (or its key repeat) must not skip us
        self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "DirectionActions"],
                                    {"ok": self.skip, "cancel": self.skip,
                                     "red": self.skip, "green": self.skip,
                                     "yellow": self.skip, "blue": self.skip,
                                     "left": self.skip, "right": self.skip,
                                     "up": self.skip, "down": self.skip}, -1)
        self.timer = Tmr(self.tick)
        self.onLayoutFinish.append(self.begin)

    def begin(self):
        logError_text("splash: shown (v%s)" % VERSION)
        self.picCheck()
        self.t0 = time.time()
        self.timer.start(120, False)

    def picCheck(self):
        """Write to the log whether this image can decode the splash picture."""
        f = os.path.join(PLUGIN_DIR, "splash_%s.jpg" % themeName())
        try:
            from enigma import ePicLoad
            pl = ePicLoad()
            pl.setPara([1280, 720, 1, 1, 0, 1, "#000000"])
            r = pl.startDecode(f, 0, 0, False)
            logError_text("splash: picture %s exists=%s decode=%s scale=%.2f theme=%s"
                          % (os.path.basename(f), os.path.isfile(f), r, scaleFactor(), themeName()))
        except Exception as e:
            logError_text("splash: picture check failed: %s" % e)

    def skip(self):
        if time.time() - self.t0 > 0.9:
            self.finish()

    def tick(self):
        self.step += 1
        resizeWidget(self["fill"], int(300.0 * self.step / self.STEPS), 5)
        if self.step >= self.STEPS:
            self.finish()

    def finish(self):
        if self.done:
            return
        self.done = True
        logError_text("splash: closed after %.1fs, step %d/%d"
                      % (time.time() - self.t0, self.step, self.STEPS))
        self.timer.stop()
        self.close()


def main(session, **kwargs):
    migrateLegacy()
    try:                                   # the intro must use the chosen theme and language too
        _cfg = loadCfg()
        setLang(_cfg.get("lang", "en"))
        setTheme(_cfg.get("theme", "midnight"))
    except Exception:
        logError()

    def done(result=None):
        if result == "reload":
            session.openWithCallback(done, CineBoxScreen)

    def start(*a):
        session.openWithCallback(done, CineBoxScreen)
    logError_text("splash: main() v%s, setting=%r" % (VERSION, loadCfg().get("splash", "1")))
    if str(loadCfg().get("splash", "1")) == "1":
        try:
            session.openWithCallback(start, SplashScreen)
            return
        except Exception:
            logError()
    start()


def Plugins(**kwargs):
    return [
        PluginDescriptor(
            name="CineBox",
            description="Your personal cinema: HDD movies & series player",
            where=PluginDescriptor.WHERE_PLUGINMENU,
            icon="plugin.png",
            fnc=main),
        PluginDescriptor(
            name="CineBox",
            description="Your personal cinema: HDD movies & series player",
            where=PluginDescriptor.WHERE_EXTENSIONSMENU,
            fnc=main),
    ]
