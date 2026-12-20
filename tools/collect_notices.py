"""Inventory distributions in the build venv and copy packaged notices."""
import re
import sys
from importlib.metadata import distributions
from pathlib import Path
from shutil import copyfile


def collect(output):
    output.mkdir(parents=True, exist_ok=True)
    index = []
    for dist in sorted(distributions(), key=lambda d: d.metadata["Name"].lower()):
        name = dist.metadata["Name"]
        key = re.sub(r"[^a-zA-Z0-9._-]", "_", name + "-" + dist.version)
        folder = output / key
        folder.mkdir(exist_ok=True)
        (folder / "METADATA.txt").write_text(dist.read_text("METADATA") or "", encoding="utf-8")
        count = 0
        for item in dist.files or ():
            if not re.search(r"license|licence|copyright|notice|copying|authors", str(item), re.I):
                continue
            if item.suffix.lower() not in ("", ".txt", ".rst", ".md", ".html", ".rtf"):
                continue
            path = Path(dist.locate_file(item))
            if path.is_file():
                count += 1
                copyfile(path, folder / f"{count}-{path.name}")
        index.append(f"{key}  {count} notice files" if count else f"{key}  CHECK METADATA")
    license_path = Path(sys.base_prefix) / "LICENSE.txt"
    if license_path.exists():
        copyfile(license_path, output / "Python-LICENSE.txt")
    (output / "inventory.txt").write_text("\n".join(index), encoding="utf-8")


if __name__ == "__main__":
    collect(Path(__file__).resolve().parents[1] / "build" / "notices")
