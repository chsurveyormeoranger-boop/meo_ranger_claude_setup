# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

When working with data files such as csv files or excel files, give priority to using pandas and if it cannot be used for that particular file then do what is best for it.

## File definition

| File | Description |
|--------|---------|
| `../95_Preplot/source/OBN013226_20260716_SRC_UTM48N.s01`| Source preplot |
| `../95_Preplot/receiver/OBN013226_20260716_RCV_UTM48N.r01`| Receiver preplot |
| `../` | Project directory |

A preplot file contains, among others the Easting, Northing of the source or receiver
positions.


## Project Context

This is a data processing and reporting project for the **Murphy OBN project in Vietnam**, an ocean bottom node marine seismic campaign by PXGEO for Murphy oil, offshore Vietnam.

## Operation Description

The ROV deploys Node on the seabed and drops these on pre defined location as indicated in the **Receiver preplot**.

SOG (Speed over ground). When in operation, SOG is between 0.5 to 1.2 knots, depending on weather conditions. We log the speed all the time 24/7. If the speed is zero for a long time, that means we are not deploying. When the speed is more than 2 knots, that also means we are not deploying

## Key Scripts

| Script | Purpose |
|--------|---------|
| `check_xml_files.py` | Parses QINSy calibration XML files in `../12_Production/xml_files` (minus `<Data>`); validates each filename against `D_#####_#.xml` (deployment) / `R_#####.xml` (recovery) — on first non-conforming filename, moves that file to `../12_Production/xml_files/Quarantine` and aborts the run; otherwise dumps parsed calibration fields (position, stats, deltas, SD) to `../12_Production/dropped_nodes.csv`. Also validates the previous day's deployment (`D_`) fixes for unique Serial Number / Filename / node station (RP_RL) — any that collide within that day's batch are quarantined and excluded — then zips the remaining XMLs for that day into `../12_Production/xml_files/daily_zips` (e.g. `18aug.zip`) |
| `generate_stats.py` | Reads `../09_Qgis/node_fixes.csv` and writes 12 PNG graphs to `../10_Stats/`: `nodes_per_day.png`, `cumulative_nodes.png`, `calibration_type_breakdown.png`, `position_accuracy_sd.png`, `hourly_distribution.png`, `fix_duration_distribution.png`, `delta_outlier_scatter.png`, `time_between_nodes_heading50.png`, `time_between_nodes_heading230.png`, `time_between_dense_nodes.png`, `time_between_sparse_nodes.png`, `receiver_line_completion_time.png`. Heading 50°/230° = RP increasing/decreasing within a receiver line; dense/sparse spacing (~259.5m/~519m) classified from preplot Easting/Northing distance between consecutive deployment fixes on same RL |
| `set_vessel_tag.py` | Validates filenames (`D_#####_#.xml`/`R_#####.xml`) and duplicate serials in `../11_Ogeo_Files/raw`, quarantining via `check_xml_files.quarantine` on failure; then rewrites `<Vessel>` text to `XLX90` in place via byte-level regex substitution (preserves original encoding, quote style, formatting — does not reserialize with ElementTree) |
| `process_svp.py` | Converts a raw SVP logger export (`../12_Production/SVP/*.xlsx`, 1 reading/sec) into a depth-binned `SVP` text profile; detects real descent/ascent legs by depth-trend prominence, bins velocity per whole-metre depth, writes `.txt` + a velocity-vs-depth `.png` to `SVP/`, then archives the raw `*_raw.xlsx` into `SVP/` too |
| `plot_sog.py` | Reads all `../11_Ogeo_Files/BSP/VESSEL_SOG_*.txt` (timestamp,SOG), concatenates and sorts by time, plots raw + 5-min rolling-smoothed speed over ground with the overall average as a reference line, saves `../10_Stats/vessel_sog_timeseries.png` |
| `sort_node_photos.py` | Sorts every node photo under `../13_Node_Photos/photos/` in place (loose `D_#####_#.jpg` files, day-batch zips, already-extracted day folders, `dive*.7z` archives) into `../13_Node_Photos/photos/<serial>/` by the first 5-digit run in the filename; copies only (sources untouched), skips files already filed, warns instead of overwriting on a same-name/different-content conflict. Requires `py7zr` for the `.7z` archives |
| `process_sps.py` | Converts every `.S01` SPS nav file in `../15_SPS` to a `.WGS84.csv` in the same folder (Line Name, Sequence Number, Shotpoint, Gun ID, Water Depth, Eastings, Northings, Julian Day, Time), parsed from the whitespace-delimited `S`-record lines |

## Stats Directory (`../10_Stats`)

Output folder for graphical stats. `generate_stats.py` writes 12 node-fix PNGs from `../09_Qgis/node_fixes.csv` (regenerate by rerunning after `check_xml_files.py` refreshes `node_fixes.csv`); `plot_sog.py` writes `vessel_sog_timeseries.png` from `../11_Ogeo_Files/BSP/VESSEL_SOG_*.txt`.

