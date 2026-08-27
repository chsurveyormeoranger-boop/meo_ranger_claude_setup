"""Plot Easting/Northing positions from a QINSy calibration fix XML.

Usage:
    python plot_fix_position.py "0D 1482026.xml"
"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib.pyplot as plt


def parse_fix(xml_path: Path):
    root = ET.parse(xml_path).getroot()

    target = root.find(".//Settings/Location")
    mean = root.find(".//Statistics/Mean/Position")
    sd = root.find(".//Statistics/Mean/Sd")
    fixes = root.findall(".//Data/Position")

    target_xy = (float(target.get("Easting")), float(target.get("Northing")))
    mean_xy = (float(mean.get("Easting")), float(mean.get("Northing")))
    fix_xy = [(float(p.get("Easting")), float(p.get("Northing"))) for p in fixes]
    sd_en = (float(sd.get("Easting")), float(sd.get("Northing")), float(sd.get("Height")))

    return target, target_xy, mean_xy, fix_xy, sd_en


def plot_fix(xml_path: Path, out_path: Path | None = None):
    target, target_xy, mean_xy, fix_xy, sd_en = parse_fix(xml_path)

    fig, ax = plt.subplots(figsize=(8, 8))

    xs, ys = zip(*fix_xy)
    ax.scatter(xs, ys, c="steelblue", s=30, label="Individual fixes", zorder=2)

    sd_e, sd_n, sd_h = sd_en
    ax.scatter(*mean_xy, c="red", marker="x", s=120, linewidths=2,
               label=f"Mean position (SD E={sd_e:.2f} N={sd_n:.2f} H={sd_h:.2f})", zorder=3)
    ax.scatter(*target_xy, c="black", marker="+", s=180, linewidths=2, label=f"Target ({target.get('Name')})", zorder=3)

    ax.set_xlabel("Easting (m)")
    ax.set_ylabel("Northing (m)")
    ax.set_title(f"Fix positions — {xml_path.name} (focused on mean)")

    pad = 1.0
    ax.set_xlim(min(xs) - pad, max(xs) + pad)
    ax.set_ylim(min(ys) - pad, max(ys) + pad)
    ax.set_aspect("equal", adjustable="box")

    ax.legend()
    ax.grid(True, linestyle="--", alpha=0.4)

    fig.tight_layout()

    out_path = out_path or xml_path.with_suffix(".png")
    fig.savefig(out_path, dpi=150)
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python plot_fix_position.py <path-to-xml>")
        sys.exit(1)

    plot_fix(Path(sys.argv[1]))
