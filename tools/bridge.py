"""Compile the local .NET Framework 4 Windows helper from source."""
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def build():
    windows = Path(os.environ["SystemRoot"])
    framework = windows / "Microsoft.NET/Framework64/v4.0.30319"
    speech = next((windows / "Microsoft.NET/assembly/GAC_MSIL/System.Speech").glob("*/System.Speech.dll"), None)
    if not speech:
        raise RuntimeError("Windows .NET Framework System.Speech is required.")
    target = ROOT / "build/JarvisBridge.exe"
    target.parent.mkdir(exist_ok=True)
    subprocess.run([str(framework / "csc.exe"), "/nologo", "/optimize+", f"/out:{target}", f"/r:{speech}",
                    *(f"/r:{framework / 'WPF' / (name+'.dll')}" for name in
                      ("UIAutomationClient", "UIAutomationTypes", "WindowsBase")),
                    str(ROOT / "native/JarvisBridge.cs"), str(ROOT / "native/Interaction.cs")], check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return target


if __name__ == "__main__":
    print(build())
