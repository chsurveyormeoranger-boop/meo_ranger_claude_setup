import csv
import glob
import os
from pathlib import Path

# --- CONFIGURATION ---

directory = str(Path(__file__).resolve().parent.parent / "15_SPS")

def process_file(input_file):
    base_name = os.path.basename(input_file)
    output_file = os.path.join(directory, os.path.splitext(base_name)[0] + '.WGS84.csv')
    
    try:
        with open(input_file, 'r') as f_in, open(output_file, 'w', newline='') as f_out:
            writer = csv.writer(f_out)
            writer.writerow(['Line Name', 'Sequence Number', 'Shotpoint', 'Gun ID', 'Water Depth', 'Eastings', 'Northings', 'Julian Day', 'Time'])
            
            for line in f_in:
                if not line.startswith('S'):
                    continue
                    
                tokens = line.split()
                if len(tokens) < 10:
                    continue

                line_name = tokens[1]
                try:
                    seq_num = line_name.split('-')[1]
                    seq_num = str(int(seq_num))
                except:
                    seq_num = ""

                shotpoint = tokens[2]
                try:
                    shotpoint = str(int(float(shotpoint)))
                except:
                    pass

                point_index_code = tokens[3]
                gun_id = point_index_code[1:] if len(point_index_code) == 3 else point_index_code
                water_depth = tokens[6]
                eastings = tokens[7]
                northings = tokens[8]
                
                # tokens[9] = surface elevation + julian day(3) + hhmmss(6) + '.' + microsecond(6)
                full_val = tokens[9]
                if len(full_val) >= 16:
                    suffix = full_val[-16:]
                    julian_day = suffix[:3]
                    time_val = suffix[3:]
                else:
                    julian_day = ""
                    time_val = full_val

                writer.writerow([
                    line_name,
                    seq_num,
                    shotpoint,
                    gun_id,
                    water_depth,
                    eastings,
                    northings,
                    julian_day,
                    time_val
                ])
        print(f"Status: Processed {base_name} -> {os.path.basename(output_file)}")
    except Exception as e:
        print(f"Error processing {base_name}: {e}")

def process_all_files():
    print(f"--- SPS PROCESSING STARTING in {directory} ---")
    sps_pattern = os.path.join(directory, '*.S01')
    sps_files = glob.glob(sps_pattern)
    
    if not sps_files:
        print(f"Warning: No .S01 files found in {directory}")
        return

    print(f"Status: Found {len(sps_files)} files to process.")
    for sps_file in sps_files:
        process_file(sps_file)
    print("--- SPS PROCESSING FINISHED ---")

# Execute immediately for QGIS Console compatibility
process_all_files()
