"""Compare mean ROV node-check fixes against as-laid (target) positions.

Reads QINSy calibration XMLs named "node check <serial>hdg<heading>.xml",
each holding a target (as-laid) position, a mean fix, SD's and individual
fixes. Groups by serial number (a node is checked at two reciprocal
headings, e.g. 50 and 230), writes a summary CSV, one comparison PNG per
node, and two overview PNGs for presentation.

Usage:
    python node_position_check.py [xml_dir]

Defaults xml_dir to this script's own folder.
"""
import csv
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib.pyplot as plt

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
OUT_DIR = PROJECT_DIR / "stats" / "node_check"
SUMMARY_CSV = PROJECT_DIR / "stats" / "node_check_summary.csv"

FILENAME_RE = re.compile(r"node check (\d+)hdg(\d+)\.xml$", re.IGNORECASE)

FIELDS = [
    "Serial", "Heading", "Filename", "TargetName",
    "TargetEasting", "TargetNorthing",
    "MeanEasting", "MeanNorthing", "MeanHeight",
    "DeltaEasting", "DeltaNorthing", "Delta2D",
    "SdEasting", "SdNorthing", "SdHeight", "FixCount",
]


def parse_check(path: Path) -> dict:
    root = ET.parse(path).getroot()
    calibration = root.find("Calibration")
    settings = calibration.find("Settings")
    target = settings.find("Location")
    stats = calibration.find("Statistics")
    mean = stats.find("Mean")
    mean_pos = mean.find("Position")
    sd = mean.find("Sd")
    fixes = calibration.findall("Data/Position")

    m = FILENAME_RE.search(path.name)
    serial, heading = (m.group(1), m.group(2)) if m else ("UNKNOWN", "?")

    target_e, target_n = float(target.get("Easting")), float(target.get("Northing"))
    mean_e = float(mean_pos.get("Easting"))
    mean_n = float(mean_pos.get("Northing"))
    mean_h = float(mean_pos.get("Height"))
    delta_e = mean_e - target_e
    delta_n = mean_n - target_n

    return {
        "Serial": serial,
        "Heading": heading,
        "Filename": path.name,
        "TargetName": target.get("Name"),
        "TargetEasting": target_e,
        "TargetNorthing": target_n,
        "MeanEasting": mean_e,
        "MeanNorthing": mean_n,
        "MeanHeight": mean_h,
        "DeltaEasting": delta_e,
        "DeltaNorthing": delta_n,
        "Delta2D": math.hypot(delta_e, delta_n),
        "SdEasting": float(sd.get("Easting")),
        "SdNorthing": float(sd.get("Northing")),
        "SdHeight": float(sd.get("Height")),
        "FixCount": int(stats.get("Count")),
        "FixXY": [(float(p.get("Easting")), float(p.get("Northing"))) for p in fixes],
    }


def load_checks(xml_dir: Path) -> list[dict]:
    checks = []
    for path in sorted(xml_dir.glob("node check *.xml")):
        if not FILENAME_RE.search(path.name):
            print(f"Skip (bad filename): {path.name}")
            continue
        checks.append(parse_check(path))
    return checks


def write_summary(checks: list[dict]):
    SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(SUMMARY_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in sorted(checks, key=lambda r: (r["Serial"], r["Heading"])):
            writer.writerow(row)
    print(f"Wrote {len(checks)} rows to {SUMMARY_CSV}")


def plot_node(serial: str, node_checks: list[dict]):
    fig, ax = plt.subplots(figsize=(8, 8))
    colors = {"50": "steelblue", "230": "darkorange"}

    target_xy = (node_checks[0]["TargetEasting"], node_checks[0]["TargetNorthing"])
    target_name = node_checks[0]["TargetName"]

    all_xy = [target_xy]
    for chk in node_checks:
        heading = chk["Heading"]
        color = colors.get(heading, "seagreen")
        xs, ys = zip(*chk["FixXY"])
        ax.scatter(xs, ys, c=color, s=20, alpha=0.5, zorder=2)
        ax.scatter(
            chk["MeanEasting"], chk["MeanNorthing"], c=color, marker="x", s=140, linewidths=2,
            label=(
                f"Hdg {heading} mean  ΔE={chk['DeltaEasting']:+.2f} ΔN={chk['DeltaNorthing']:+.2f} "
                f"(2D={chk['Delta2D']:.2f}m)  SD E={chk['SdEasting']:.2f} N={chk['SdNorthing']:.2f} H={chk['SdHeight']:.2f}"
            ),
            zorder=3,
        )
        all_xy.extend(chk["FixXY"])

    ax.scatter(*target_xy, c="black", marker="+", s=220, linewidths=2,
               label=f"As-laid target ({target_name})", zorder=4)

    ax.set_xlabel("Easting (m)")
    ax.set_ylabel("Northing (m)")
    ax.set_title(f"Node {serial} — mean fix vs as-laid position")

    all_xs, all_ys = zip(*all_xy)
    pad = 1.0
    ax.set_xlim(min(all_xs) - pad, max(all_xs) + pad)
    ax.set_ylim(min(all_ys) - pad, max(all_ys) + pad)
    ax.set_aspect("equal", adjustable="box")

    ax.legend(fontsize=8, loc="best")
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"node_{serial}_check.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {out_path}")


