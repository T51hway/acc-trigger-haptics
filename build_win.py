"""Build and package the Windows x64 Qt candidate with PyInstaller.

Usage:
    .venv\\Scripts\\python.exe build_win.py

The script verifies the locked build dependencies, invokes PyInstaller in
--onedir --windowed mode, assembles the complete candidate directory, writes
SHA256SUMS.txt from the final bytes, and creates the distributable ZIP.
"""

import hashlib
import importlib.metadata
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import PySide6

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
VERSION_TEXT = (SRC / "version.py").read_text(encoding="utf-8")
VERSION = re.search(r'VERSION\s*=\s*"([^"]+)"', VERSION_TEXT).group(1)
CANDIDATE_NAME = "ACC-Trigger-Haptics-v%s-win-x64" % VERSION
BUILD_DIR = ROOT / "build" / ("v%s" % VERSION)
STAGE = ROOT / "dist" / CANDIDATE_NAME
ZIP_PATH = ROOT / "dist" / (CANDIDATE_NAME + ".zip")
ICON = ROOT / "src" / "gui" / "assets" / "app-icon.ico"
PROXY = ROOT / "tools" / "xinput_proxy" / "xinput1_3.dll"
TRANSLATION = Path(PySide6.__file__).resolve().parent / "translations" / "qtbase_zh_CN.qm"


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_locked_dependencies():
    requirements = ROOT / "requirements-build.txt"
    missing = []
    for raw in requirements.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, version = line.split("==", 1)
        try:
            actual = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            missing.append("%s==%s (not installed)" % (name, version))
            continue
        if actual != version:
            missing.append("%s==%s (installed %s)" % (name, version, actual))
    if missing:
        raise SystemExit("Build dependency mismatch:\n  " + "\n  ".join(missing))
    print("Python", sys.version.split()[0], "x64" if sys.maxsize > 2**32 else "x86")
    print("PySide6-Essentials", importlib.metadata.version("PySide6-Essentials"),
          "Qt", importlib.metadata.version("PySide6-Essentials"))
    print("PyInstaller", importlib.metadata.version("pyinstaller"),
          "hooks-contrib", importlib.metadata.version("pyinstaller-hooks-contrib"))
    print("Version", VERSION, "candidate", CANDIDATE_NAME)


