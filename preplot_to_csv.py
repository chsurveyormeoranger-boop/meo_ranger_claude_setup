from pyproj import Proj, Transformer


class PreplotToCsv:

    def __init__(self, preplot_path):
        self.preplot = preplot_path

    # Coverts P190 preplot to a dataframe
    def get_preplot_coordinates(self):

        full_lines = []

        with open(self.preplot, 'r') as file:
            for line in file:
                # print(line)
                match = re.match(r"S(\d{4})\s+(\d+)(\d{6}\.\d{2}[NS])(\d{7}\.\d{2}[EW])\s+(\d+\.\d)(\d+\.\d)", line.strip())
                if match:
                    # print('Match found')
                    linename, sp, lat, lon, east, north = match.groups()
                    # print(linename, sp, lat, lon, east, north)
                    full_lines.append({
                        'linename': linename,
                        'sp': sp,
                        'lat': lat,
                        'lon': lon,
                        'east': east,
                        'north': north
                    })

        data_dict = {}
        for line in full_lines:
            # print(line)
            name = line['linename']

            if name in data_dict: #if line name is in the data_dict,
                data_dict[f'{name}']['sp2'] = line['sp']
                data_dict[f'{name}']['lat2'] = line['lat']
                data_dict[f'{name}']['lon2'] = line['lon']
                data_dict[f'{name}']['east2'] = line['east']
                data_dict[f'{name}']['north2'] = line['north']
            else: #if line name not exists in data_dict, get SP1
                data_dict[f'{name}'] = {}
                data_dict[f'{name}']['sp1'] = line['sp']
                data_dict[f'{name}']['lat1'] = line['lat']
                data_dict[f'{name}']['lon1'] = line['lon']
                data_dict[f'{name}']['east1'] = line['east']
                data_dict[f'{name}']['north1'] = line['north']

        # print(data_dict)
        df = pd.DataFrame.from_dict(data=data_dict, orient='index')
        df.reset_index(inplace=True)
        df = df.rename(columns={'index': 'linename'})
        # print(df)

        # function to get preplot length
        def get_dy(north2, north1):
            dy = round(round(float(north2), 3) - round(float(north1), 3), 3)
            return dy

        def get_dx(east2, east1):
            dx = round(round(float(east2), 3) - round(float(east1), 3), 3)
            return dx

        def get_az(dx, dy):
            if dx > 0 and dy > 0:
                az = round(90 - math.degrees(math.atan(dy/dx)), 3)
                return az
            elif dx > 0 and dy < 0:
                dy = abs(dy)
                az = round(90 + math.degrees(math.atan(dy/dx)), 3)
                return az
            elif dx < 0 and dy < 0:
                dx = abs(dx)
                dy = abs(dy)
                az = round(270 + math.degrees(math.atan(dy/dx)), 3)
                return az
            elif dx < 0 and dy > 0:
                dx = abs(dx)
                az = round(270 + math.degrees(math.atan(dy/dx)), 3)
                return az
            elif dx == 0 and dy > 0:
                return 0.0
            elif dx == 0 and dy < 0:
                return 180.0
            elif dx > 0 and dy == 0:
                return 90.0
            elif dx < 0 and dy == 0:
                return 270.0
            
        def get_distance(dE, dN):
            d = (dE**2 + dN**2)**0.5
            return d

        df['dE'] = df.apply(lambda x: get_dx(x['east2'], x['east1']), axis=1)
        df['dN'] = df.apply(lambda x: get_dy(x['north2'], x['north1']), axis=1)
        df['Az'] = df.apply(lambda x: get_az(x['dE'], x['dN']), axis=1)
        df['length'] = df.apply(lambda x: get_distance(x['dE'], x['dN']), axis=1)

        return df

    # returns dataframe of start and end points
    def create_points(self):

        df = self.get_preplot_coordinates()
        startpoint_df = df[['linename', 'sp1', 'east1', 'north1']].copy()
        endpoint_df = df[['linename', 'sp2', 'east2', 'north2']].copy()

        return startpoint_df, endpoint_df

    # returns a dictionary of preplot lines dataframes
    # def get_preplot_shots(self):
    #
    #     spi = 16.666666666667
    #
    #     df = self.get_preplot_coordinates()
    #     # print(df.head())
    #     # numrows = len(df.index)
    #
    #     def grid_to_geographic(easting, northing):
    #         # Create a transformer for UTM zone 15N to WGS84
    #         transformer = Transformer.from_crs("epsg:32615", "epsg:4326", always_xy=True)
    #
    #         longitude, latitude = transformer.transform(easting, northing)
    #         return latitude, longitude
    #
    #     df_dict = {}
    #     for k, v in df['linename'].items():
    #         # print(f"doing {v}")
    #
    #         d0 = int(df.at[k, 'length'])
    #         e0 = float(df.at[k, 'east1'])
    #         n0 = float(df.at[k, 'north1'])
    #         sp0 = int(df.at[k, 'sp1'])
    #         a = float(df.at[k, 'Az'])
    #
    #         segments = round(d0/spi)
    #         # print(segments)
    #         data_list = []
    #
    #         for i in range(segments+1):
    #             d = spi*i
    #             e = e0 + d * math.sin(math.radians(a))
    #             n = n0 + d * math.cos(math.radians(a))
    #             sp = sp0 + i
    #             print(sp0)
    #             # print(d, e, n, sp)
    #             lat, lon = grid_to_geographic(e, n)
    #             point = [sp, e, n, lat, lon]
    #             # print(point)
    #             data_list.append(point)
    #
    #         # print(data_list)
    #         df_dict[f'{v}'] = pd.DataFrame(data=data_list, columns=['sp', 'east', 'north', 'lat', 'lon'])
    #         # print(f"{v} done")
    #         # print(df_dict)
    #     return df_dict

    def get_preplot_shots(self):

        spi = 16.66666666667  # Change according to acquisition plan

        df = self.get_preplot_coordinates()

        # Create a batch transformer for UTM zone 15N to WGS84
        transformer = Transformer.from_crs("epsg:32615", "epsg:4326", always_xy=True)

        df_dict = {}

        # for ascending shots

        for k, v in df['linename'].items():
            d0 = int(df.at[k, 'length'])
            e0 = float(df.at[k, 'east1'])
            n0 = float(df.at[k, 'north1'])
            sp0 = int(df.at[k, 'sp1'])
            a = float(df.at[k, 'Az'])

            segments = round(d0 / spi)

            # for ascending shots
            # **Vectorized Calculation**
            d = np.arange(segments + 1) * spi
            e = e0 + d * np.sin(np.radians(a))
            n = n0 + d * np.cos(np.radians(a))
            sp = sp0 + np.arange(segments + 1)


            # **Batch coordinate transformation**
            lon, lat = transformer.transform(e, n)

            # **Create DataFrame directly using NumPy arrays**
            df_dict[f'{v}'] = pd.DataFrame(
                {'sp': sp, 'east': e, 'north': n, 'lat': lat, 'lon': lon}
            )

        # # for descending shots
        #
        # for k, v in df['linename'].items():
        #     d0 = int(df.at[k, 'length'])
        #     e0 = float(df.at[k, 'east2'])
        #     n0 = float(df.at[k, 'north2'])
        #     sp0 = int(df.at[k, 'sp2'])
        #     a = float(df.at[k, 'Az']) - 180
        #
        #     segments = round(d0 / spi)
        #
        #     # for ascending shots
        #     # **Vectorized Calculation**
        #     d = np.arange(segments + 1) * spi
        #     e = e0 + d * np.sin(np.radians(a))
        #     n = n0 + d * np.cos(np.radians(a))
        #     sp = sp0 - np.arange(segments + 1)
        #
        #     # **Batch coordinate transformation**
        #     lon, lat = transformer.transform(e, n)
        #
        #     # **Create DataFrame directly using NumPy arrays**
        #     df_dict[f'{v}'] = pd.DataFrame(
        #         {'sp': sp, 'east': e, 'north': n, 'lat': lat, 'lon': lon}
        #     )

        return df_dict


