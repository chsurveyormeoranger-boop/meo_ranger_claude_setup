"""Plot vessel speed over ground (SOG) time series from 11_Ogeo_Files/BSP/*.txt into 10_Stats/."""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
BSP_DIR = PROJECT_DIR / "11_Ogeo_Files" / "BSP"
STATS_DIR = PROJECT_DIR / "10_Stats"

SMOOTH_WINDOW = "5min"  # rolling window for smoothing

# Per CLAUDE.md: while deploying, SOG runs 0.5-1.2 kt. Zero (idle) or >2 kt
# (transiting) means the vessel is not deploying.
DEPLOY_SOG_MIN = 0.5
DEPLOY_SOG_MAX = 1.2

sns.set_theme(style="whitegrid")


def load_data() -> pd.DataFrame:
    files = sorted(BSP_DIR.glob("VESSEL_SOG_*.txt"))
    if not files:
        raise FileNotFoundError(f"No VESSEL_SOG_*.txt files found in {BSP_DIR}")

    frames = []
    for f in files:
        df = pd.read_csv(f, header=None, names=["Timestamp", "SOG"])
        frames.append(df)

    data = pd.concat(frames, ignore_index=True)
    data["Timestamp"] = pd.to_datetime(data["Timestamp"], utc=True, errors="coerce")
    data = data.dropna(subset=["Timestamp", "SOG"])
    data = data.sort_values("Timestamp").set_index("Timestamp")
    return data


def plot_sog(df: pd.DataFrame):
    deploying = df["SOG"].between(DEPLOY_SOG_MIN, DEPLOY_SOG_MAX)
    deploy_sog = df["SOG"].where(deploying)  # NaN outside deploying periods -> gaps in the line

    smoothed = deploy_sog.rolling(SMOOTH_WINDOW).mean()
    avg_speed = deploy_sog.mean()

    plt.figure(figsize=(14, 6))
    plt.plot(df.index, deploy_sog, color="lightsteelblue", linewidth=0.5, alpha=0.6, label="Raw SOG (deploying)")
    plt.plot(smoothed.index, smoothed.values, color="steelblue", linewidth=1.8, label=f"Smoothed ({SMOOTH_WINDOW})")
    plt.axhline(avg_speed, color="firebrick", linestyle="--", linewidth=1.2,
                label=f"Average: {avg_speed:.2f} kt")

    plt.title(f"Vessel Speed Over Ground — Deploying Periods ({DEPLOY_SOG_MIN}-{DEPLOY_SOG_MAX} kt)")
    plt.xlabel("Time (UTC)")
    plt.ylabel("SOG (knots)")
    plt.legend()
    plt.tight_layout()

    STATS_DIR.mkdir(exist_ok=True)
    plt.savefig(STATS_DIR / "vessel_sog_timeseries.png", dpi=150)
    plt.close()


def main():
    df = load_data()
    plot_sog(df)
    print(f"Saved {STATS_DIR / 'vessel_sog_timeseries.png'}")


if __name__ == "__main__":
    main()