## Dependencies

- `pandas`, `matplotlib`, `seaborn` — used by `generate_stats.py` / `plot_sog.py`
- `openpyxl`, `numpy`, `scipy` — used by `process_svp.py`
- `py7zr` — used by `sort_node_photos.py` to unpack `dive*.7z` archives
- No `requirements.txt`; dependencies embedded in scripts

## Path Notes

Several scripts contain hardcoded absolute paths (`C:\Users\nv6.chsurvey\...`). When modifying for portability, prefer paths relative to the script's `__file__` location.

## Node CSV File Description

| file | description |
|---- | ----------- |
| `../09_Qgis/node_fixes.csv` | file of all nodes deployed |
| `../11_Ogeo_Files/BSP/VESSEL_SOG_*.txt` | Speed over ground of the vessel |
| `../12_Production/SVP/*.xlsx` | raw SVP file |
| `../12_Production/SVP/*.txt` | processed SVP file |

## Directories

| directory | description |
|---- | ----------- |
| `../11_Ogeo_Files/BSP` | folder where speed over ground of the vessel is stored |
| `../12_Production/SVP` | Unprocessed raw SVP cast exports (`*.xlsx`) land here. |
| `../11_Ogeo_Files/raw` | Folder where node xmls are initially stored. |
| `../12_Production/xml_files/daily_zips` | Per-day zips of validated deployment XMLs, written by `check_xml_files.py` |
| `../13_Node_Photos/photos` | Node photos folder |
| `../04_Calibrations` | folder where all calibration data and verification data is stored |
| `../15_SPS` | Folder where raw source-side `.S01` SPS nav files are stored; `process_sps.py` converts each to a `.WGS84.csv` in place |


## Master Deliverable Column Reference (`../09_Qgis/node_fixes.csv`)

| Col | Contents |
|-----|----------|
| A | Node Serial Number |
| B | Filename |
| E | Fix Type, either "Establishment Fix" or "Position Fix"  |
| G | UTC time when fix was taken. Format is YYY-MM-DDTHH:MM:SS.000+00:00 |
| H | UTC time when fix finished. Format is YYY-MM-DDTHH:MM:SS.000+00:00 |
| L | Node Position. It is written as Point:RL_RP, where RL is receiver line, RP is receiver point |
| M | Node Position Easting |
| N | Node Position Northing |
| X | Mean aslaid Node Position Easting |
| Y | Mean aslaid Node Position Northing |
| Z | Mean aslaid Node Position Depth |

## Definition of acronyms

| Acronym | Definition |
| ------- | ---------- |
| SVP | Sound Velocity Profile - A sound velocity profile is a graph or set of data that shows how the speed of sound changes at different depths in a body of water. It helps scientists and ships understand how sound waves bend as they travel through the water column |
| SPS | Files that end with *.SO1. |
| BSP | Bottom Speed. This is the speed of the vessel over ground |
| SOG | Speed over ground |

## Definition of terms

| Term | Definition |
| ---- | ---------- |
| node serial number | This is the five digit serial number present in the xml files and the node photo's files |

## SPS File description

| ITEM | DEFINITION | COLUMNS | FORMAT |
| ---- | ---------- | ------- | ------ |
| 1 | Record identification | 1-1 | S |  
| 2 | Line name (right adjusted) | 2-11 | F10.2 | 
| 3 | Point number (right adjusted) | 12-21 | F10.2 | 
| 4 | Blank | 22-23 | |          
| 5 | Point index | 24-24 | I1 |    
| 6 | Point code | 25-26 | A2 |    
| 7 | Static correction | 27-30 | I4 |   
| 8 | Point depth | 31-34 | F4.1 | 
| 9 | Seismic datum | 35-38 | I4 |    
| 10 | Uphole time | 39-40 | I2 |   
| 11 | Water depth at point | 41-46 | F6.1 |  
| 12 | Point easting (m) | 47-55 | F9.1 |  
| 13 | Point northing (m) | 56-65 | F10.1 |
| 14 | Surface elevation at point | 66-71 | F6.1 |  
| 15 | Julian day | 72-74 | I3 |   
| 16 | Time (hhmmss) | 75-80 | 3I2 |   
| 17 | Punctuation ('.') | 81-81 | A1 |   
| 18 | Time (microsecond part) | 82-87 | I6 |   
| 19 | Sequence Num (right adjusted) | 88-92 | I5 |    
| 20 | Nominal Survey Azimuth (deg) | 93-95 | I3 |    
| 21 | Year of Shot | 96-97 | I2 |    
| 22 | Depth Edit Flag | 98-98 | I1 |   
| 23 | Gun Timing Edit Flag | 99-99 | I1 |    
| 24 | Gun Pressure Edit Flag | 100-100 | I1 |    
| 25 | Source repeatability edit flag | 101-101 | I1 |    
| 26 | Source position accuracy flag | 102-102 | I1 |    
| 27 | Shot Dither (ms) | 103-107 | I5 |   
