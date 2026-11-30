# -*- mode: python ; coding: utf-8 -*-
'''
PyInstaller spec for the stand-alone app: "Semantic Nets.app" on the Mac (see
build.xml's "app" target); on Windows, a "Semantic Nets" folder with "Semantic
Nets.exe" in it, and on Linux one with "semantic-nets" (see
.github/workflows/build.yml, and installer.iss and appimage.sh, which package
them). Run from the project's top folder:

  .venv-build/bin/pyinstaller --noconfirm --distpath dist --workpath build/pyinstaller packaging/semanticNets.spec

The app is the graphical editor (sn/__main__.py) with its own Python, Tk and
reasoner engines (clingo and Nemo) inside. It's ad hoc signed, without the
hardened runtime, so it can also load an engine's compiled package from a
Python installed on the computer (eg: CLIPS's, or SWI-Prolog's: see util.localPython, and
sn.model.reasoner.engineInstalled()): with the hardened runtime, that would
need the com.apple.security.cs.disable-library-validation entitlement. It bundles, at the same relative places sn.resourcePath() looks:

  - sn/examples/  the example models (package data), installed on the first launch;
  - plugins/    the plugins that come with it (pythonParser, XMLreader,
                rnetReader: see sn.plugins), copied to ~/.sn/plugins when the
                app starts;
  - help/       the HTML documentation (built by the "doc" target), for the Help menu.

the metadata of the libraries it includes (for the About box: their
versions and licences), and sn/build.json: when it was built (for the About
box too: see util.buildInfo).

.. codeauthor:: Rob Kremer <robkremer@me.com>
'''
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
SRC = os.path.join(ROOT, "src")
UTILS = os.path.abspath(os.path.join(ROOT, "..", "pythonUtils", "src"))

import platform, re, sys
sys.path[:0] = [SRC, UTILS]
MAC, WINDOWS = sys.platform == "darwin", sys.platform == "win32"

def _snConstant(name:str) -> str:
  # (read from sn/__init__.py's text: importing sn would set up its log file and prefs)
  with open(os.path.join(SRC, "sn", "__init__.py"), encoding="utf-8") as f:
    return re.search(rf'^{name}\s*=\s*"([^"]*)"', f.read(), re.M).group(1)
NAME, VERSION = _snConstant("NAME"), _snConstant("VERSION")

TARGET_ARCH = (os.environ.get("SN_TARGET_ARCH") or None) if MAC else None
"""The app's architecture: unset for the building Mac's (eg: arm64), or "universal2"
for Intel and Apple silicon both (see build.xml's "appUniversal" target: its
compiled packages must be universal too -- packaging/makeUniversalWheels.py)."""

MIN_MACOS = {"x86_64": "10.15", "arm64": "11.0"}
"The macOS each architecture's bundled binaries (Python, Tk, clingo, ...) need."

datas = [
  (os.path.join(SRC, "sn", "model", "clingoReasoner.lp"), os.path.join("sn", "model")),
  (os.path.join(SRC, "sn", "model", "nemoReasoner.rls"), os.path.join("sn", "model")), # (Nemo's: nemo-python is in the build venv -- see requirements-build.txt)
  (os.path.join(SRC, "sn", "model", "clipsReasoner.clp"), os.path.join("sn", "model")), # (CLIPS's: clipspy itself comes from a Python on the computer -- see util.localPython)
  (os.path.join(SRC, "sn", "model", "prologReasoner.pl"), os.path.join("sn", "model")), # (SWI-Prolog's: it, and janus-swi, come from the computer -- see util.localPython)
  (os.path.join(SRC, "sn", "model", "baseRules.snm"), os.path.join("sn", "model")),
  (os.path.join(SRC, "sn", "examples"), os.path.join("sn", "examples")),
  (os.path.join(SRC, "sn", "about"), os.path.join("sn", "about")), # (the About box's and the windows' icons, and the licences that aren't in the libraries' metadata: see sn.view.graphics.aboutBox)
]

# The bundled libraries' metadata (and their dependencies'), for the About box:
# their versions, and their licences' texts (see util.aboutDialog.licenceFiles()).
# They're the ones requirements.txt and requirements-nemo.txt name for this
# platform (eg: not Pillow on the Mac).
from PyInstaller.utils.hooks import copy_metadata
from packaging.requirements import Requirement
def _requirements(*names:str) -> list[str]:
  ret = []
  for name in names:
    with open(os.path.join(SPECPATH, name), encoding="utf-8") as f:
      for line in f:
        line = line.split("#", 1)[0].strip()
        if line and not line.startswith("-"):
          r = Requirement(line)
          if r.marker is None or r.marker.evaluate():
            ret.append(r.name)
  return ret
for dist in _requirements("requirements.txt", "requirements-nemo.txt"):
  datas += copy_metadata(dist, recursive=True)

# When it was built, for the About box (see sn.view.graphics.aboutBox.built()):
# written in the build's work folder, not the source, which has none.
from util import buildInfo
datas.append((buildInfo.stamp(os.path.join(workpath, "stamp")), "sn"))