def plot_overview_bar(checks: list[dict]):
    checks = sorted(checks, key=lambda r: (r["Serial"], r["Heading"]))
    labels = [f"{c['Serial']}\nhdg{c['Heading']}" for c in checks]
    delta2d = [c["Delta2D"] for c in checks]
    sd_2d = [math.hypot(c["SdEasting"], c["SdNorthing"]) for c in checks]
    colors = ["steelblue" if c["Heading"] == "50" else "darkorange" for c in checks]

    fig, ax = plt.subplots(figsize=(max(10, len(checks) * 0.9), 6))
    x = range(len(checks))
    bars = ax.bar(x, delta2d, yerr=sd_2d, capsize=4, color=colors)
    ax.bar_label(bars, fmt="%.2f m", padding=8, fontsize=8)

    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel("Mean fix vs as-laid offset, 2D (m)")
    ax.set_title("Node check: mean fix offset from as-laid position (error bar = SD)")

    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color="steelblue", label="Hdg 50"), Patch(color="darkorange", label="Hdg 230")])
    ax.grid(True, axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "overview_offset_bar.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {out_path}")


def plot_overview_scatter(checks: list[dict]):
    fig, ax = plt.subplots(figsize=(8, 8))
    colors = {"50": "steelblue", "230": "darkorange"}

    for chk in checks:
        color = colors.get(chk["Heading"], "seagreen")
        ax.scatter(chk["DeltaEasting"], chk["DeltaNorthing"], c=color, s=60, zorder=3)
        ax.annotate(
            f"{chk['Serial']}/{chk['Heading']}",
            (chk["DeltaEasting"], chk["DeltaNorthing"]),
            fontsize=7, xytext=(5, 5), textcoords="offset points",
        )

    r = math.hypot(0, 0)
    max_r = max(c["Delta2D"] for c in checks) if checks else 1.0
    for radius, ls in ((max_r * 0.5, ":"), (max_r, "--")):
        circ = plt.Circle((0, 0), radius, fill=False, linestyle=ls, color="gray", linewidth=1)
        ax.add_patch(circ)

    ax.axhline(0, color="black", linewidth=0.5)
    ax.axvline(0, color="black", linewidth=0.5)
    ax.set_xlabel("Delta Easting (m)  [fix - as-laid]")
    ax.set_ylabel("Delta Northing (m)  [fix - as-laid]")
    ax.set_title("Node check: fix offset vectors from as-laid position")
    ax.set_aspect("equal", adjustable="datalim")

    from matplotlib.lines import Line2D
    handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor="steelblue", markersize=8, label="Hdg 50"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="darkorange", markersize=8, label="Hdg 230"),
    ]
    ax.legend(handles=handles)
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "overview_offset_scatter.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {out_path}")


def main():
    xml_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else SCRIPT_DIR
    checks = load_checks(xml_dir)
    if not checks:
        print(f"No 'node check *.xml' files found in {xml_dir}")
        return

    write_summary(checks)

    by_serial: dict[str, list[dict]] = {}
    for chk in checks:
        by_serial.setdefault(chk["Serial"], []).append(chk)
    for serial, node_checks in by_serial.items():
        plot_node(serial, node_checks)

    plot_overview_bar(checks)
    plot_overview_scatter(checks)

    print(f"\nDone: {len(checks)} fixes across {len(by_serial)} nodes.")


if __name__ == "__main__":
    main()
