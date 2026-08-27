import openpyxl
import statistics
import numpy as np
import shutil
from pathlib import Path
from scipy.signal import find_peaks
import matplotlib.pyplot as plt

# ---------------------------------------------------------------- settings
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
SVP_DIR = PROJECT_DIR / "12_Production" / "SVP"  # unprocessed raw casts land here
PROCESSED_DIR = SVP_DIR                          # processed .txt/.png (+ archived raw) go here too

RAW_XLSX_NAME = "Triton_XLX90_26082026.xlsx"  # <-- set to the raw file (in SVP_DIR) to process
SMOOTH_WINDOW = 11        
MIN_LEG_RANGE_M = 8.0    
VEL_DECIMALS = 1

# ------------------------------------------------------------------ load
VEL_HEADER_NAMES = {"velocity", "svp"}
DEPTH_HEADER_NAMES = {"depth"}
TIME_HEADER_NAMES = {"time"}


def _match_header(label, names):
    
    return any(name in label for name in names)


def _find_header_row(ws):
   
    for row_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=10, values_only=True), start=1):
        col_idx = {}
        for i, c in enumerate(row):
            if c is None:
                continue
            label = str(c).strip().lower()
            if _match_header(label, TIME_HEADER_NAMES):
                col_idx["time"] = i
            elif _match_header(label, VEL_HEADER_NAMES):
                col_idx["vel"] = i
            elif _match_header(label, DEPTH_HEADER_NAMES):
                col_idx["depth"] = i
        if {"time", "vel", "depth"} <= col_idx.keys():
            return row_idx, col_idx
    raise ValueError("Could not find a Time/Velocity(SVP)/Depth header row in the first 10 rows")


def load_raw(path):
   
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb.active
    header_row, col_idx = _find_header_row(ws)

    times, vels, depths = [], [], []
    for row in ws.iter_rows(min_row=header_row + 1, values_only=True):
        t, vel, depth = row[col_idx["time"]], row[col_idx["vel"]], row[col_idx["depth"]]
        if vel is None or depth is None or vel == 0:
            continue
        times.append(t)
        vels.append(float(vel))
        depths.append(float(depth))
    return times, vels, depths


def smooth(values, window):
    half = window // 2
    n = len(values)
    out = []
    for i in range(n):
        lo, hi = max(0, i - half), min(n, i + half + 1)
        out.append(sum(values[lo:hi]) / (hi - lo))
    return out


# --------------------------------------------------------- leg detection
def find_legs(depths, smoothed):
   
    arr = np.array(smoothed)
    peak_idx, _ = find_peaks(arr, prominence=MIN_LEG_RANGE_M)
    trough_idx, _ = find_peaks(-arr, prominence=MIN_LEG_RANGE_M)

    turning_points = sorted(set([0, len(arr) - 1]) | set(peak_idx.tolist()) | set(trough_idx.tolist()))

    legs = []
    for a, b in zip(turning_points[:-1], turning_points[1:]):
        lo = min(depths[a:b + 1])
        hi = max(depths[a:b + 1])
        if (hi - lo) < MIN_LEG_RANGE_M:
            continue  # too small a wiggle to be a real leg
        direction = "descent" if smoothed[b] > smoothed[a] else "ascent"
        legs.append((direction, a, b, lo, hi))
    return legs


# --------------------------------------------------------------- binning
def bin_leg(depths, vels, s, e, direction):
    """Average velocity per whole-metre depth within [s, e], return list of
    (depth, velocity) ordered in travel direction."""
    buckets = {}
    for i in range(s, e + 1):
        d = round(depths[i])
        d = max(d, 0)
        buckets.setdefault(d, []).append(vels[i])

    depth_values = sorted(buckets.keys(), reverse=(direction == "ascent"))
    return [(d, statistics.mean(buckets[d])) for d in depth_values]


# ----------------------------------------------------------------- plot
def plot_svp(down_points, up_points, out_txt_path):
    """Plot velocity-vs-depth for the down- and up-cast, with each leg's
    mean velocity marked as a vertical dashed line and shown in the legend."""
    fig, ax = plt.subplots(figsize=(6, 8))

    if down_points:
        d_depths = [d for d, _ in down_points]
        d_vels = [v for _, v in down_points]
        mean_down = statistics.mean(d_vels)
        ax.plot(d_vels, d_depths, marker="o", markersize=2, color="steelblue",
                 label=f"Downcast (mean {mean_down:.1f} m/s)")
        ax.axvline(mean_down, color="steelblue", linestyle="--", linewidth=1)

    if up_points:
        u_depths = [d for d, _ in up_points]
        u_vels = [v for _, v in up_points]
        mean_up = statistics.mean(u_vels)
        ax.plot(u_vels, u_depths, marker="o", markersize=2, color="darkorange",
                 label=f"Upcast (mean {mean_up:.1f} m/s)")
        ax.axvline(mean_up, color="darkorange", linestyle="--", linewidth=1)

    ax.invert_yaxis()
    ax.set_xlabel("Sound Velocity (m/s)")
    ax.set_ylabel("Depth (m)")
    ax.set_title("Sound Velocity Profile")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()

    png_path = Path(out_txt_path).with_suffix(".png")
    plt.savefig(png_path, dpi=150)
    plt.close()
    print(f"Wrote SVP plot to {png_path}")


# ------------------------------------------------------------------ main
def main():
    raw_xlsx = SVP_DIR / RAW_XLSX_NAME
    PROCESSED_DIR.mkdir(exist_ok=True)

    stem = raw_xlsx.stem
    if stem.endswith("_raw"):
        stem = stem[: -len("_raw")]
    out_txt = PROCESSED_DIR / f"{stem}.txt"

    times, vels, depths = load_raw(raw_xlsx)
    smoothed = smooth(depths, SMOOTH_WINDOW)
    legs = find_legs(depths, smoothed)

    print("Detected legs:")
    for direction, s, e, lo, hi in legs:
        print(f"  {direction:8s} rows {s:5d}-{e:5d}  depth {lo:5.1f} -> {hi:5.1f} m "
              f"({times[s]}-{times[e]})")

    rows = []
    down_points = []
    up_points = []
    for direction, s, e, lo, hi in legs:
        leg_rows = bin_leg(depths, vels, s, e, direction)
        rows.extend(leg_rows)
        if direction == "descent":
            down_points.extend(leg_rows)
        else:
            up_points.extend(leg_rows)

    # enforce: only one depth-0 row in the whole output
    seen_zero = False
    deduped = []
    for d, v in rows:
        if d == 0:
            if seen_zero:
                continue
            seen_zero = True
        deduped.append((d, v))

    with open(out_txt, "w") as f:
        f.write("SVP\n")
        for d, v in deduped:
            f.write(f"{d},{round(v, VEL_DECIMALS)}\n")

    print(f"\nWrote {len(deduped)} rows to {out_txt}")

    plot_svp(down_points, up_points, out_txt)

    archived_raw = PROCESSED_DIR / raw_xlsx.name
    shutil.move(str(raw_xlsx), str(archived_raw))
    print(f"Archived raw cast to {archived_raw}")


if __name__ == "__main__":
    main()
