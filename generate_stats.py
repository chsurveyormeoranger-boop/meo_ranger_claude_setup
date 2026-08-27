"""Generate graphical stats from 09_Qgis/node_fixes.csv into 10_Stats/ folder."""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.axes import Axes
from matplotlib.container import BarContainer
from matplotlib.patches import Circle
from pathlib import Path
from typing import cast

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
NODE_FIXES_CSV = PROJECT_DIR / "09_Qgis" / "node_fixes.csv"
STATS_DIR = PROJECT_DIR / "10_Stats"

sns.set_theme(style="whitegrid")


def load_data() -> pd.DataFrame:
    df = pd.read_csv(NODE_FIXES_CSV)
    df["StartTime"] = pd.to_datetime(df["StartTime"], utc=True)
    df["Date"] = df["StartTime"].dt.date
    df["Hour"] = df["StartTime"].dt.hour
    df["FixType"] = df["Filename"].str.extract(r"^([DR])_").fillna("?")
    df["FixType"] = df["FixType"].map({"D": "Deployment", "R": "Recovery"}).fillna("Unknown")
    return df


def plot_nodes_per_day(df: pd.DataFrame):
    counts = df.groupby(["Date", "FixType"]).size().unstack(fill_value=0)
    ax: Axes = counts.plot(kind="bar", stacked=True, figsize=(10, 6))
    ax.set_title("Nodes per Day")
    ax.set_xlabel("Date")
    ax.set_ylabel("Node Count")
    for container in ax.containers:
        if isinstance(container, BarContainer):
            ax.bar_label(container, label_type="center", fmt=lambda v: f"{v:.0f}" if v else "")
    totals = counts.sum(axis=1)
    for x, total in enumerate(totals):
        ax.text(x, total, f"{total:.0f}", ha="center", va="bottom")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig(STATS_DIR / "nodes_per_day.png", dpi=150)
    plt.close()


def plot_cumulative_nodes(df: pd.DataFrame):
    daily = df.groupby("Date").size().sort_index().cumsum()
    plt.figure(figsize=(10, 6))
    plt.plot(daily.index.astype(str), daily.to_numpy(), marker="o")
    plt.title("Cumulative Nodes Over Time")
    plt.xlabel("Date")
    plt.ylabel("Cumulative Node Count")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig(STATS_DIR / "cumulative_nodes.png", dpi=150)
    plt.close()


def plot_calibration_type_breakdown(df: pd.DataFrame):
    counts = df["CalibrationType"].value_counts()
    plt.figure(figsize=(8, 6))
    ax: Axes = counts.plot(kind="bar", color="steelblue")
    ax.bar_label(cast(BarContainer, ax.containers[0]))
    plt.title("Fix Count by Calibration Type")
    plt.xlabel("Calibration Type")
    plt.ylabel("Count")
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    plt.savefig(STATS_DIR / "calibration_type_breakdown.png", dpi=150)
    plt.close()


def plot_position_accuracy(df: pd.DataFrame):
    sd_cols = ["SdEasting", "SdNorthing", "SdHeight"]
    melted = df[sd_cols].melt(var_name="Component", value_name="StdDev (m)")
    plt.figure(figsize=(8, 6))
    sns.boxplot(data=melted, x="Component", y="StdDev (m)")
    plt.title("Position Fix Standard Deviation")
    plt.tight_layout()
    plt.savefig(STATS_DIR / "position_accuracy_sd.png", dpi=150)
    plt.close()


def plot_hourly_distribution(df: pd.DataFrame):
    counts = df.groupby("Hour").size().reindex(range(24), fill_value=0)
    plt.figure(figsize=(10, 6))
    ax: Axes = counts.plot(kind="bar", color="darkorange")
    ax.bar_label(cast(BarContainer, ax.containers[0]))
    plt.title("Node Fixes by Hour of Day (UTC)")
    plt.xlabel("Hour (UTC)")
    plt.ylabel("Count")
    plt.tight_layout()
    plt.savefig(STATS_DIR / "hourly_distribution.png", dpi=150)
    plt.close()


def plot_delta_outliers(df: pd.DataFrame):
    d = df.dropna(subset=["DeltaEasting", "DeltaNorthing"])
    if d.empty:
        return
    x = d["DeltaEasting"].astype(float)
    y = d["DeltaNorthing"].astype(float)
    r = np.hypot(x, y)
    threshold = r.mean() + 2 * r.std()
    is_outlier = r > threshold

    _, ax = plt.subplots(figsize=(8, 8))
    ax.scatter(x[~is_outlier], y[~is_outlier], s=25, alpha=0.6, color="steelblue", label="Fix")
    ax.scatter(x[is_outlier], y[is_outlier], s=45, color="red", label="Outlier (>mean+2SD)")
    for _, row in d[is_outlier].iterrows():
        ax.annotate(
            str(row["SerialNumber"]),
            (row["DeltaEasting"], row["DeltaNorthing"]),
            fontsize=7,
            xytext=(4, 4),
            textcoords="offset points",
        )

    for k, ls in ((1, "--"), (2, ":")):
        circ = Circle((0, 0), r.mean() + k * r.std(), fill=False, linestyle=ls, color="gray", label=f"mean+{k}SD")
        ax.add_patch(circ)

    ax.axhline(0, color="black", linewidth=0.5)
    ax.axvline(0, color="black", linewidth=0.5)
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_xlabel("Delta Easting (m)")
    ax.set_ylabel("Delta Northing (m)")
    ax.set_title("Position Delta Outliers (Preplot vs Fix)")
    ax.legend(loc="upper right", fontsize=8)
    plt.tight_layout()
    plt.savefig(STATS_DIR / "delta_outlier_scatter.png", dpi=150)
    plt.close()


