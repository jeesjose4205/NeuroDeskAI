"""File operations scoped to explicitly approved folders."""
import hashlib
import ntpath
import os
import shutil
import stat
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

GROUPS = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic"},
    "Documents": {".pdf", ".docx", ".xlsx", ".pptx", ".txt", ".csv", ".odt", ".md"},
    "Videos": {".mp4", ".mkv", ".mov", ".avi", ".webm"},
    "Audio": {".mp3", ".m4a", ".wav", ".flac", ".ogg"},
    "Archives": {".zip", ".7z", ".rar", ".gz", ".tar"},
    "Installers": {".exe", ".msi", ".msix", ".msp", ".appx", ".appxbundle", ".msixbundle"},
    "Programming": {".py", ".js", ".ts", ".tsx", ".jsx", ".dart", ".cpp", ".c", ".h", ".rs", ".go",
                    ".kt", ".java", ".cs", ".rb", ".php", ".sh", ".ps1", ".html", ".css", ".json",
                    ".yaml", ".yml", ".toml", ".sql"},
}
PROTECTED_NAMES = {"$recycle.bin", "system volume information", "windows", ".preview", ".runtime312", ".check312",
                   "program files", "program files (x86)", "programdata", "appdata",
                   ".git", ".aws", ".ssh", ".codex", ".agents", ".venv"}


def safe_component(name):
    if (not name or name in {".", ".."} or name.rstrip(" .") != name
            or any(c in '<>:"/\\|?*' or ord(c) < 32 for c in name)
            or (hasattr(ntpath, "isreserved") and ntpath.isreserved(name))):
        return False
    return name.split(".")[0].upper() not in (
        {"CON", "PRN", "AUX", "NUL"} |
        {p + c for p in ("COM", "LPT") for c in "123456789¹²³"}
    )


def validated(path, roots=None, missing=False, protected=PROTECTED_NAMES):
    p = Path(path)
    if (not p.is_absolute() or p == Path(p.anchor)
            or p.anchor.startswith("\\\\")
            or any(not safe_component(part) or part.lower() in protected
                   for part in p.parts[1:])):
        raise ValueError("Choose a regular local path outside protected folders.")
    if roots is not None and not any(p.is_relative_to(Path(root)) for root in roots):
        raise ValueError("This path is outside the approved folders.")
    for cursor in [*reversed(p.parents), p]:
        try:
            info = cursor.lstat()
        except FileNotFoundError:
            if missing and cursor == p:
                break
            raise
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & 0x400):
            raise ValueError("Symbolic links and reparse points are blocked.")
    return p


def files_at(folder, roots):
    for item in validated(folder, roots).iterdir():
        try:
            checked = validated(item, roots)
            if checked.is_file():
                yield checked
        except (ValueError, OSError):
            continue


def organize_plan(folder, roots):
    moves = []
    for src in files_at(folder, roots):
        group = next((name for name, exts in GROUPS.items()
                      if src.suffix.lower() in exts), "Others")
        dst = src.parent / group / src.name
        if not dst.exists():
            moves.append((str(src), str(dst)))
    return sorted(moves)


def file_signature(path):
    st = path.stat()
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns]


def move_file(src, dst, roots):
    src = validated(src, roots)
    parent = validated(Path(dst).parent, roots, missing=True)
    if not parent.exists():
        parent.mkdir()
    dst = validated(dst, roots, missing=True)
    if dst.exists() or not src.is_file():
        raise ValueError("The source is unavailable or the destination already exists.")
    if os.name == "nt":
        src.rename(dst)
    else:
        os.link(src, dst)
        src.unlink()


def destination_path(folder, name, roots):
    if not safe_component(name):
        raise ValueError("Enter a valid name without path separators.")
    directory = validated(folder, roots)
    if not directory.is_dir():
        raise ValueError("Choose a folder.")
    return validated(directory / name, roots, missing=True)


