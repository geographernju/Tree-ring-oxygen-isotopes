import sys
sys.dont_write_bytecode = True
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
import xarray as xr
from scipy.sparse import csr_matrix
import time
def log(message):
    print(time.strftime('%H:%M:%S'), message, flush=True)
def coordinate_weights(source, target, step, latitude=False):
    native = float(np.median(np.abs(np.diff(source))))
    low = np.maximum(target[:, None] - step / 2, source[None, :] - native / 2)
    high = np.minimum(target[:, None] + step / 2, source[None, :] + native / 2)
    weights = np.where(high > low, np.sin(np.radians(high)) - np.sin(np.radians(low)), 0) if latitude else np.maximum(high - low, 0)
    weights /= weights.sum(axis=1, keepdims=True)
    np.testing.assert_allclose(weights.sum(axis=1), 1, atol=1e-12)
    return csr_matrix(weights)
def spatial_sum(values, wy, wx):
    nt, ny, nx = values.shape
    a = (wx @ values.reshape(nt * ny, nx).T).T.reshape(nt, ny, wx.shape[0])
    return (wy @ a.transpose(1, 0, 2).reshape(ny, -1)).reshape(wy.shape[0], nt, wx.shape[0]).transpose(1, 0, 2)
def coarse(values, wy, wx):
    finite = np.isfinite(values)
    coverage = spatial_sum(finite.astype(np.float32), wy, wx)
    total = spatial_sum(np.where(finite, values, 0), wy, wx)
    return np.divide(total, coverage, out=np.full(total.shape, np.nan), where=coverage >= 0.5 - 1e-08).astype(np.float32)
