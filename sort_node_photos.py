"""Sort node photos in 13_Node_Photos/photos/ into per-serial-number subfolders."""

import re
import tempfile
import zipfile
from pathlib import Path

import py7zr

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
PHOTOS_DIR = PROJECT_DIR / "13_Node_Photos" / "photos"

IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
SERIAL_RE = re.compile(r"(\d{5})")


def serial_for(filename: str) -> str | None:
    match = SERIAL_RE.search(filename)
    return match.group(1) if match else None


def is_already_sorted(path: Path) -> bool:
    """True if path already sits inside a PHOTOS_DIR/<5-digit serial>/ folder."""
    rel_parts = path.relative_to(PHOTOS_DIR).parts[:-1]
    return any(len(p) == 5 and p.isdigit() for p in rel_parts)


def copy_bytes(dest: Path, data: bytes, source: str) -> str:
    if dest.exists():
        if dest.read_bytes() == data:
            return "skip-identical"
        print(f"WARNING: {dest} already exists with different content (from {source}); not overwritten")
        return "conflict"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return "copied"


def file_dest(filename: str, source: str) -> Path | None:
    serial = serial_for(filename)
    if not serial:
        print(f"Skip (no serial number found) in {source}: {filename}")
        return None
    return PHOTOS_DIR / serial / filename


def sort_loose_and_extracted() -> int:
    count = 0
    for path in PHOTOS_DIR.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTS:
            continue
        if is_already_sorted(path):
            continue
        dest = file_dest(path.name, str(path.relative_to(PHOTOS_DIR)))
        if dest is None:
            continue
        if copy_bytes(dest, path.read_bytes(), str(path.relative_to(PHOTOS_DIR))) == "copied":
            count += 1
    return count


def sort_zips() -> int:
    count = 0
    for zip_path in sorted(PHOTOS_DIR.glob("*.zip")):
        with zipfile.ZipFile(zip_path) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                name = Path(info.filename).name
                if Path(name).suffix.lower() not in IMAGE_EXTS:
                    continue
                dest = file_dest(name, zip_path.name)
                if dest is None:
                    continue
                if copy_bytes(dest, zf.read(info), zip_path.name) == "copied":
                    count += 1
    return count


def sort_7z() -> int:
    count = 0
    for sz_path in sorted(PHOTOS_DIR.glob("*.7z")):
        with tempfile.TemporaryDirectory() as tmp_dir:
            with py7zr.SevenZipFile(sz_path, mode="r") as zf:
                zf.extractall(path=tmp_dir)
            for extracted in Path(tmp_dir).rglob("*"):
                if not extracted.is_file() or extracted.suffix.lower() not in IMAGE_EXTS:
                    continue
                dest = file_dest(extracted.name, sz_path.name)
                if dest is None:
                    continue
                if copy_bytes(dest, extracted.read_bytes(), sz_path.name) == "copied":
                    count += 1
    return count


def main():
    if not PHOTOS_DIR.exists():
        raise FileNotFoundError(f"{PHOTOS_DIR} does not exist")

    total = sort_loose_and_extracted() + sort_zips() + sort_7z()
    print(f"Filed {total} photos into serial-number folders under {PHOTOS_DIR}")


if __name__ == "__main__":
    main()