def csv_to_shp(csv_directory, output_directory, epsg=32648):

    # Ensure the output directory exists
    os.makedirs(output_directory, exist_ok=True)

    # Define the EPSG code for your coordinate system
    crs = CRS.from_epsg(epsg)

    # Loop through all CSV files in the directory
    for csv_file in os.listdir(csv_directory):
        if csv_file.endswith('.csv'):
            # Construct full file path
            csv_path = os.path.join(csv_directory, csv_file)

            # Read the CSV file into a pandas DataFrame
            df = pd.read_csv(csv_path)

            # If they are named differently, adjust accordingly
            geometry = [Point(xy) for xy in zip(df['east'], df['north'])]

            # Create a GeoDataFrame
            gdf = gpd.GeoDataFrame(df, crs=crs, geometry=geometry)

            # Drop the original Easting and Northing columns if you don't want them in the shapefile
            gdf = gdf.drop(columns=['east', 'north'])

            # Save the GeoDataFrame as a shapefile
            shapefile_name = os.path.splitext(csv_file)[0] + '.shp'
            shapefile_path = os.path.join(output_directory, shapefile_name)
            gdf.to_file(shapefile_path)

    print("Shapefiles created successfully!")


if __name__ == '__main__':
    import pandas as pd
    import os
    import math
    import re
    import numpy as np
    import geopandas as gpd
    from shapely.geometry import Point
    from pyproj import CRS

    preplot_fullpath = r"C:\Users\nv6.chsurvey\Documents\Jobs\Murphy_Vietnam_3D_OBN\preplot\source\OBN013226_20260716_SRC_UTM48N.s01"
    points_csv = r"C:\Users\nv6.chsurvey\Documents\Jobs\Murphy_Vietnam_3D_OBN\preplot\source"

    # Define the directory containing your CSV files
    csv_directory = r"C:\Users\nv6.chsurvey\Documents\Jobs\Murphy_Vietnam_3D_OBN\preplot\source"
    output_directory = r"C:\Users\nv6.chsurvey\Documents\Jobs\Murphy_Vietnam_3D_OBN\preplot\source"


    startpoints_file = 'startpoint.csv'
    endpoint_file = 'endpoint.csv'
    # shotpoint_file = 'allshots.csv'

    preplot = PreplotToCsv(preplot_fullpath)
    df = preplot.get_preplot_coordinates()
    linename_dict = preplot.get_preplot_shots()

    for line, df in linename_dict.items():
        print(df.head())
        df.to_csv(os.path.join(points_csv, line + '.csv'), index=False)
        print(os.path.join(points_csv, line + '.csv'))

    # csv_to_shp(csv_directory, output_directory)