def copy_file(src, dst, roots, cancel):
    src = validated(src, roots)
    dst = validated(dst, roots, missing=True)
    if not src.is_file():
        raise ValueError("Choose a regular file to copy.")
    if cancel.is_set():
        raise InterruptedError("Copy cancelled.")
    with src.open("rb") as source:
        target = dst.open("xb")
        try:
            with target:
                copy_stream(source, target, cancel)
        except BaseException:
            dst.unlink()
            raise


def bulk_rename_plan(paths, prefix, roots):
    if not safe_component(prefix):
        raise ValueError("Enter a valid filename prefix.")
    plan = []
    for number, source in enumerate(paths, start=1):
        source = validated(source, roots)
        if not source.is_file():
            raise ValueError("Bulk rename requires a selection of files.")
        dest = destination_path(source.parent, f"{prefix} {number:02}{source.suffix}", roots)
        if source != dest and dest.exists():
            raise FileExistsError(f"A file named {dest.name} already exists.")
        if source != dest:
            plan.append((source, dest))
    return plan


def duplicates(folder, roots, cancel, emit):
    sizes = {}
    for p in files_at(folder, roots):
        if cancel.is_set():
            return []
        sizes.setdefault(p.stat().st_size, []).append(p)
    hashes = {}
    candidates = [path for group in sizes.values() if len(group) > 1 for path in group]
    for index, candidate in enumerate(candidates, start=1):
        if index == 1 or index % 15 == 0 or index == len(candidates):
            emit(f"Checking candidate {index} of {len(candidates)}")
        if cancel.is_set():
            return []
        p = validated(candidate, roots)
        before = file_signature(p)
        digest = hashlib.sha256()
        with p.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                if cancel.is_set():
                    return []
                digest.update(chunk)
        if file_signature(p) == before:
            hashes.setdefault((before[2], digest.digest()), []).append(p.name)
    return [names for names in hashes.values() if len(names) > 1]


def create_zip(path, selected, roots, cancel):
    path = validated(path, roots, missing=True)
    completed = False
    with path.open("xb") as target:
        try:
            from zipfile import ZIP_DEFLATED
            with ZipFile(target, "w", ZIP_DEFLATED) as z:
                for src in selected:
                    src = validated(src, roots)
                    with src.open("rb") as f, z.open(src.name, "w", force_zip64=True) as out:
                        copy_stream(f, out, cancel)
            completed = True
        finally:
            if not completed:
                target.close()
                path.unlink()


def copy_stream(source, target, cancel):
    for chunk in iter(lambda: source.read(1024 * 1024), b""):
        if cancel.is_set():
            raise InterruptedError("Cancelled.")
        target.write(chunk)


def extract_zip(path, dest, roots, cancel):
    dest = validated(dest, roots, missing=True)
    path = validated(path, roots)
    with ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > 5000 or sum(i.file_size for i in entries) > 1024**3:
            raise ValueError("Archive exceeds the extraction limit.")
        planned = []
        seen = set()
        for info in entries:
            name = info.filename.removesuffix("/")
            parts = name.split("/")
            parsed = PurePosixPath(name)
            mode = info.external_attr >> 16
            if (parsed.is_absolute() or not all(safe_component(p) for p in parts)
                    or any(p.lower() in PROTECTED_NAMES for p in parts)
                    or stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or name.casefold() in seen):
                raise ValueError(f"Unsafe or repeated archive entry: {info.filename}")
            seen.add(name.casefold())
            planned.append((info, dest.joinpath(*parts)))
        dest.mkdir()
        try:
            for info, output in planned:
                if cancel.is_set():
                    raise InterruptedError("Cancelled.")
                if info.is_dir():
                    output.mkdir(parents=True, exist_ok=True)
                else:
                    output.parent.mkdir(parents=True, exist_ok=True)
                    validated(output, roots, missing=True)
                    with archive.open(info) as source, output.open("xb") as target:
                        copy_stream(source, target, cancel)
        except Exception:
            shutil.rmtree(dest)
            raise


