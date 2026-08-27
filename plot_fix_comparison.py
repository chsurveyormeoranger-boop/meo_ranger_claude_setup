import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt

from plot_fix_position import parse_fix

COLORS = ["steelblue", "darkorange", "seagreen", "purple", "firebrick", "teal"]


def plot_comparison(xml_paths: list[Path], out_path: Path | None = None):
    fig, ax = plt.subplots(figsize=(9, 9))

    # first pass: parse everything and lock in the target position (shared by
    # all heading checks) before drawing anything
    target = None
    target_xy = None
    all_xy = []
    checks = []
    for i, xml_path in enumerate(xml_paths):
        t, txy, mean_xy, fix_xy, _sd_en = parse_fix(xml_path)
        if target_xy is None:
            target, target_xy = t, txy
        checks.append((xml_path, mean_xy, fix_xy, COLORS[i % len(COLORS)]))
        all_xy.extend(fix_xy)
    all_xy.append(target_xy)

    target_e, target_n = target_xy

    for xml_path, mean_xy, fix_xy, color in checks:
        label = xml_path.stem
        mean_e, mean_n = mean_xy
        delta = math.hypot(mean_e - target_e, mean_n - target_n)

        xs, ys = zip(*fix_xy)
        ax.scatter(xs, ys, c=color, s=20, alpha=0.5, zorder=2)
        ax.scatter(*mean_xy, c=color, marker="x", s=140, linewidths=2,
                   label=f"{label} mean E={mean_e:.2f} N={mean_n:.2f} Δ={delta:.2f}m",
                   zorder=3)

    ax.scatter(*target_xy, c="black", marker="+", s=220, linewidths=2,
               label=f"Target ({target.get('Name')}) E={target_e:.2f} N={target_n:.2f}", zorder=4)

    ax.set_xlabel("Easting (m)")
    ax.set_ylabel("Northing (m)")
    ax.set_title("Fix position comparison (focused on means)")
    ax.ticklabel_format(style="plain", useOffset=False, axis="both")

    all_xs, all_ys = zip(*all_xy)
    pad = 1.0
    ax.set_xlim(min(all_xs) - pad, max(all_xs) + pad)
    ax.set_ylim(min(all_ys) - pad, max(all_ys) + pad)
    ax.set_aspect("equal", adjustable="box")

    ax.legend()
    ax.grid(True, linestyle="--", alpha=0.4)

    fig.tight_layout()

    out_path = out_path or Path("fix_comparison.png")
    fig.savefig(out_path, dpi=150)
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python plot_fix_comparison.py <xml1> <xml2> ...")
        sys.exit(1)

    plot_comparison([Path(p) for p in sys.argv[1:]])