# The bundled plugins: as files (they're imported from their installed copies,
# in ~/.sn/plugins, not from the app): see bundledPlugins.py.
sys.path.insert(0, SPECPATH)
import bundledPlugins
pluginFiles = bundledPlugins.files(os.path.join(ROOT, "plugins"))
datas += [(f, os.path.dirname(os.path.join("plugins", p))) for f, p in pluginFiles]

html = os.path.join(ROOT, "sphinx", "build", "html")
if os.path.isdir(html):
  datas.append((html, "help"))
else:
  print(f"WARNING: no documentation in {html}: the app's Help menu won't have it (run the \"doc\" target first).")

# Saved files name their classes by module (eg: "sn.view.graphics.sngView.SNGView"),
# and serialization strategies are found by name: include every module, not just
# the ones imported statically.
UNUSED = {"rtValuesDialog.py"} # (pythonUtils modules the app doesn't use, and that need matplotlib)

def _modules(top:str, package:str) -> list[str]:
  # (found from the files, not by importing them as collect_submodules() would:
  # importing sn sets up its log file and saves its prefs at exit)
  ret = []
  for folder, dirs, files in os.walk(os.path.join(top, package)):
    dirs[:] = [d for d in dirs if d != "__pycache__"]
    rel = os.path.relpath(folder, top).replace(os.sep, ".")
    ret += [rel if f == "__init__.py" else f"{rel}.{f[:-3]}" for f in files
            if f.endswith(".py") and not f.startswith("x_") and f not in UNUSED]
  return ret
hiddenimports = _modules(SRC, "sn") + _modules(UTILS, "util") + bundledPlugins.stdlibImports([f for f, _ in pluginFiles if f.endswith(".py")]) \
  + ["_cffi_backend", "clingo._clingo"] # (clingo's compiled core is a cffi extension: PyInstaller doesn't see that it needs cffi)

binaries = []
if not (MAC or WINDOWS):
  # (a Python whose Tcl and Tk libraries are in its own lib folder -- eg, uv's --
  # links _tkinter to them in a way PyInstaller doesn't follow: name them)
  import glob
  binaries = [(f, ".") for f in sorted(glob.glob(os.path.join(sys.base_prefix, "lib", "libtcl*.so*")))]

a = Analysis(
  [os.path.join(SRC, "sn", "__main__.py")],
  pathex=[SRC, UTILS],
  binaries=binaries,
  datas=datas,
  hiddenimports=hiddenimports,
  excludes=["matplotlib", "numpy", "mypyc", "util.rtValuesDialog", # (not used: keep the app small)
            "clips", "janus_swi"] # (engines the app uses from a Python on the computer, even if the build venv has them: see sn.model.reasoner.ENGINES)
    + (["PIL", "pypdfium2"] if MAC else []), # (pictures are made with sips there, not these -- see util.platformSupport.pdfToPNG() -- and Pillow, if it's in .venv-build, isn't universal)
  noarchive=False,
)
pyz = PYZ(a.pure)

ICON = os.path.join(SPECPATH, "sn.icns" if MAC else "sn.ico") if MAC or WINDOWS else None
"(Linux has no icon in the program: the AppImage's .desktop file has it -- see appimage.sh)"

exe = EXE(
  pyz, a.scripts, [],
  exclude_binaries=True,
  name="Semantic Nets" if MAC or WINDOWS else "semantic-nets",
  console=False,          # a windowed (GUI) app
  argv_emulation=False,   # (Tk itself receives the Finder's "open document" events: see guiApp.onOpenDocument())
  codesign_identity=None, # ad hoc signing
  target_arch=TARGET_ARCH,
  icon=ICON,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Semantic Nets")

DOCUMENT_TYPES = [
  {"CFBundleTypeName": "Semantic Nets View", "CFBundleTypeRole": "Editor",
   "CFBundleTypeExtensions": ["snv"], "LSHandlerRank": "Owner",
   "CFBundleTypeIconFile": "sn.icns"},
  {"CFBundleTypeName": "Semantic Nets Model", "CFBundleTypeRole": "Editor",
   "CFBundleTypeExtensions": ["snm"], "LSHandlerRank": "Owner",
   "CFBundleTypeIconFile": "sn.icns"},
]

if MAC:
  app = BUNDLE(
    coll,
    name="Semantic Nets.app",
    icon=os.path.join(SPECPATH, "sn.icns"),
    bundle_identifier="com.robkremer.semanticnets",
    version=VERSION,
    info_plist={
      "CFBundleName": NAME,
      "CFBundleDisplayName": NAME,
      "CFBundleShortVersionString": VERSION,
      "CFBundleVersion": VERSION,
      "CFBundleDocumentTypes": DOCUMENT_TYPES,
      "NSHighResolutionCapable": True,
      # (what the bundled binaries need -- see MIN_MACOS -- for each architecture the app has)
      "LSMinimumSystemVersion": MIN_MACOS["x86_64"] if TARGET_ARCH == "universal2" else MIN_MACOS[TARGET_ARCH or platform.machine()],
      **({"LSMinimumSystemVersionByArchitecture": MIN_MACOS} if TARGET_ARCH == "universal2" else {}),
      "NSHumanReadableCopyright": "(c) 2023-2026 Rob Kremer. MIT licence.",
    },
  )