def build_fields(data_dir, raw_dir=Path('H:/Climatic data')):
    data_dir = Path(data_dir)
    raw_dir = Path(raw_dir)
    cache = data_dir / '11. regional_seasonal_climate_and_circulation.nc'
    if cache.exists():
        with xr.open_dataset(cache) as ds:
            assert ds.attrs.get('version') == 'regional-circulation-v1'
        return cache
    lat = np.arange(0.0, 61.0)
    lon = np.arange(60.0, 151.0)
    times = pd.date_range('1960-01-01', '2024-12-01', freq='MS')
    variables = {}
    jobs = [('other/wind.nc', [('u', 850, 'u850'), ('v', 850, 'v850'), ('u', 500, 'u500'), ('v', 500, 'v500'), ('z', 500, 'z500')]), ('other/w.nc', [('w', 500, 'w500')]), ('ERA5/mixed2.nc', [('tp', None, 'precip')]), ('ERA5/mixed.nc', [('t2m', None, 't2m'), ('d2m', None, 'd2m'), ('sp', None, 'sp')])]
    for filename, items in jobs:
        path = raw_dir / filename
        with xr.open_dataset(path, cache=False) as ds:
            original_times = ds.valid_time.to_index()
            ids = np.flatnonzero((original_times >= times[0]) & (original_times <= times[-1]))
            assert original_times[ids].equals(times), 'Missing or duplicated monthly time stamps'
            iy = np.flatnonzero((ds.latitude.values >= -0.6) & (ds.latitude.values <= 60.6))
            ix = np.flatnonzero((ds.longitude.values >= 59.4) & (ds.longitude.values <= 150.6))
            ys = slice(int(iy.min()), int(iy.max()) + 1)
            xs = slice(int(ix.min()), int(ix.max()) + 1)
            wy = coordinate_weights(ds.latitude.values[ys], lat, 1, True)
            wx = coordinate_weights(ds.longitude.values[xs], lon, 1)
            for var, level, name in items:
                da = ds[var]
                if level is not None:
                    da = da.sel(pressure_level=level)
                assert da.dims == ('valid_time', 'latitude', 'longitude')
                if var == 'tp':
                    assert 'moda' in ds.attrs.get('history', '')
                if var == 'z':
                    assert da.attrs.get('units') == 'm**2 s**-2'
                if var == 'w':
                    assert da.attrs.get('units') == 'Pa s**-1'
                result = np.empty((len(times), len(lat), len(lon)), np.float32)
                block = int(ds[var].encoding.get('chunksizes', (76,))[0])
                for begin in range(0, len(times), block):
                    stop = min(begin + block, len(times))
                    raw = da.isel(valid_time=slice(int(ids[begin]), int(ids[stop - 1]) + 1), latitude=ys, longitude=xs).values
                    raw = np.where(abs(raw) > 1000000000000000.0, np.nan, raw)
                    if var == 'tp':
                        if np.nanmin(raw) < -1e-05:
                            raise ValueError('Substantial negative precipitation')
                        raw = np.maximum(raw, 0) * 1000
                    if var == 'z':
                        raw = raw / 9.80665
                    result[begin:stop] = coarse(raw, wy, wx)
                    log(f'{name}: {stop}/{len(times)} months')
                variables[name] = result
    temperature = variables.pop('t2m') - 273.15
    dewpoint = variables.pop('d2m') - 273.15
    es = 0.6108 * np.exp(17.27 * temperature / (temperature + 237.3))
    vapor = 0.6108 * np.exp(17.27 * dewpoint / (dewpoint + 237.3))
    variables['RH'] = np.clip(100 * vapor / es, 0, 100)
    variables['VPD'] = np.maximum(es - vapor, 0)
    years = np.arange(1960, 2025)
    seasonal = {}
    for name, v in variables.items():
        byseason = []
        for months in [np.arange(4, 10), np.array([6, 7, 8])]:
            rows = []
            for year in years:
                mask = (times.year == year) & np.isin(times.month, months)
                weights = times.days_in_month.to_numpy()[mask].astype(float)
                a = v[mask]
                total = np.sum(a * weights[:, None, None], axis=0)
                if name != 'precip':
                    total /= weights.sum()
                rows.append(total.astype(np.float32))
            byseason.append(np.stack(rows))
        seasonal[name] = (('season', 'Year', 'latitude', 'longitude'), np.stack(byseason))
    ds = xr.Dataset(seasonal, coords={'season': ['Apr-Sep', 'JJA'], 'Year': years, 'latitude': lat, 'longitude': lon})
    for season in ds.season.values:
        sp = ds.sp.sel(season=season).values
        for level, names in [(85000, ['u850', 'v850']), (50000, ['u500', 'v500', 'z500', 'w500'])]:
            below = (np.isfinite(sp) & (sp < level)).any(axis=0)
            for name in names:
                ds[name].loc[dict(season=season)] = ds[name].sel(season=season).where(~xr.DataArray(below, dims=['latitude', 'longitude']))
    units = {'precip': 'mm per season', 'RH': '%', 'VPD': 'kPa', 'sp': 'Pa', 'u850': 'm s-1', 'v850': 'm s-1', 'u500': 'm s-1', 'v500': 'm s-1', 'z500': 'geopotential m', 'w500': 'Pa s-1'}
    for name, unit in units.items():
        ds[name].attrs['units'] = unit
    ds.attrs.update(version='regional-circulation-v1', raw_directory=str(raw_dir), grid='1-degree spherical conservative cell-overlap average; minimum finite-area fraction 0.5', period='1960-2024 complete monthly records', seasonal_weighting='actual month lengths', precipitation='ERA5 moda monthly mean daily depth multiplied by actual days, then seasonal sum', RH='computed from 1-degree monthly mean temperature/dewpoint; approximate diagnostic', terrain='fixed per-season mask where surface pressure falls below pressure level in any year', omega='positive=descent, negative=ascent', height='z divided by 9.80665')
    data_dir.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_suffix('.building.nc')
    ds.to_netcdf(tmp, encoding={name: {'zlib': True, 'complevel': 4, 'dtype': 'float32'} for name in ds.data_vars})
    tmp.replace(cache)
    log(f'Saved seasonal cache: {cache}')
    return cache
def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-dir', type=Path, default=Path('D:/data'))
    p.add_argument('--raw-dir', type=Path, default=Path('H:/Climatic data'))
    a = p.parse_args()
    a.output_dir.mkdir(parents=True, exist_ok=True)
    print(build_fields(a.output_dir, a.raw_dir))
if __name__ == '__main__':
    main()
