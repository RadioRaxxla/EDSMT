# One file. The whole program in a single EDSMT.exe.
#
# This is the download people actually get: click the link, run the file.
# No zip to extract, no installer to approve, no folder of DLLs to keep
# together - which is where non-technical commanders lose the thread.
#
# A onefile build unpacks itself to a temp folder on every launch, so it
# starts slower than a folder build. That cost used to be about ten seconds
# because a plotting library and a dataframe library were aboard. Neither is
# any more, so it is a second or two, which is worth paying to make the
# download a single file.
#
#   pyinstaller build/EDSMT-onefile.spec --noconfirm

import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
ICON = os.path.join(ROOT, "edsmt.ico")

datas = collect_data_files("customtkinter")
# The EDSMT logo, and the old Radio Raxxla icon as the fallback.
datas += [(ICON, "."), (os.path.join(ROOT, "radioraxxla.ico"), ".")]
# The rig warning sounds. A folder of their own inside the bundle, found
# at run time through sys._MEIPASS like the icon.
datas += [(os.path.join(ROOT, "sounds", name), "sounds")
          for name in ("rig-warning.wav", "rig-warning-profane.wav")]
# The EDSMT badge on the welcome window and in Settings > About, and the Rhino.
datas += [(os.path.join(ROOT, "images", name), "images")
          for name in ("rhino-about.png", "edsmt-badge-256.png", "edsmt-badge-512.png")]
# The patch notes: the welcome window lists this version's headlines.
datas += [(os.path.join(ROOT, "CHANGELOG.md"), ".")]
# The licences of what EDSMT is built with travel with every copy (1.10041).
import glob as _glob_fonts
datas += [(os.path.join(ROOT, "THIRD-PARTY-NOTICES.txt"), ".")]
# 1.2: the voices, sounds and logos are Radio Raxxla's, not GPL.
datas += [(os.path.join(ROOT, "ASSETS-LICENCE.txt"), ".")]
# The session card's type (1.10042), the weekly card's own: Rajdhani and
# Share Tech Mono, with their licences (SIL Open Font License).
datas += [(path, "fonts") for path in sorted(_glob_fonts.glob(os.path.join(ROOT, "fonts", "*.ttf")))]
datas += [(os.path.join(ROOT, "fonts", name), "fonts")
          for name in ("OFL-Rajdhani.txt", "OFL-ShareTechMono.txt")]
# 1.204: the words on screen in other languages (lang.py).
datas += [(path, "lang") for path in sorted(_glob_fonts.glob(os.path.join(ROOT, "lang", "*.json")))]
# The Basic voice line pack (1.10040): one .wav per line, found by
# voice.recording() under voice/<theme>/ in the bundle - voice/ship_computer
# for the Ship computer, voice/celestia/<ship|srv|foot> for Celestia - each
# kept in its own folder.
import glob as _glob
datas += [(path, os.path.dirname(os.path.relpath(path, ROOT)))
          for path in sorted(_glob.glob(os.path.join(ROOT, "voice", "**", "*.wav"), recursive=True))]

hiddenimports = collect_submodules("customtkinter")
hiddenimports += ["promptlog"]
hiddenimports += ["survey", "planview", "journal", "edonline", "overlay",
                  "rigplan", "bodybook", "mapimage", "shiphold",
                  "sessionledger", "supportbundle",
                  "chattags", "inputdev", "inputmix"]
# Guided survey and the pointers (1.10035): the window imports both.
hiddenimports += ["waypoints", "guidance"]
hiddenimports += ["cardlook", "sessionpage", "findcard"]   # 1.204: the one look, the report page, a find's card
hiddenimports += ["streampc"]   # 1.204: OBS on a second PC
hiddenimports += ["bearingcentre", "depositedit"]   # 1.204: a centre from a bearing, the deposit edit check
# 1.10040: the welcome window, the logo, the chrome and the hub manifest.
hiddenimports += ["voiceask", "voiceblocks", "nowstatus", "audiodev", "welcome", "logo", "hubmanifest", "tabstrip", "uichrome", "pairing", "sitecard", "shipview", "groundtexture", "rhinoanim", "signing", "weekcard", "squadshare", "eddnsend", "signalcsv", "commfx", "voicecues", "installkey", "planring", "richpresence", "perks", "packs", "tickcache", "sharerules", "textfit"]
# Map pictures (1.10035) are drawn with Pillow. It is imported inside
# functions, so name it: a build that left it out would still start, and
# every picture button would then say the library is missing.
hiddenimports += ["PIL", "PIL.Image", "PIL.ImageDraw", "PIL.ImageFont"]

