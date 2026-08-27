"""For each source line in 15_SPS, find the first and last Gun A1 shot and
write one summary row per line to 15_SPS/A1_first_last_shots.csv."""

from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
SPS_DIR = PROJECT_DIR / "15_SPS"
OUTPUT_CSV = SPS_DIR / "A1_first_last_shots.csv"

GUN = "A1"


def parse_a1_shots(sps_file: Path) -> pd.DataFrame:
    """Return a DataFrame of Gun A1 S-records (line_name, shotpoint, easting,
    northing, julian_day, time) in file order."""
    records = []
    with open(sps_file, "r") as f:
        for line in f:
            if not line.startswith("S"):
                continue
            tokens = line.split()
            if len(tokens) < 10:
                continue

            point_index_code = tokens[3]
            gun_id = point_index_code[1:] if len(point_index_code) == 3 else point_index_code
            if gun_id != GUN:
                continue

            full_val = tokens[9]
            if len(full_val) >= 16:
                suffix = full_val[-16:]
                julian_day = suffix[:3]
                time_val = suffix[3:]
            else:
                julian_day = ""
                time_val = full_val

            records.append({
                "line_name": tokens[1],
                "shotpoint": tokens[2],
                "easting": tokens[7],
                "northing": tokens[8],
                "julian_day": julian_day,
                "time": time_val,
            })

    df = pd.DataFrame(records)
    if not df.empty:
        df["shotpoint"] = df["shotpoint"].apply(
            lambda v: str(int(float(v))) if v.replace(".", "", 1).lstrip("-").isdigit() else v
        )
    return df


def main():
    sps_files = sorted(SPS_DIR.glob("*.S01"))
    if not sps_files:
        print(f"No .S01 files found in {SPS_DIR}")
        return

    rows = []
    for sps_file in sps_files:
        shots = parse_a1_shots(sps_file)
        if shots.empty:
            print(f"Warning: no Gun {GUN} shots found in {sps_file.name}")
            continue

        first, last = shots.iloc[0], shots.iloc[-1]
        wkt = f"LINESTRING ({first.easting} {first.northing}, {last.easting} {last.northing})"

        rows.append({
            "Line Name": first.line_name,
            "First A1 Shotpoint": first.shotpoint,
            "First A1 Easting": first.easting,
            "First A1 Northing": first.northing,
            "First A1 Julian Day": first.julian_day,
            "First A1 Time": first.time,
            "Last A1 Shotpoint": last.shotpoint,
            "Last A1 Easting": last.easting,
            "Last A1 Northing": last.northing,
            "Last A1 Julian Day": last.julian_day,
            "Last A1 Time": last.time,
            "WKT": wkt,
        })

    pd.DataFrame(rows).to_csv(OUTPUT_CSV, index=False)
    print(f"Wrote {len(rows)} lines to {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
