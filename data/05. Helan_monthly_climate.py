import sys
sys.dont_write_bytecode = True
import argparse
from pathlib import Path
import os
import re
import numpy as np
import pandas as pd
import xarray as xr
lat0 = 38.735911
lon0 = 105.912572
era_dir = 'H:\\Climatic data\\ERA5'
era_files = ['mixed.nc', 'mixed2.nc', 'radiation.nc', 'RH-VPD.nc', 'soil.nc']
spei_file = 'H:\\Climatic data\\SPEI\\SPEI2025month\\SPEI_0.5deg.nc'
scpdsi_file = 'H:\\Climatic data\\scPDSI\\scPDSI2024.nc'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output-dir', type=Path, default=Path('D:/data'))
extract_args = parser.parse_args()
out_file = str(extract_args.output_dir / '05. Helan_monthly_climate.csv')
spei_scales = [1, 3, 6, 12]
name_map = {'t2m': 'T2M', '2m_temperature': 'T2M', 'd2m': 'D2M', '2m_dewpoint_temperature': 'D2M', 'tp': 'PRE', 'pre': 'PRE', 'precip': 'PRE', 'precipitation': 'PRE', 'total_precipitation': 'PRE', 'sp': 'SP', 'surface_pressure': 'SP', 'msl': 'MSLP', 'mean_sea_level_pressure': 'MSLP', 'u10': 'U10', '10m_u_component_of_wind': 'U10', 'v10': 'V10', '10m_v_component_of_wind': 'V10', 'si10': 'WS10', 'ws10': 'WS10', 'wind_speed': 'WS10', '10m_wind_speed': 'WS10', 'rh': 'RH', 'relative_humidity': 'RH', 'vpd': 'VPD', 'vapour_pressure_deficit': 'VPD', 'vapor_pressure_deficit': 'VPD', 'ssr': 'SSR', 'surface_net_solar_radiation': 'SSR', 'ssrd': 'SSRD', 'surface_solar_radiation_downwards': 'SSRD', 'str': 'STR', 'surface_net_thermal_radiation': 'STR', 'strd': 'STRD', 'surface_thermal_radiation_downwards': 'STRD', 'slhf': 'SLHF', 'surface_latent_heat_flux': 'SLHF', 'sshf': 'SSHF', 'surface_sensible_heat_flux': 'SSHF', 'e': 'E', 'evaporation': 'E', 'pev': 'PET', 'pet': 'PET', 'potential_evaporation': 'PET', 'swvl1': 'SWVL1', 'swvl2': 'SWVL2', 'swvl3': 'SWVL3', 'swvl4': 'SWVL4', 'stl1': 'STL1', 'stl2': 'STL2', 'stl3': 'STL3', 'stl4': 'STL4'}
preferred_order = ['T2M', 'D2M', 'PRE', 'SP', 'MSLP', 'U10', 'V10', 'WS10', 'RH', 'VPD', 'SSR', 'SSRD', 'STR', 'STRD', 'SLHF', 'SSHF', 'E', 'PET', 'SWVL1', 'SWVL2', 'SWVL3', 'SWVL4', 'STL1', 'STL2', 'STL3', 'STL4', 'SPEI1', 'SPEI3', 'SPEI6', 'SPEI12', 'scPDSI']
def check_file(path):
    if not os.path.isfile(path):
        raise FileNotFoundError(f'File not found: {path}')
def find_coordinate(ds, names, label):
    for name in names:
        if name in ds.coords or name in ds.variables:
            if name not in ds.coords:
                ds = ds.set_coords(name)
            return (ds, name)
    raise ValueError(f'Missing {label} coordinate; available coordinates: {list(ds.coords)}')
def find_coordinates(ds):
    ds, lat_name = find_coordinate(ds, ['latitude', 'lat', 'Latitude', 'LAT', 'y'], 'latitude')
    ds, lon_name = find_coordinate(ds, ['longitude', 'lon', 'Longitude', 'LON', 'x'], 'longitude')
    ds, time_name = find_coordinate(ds, ['valid_time', 'time', 'date', 'datetime', 'Time', 'TIME'], 'time')
    return (ds, lat_name, lon_name, time_name)
def convert_target_lon(lon_values):
    values = np.asarray(lon_values, dtype=float)
    if np.nanmax(values) > 180:
        return lon0 % 360
    return (lon0 + 180) % 360 - 180
def normalize_variable_name(name):
    key = str(name).strip().lower()
    if key in name_map:
        return name_map[key]
    clean = re.sub('[^A-Za-z0-9]+', '_', str(name)).strip('_')
    return clean.upper()