excludes = [
    "PyQt5", "PyQt6", "PySide2", "PySide6", "wx",
    "IPython", "jupyter", "notebook", "nbconvert", "tornado",
    "scipy", "sympy", "pytest", "sphinx", "docutils",
    "matplotlib", "numpy", "pandas",
    "fastapi", "uvicorn", "pydantic", "httpx", "tests", "_ctkstub",
]

# 1.10035: the Find filters and the Powerplay record.
hiddenimports += ["finder", "powerplay", "sellplan", "board", "crowd", "presale", "gamebinds", "deckprofile", "galaxy"]

# 1.10035: importing from other tools, depleted marks and regrowth, the bin
# and favourites, and the map filters.
hiddenimports += ["importers", "importdb", "regrowth", "sitebook", "markerfilter"]
# 1.10038: which mining location you are in, without targeting it.
hiddenimports += ["zone"]
# 1.10039: the shape of an overlay box - a keystone and a bend.
hiddenimports += ["warp"]
# 1.10039: the game's own HUD colours as a theme.
hiddenimports += ["gametheme"]
# 1.10040: several Discord webhooks of your own, and streamer mode.
hiddenimports += ["webhooks", "streamer"]
# 1.10040: the session on a stream - the OBS page, and the session card.
hiddenimports += ["streamout", "sessioncard"]
# 1.10040: best to mine and what each kind of ground carries, good and bad
# marks on shared sites, and the materials the lists offer.
hiddenimports += ["bestmine", "sitemarks", "materials"]
# 1.10040: the wing - your in-game wing, one shared survey, pins split.
hiddenimports += ["wingmates", "wingground", "siteadd", "miningmissions", "beta"]
# 1.10040: Find's Powerplay search.
hiddenimports += ["ppsearch"]
# 1.10040: Voice Mode and spoken directions, the proximity sonar, and the
# VoiceAttack profile.
hiddenimports += ["voice", "sonar", "voiceattack"]
# 1.10040: the big tables on the tree view, the journal read in chunks
# off the window's thread, and the journal's own checks on a session.
hiddenimports += ["tableview", "catchup", "journalrows", "folderwait"]
# 1.10041: finds held until the CMDR name is known, and the certificates
# HTTPS is checked against.
hiddenimports += ["sharehold", "certstore"]
# 1.10042: everything recorded as one tree, a closed window taking its
# timers with it, and a restart or update that unpacks for itself.
hiddenimports += ["sitetree", "tkguard", "relaunch"]
# 1.10042: the Powerplay tool's search on a thread of its own.
hiddenimports += ["searchjob"]
hiddenimports += ["startbackup", "folderstats", "statuslines", "filltimer", "basiccues", "rigfill", "settingsfile", "csvexport", "rhinototals"]
# 1.204: the rig planner from a picture.
hiddenimports += ["riglayout", "rigshot", "rigshotimage", "PIL.ImageTk"]
hiddenimports += ["miningrun"]
# 1.204: the modules added in this version.
hiddenimports += ["dropspots", "mapcolour", "rigloads", "rigcharge", "sessionrecover", "sessionreport", "spokencount", "twitchlink", "voicemoments", "widefind", "wsclient", "streamalerts", "crewcredit", "twitchevents", "rhinohorn", "monthbook", "records", "bodymarks", "routefind", "voiceorders"]
hiddenimports += ["amountfilter", "findground", "deckbuttons", "seennote", "daysummary", "patchnotes", "notesart", "rigcount"]
hiddenimports += ["startbackup", "folderstats", "statuslines", "filltimer", "basiccues", "rigfill", "settingsfile", "csvexport", "rhinototals", "cmdrbooks", "wingtotals"]
hiddenimports += ["riglayout", "rigshot", "rigshotimage", "PIL.ImageTk", "freemarks", "centreline"]
hiddenimports += ["underfire"]
# 1.10042: the map's key and the switch for each of its layers.
hiddenimports += ["mapkey"]
hiddenimports += ["traillook"]
hiddenimports += ["shipstops"]
# 1.10039: the same spec builds the Linux file (dist/EDSMT, no extension).
# The work keys there go through python-xlib, imported inside a function
# and loading its keysym tables by name, so the whole package is named.
# Windows gets none of this, and its build is the same as before.
LINUX = sys.platform.startswith("linux")
if LINUX:
    hiddenimports += ["x11keys"] + collect_submodules("Xlib")
    # 1.204: Pillow's compiled Tk part loads this by name, on Linux only, and
    # without it every picture in the window is refused.
    hiddenimports += ["PIL._tkinter_finder"]