def write_version_resource(path):
    content = """VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=(0, 3, 0, 0),
    prodvers=(0, 3, 0, 0),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [
          StringStruct('CompanyName', 'T51hway / ACC Trigger Haptics'),
          StringStruct('FileDescription', 'ACC Trigger Haptics'),
          StringStruct('FileVersion', '0.3.0'),
          StringStruct('InternalName', 'ACC-Trigger-Haptics'),
          StringStruct('OriginalFilename', 'ACC-Trigger-Haptics.exe'),
          StringStruct('ProductName', 'ACC Trigger Haptics'),
          StringStruct('ProductVersion', '0.3.0')
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    path.write_text(content, encoding="utf-8")


def run_pyinstaller():
    pyi_dist = BUILD_DIR / "pyinstaller-dist"
    pyi_work = BUILD_DIR / "pyinstaller-work"
    pyi_spec = BUILD_DIR / "pyinstaller-spec"
    version_file = BUILD_DIR / "version_info.txt"
    write_version_resource(version_file)
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--noupx",
        "--onedir", "--windowed",
        "--name", "ACC-Trigger-Haptics",
        "--icon", str(ICON),
        "--version-file", str(version_file),
        "--distpath", str(pyi_dist),
        "--workpath", str(pyi_work),
        "--specpath", str(pyi_spec),
        "--paths", str(SRC),
        "--add-data", "%s;src/gui/assets" % ICON,
        "--add-data", "%s;tools/xinput_proxy" % PROXY,
        "--add-data", "%s;translations" % TRANSLATION,
        str(SRC / "qt_panel.py"),
    ]
    print("Running:", subprocess.list2cmdline(cmd))
    result = subprocess.run(cmd, cwd=str(ROOT))
    if result.returncode != 0:
        raise SystemExit("PyInstaller failed with exit code %d" % result.returncode)
    built = pyi_dist / "ACC-Trigger-Haptics"
    if not (built / "ACC-Trigger-Haptics.exe").is_file():
        raise SystemExit("PyInstaller output missing EXE: %s" % built)
    return built


def check_bundle(stage):
    exe = stage / "ACC-Trigger-Haptics.exe"
    internal = stage / "_internal"
    if not exe.is_file() or not internal.is_dir():
        raise SystemExit("Stage missing EXE or _internal directory")
    required_suffixes = {
        "platform plugin": internal / "PySide6" / "plugins" / "platforms" / "qwindows.dll",
        "windows11 style plugin": internal / "PySide6" / "plugins" / "styles" / "qmodernwindowsstyle.dll",
        "proxy DLL": internal / "tools" / "xinput_proxy" / "xinput1_3.dll",
        "app icon": internal / "src" / "gui" / "assets" / "app-icon.ico",
        "qt zh_CN translation": internal / "translations" / "qtbase_zh_CN.qm",
    }
    # Plugin directory names can vary between PyInstaller/PySide6 hook layouts.
    for label, preferred in required_suffixes.items():
        if preferred.exists():
            continue
        name = preferred.name
        matches = list(internal.rglob(name))
        if not matches:
            raise SystemExit("Missing %s (%s)" % (label, preferred))
    for forbidden in ("panel.log", "panel-settings.json", "手感设置.toml"):
        found = list(stage.rglob(forbidden))
        if found:
            raise SystemExit("Personal/test data leaked into package: %s" % found)
    # Ensure proxy DLL and icon bytes match the source assets.
    if sha256_file(internal / "tools" / "xinput_proxy" / "xinput1_3.dll") != sha256_file(PROXY):
        raise SystemExit("Bundled proxy DLL hash mismatch")
    if sha256_file(internal / "src" / "gui" / "assets" / "app-icon.ico") != sha256_file(ICON):
        raise SystemExit("Bundled app icon hash mismatch")


def assemble_stage(built):
    if STAGE.exists():
        shutil.rmtree(STAGE)
    STAGE.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(built, STAGE)
    shutil.copy2(ROOT / "LICENSE", STAGE / "LICENSE")
    shutil.copy2(ROOT / "packaging" / "使用说明.txt", STAGE / "使用说明.txt")
    shutil.copy2(ROOT / "packaging" / "THIRD-PARTY-NOTICES.md",
                 STAGE / "THIRD-PARTY-NOTICES.md")
    shutil.copytree(ROOT / "packaging" / "licenses", STAGE / "licenses")
    shutil.copy2(ROOT / "tools" / "verify_sha256.ps1", STAGE / "verify_sha256.ps1")
    bat_bytes = (ROOT / "tools" / "verify_sha256.bat").read_bytes()
    bat_bytes = bat_bytes.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    (STAGE / "verify_sha256.bat").write_bytes(bat_bytes)
    check_bundle(STAGE)


def write_manifest(stage):
    manifest = stage / "SHA256SUMS.txt"
    files = sorted(
        (path for path in stage.rglob("*")
         if path.is_file() and path != manifest),
        key=lambda path: path.relative_to(stage).as_posix())
    lines = []
    for path in files:
        rel = path.relative_to(stage).as_posix()
        lines.append("%s  %s" % (sha256_file(path), rel))
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return len(lines)


def create_zip(stage):
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    files = sorted(path for path in stage.rglob("*") if path.is_file())
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in files:
            arcname = "%s/%s" % (CANDIDATE_NAME, path.relative_to(stage).as_posix())
            zf.write(path, arcname)
    return len(files)


def directory_size(path):
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def main():
    for required in (ICON, PROXY, TRANSLATION):
        if not required.is_file():
            raise SystemExit("Required build input missing: %s" % required)
    verify_locked_dependencies()
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    built = run_pyinstaller()
    assemble_stage(built)
    manifest_count = write_manifest(STAGE)
    file_count = create_zip(STAGE)
    summary = {
        "candidate": CANDIDATE_NAME,
        "version": VERSION,
        "zip": str(ZIP_PATH),
        "zip_size": ZIP_PATH.stat().st_size,
        "zip_sha256": sha256_file(ZIP_PATH),
        "stage": str(STAGE),
        "stage_size": directory_size(STAGE),
        "exe": str(STAGE / "ACC-Trigger-Haptics.exe"),
        "manifest_entries": manifest_count,
        "zip_entries": file_count,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    (BUILD_DIR / "build_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
