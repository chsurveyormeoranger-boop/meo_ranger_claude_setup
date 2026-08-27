"""Read all XML files in 12_Production/xml_files/ and dump their details (minus <Data>) to CSV."""

import csv
import re
import shutil
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import glob

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent

INPUT_DIR = PROJECT_DIR / "12_Production" / "xml_files"
OUTPUT_CSV = PROJECT_DIR / "09_Qgis" / "node_fixes.csv"
QUARANTINE_DIR = INPUT_DIR / "Quarantine"
DROPPED_NODES_CSV = PROJECT_DIR / "12_Production" / "dropped_nodes.csv"
DAILY_ZIP_DIR = INPUT_DIR / "daily_zips"

DROPPED_FIELDS = [
    "Fix Easting",
    "Fix Northing",
    "ROV Depth",
    "Start Time",
    "Fix Type",
    "RP_RL",
    "Serial Number",
]

SERIAL_RE = re.compile(r"(\d{5})")
FILENAME_RE = re.compile(r"^(D_\d{5}_\d+|R_\d{5})\.xml$")

FIELDS = [
    "SerialNumber",
    "Filename",
    "QINSyVersion",
    "ProjectName",
    "CalibrationType",
    "Duration",
    "StartTime",
    "EndTime",
    "Node",
    "Vessel",
    "Computation",
    "LocationName",
    "LocationEasting",
    "LocationNorthing",
    "LocationHeight",
    "LocationLatitude",
    "LocationLongitude",
    "ProjectionName",
    "SurveyDatumName",
    "VerticalDatumName",
    "StatsCount",
    "StatsEnabled",
    "StatsDisabled",
    "MeanEasting",
    "MeanNorthing",
    "MeanHeight",
    "MeanLatitude",
    "MeanLongitude",
    "DeltaEasting",
    "DeltaNorthing",
    "DeltaHeight",
    "DeltaRange2D",
    "DeltaRange3D",
    "SdEasting",
    "SdNorthing",
    "SdHeight",
]


def attr(elem, name):
    return elem.get(name) if elem is not None else None


def child_attr(parent, tag, name):
    """Get attribute 'name' from child element 'tag' of parent, safely."""
    if parent is None:
        return None
    child = parent.find(tag)
    return child.get(name) if child is not None else None


def child_text(parent, tag):
    """Get text of child element 'tag' of parent, safely."""
    return parent.findtext(tag) if parent is not None else None


def parse_file(path: Path) -> dict:
    tree = ET.parse(path)
    root = tree.getroot()
    calibration = root.find("Calibration")
    settings = calibration.find("Settings") if calibration is not None else None
    location = settings.find("Location") if settings is not None else None
    geodetics = settings.find("Geodetics") if settings is not None else None
    statistics = calibration.find("Statistics") if calibration is not None else None
    mean = statistics.find("Mean") if statistics is not None else None
    mean_position = mean.find("Position") if mean is not None else None
    mean_delta = mean.find("Delta") if mean is not None else None
    mean_sd = mean.find("Sd") if mean is not None else None
    projection = geodetics.find("Projection") if geodetics is not None else None
    survey_datum = geodetics.find("SurveyDatum") if geodetics is not None else None
    vertical_datum = geodetics.find("VerticalDatum") if geodetics is not None else None

    serial_match = SERIAL_RE.search(path.stem)
    serial_number = serial_match.group(1) if serial_match else ""

    return {
        "SerialNumber": serial_number,
        "Filename": path.name,
        "QINSyVersion": child_attr(root, "QINSy", "Version"),
        "ProjectName": child_attr(root, "Project", "Name"),
        "CalibrationType": attr(calibration, "Type"),
        "Duration": child_text(calibration, "Duration"),
        "StartTime": child_text(calibration, "StartTime"),
        "EndTime": child_text(calibration, "EndTime"),
        "Node": child_text(settings, "Node"),
        "Vessel": child_text(settings, "Vessel"),
        "Computation": child_text(settings, "Computation"),
        "LocationName": attr(location, "Name"),
        "LocationEasting": attr(location, "Easting"),
        "LocationNorthing": attr(location, "Northing"),
        "LocationHeight": attr(location, "Height"),
        "LocationLatitude": attr(location, "Latitude"),
        "LocationLongitude": attr(location, "Longitude"),
        "ProjectionName": attr(projection, "Name"),
        "SurveyDatumName": attr(survey_datum, "Name"),
        "VerticalDatumName": attr(vertical_datum, "Name"),
        "StatsCount": attr(statistics, "Count"),
        "StatsEnabled": attr(statistics, "Enabled"),
        "StatsDisabled": attr(statistics, "Disabled"),
        "MeanEasting": attr(mean_position, "Easting"),
        "MeanNorthing": attr(mean_position, "Northing"),
        "MeanHeight": attr(mean_position, "Height"),
        "MeanLatitude": attr(mean_position, "Latitude"),
        "MeanLongitude": attr(mean_position, "Longitude"),
        "DeltaEasting": attr(mean_delta, "Easting"),
        "DeltaNorthing": attr(mean_delta, "Northing"),
        "DeltaHeight": attr(mean_delta, "Height"),
        "DeltaRange2D": attr(mean_delta, "Range2D"),
        "DeltaRange3D": attr(mean_delta, "Range3D"),
        "SdEasting": attr(mean_sd, "Easting"),
        "SdNorthing": attr(mean_sd, "Northing"),
        "SdHeight": attr(mean_sd, "Height"),
    }


