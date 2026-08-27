from pathlib import Path
import re
import sys

from check_xml_files import quarantine

def set_vessel_tag(xml_files: list[Path], vessel: str = "XLX90"):

    VESSEL_TAG_RE = re.compile(r"(<Vessel>).*?(</Vessel>)")

    for path in xml_files:
        raw = path.read_bytes()
        encoding = "ISO-8859-1"
        decl_match = re.search(rb"encoding=[\"']([\w-]+)[\"']", raw[:200])
        if decl_match:
            encoding = decl_match.group(1).decode("ascii")
        text = raw.decode(encoding)
        new_text, count = VESSEL_TAG_RE.subn(rf"\g<1>{vessel}\g<2>", text, count=1)
        if count:
            path.write_bytes(new_text.encode(encoding))

if __name__ == "__main__":

    PROJECT_DIR = Path(__file__).resolve().parent.parent
    INPUT_DIR = PROJECT_DIR / "11_Ogeo_Files" / "raw"
    SERIAL_RE = re.compile(r"(\d{5})")
    FILENAME_RE = re.compile(r"^(D_\d{5}_\d+|R_\d{5})\.xml$")

    xml_files = sorted(INPUT_DIR.glob("*.xml"))
    if not xml_files:
        print(f"No XML files found in {INPUT_DIR}")
        sys.exit(1)

    for path in xml_files:
        if not FILENAME_RE.match(path.name):
            quarantine(path, "bad filename")
            sys.exit(1)

    by_serial: dict[str, list[Path]] = {}
    for path in xml_files:
        serial_match = SERIAL_RE.search(path.stem)
        if serial_match:
            by_serial.setdefault(serial_match.group(1), []).append(path)

    duplicate_serials = {s: p for s, p in by_serial.items() if len(p) > 1}
    if duplicate_serials:
        for serial, paths in duplicate_serials.items():
            for path in paths:
                quarantine(path, f"duplicate SerialNumber {serial}")
        sys.exit(1)

    set_vessel_tag(xml_files)