# 1.10042: the data window - your own marks, and guiding to any deposit.
hiddenimports += ["ownmarks", "farguide"]
# 1.10042: tonnes left for everyone, and keeping the map right (checks).
hiddenimports += ["tonnesleft", "recheck"]
hiddenimports += ["ownfinds", "outage", "pricerules", "sitewalk", "refcard"]
# 1.202: taking your own find off the map, and tidying doubles.
hiddenimports += ["mapremoval", "tidyfinds", "onespot", "highgravity", "testerbundle", "redirects"]
# 1.202: the hologram, and what it needs of Pillow to play a film: the
# reader for the kind of film a pack carries, and the picture the
# toolkit shows.
hiddenimports += ["hologram", "PIL.ImageTk", "PIL.ImageChops", "PIL.AvifImagePlugin"]
# 1.202: the rig keys for two Rhinos, and the swept-ground module, by name.
hiddenimports += ["rigkeys", "coverage", "cardflow"]
# 1.204: rows of buttons wrap when a tab is narrow.
hiddenimports += ["wraprow"]
# 1.203: the three voices' recorded words (voice.py reads them).
hiddenimports += ["voicewords"]
hiddenimports += ["reportflow", "rawstock"]
hiddenimports += ["radioplay", "crashreport", "systemlink", "headsetnote", "badges", "badgetally"]

# 1.204: the boxes in a headset. The two modules by name, and the library
# with the file it loads; a build without it still starts, and the headset
# switch then says the library is missing.
hiddenimports += ["vrscope", "canvaspicture"]
try:
    from PyInstaller.utils.hooks import collect_dynamic_libs
    binaries_vr = collect_dynamic_libs("openvr")
    datas += collect_data_files("openvr")
    hiddenimports += ["openvr"]
except Exception:      # the library is not on the build machine
    binaries_vr = []
hiddenimports += ["tonnestable"]
# 1.204: the text sizes, imported by name at the top of the app.
hiddenimports += ["textsize"]
hiddenimports += ["mapleft"]
hiddenimports += ["syssecurity", "edsmsend"]
hiddenimports += ["scanfire"]
hiddenimports += ["posstep"]
hiddenimports += ["startmark"]
hiddenimports += ["glide"]

a = Analysis([os.path.join(ROOT, "edsmt.py")], pathex=[ROOT],
             binaries=binaries_vr, datas=datas,
             hiddenimports=hiddenimports, hookspath=[], runtime_hooks=[],
             excludes=excludes, noarchive=False,
             # 2 = no docstrings and no asserts in the shipped bytecode.
             # The docstrings explain how this was built and why; they
             # are for the source, not for every PC it is installed on.
             # The app is checked to run this way before every release.
             optimize=2)

pyz = PYZ(a.pure)

# The .ico and the version resource are Windows things; on Linux neither
# applies, so neither is asked for.
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
          name="EDSMT", debug=False, strip=False, upx=False,
          runtime_tmpdir=None, console=False,
          icon=None if LINUX else ICON,
          version=None if LINUX else os.path.join(SPECPATH, "version_info.txt"))