def get_year_month(time_da):
    values = np.asarray(time_da.values).reshape(-1)
    if np.issubdtype(values.dtype, np.datetime64):
        dates = pd.DatetimeIndex(pd.to_datetime(values))
        return (dates.year.to_numpy(dtype=int), dates.month.to_numpy(dtype=int))
    if values.size > 0 and hasattr(values[0], 'year') and hasattr(values[0], 'month'):
        years = np.array([int(value.year) for value in values], dtype=int)
        months = np.array([int(value.month) for value in values], dtype=int)
        return (years, months)
    numeric = pd.to_numeric(pd.Series(values), errors='coerce').to_numpy()
    if np.isfinite(numeric).all():
        integer = numeric.astype(np.int64)
        years = integer // 100
        months = integer % 100
        if np.all((years >= 1000) & (years <= 3000) & (months >= 1) & (months <= 12)):
            return (years.astype(int), months.astype(int))
        years = integer // 10000
        months = integer // 100 % 100
        days = integer % 100
        if np.all((years >= 1000) & (years <= 3000) & (months >= 1) & (months <= 12) & (days >= 1) & (days <= 31)):
            return (years.astype(int), months.astype(int))
    dates = pd.DatetimeIndex(pd.to_datetime(values, errors='coerce'))
    if not dates.isna().all():
        return (dates.year.to_numpy(dtype=int), dates.month.to_numpy(dtype=int))
    raise ValueError(f'Unrecognized time coordinate; first five values: {values[:5]}')
def dataarray_to_series(da, time_name):
    da = da.squeeze(drop=True)
    if time_name not in da.dims:
        return None
    if not np.issubdtype(da.dtype, np.number):
        return None
    extra_dims = [dim for dim in da.dims if dim != time_name]
    if extra_dims:
        da = da.mean(dim=extra_dims, skipna=True)
    da = da.transpose(time_name)
    years, months = get_year_month(da[time_name])
    values = np.asarray(da.values, dtype=float).reshape(-1)
    valid = (months >= 1) & (months <= 12) & np.isfinite(years)
    index = pd.MultiIndex.from_arrays([years[valid], months[valid]], names=['Year', 'Month'])
    series = pd.Series(values[valid], index=index, dtype=float)
    return series.groupby(level=['Year', 'Month']).mean().sort_index()
def merge_series(container, name, series):
    if series is None or series.empty:
        return
    if name in container:
        container[name] = container[name].combine_first(series)
    else:
        container[name] = series
def select_point(ds, lat_name, lon_name):
    target_lon = convert_target_lon(ds[lon_name].values)
    return ds.sel({lat_name: lat0, lon_name: target_lon}, method='nearest')
def print_point_info(path, point, lat_name, lon_name, names):
    selected_lat = float(np.asarray(point[lat_name].values).squeeze())
    selected_lon = float(np.asarray(point[lon_name].values).squeeze())
    print(f'{os.path.basename(path)} | Lat={selected_lat:.6f} | Lon={selected_lon:.6f} | Variables={names}')
def extract_era_file(path):
    check_file(path)
    result = {}
    with xr.open_dataset(path, decode_times=True) as ds0:
        ds, lat_name, lon_name, time_name = find_coordinates(ds0)
        point = select_point(ds, lat_name, lon_name)
        for variable in point.data_vars:
            if time_name not in point[variable].dims:
                continue
            if not np.issubdtype(point[variable].dtype, np.number):
                continue
            variable_low = variable.lower()
            if any((text in variable_low for text in ['bnds', 'bounds', 'expver'])):
                continue
            name = normalize_variable_name(variable)
            series = dataarray_to_series(point[variable], time_name)
            merge_series(result, name, series)
        print_point_info(path, point, lat_name, lon_name, list(result.keys()))
    return result
def parse_scale_from_name(name):
    text = str(name).lower()
    patterns = ['spei[_\\-]?0*(1|3|6|12)(?:\\D|$)', '(?:scale|timescale|time_scale)[_\\-]?0*(1|3|6|12)(?:\\D|$)']
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return int(match.group(1))
    return None
def parse_scale_from_attrs(da):
    attr_names = ['scale', 'timescale', 'time_scale', 'accumulation', 'accumulation_period', 'window', 'months']
    for attr_name in attr_names:
        if attr_name not in da.attrs:
            continue
        value = da.attrs[attr_name]
        numbers = re.findall('\\d+', str(value))
        for number in numbers:
            scale = int(number)
            if scale in spei_scales:
                return scale
    return None