def sync_dropped_nodes(rows: list[dict]):
    existing_serials = set()
    if DROPPED_NODES_CSV.exists():
        with open(DROPPED_NODES_CSV, newline="", encoding="utf-8") as f:
            existing_serials = {r["Serial Number"] for r in csv.DictReader(f)}

    new_rows = []
    for row in rows:
        serial = row["SerialNumber"]
        if not serial or serial in existing_serials:
            continue
        location = row["LocationName"] or ""
        rp_rl = location[len("Point: "):] if location.startswith("Point: ") else location
        new_rows.append({
            "Fix Easting": row["MeanEasting"],
            "Fix Northing": row["MeanNorthing"],
            "ROV Depth": row["MeanHeight"],
            "Start Time": row["StartTime"],
            "Fix Type": row["CalibrationType"],
            "RP_RL": rp_rl,
            "Serial Number": serial,
        })
        existing_serials.add(serial)

    if not new_rows:
        print("No new nodes to add to dropped_nodes.csv")
        return

    write_header = not DROPPED_NODES_CSV.exists()
    while True:
        try:
            with open(DROPPED_NODES_CSV, "a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=DROPPED_FIELDS)
                if write_header:
                    writer.writeheader()
                writer.writerows(new_rows)
            break
        except PermissionError:
            input(f"\n{DROPPED_NODES_CSV.name} is open in another program (e.g. Excel) "
                  f"and can't be updated. Close it, then press Enter to retry...")
    print(f"Appended {len(new_rows)} new rows to {DROPPED_NODES_CSV}")


VESSEL_TAG_RE = re.compile(r"(<Vessel>).*?(</Vessel>)")


def set_vessel_tag(xml_files: list[Path], vessel: str = "XLX90"):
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


def find_daily_duplicates(daily_rows: list[dict]) -> set[str]:
    """Filenames within one day's deployment batch that share a Serial
    Number, Filename, or node station (RP_RL) with another row in the same
    batch."""
    by_serial = defaultdict(list)
    by_filename = defaultdict(list)
    by_station = defaultdict(list)
    for row in daily_rows:
        by_serial[row["SerialNumber"]].append(row["Filename"])
        by_filename[row["Filename"]].append(row["Filename"])
        location = row["LocationName"] or ""
        station = location[len("Point: "):] if location.startswith("Point: ") else location
        by_station[station].append(row["Filename"])

    dup_filenames = set()
    for group in (by_serial, by_filename, by_station):
        for key, filenames in group.items():
            if key and len(filenames) > 1:
                dup_filenames.update(filenames)
    return dup_filenames


def build_daily_zip(rows: list[dict], target_date=None):
    """Validate the previous day's deployment (D_) fixes for unique Serial
    Number / Filename / node station, quarantine any that collide within
    that day's batch, then zip the remaining XMLs into DAILY_ZIP_DIR as
    ddmmm.zip (e.g. 18aug.zip)."""
    target_date = target_date or (datetime.now(timezone.utc).date() - timedelta(days=1))
    target_iso = target_date.isoformat()

    daily_rows = [
        r for r in rows
        if r["Filename"].startswith("D_") and (r["StartTime"] or "")[:10] == target_iso
    ]
    if not daily_rows:
        print(f"No deployment fixes found for {target_iso}; skipping daily zip")
        return

    dup_filenames = find_daily_duplicates(daily_rows)
    if dup_filenames:
        for filename in sorted(dup_filenames):
            src = INPUT_DIR / filename
            if src.exists():
                quarantine(src, "duplicate serial/filename/station within daily batch")
        daily_rows = [r for r in daily_rows if r["Filename"] not in dup_filenames]

    if not daily_rows:
        print(f"All {target_iso} deployment fixes were duplicates; no zip created")
        return

    DAILY_ZIP_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = DAILY_ZIP_DIR / f"{target_date.strftime('%d%b').lower()}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for row in daily_rows:
            src = INPUT_DIR / row["Filename"]
            if src.exists():
                zf.write(src, arcname=row["Filename"])

    print(f"Zipped {len(daily_rows)} deployment fixes for {target_iso} -> {zip_path}")


def quarantine(path: Path, reason: str):
    QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
    dest = QUARANTINE_DIR / path.name
    shutil.move(str(path), str(dest))
    print(f"Quarantined ({reason}): {path.name} -> {dest}")


def main():
    xml_files = sorted(INPUT_DIR.glob("*.xml"))
    if not xml_files:
        print(f"No XML files found in {INPUT_DIR}")
        return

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

    # set_vessel_tag(xml_files)

    rows = []
    for path in xml_files:
        try:
            rows.append(parse_file(path))
        except Exception as exc:
            print(f"Skip {path.name}: {exc}")

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} rows to {OUTPUT_CSV}")

    sync_dropped_nodes(rows)
    build_daily_zip(rows)


if __name__ == "__main__":
    main()