def compute_deploy_gaps(df: pd.DataFrame) -> pd.DataFrame:
    """Per consecutive-fix-pair (same RL, sorted by StartTime): time gap, heading, spacing."""
    dep = df[df["FixType"] == "Deployment"].copy()
    loc = dep["LocationName"].str.extract(r"Point:\s*(\d+)_(\d+)")
    dep["RL"] = pd.to_numeric(loc[0], errors="coerce")
    dep["RP"] = pd.to_numeric(loc[1], errors="coerce")
    dep["LocationEasting"] = pd.to_numeric(dep["LocationEasting"], errors="coerce")
    dep["LocationNorthing"] = pd.to_numeric(dep["LocationNorthing"], errors="coerce")
    dep = dep.dropna(subset=["RL", "RP", "LocationEasting", "LocationNorthing"])
    dep = dep.sort_values(["RL", "StartTime"])

    g = dep.groupby("RL")
    dep["dt_min"] = g["StartTime"].diff().dt.total_seconds() / 60
    dRP = g["RP"].diff()
    dE = g["LocationEasting"].diff()
    dN = g["LocationNorthing"].diff()
    dep["spacing_m"] = np.hypot(dE, dN)
    dep["heading"] = np.select([dRP > 0, dRP < 0], [50, 230], default=np.nan)
    dep["spacing_class"] = np.where(
        (dep["spacing_m"] - 259.5).abs() < (dep["spacing_m"] - 519).abs(), "dense", "sparse"
    )
    return dep.dropna(subset=["dt_min", "heading"])


def compute_rl_completion_hours(df: pd.DataFrame) -> pd.Series:
    """Per receiver line: hours from first to last deployment fix."""
    dep = df[df["FixType"] == "Deployment"].copy()
    loc = dep["LocationName"].str.extract(r"Point:\s*(\d+)_(\d+)")
    dep["RL"] = pd.to_numeric(loc[0], errors="coerce")
    dep = dep.dropna(subset=["RL"])
    span = dep.groupby("RL")["StartTime"].agg(lambda s: (s.max() - s.min()).total_seconds() / 3600)
    return span[span > 0]


def _plot_duration_hist(values: pd.Series, unit: str, title: str, xlabel: str, color: str, filename: str):
    plt.figure(figsize=(8, 6))
    plt.hist(values, bins=20, color=color, edgecolor="black")
    mean_val = values.mean()
    plt.axvline(mean_val, color="black", linestyle="--", label=f"Mean = {mean_val:.1f} {unit}")
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel("Count")
    plt.legend()
    plt.tight_layout()
    plt.savefig(STATS_DIR / filename, dpi=150)
    plt.close()


def plot_time_between_nodes_by_heading(gaps: pd.DataFrame):
    headings = [
        (50, "Heading 50° (RP increasing)", "steelblue", "time_between_nodes_heading50.png"),
        (230, "Heading 230° (RP decreasing)", "indianred", "time_between_nodes_heading230.png"),
    ]
    for heading, label, color, filename in headings:
        d = gaps.loc[gaps["heading"] == heading, "dt_min"]
        if d.empty:
            continue
        _plot_duration_hist(
            d, "min", f"Time Between Nodes — {label}", "Time Between Nodes (min)", color, filename
        )


def plot_time_between_nodes_by_spacing(gaps: pd.DataFrame):
    classes = [
        ("dense", "Dense Spacing (~259.5m)", "seagreen", "time_between_dense_nodes.png"),
        ("sparse", "Sparse Spacing (~519m)", "darkorange", "time_between_sparse_nodes.png"),
    ]
    for cls, label, color, filename in classes:
        d = gaps.loc[gaps["spacing_class"] == cls, "dt_min"]
        if d.empty:
            continue
        _plot_duration_hist(
            d, "min", f"Time Between Nodes — {label}", "Time Between Nodes (min)", color, filename
        )


def plot_rl_completion_time(hours: pd.Series):
    if hours.empty:
        return
    _plot_duration_hist(
        hours,
        "hr",
        "Time to Complete Deploying a Receiver Line",
        "Duration (hours)",
        "mediumpurple",
        "receiver_line_completion_time.png",
    )


def plot_fix_duration(df: pd.DataFrame):
    duration_s = pd.to_timedelta(df["Duration"]).dt.total_seconds()
    plt.figure(figsize=(8, 6))
    plt.hist(duration_s, bins=20, color="seagreen", edgecolor="black")
    plt.title("Fix Duration Distribution")
    plt.xlabel("Duration (s)")
    plt.ylabel("Count")
    plt.tight_layout()
    plt.savefig(STATS_DIR / "fix_duration_distribution.png", dpi=150)
    plt.close()


def main():
    STATS_DIR.mkdir(parents=True, exist_ok=True)
    df = load_data()

    plot_nodes_per_day(df)
    plot_cumulative_nodes(df)
    plot_calibration_type_breakdown(df)
    plot_position_accuracy(df)
    plot_hourly_distribution(df)
    plot_fix_duration(df)
    plot_delta_outliers(df)

    gaps = compute_deploy_gaps(df)
    plot_time_between_nodes_by_heading(gaps)
    plot_time_between_nodes_by_spacing(gaps)
    plot_rl_completion_time(compute_rl_completion_hours(df))

    print(f"Wrote 12 graphs to {STATS_DIR}")


if __name__ == "__main__":
    main()
