"""Build with the project venv even when Windows disallows .ps1 files."""
import argparse
import importlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv/Scripts/python.exe"
EXE = ROOT / "dist/NeuroDeskAI/NeuroDeskAI.exe"
INSTALLER = ROOT / "dist/NeuroDeskAI-Setup.exe"


def module(name, *args, **kwargs):
    subprocess.run([str(PYTHON), "-m", name, *args], check=True, **kwargs)


def verify_imports():
    # Keep native imports isolated from the packaging process.
    modules = """ssl unittest venv pip PySide6.QtWidgets PySide6.QtSvg psutil win32api
        pythoncom win32com.client numpy scipy sklearn joblib PIL.Image qrcode
        pytesseract pypdfium2 docx sounddevice faster_whisper ctranslate2._ext av
        onnxruntime pytest pytestqt PyInstaller app.window""".split()
    # Probe optional transitive packages only if present. Their names vary by
    # version (e.g. the HTTP libraries used by huggingface-hub).
    from importlib.metadata import distributions
    aliases = {
        "pillow": "PIL.Image", "pyside6_essentials": "PySide6.QtWidgets",
        "protobuf": "google.protobuf", "pyinstaller": "PyInstaller",
        "pyinstaller_hooks_contrib": "_pyinstaller_hooks_contrib",
        "pyyaml": "yaml", "pytest_qt": "pytestqt", "python_docx": "docx",
        "pywin32": "win32api", "pywin32_ctypes": "win32ctypes",
        "scikit_learn": "sklearn", "lxml": "lxml.etree",
    }
    for dist in distributions(path=[str(ROOT / ".venv/Lib/site-packages")]):
        name = dist.metadata["Name"].lower().replace("-", "_")
        modules.append(aliases.get(name, name))
    modules = list(dict.fromkeys(["setuptools", *modules]))
    failed = []
    for name in modules:
        try:
            importlib.import_module(name)
        except Exception as error:
            failed.append(f"{name} - {error!r}")
    if failed:
        raise SystemExit("\n".join(failed))
    print("Imports passed", len(modules))


def test():
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    module("pip", "check")
    module("tools.release", "imports", env=env)
    module("pytest", "-ra", env=env)
    subprocess.run([str(PYTHON), "main.py", "--smoke"], check=True, env=env, timeout=90)


def build():
    test()
    module("tools.bridge")
    module("tools.make_icon")
    module("tools.collect_notices")
    args = ["--onedir", "--windowed", "--noupx", "--name", "NeuroDeskAI",
            "--add-binary", "build/JarvisBridge.exe;native",
            "--add-data", "browser;browser",
            "--add-data", "tests/voice_commands.tsv;tests",
            "--icon", "assets/logo.ico", "--exclude-module", "pytest",
            "--exclude-module", "pytestqt", "--hidden-import", "PySide6.QtSvg",
            "--hidden-import", "win32timezone", "--copy-metadata", "faster-whisper"]
    for source, dest in [("assets", "assets"), ("LICENSES.md", "."),
                         ("build/notices", "notices"), ("docs", "docs"), ("data", "data")]:
        args.extend(["--add-data", f"{source};{dest}"])
    for package in ("faster_whisper", "ctranslate2", "onnxruntime", "pypdfium2_raw",
                    "_sounddevice_data", "av"):
        args.extend(["--collect-all", package])
    module("PyInstaller", *args, "main.py")
    smoke()


def smoke():
    print("Executable bytes", EXE.stat().st_size)
    import psutil
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "smoke.txt"
        env = dict(os.environ, NEURODESK_SMOKE_REPORT=str(report))
        env.pop("QT_QPA_PLATFORM", None)
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = subprocess.SW_HIDE
        with subprocess.Popen([str(EXE), "--smoke"], env=env, startupinfo=startup) as child:
            peak = 0
            try:
                proc = psutil.Process(child.pid)
                for _ in range(1800):
                    if child.poll() is not None:
                        break
                    try:
                        peak = max(peak, proc.memory_info().peak_wset)
                    except psutil.NoSuchProcess:
                        break
                    try:
                        child.wait(.05)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                if child.wait(timeout=2):
                    raise SystemExit("Packaged smoke failed")
            finally:
                if child.poll() is None:
                    child.kill()
            if report.read_text() != "13 pages OK":
                raise SystemExit("Incomplete packaged startup")
            print("Packaged smoke peak working set MiB", round(peak / 2**20, 1))


def installer():
    compiler = shutil.which("ISCC.exe")
    if not compiler:
        for base in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            folder = Path(os.environ[base])
            if base == "LOCALAPPDATA":
                folder /= "Programs"
            for version in ("7", "6"):
                candidate = folder / f"Inno Setup {version}/ISCC.exe"
                if candidate.is_file():
                    compiler = str(candidate)
                    break
            if compiler:
                break
    if not compiler:
        raise SystemExit("Inno Setup compiler unavailable")
    subprocess.run([compiler, "installer.iss"], check=True)
    print("Installer bytes", INSTALLER.stat().st_size)


if __name__ == "__main__":
    os.chdir(ROOT)
    if not PYTHON.samefile(sys.executable) or sys.version_info[:2] != (3, 12) or sys.maxsize < 2**32:
        raise SystemExit("Use the project's x64 Python 3.12 venv.")
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["imports", "test", "build", "installer", "all"], default="all", nargs="?")
    stage = parser.parse_args().stage
    if stage == "imports":
        verify_imports()
    elif stage == "test":
        test()
    else:
        if stage == "installer" and EXE.is_file():
            smoke()
        else:
            build()
        if stage in ("all", "installer"):
            installer()
