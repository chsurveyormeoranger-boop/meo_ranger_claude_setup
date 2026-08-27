import argparse
from pathlib import Path

import openpyxl
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent

VELOCITY_MIN = 1400.0
VELOCITY_MAX = 1600.0


def load_raw(path: Path) -> pd.DataFrame:
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    df = pd.DataFrame(rows, columns=["Time", "Date", "Velocity", "Depth", "IPS"])
    return df.dropna(subset=["Velocity", "Depth"])


def build_profile(df: pd.DataFrame) -> list[tuple[int, float]]:
    valid = df[(df["Velocity"] >= VELOCITY_MIN) & (df["Velocity"] <= VELOCITY_MAX)].copy()
    valid["DepthRound"] = valid["Depth"].round().astype(int)

    turn_idx = valid["Depth"].values.argmin()
    down = valid.iloc[: turn_idx + 1]
    up = valid.iloc[turn_idx + 1 :]

    down_g = down.groupby("DepthRound")["Velocity"].mean()
    up_g = up.groupby("DepthRound")["Velocity"].mean()

    down_max = int(down["DepthRound"].max())
    up_max = int(up["DepthRound"].max())

    sequence = list(range(down_max, -1, -1)) + list(range(1, up_max + 1))
    groups = [down_g] * (down_max + 1) + [up_g] * up_max

    profile = []
    last_val = None
    for depth, g in zip(sequence, groups):
        val = float(g.loc[depth]) if depth in g.index else last_val
        last_val = val
        profile.append((depth, val))
    return profile


def write_svp(profile: list[tuple[int, float]], output_path: Path):
    lines = ["SVP\t"]
    for depth, velocity in profile:
        lines.append(f"{depth}\t{round(velocity, 1):g}")
    with open(output_path, "w", newline="\r\n", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def generate_svp(input_path: Path, output_path: Path):
    df = load_raw(input_path)
    profile = build_profile(df)
    write_svp(profile, output_path)
    print(f"Wrote {len(profile)} depth rows to {output_path}")


def default_output_path(input_path: Path) -> Path:
    name = input_path.stem
    if name.endswith("_raw"):
        name = name[: -len("_raw")]
    return input_path.with_name(name + ".txt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=SCRIPT_DIR / "Triton_XLX9_07082026_raw.xlsx",
        help="Raw SVP xlsx export",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output SVP txt path (defaults to <input date>.txt next to the input)",
    )
    args = parser.parse_args()

    output_path = args.output or default_output_path(args.input)
    generate_svp(args.input, output_path)


if __name__ == "__main__":
    main()