def detect_scale_dimension(da, time_name):
    candidate_names = ['scale', 'timescale', 'time_scale', 'spei_scale', 'accumulation', 'window']
    extra_dims = [dim for dim in da.dims if dim != time_name]
    ordered_dims = [dim for dim in candidate_names if dim in extra_dims] + [dim for dim in extra_dims if dim not in candidate_names]
    for dim in ordered_dims:
        if dim in da.coords:
            coord_values = np.asarray(da[dim].values).reshape(-1)
            numeric = pd.to_numeric(pd.Series(coord_values), errors='coerce').to_numpy()
            found = {int(value) for value in numeric if np.isfinite(value) and int(value) in spei_scales}
            if found:
                return dim
    return None
def extract_spei_file(path):
    check_file(path)
    result = {}
    with xr.open_dataset(path, decode_times=True) as ds0:
        ds, lat_name, lon_name, time_name = find_coordinates(ds0)
        point = select_point(ds, lat_name, lon_name)
        numeric_variables = [variable for variable in point.data_vars if time_name in point[variable].dims and np.issubdtype(point[variable].dtype, np.number)]
        spei_variables = [variable for variable in numeric_variables if 'spei' in variable.lower()]
        if not spei_variables and len(numeric_variables) == 1:
            spei_variables = numeric_variables
        if not spei_variables:
            raise ValueError(f'No SPEI variable found; available variables: {numeric_variables}')
        for variable in spei_variables:
            da = point[variable]
            scale_dim = detect_scale_dimension(da, time_name)
            if scale_dim is not None:
                coord_values = np.asarray(da[scale_dim].values).reshape(-1)
                numeric_values = pd.to_numeric(pd.Series(coord_values), errors='coerce').to_numpy()
                for index, value in enumerate(numeric_values):
                    if not np.isfinite(value):
                        continue
                    scale = int(value)
                    if scale not in spei_scales:
                        continue
                    selected = da.isel({scale_dim: index})
                    series = dataarray_to_series(selected, time_name)
                    merge_series(result, f'SPEI{scale}', series)
                continue
            scale = parse_scale_from_name(variable)
            if scale is None:
                scale = parse_scale_from_attrs(da)
            if scale in spei_scales:
                series = dataarray_to_series(da, time_name)
                merge_series(result, f'SPEI{scale}', series)
        missing = [scale for scale in spei_scales if f'SPEI{scale}' not in result]
        if missing:
            raise ValueError(f'Missing SPEI timescales: {missing}; detected variables: {list(result.keys())}; source variables: {spei_variables}')
        print_point_info(path, point, lat_name, lon_name, list(result.keys()))
    return result
def extract_scpdsi_file(path):
    check_file(path)
    result = {}
    with xr.open_dataset(path, decode_times=True) as ds0:
        ds, lat_name, lon_name, time_name = find_coordinates(ds0)
        point = select_point(ds, lat_name, lon_name)
        numeric_variables = [variable for variable in point.data_vars if time_name in point[variable].dims and np.issubdtype(point[variable].dtype, np.number)]
        matched = [variable for variable in numeric_variables if any((key in variable.lower() for key in ['scpdsi', 'sc_pdsi', 'pdsi']))]
        if not matched and len(numeric_variables) == 1:
            matched = numeric_variables
        if not matched:
            raise ValueError(f'No scPDSI data variable found; available variables: {numeric_variables}')
        series = dataarray_to_series(point[matched[0]], time_name)
        merge_series(result, 'scPDSI', series)
        print_point_info(path, point, lat_name, lon_name, list(result.keys()))
    return result
all_series = {}
for filename in era_files:
    extracted = extract_era_file(os.path.join(era_dir, filename))
    for name, series in extracted.items():
        merge_series(all_series, name, series)
spei_result = extract_spei_file(spei_file)
for name, series in spei_result.items():
    merge_series(all_series, name, series)
scpdsi_result = extract_scpdsi_file(scpdsi_file)
for name, series in scpdsi_result.items():
    merge_series(all_series, name, series)
if not all_series:
    raise ValueError('No climate variables extracted')
all_years = sorted({int(year) for series in all_series.values() for year in series.index.get_level_values('Year')})
variable_order = [name for name in preferred_order if name in all_series] + sorted((name for name in all_series if name not in preferred_order))
output_columns = {'Year': all_years}
for name in variable_order:
    monthly = all_series[name].unstack('Month').reindex(index=all_years, columns=range(1, 13))
    for month in range(1, 13):
        output_columns[f'{name}_M{month:02d}'] = monthly[month].to_numpy(dtype=float)
df_out = pd.DataFrame(output_columns)
os.makedirs(os.path.dirname(out_file), exist_ok=True)
df_out.to_csv(out_file, index=False, encoding='utf-8-sig')
print(f'Saved: {out_file}')
print(f'Year range: {df_out['Year'].min()}–{df_out['Year'].max()}')
print(f'Variables: {variable_order}')
print(f'SPEI variables: {[name for name in variable_order if name.startswith('SPEI')]}')
