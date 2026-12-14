import sys
sys.dont_write_bytecode = True
from pathlib import Path
def _standalone_figure_style():
    import re
    from pathlib import Path
    import matplotlib as mpl
    from matplotlib.text import Text
    from matplotlib import font_manager
    def configure_fonts():
        mpl.rcParams.update({'font.family':'Times New Roman','mathtext.fontset':'custom',
            'mathtext.rm':'Times New Roman','mathtext.it':'Times New Roman:italic',
            'mathtext.bf':'Times New Roman:bold','mathtext.bfit':'Times New Roman:bold:italic',
            'mathtext.sf':'Times New Roman','mathtext.tt':'Times New Roman',
            'mathtext.cal':'Times New Roman:italic','mathtext.fallback':None})
    configure_fonts()
    def scientific_text(value):
        pieces = re.split(r'(\$[^$]*\$)', value)
        for i, piece in enumerate(pieces):
            if piece.startswith('$'):
                continue
            for species in ['Picea crassifolia', 'Pinus tabuliformis']:
                if species in piece:
                    piece = piece.replace(species, r'$\mathit{' + species.replace(' ', r'\ ') + '}$')
            segments = re.split(r'(\$[^$]*\$)', piece)
            for j, segment in enumerate(segments):
                if segment.startswith('$'):
                    continue
                segment = re.sub(r'\b[rnpqz]\b', lambda m: '$' + m.group(0) + '$', segment)
                segments[j] = segment
            pieces[i] = ''.join(segments)
        return ''.join(pieces)
    def apply_fonts(fig):
        configure_fonts()
        for artist in fig.findobj(match=Text):
            value = scientific_text(artist.get_text())
            if value != artist.get_text():
                artist.set_text(value)
            artist.set_fontfamily('Times New Roman')
            artist.set_math_fontfamily('custom')
    def standardize_layout(fig):
        from matplotlib.transforms import ScaledTranslation
        for ax in fig.axes:
            for text in ax.texts:
                match = re.match(r'^\(?([a-z])\)\s*(.*)$', text.get_text(), re.S)
                if not match:
                    continue
                suffix = match.group(2).strip()
                text.set_text(f'({match.group(1)})' + (' ' + suffix if suffix else ''))
                text.set_position((0, 1))
                text.set_transform(ax.transAxes + ScaledTranslation(0, 10/72, fig.dpi_scale_trans))
                text.set_horizontalalignment('left')
                text.set_verticalalignment('bottom')
                text.set_bbox(None)
                text.set_clip_on(False)
            bar = getattr(ax, '_colorbar', None)
            if bar is not None:
                candidates = [ax.get_title(), ax.get_ylabel(), ax.get_xlabel()]
                if any(re.fullmatch(r'(Pearson\s+)?\$?r\$?', s.strip()) for s in candidates):
                    size = max(ax.title.get_fontsize(), ax.yaxis.label.get_fontsize())
                    ax.set_title('$r$', fontsize=size, pad=10, loc='center')
                    ax.set_xlabel('')
                    bar.set_label('')
            if hasattr(ax, 'projection'):
                ax.tick_params(axis='both', which='both', direction='out',
                               top=False, right=False, labeltop=False, labelright=False)
    def save_figure(fig,path,*args,**kwargs):
        standardize_layout(fig)
        apply_fonts(fig)
        fig.canvas.draw()
        apply_fonts(fig)
        import io
        import numpy as np
        from matplotlib.image import imsave
        margin_fraction = 0.01
        dpi = kwargs.get('dpi', mpl.rcParams['savefig.dpi'])
        if dpi == 'figure':
            dpi = fig.get_dpi()
        width, height = (fig.get_size_inches() * dpi).astype(int)
        with io.BytesIO() as buffer:
            fig.savefig(buffer, *args, format='rgba', **kwargs)
            rgba = np.frombuffer(buffer.getvalue(), dtype=np.uint8).reshape(height, width, 4)
        ink = rgba.view(np.uint32).reshape(height, width) != 0xffffffff
        rows = np.flatnonzero(ink.any(axis=1))
        cols = np.flatnonzero(ink.any(axis=0))
        if not len(rows):
            raise ValueError('The figure is blank')
        content = rgba[rows[0]:rows[-1]+1, cols[0]:cols[-1]+1]
        pad = max(1, round(content.shape[1] * margin_fraction))
        canvas = np.pad(content, ((pad, pad), (pad, pad), (0, 0)), constant_values=255)
        imsave(path, canvas, format='png', dpi=dpi, origin='upper')
    def set_geographic_ticks(ax, longitudes, latitudes, fontsize=18.8):
        import numpy as np
        import cartopy.crs as ccrs
        from cartopy.mpl.ticker import LongitudeFormatter, LatitudeFormatter
        extent = ax.get_extent(ccrs.PlateCarree())
        xs = [x for x in longitudes if extent[0]-1e-6 <= x <= extent[1]+1e-6]
        ys = [y for y in latitudes if extent[2]-1e-6 <= y <= extent[3]+1e-6]
        try:
            spec = ax.get_subplotspec()
            left, bottom = spec.is_first_col(), spec.is_last_row()
        except (AttributeError, TypeError):
            left, bottom = True, True
        ax.set_xticks(xs, crs=ccrs.PlateCarree())
        ax.set_yticks(ys, crs=ccrs.PlateCarree())
        ax.xaxis.set_major_formatter(LongitudeFormatter())
        ax.yaxis.set_major_formatter(LatitudeFormatter())
        ax.tick_params(axis='both', which='major', direction='out', length=4.5, width=0.8,
                       bottom=True, top=False, left=True, right=False,
                       labelbottom=bottom, labelleft=left, labeltop=False, labelright=False,
                       labelsize=fontsize, pad=5)
        ax._geographic_tick_policy = {'left_labels':bool(left), 'bottom_labels':bool(bottom),
                                      'longitudes':xs, 'latitudes':ys}
    return save_figure, set_geographic_ticks
save_figure, set_geographic_ticks = _standalone_figure_style()
del _standalone_figure_style
def _standalone_helan_series():
    from pathlib import Path
    import numpy as np
    import pandas as pd
    SOURCE_RELATIVE = Path('02. Helan_tree_ring_d18O_group_means.csv')
    def load_helan_all(data_root, start_year=1961, end_year=2021):
        path = Path(data_root) / SOURCE_RELATIVE
        table = pd.read_csv(path, float_precision='round_trip')
        if not {'Year', 'All'}.issubset(table.columns):
            raise ValueError(f'Year and All columns are required: {path}')
        years = pd.to_numeric(table['Year'], errors='raise')
        if years.isna().any() or not np.isfinite(years).all() or not np.equal(years, np.floor(years)).all():
            raise ValueError(f'Invalid calendar years: {path}')
        if years.duplicated().any():
            raise ValueError(f'Duplicate calendar years: {path}')
        values = pd.to_numeric(table['All'], errors='raise')
        if np.isinf(values).any():
            raise ValueError(f'Infinite All values: {path}')
        result = pd.Series(values.to_numpy(), index=years.astype(int).to_numpy(), name='Helan').sort_index()
        result = result.reindex(range(start_year, end_year + 1))
        result.index.name = 'Year'
        result.attrs.update(source_file=str(path), source_column='All')
        return result
    return load_helan_all,
load_helan_all, = _standalone_helan_series()
del _standalone_helan_series
DATA_ROOT = Path('D:/data')
RESULT_ROOT = Path('D:/result')
MAP_ROOT = DATA_ROOT / 'Map'
import argparse
import numpy as np
import pandas as pd
from scipy.stats import linregress, pearsonr, t as student_t
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import xarray as xr
import cartopy.crs as ccrs
import cartopy.io.shapereader as shp
from matplotlib.ticker import FixedLocator
PRIMARY = [f'O{i}' for i in range(1, 17)]
SPECIES = ['Picea crassifolia', 'Pinus tabuliformis']
RAW_GROUPS = [s + ' ' + status for s in SPECIES for status in ['live', 'dead']]
GROUPS = ['Helan composite']
LABELS = ['Helan composite']
COLORS = ['#287b83']
HELON, HELAT = (105.912572, 38.735911)
BASE = Path(__file__).resolve().parent
def calendar_table(path):
    d = pd.read_csv(path, float_precision='round_trip')
    d = d.rename(columns={d.columns[0]: 'Year'})
    yy = pd.to_numeric(d.Year, errors='raise')
    assert yy.notna().all() and np.equal(yy, np.floor(yy)).all() and (not yy.duplicated().any())
    d.Year = yy.astype(int)
    d = d.set_index('Year').sort_index().apply(pd.to_numeric, errors='raise')
    assert not np.isinf(d.to_numpy()).any()
    return d
def detrended_z(d):
    result = d.copy()
    for column in d:
        observed = d[column].dropna()
        fit = linregress(observed.index, observed.to_numpy())
        resid = d[column] - fit.intercept - fit.slope * d.index.to_numpy()
        result[column] = (resid - resid.mean()) / resid.std(ddof=1)
    return result
def pca(z):
    assert z.notna().all().all()
    u, s, vt = np.linalg.svd(z.to_numpy(float), full_matrices=False)
    score = pd.Series(u[:, 0] * s[0], index=z.index, name='PC1')
    if score.corr(z.mean(axis=1)) < 0:
        score = -score
        vt[0] *= -1
    score = (score - score.mean()) / score.std(ddof=1)
    explained = s * s / np.sum(s * s)
    loading = pd.Series({c: score.corr(z[c]) for c in z}, name='Loading_r')
    return (score, explained, loading)
def helan_composite(folder):
    return load_helan_all(folder, 1960, 2024).to_frame('Helan composite')
def paired_result(x, y):
    pair = pd.concat([x.rename('x'), y.rename('y')], axis=1).dropna()
    if len(pair) < 20:
        raise ValueError('At least 20 actual overlapping years required')
    z = detrended_z(pair)
    return dict(r=float(z.x.corr(z.y)), n=len(pair), start=int(pair.index.min()), end=int(pair.index.max()), years=pair.index, z=z)
def correlation_groups(all_series, positions, threshold=0.4):
    from scipy.cluster.hierarchy import linkage, fcluster
    from scipy.spatial.distance import squareform
    labels = list(all_series.columns)
    corr = pd.DataFrame(index=labels, columns=labels, dtype=float)
    for i, a in enumerate(labels):
        for b in labels[i:]:
            value = paired_result(all_series[a], all_series[b])['r']
            corr.loc[a, b] = corr.loc[b, a] = value
    distance = np.maximum(0, 1 - corr.to_numpy())
    np.fill_diagonal(distance, 0)
    tree = linkage(squareform(distance, checks=False), method='average')
    assigned = fcluster(tree, 1 - threshold, criterion='distance')
    clusters = [[label for label, g in zip(labels, assigned) if g == key] for key in sorted(set(assigned))]
    eligible = [group for group in clusters if len(group) >= 3 and len(all_series[group].dropna()) >= 30]
    eligible.sort(key=lambda group: (float(positions.loc[group, 'Longitude'].mean()), tuple((labels.index(x) for x in group))))
    return (eligible, corr, clusters, tree)
def extract_mode(all_series, members):
    core = all_series[members].dropna()
    if len(core) < 20:
        raise ValueError('Too few actual shared years for group mode')
    z = detrended_z(core)
    score, explained, loadings = pca(z)
    return dict(members=list(members), core=core, z=z, score=score, explained=explained, loadings=loadings)
def read_regional_series(path, labels):
    frame = pd.read_csv(path, float_precision='round_trip').set_index('Year', verify_integrity=True)
    if set(frame.columns) != set(labels):
        raise ValueError(f'Expected one column for each site O1–O16 in {path}')
    if not pd.api.types.is_integer_dtype(frame.index.dtype):
        raise ValueError(f'Expected integer years in {path}')
    values = frame.loc[:, list(labels)].apply(pd.to_numeric, errors='raise').sort_index()
    if np.isinf(values.to_numpy()).any():
        raise ValueError(f'Infinite value in {path}')
    return values
def load(folder):
    meta = pd.read_csv(folder / '08. regional_tree_ring_d18O_sites.csv', keep_default_na=False).set_index('map_label', verify_integrity=True)
    if set(meta.index) != set(PRIMARY):
        raise ValueError('Expected station metadata for O1–O16')
    regional = read_regional_series(folder / '09. regional_tree_ring_d18O_series.csv', PRIMARY)
    all_series = regional.reindex(range(1961, 2022))
    composite = helan_composite(folder)
    all_series['Helan'] = composite['Helan composite'].reindex(all_series.index)
    all_series.index.name = 'Year'
    positions = meta.loc[PRIMARY, ['longitude', 'latitude']].astype(float).rename(columns={'longitude': 'Longitude', 'latitude': 'Latitude'})
    positions.loc['Helan'] = [HELON, HELAT]
    found, corr, clusters, tree = correlation_groups(all_series, positions)
    palette = ['#287eaa', '#c77d36', '#35866a', '#9966a0', '#c6505e', '#6f7793']
    regional = []
    membership = pd.Series('Unassigned', index=all_series.columns, name='Group')
    for i, members in enumerate(found):
        group = extract_mode(all_series, members)
        group.update(id=f'G{i + 1}', color=palette[i % len(palette)])
        reference = [label for label in members if label != 'Helan']
        group['reference'] = extract_mode(all_series, reference)
        group['coupling_full'] = paired_result(group['reference']['score'], all_series.Helan)
        membership.loc[members] = group['id']
        regional.append(group)
    if not regional:
        raise ValueError('No groups meet the stated criteria')
    scores = pd.DataFrame({group['id']: group['score'] for group in regional})
    common = pd.concat([scores, all_series.Helan], axis=1).dropna().index
    assert len(common) >= 20
    for group in regional:
        group['coupling_common'] = paired_result(group['reference']['score'].reindex(common), all_series.Helan.reindex(common))
    pair_n = pd.DataFrame(index=all_series.columns, columns=all_series.columns, dtype=int)
    pair_periods = []
    for i, a in enumerate(all_series):
        for b in list(all_series)[i:]:
            result = paired_result(all_series[a], all_series[b])
            pair_n.loc[a, b] = pair_n.loc[b, a] = result['n']
            pair_periods.append(dict(A=a, B=b, r=result['r'], N=result['n'], Start=result['start'], End=result['end']))
    return dict(meta=meta, all_series=all_series, positions=positions, composite_table=composite, regional_groups=regional, scores=scores, common=common, membership=membership, pair_r=corr, pair_n=pair_n, pair_periods=pair_periods, clusters=clusters, linkage=tree, helan_full_z=detrended_z(all_series[['Helan']]).Helan)
from pathlib import Path
import time
import numpy as np
import pandas as pd
import xarray as xr
from scipy.sparse import csr_matrix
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
def configure():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-dir', type=Path, default=DATA_ROOT)
    p.add_argument('--raw-dir', type=Path, default=Path('H:/Climatic data'))
    p.add_argument('--output-dir', type=Path, default=RESULT_ROOT)
    p.add_argument('--diagnostics', action='store_true')
    args = p.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 23.8, 'axes.labelsize': 27.5, 'xtick.labelsize': 20.0, 'ytick.labelsize': 20.0, 'mathtext.fontset': 'custom', 'axes.unicode_minus': False, 'savefig.dpi': 350})
    return args
def fields(args):
    cache = build_fields(args.data_dir, args.raw_dir)
    with xr.open_dataset(cache) as ds:
        result = ds.load()
    return result
def residual(v, years):
    X = np.column_stack([np.ones(len(years)), np.asarray(years) - 1990])
    return v - X @ np.linalg.lstsq(X, v, rcond=None)[0]
def corr_columns(a, b):
    a = a - a.mean(axis=0)
    b = b - b.mean(axis=0)
    return np.sum(a * b, axis=0) / np.sqrt(np.sum(a * a, axis=0) * np.sum(b * b, axis=0))
def bh(p):
    q = np.full(p.shape, np.nan)
    finite = np.flatnonzero(np.isfinite(p))
    order = finite[np.argsort(p[finite])]
    if len(order):
        q[order] = np.minimum(1, np.minimum.accumulate((p[order] * len(order) / np.arange(1, len(order) + 1))[::-1])[::-1])
    return q
def field_stats(index, field):
    index = index.dropna()
    years = index.index.to_numpy(int)
    if len(index) < 20:
        raise ValueError('At least 20 paired observations required')
    a = field.sel(Year=years).transpose('Year', 'latitude', 'longitude').values
    shape = a.shape[1:]
    flat = a.reshape(len(index), -1)
    valid = np.isfinite(flat).all(axis=0)
    valid[valid] = np.std(flat[:, valid], axis=0) > 1e-12
    answer = {key: np.full(flat.shape[1], np.nan) for key in ['r', 'beta', 'p', 'q']}
    if not valid.any():
        return {k: v.reshape(shape) for k, v in answer.items()}
    x = residual(index.to_numpy()[:, None], years)
    x /= x.std(ddof=1)
    y = residual(flat[:, valid], years)
    rr = np.clip(corr_columns(x, y), -0.999999999, 0.999999999)
    beta = (x * y).sum(axis=0) / (x * x).sum()
    adjacent = np.diff(years) == 1
    rho_x = corr_columns(x[:-1][adjacent], x[1:][adjacent])[0]
    rho_y = corr_columns(y[:-1][adjacent], y[1:][adjacent])
    product = np.clip(rho_x * rho_y, -0.95, 0.95)
    neff = np.clip(len(index) * (1 - product) / (1 + product), 4, len(index))
    pp = 2 * student_t.sf(abs(rr) * np.sqrt((neff - 2) / (1 - rr * rr)), neff - 2)
    for key, value in [('r', rr), ('beta', beta), ('p', pp)]:
        answer[key][valid] = value
    answer['q'] = bh(answer['p'])
    return {k: v.reshape(shape) for k, v in answer.items()}
def area_mean(da, box):
    west, east, south, north = box
    lat = da.latitude.values
    lon = da.longitude.values
    yl = np.maximum(lat - 0.5, south)
    yh = np.minimum(lat + 0.5, north)
    xl = np.maximum(lon - 0.5, west)
    xh = np.minimum(lon + 0.5, east)
    wy = np.where(yh > yl, np.sin(np.radians(yh)) - np.sin(np.radians(yl)), 0)
    wx = np.maximum(xh - xl, 0)
    w = wy[:, None] * wx[None, :]
    values = da.transpose('Year', 'latitude', 'longitude').values
    good = np.isfinite(values).all(axis=0) & (w > 0)
    if not good.any():
        raise ValueError('No fixed-support cells inside area box')
    return pd.Series(np.sum(values[:, good] * w[good], axis=1) / w[good].sum(), index=da.Year.values)
def circulation_indices(ds, season):
    d = ds.sel(season=season)
    return pd.DataFrame({'EASM-V': area_mean(d.v850, (120, 140, 20, 40)), 'Inverse WF': area_mean(d.u850, (110, 140, 22.5, 32.5)) - area_mean(d.u850, (90, 130, 5, 15)), 'P_NC': area_mean(d.precip, (105, 120, 35, 42)), 'RH_NC': area_mean(d.RH, (105, 120, 35, 42)), 'Omega500_NC': area_mean(d.w500, (100, 115, 35, 42)), 'U500_W': area_mean(d.u500, (70, 100, 35, 45))})
def map_axis(fig, position, args, label, extent=[65, 145, 10, 55]):
    ax = fig.add_subplot(*position, projection=ccrs.PlateCarree()) if isinstance(position, tuple) else fig.add_subplot(position, projection=ccrs.PlateCarree())
    ax.set_extent(extent, crs=ccrs.PlateCarree())
    ax.set_facecolor('#f1f1f1')
    for file, width, color in [('ne_110m_coastline.shp', 0.65, '.3'), ('ne_110m_admin_0_boundary_lines_land.shp', 0.55, '.35'), ('china_province_boundaries.shp', 0.35, '.5')]:
        ax.add_geometries(shp.Reader(args.data_dir / 'Map' / file).geometries(), ccrs.PlateCarree(), facecolor='none', edgecolor=color, linewidth=width, zorder=4)
    set_geographic_ticks(ax, [60, 80, 100, 120, 140], [10, 20, 30, 40, 50], fontsize=21.5)
    ax.text(0, 1.02, label, transform=ax.transAxes, va='bottom', fontsize=25.0, zorder=10)
    return ax
def shade(ax, ds, stats, field='r', bound=1, cmap='RdBu_r', dots=True):
    artist = ax.pcolormesh(ds.longitude, ds.latitude, stats[field], cmap=cmap, vmin=-bound, vmax=bound, shading='auto', transform=ccrs.PlateCarree(), zorder=1)
    if dots:
        lon, lat = np.meshgrid(ds.longitude, ds.latitude)
        mask = np.isfinite(stats['p']) & (stats['p'] < 0.05)
        ax.scatter(lon[mask], lat[mask], s=6, c='black', edgecolors='none', transform=ccrs.PlateCarree(), zorder=5)
    return artist
def plot_group_members(ax, data, group):
    from matplotlib.transforms import Bbox
    members = group['members']
    positions = data['positions'].loc[members]
    transform = ccrs.PlateCarree()._as_mpl_transform(ax)
    for label, point in positions.iterrows():
        marker = ax.scatter(point.Longitude, point.Latitude, marker='o', s=95, facecolors=group['color'], edgecolors='black', linewidths=0.9, transform=ccrs.PlateCarree(), zorder=9)
        if label == 'Helan':
            marker.set_gid('helan-group-member')
    ax.figure.canvas.draw()
    renderer = ax.figure.canvas.get_renderer()
    centers = transform.transform(positions[['Longitude', 'Latitude']].to_numpy())
    occupied = [Bbox.from_bounds(x - 10, y - 10, 20, 20) for x, y in centers]
    occupied.extend((text.get_window_extent(renderer).expanded(1.03, 1.08) for text in ax.texts))
    offsets = [(6, 10), (6, -13), (-6, 10), (-6, -13), (0, 24), (0, -25), (24, 3), (-24, 3), (24, 22), (-24, 22), (28, -24), (-28, -24), (0, 38), (0, -39)]
    for label, point in positions.iterrows():
        candidates = []
        for dx, dy in offsets:
            align = 'center' if dx == 0 else 'left' if dx > 0 else 'right'
            trial = ax.annotate(label, (point.Longitude, point.Latitude), xycoords=transform, xytext=(dx, dy), textcoords='offset points', ha=align, va='center', fontsize=21, fontweight='bold')
            box = trial.get_window_extent(renderer).expanded(1.1, 1.15)
            outside = not (ax.bbox.x0 <= box.x0 and box.x1 <= ax.bbox.x1 and (ax.bbox.y0 <= box.y0) and (box.y1 <= ax.bbox.y1))
            score = 10000 * (sum((box.overlaps(other) for other in occupied)) + int(outside)) + dx * dx + dy * dy
            candidates.append((score, dx, dy, align, box))
            trial.remove()
        _, dx, dy, align, box = min(candidates, key=lambda item: item[0])
        occupied.append(box)
        ax.annotate(label, (point.Longitude, point.Latitude), xycoords=transform, xytext=(dx, dy), textcoords='offset points', ha=align, va='center', fontsize=21, fontweight='bold', color='black', zorder=11, bbox={'facecolor': 'white', 'edgecolor': 'none', 'alpha': 0.55, 'pad': 0.12}, arrowprops={'arrowstyle': '-', 'color': '.25', 'lw': 0.65, 'shrinkA': 2, 'shrinkB': 5})
def target_series(args, r, full=False):
    h = r['composite_table'][['Helan composite']]
    return h.dropna() if full else h.reindex(r['common']).dropna()
def network_diagnostics(folder, r):
    print('All clustering inputs:', r['all_series'].columns.tolist())
    print('Membership:', r['membership'].to_dict())
    print('Common comparison years:', r['common'].tolist())
    for threshold in [0.35, 0.4, 0.45, 0.5]:
        groups, _, _, _ = correlation_groups(r['all_series'], r['positions'], threshold)
        print('Threshold sensitivity:', threshold, groups)
    for group in r['regional_groups']:
        print(group['id'], group['members'], 'period', group['score'].index.min(), group['score'].index.max(), len(group['score']), 'PC1 explained', group['explained'][0], 'loadings', group['loadings'].to_dict())
        print('Helan comparison excludes Helan from reference PC1:', group['reference']['members'])
        for key in ['coupling_full', 'coupling_common']:
            result = group[key]
            print(key, result['start'], result['end'], result['n'], result['r'])
        years = group['core'].index
        mid = (int(years.min()) + int(years.max())) // 2
        for lo, hi in [(int(years.min()), mid), (mid + 1, int(years.max()))]:
            zz = detrended_z(group['core'].loc[lo:hi])
            cc = zz.corr().to_numpy()
            pairs = cc[np.triu_indices(len(zz.columns), 1)]
            _, ev, loads = pca(zz)
            print('Split coherence:', lo, hi, 'mean/min r', pairs.mean(), pairs.min(), 'PC1', ev[0], 'min loading', loads.min())
        for label in group['members']:
            trial = extract_mode(r['all_series'], [x for x in group['members'] if x != label])
            result = paired_result(trial['score'], group['score'])
            print('Leave-one-out:', group['id'], label, 'agreement', result['r'])
    print('Helan full observed years:', r['all_series'].Helan.count())
    print('Actual pairwise periods:', pd.DataFrame(r['pair_periods']).to_string(index=False))
CLIMATE_ROWS = [('VPD', 'VPD'), ('precip', 'TP'), ('SPEI1', 'SPEI1')]
def seasonal_spei1(raw_dir, grid, years):
    path = raw_dir / 'SPEI/SPEI2025month/SPEI_0.5deg.nc'
    lat, lon = grid.latitude.values, grid.longitude.values
    years = np.asarray(years, dtype=int)
    output = np.empty((len(years), len(lat), len(lon)), dtype=float)
    with xr.open_dataset(path, cache=False) as source:
        da = source['SPEI1'].transpose('time', 'latitude', 'longitude')
        dates = pd.to_datetime(da.time.values.astype(str), format='%Y%m')
        if not dates.is_unique or not dates.is_monotonic_increasing:
            raise ValueError('SPEI1 months must be unique and ordered')
        da = da.sel(latitude=slice(lat.min()-0.6, lat.max()+0.6),
                    longitude=slice(lon.min()-0.6, lon.max()+0.6))
        wy = coordinate_weights(da.latitude.values, lat, 1, True)
        wx = coordinate_weights(da.longitude.values, lon, 1)
        for i, year in enumerate(years):
            months = pd.date_range(f'{year}-04-01', periods=6, freq='MS')
            idx = dates.get_indexer(months)
            if (idx < 0).any():
                raise ValueError(f'Incomplete April–September SPEI1 for {year}')
            values = da.isel(time=slice(idx[0], idx[-1]+1)).values
            monthly = coarse(np.where(np.abs(values) > 1e15, np.nan, values), wy, wx)
            days = months.days_in_month.to_numpy(dtype=float)
            output[i] = (monthly * days[:, None, None]).sum(axis=0) / days.sum()
    return xr.DataArray(output, dims=('Year', 'latitude', 'longitude'),
                        coords={'Year': years, 'latitude': lat, 'longitude': lon},
                        name='SPEI1')
def diagnostics(args, r, ds, growing_season):
    network_diagnostics(args.data_dir, r)
    print(index_results(r, ds).to_string(index=False))
    print('Matched group/climate comparisons:')
    print(matched_index_results(r, ds).to_string(index=False))
    for group in r['regional_groups']:
        for name, _ in CLIMATE_ROWS:
            stat = field_stats(group['score'], growing_season[name])
            print(group['id'], name, 'N', len(group['score']), 'P<.05 cells', int((stat['p'] < 0.05).sum()), 'BH q<.05 cells', int((stat['q'] < 0.05).sum()))
def index_results(r, ds):
    targets = {group['id']: group['score'] for group in r['regional_groups']}
    targets.update({label: r['all_series'][label] for label in r['all_series']})
    rows = []
    for season in ['Apr-Sep', 'JJA']:
        indices = circulation_indices(ds, season)
        for label, target in targets.items():
            for factor in indices:
                result = paired_result(target, indices[factor])
                rows.append(dict(Series=label, Season=season, Factor=factor, r=result['r'], N=result['n'], Start=result['start'], End=result['end']))
    return pd.DataFrame(rows)
def matched_index_results(r, ds):
    rows = []
    years = r['common']
    factors = ['P_NC', 'RH_NC', 'EASM-V', 'Inverse WF']
    for season in ['Apr-Sep', 'JJA']:
        indices = circulation_indices(ds, season)
        for group in r['regional_groups']:
            for factor in factors:
                result = paired_result(group['score'].reindex(years), indices.loc[years, factor])
                rows.append(dict(Series=group['id'], Season=season, Factor=factor, r=result['r'], N=result['n'], Start=result['start'], End=result['end']))
    return pd.DataFrame(rows)
def main():
    args = configure()
    r = load(args.data_dir)
    ds = fields(args)
    groups = r['regional_groups']
    years = np.unique(np.concatenate([g['score'].index.to_numpy(int) for g in groups]))
    d = ds.sel(season='Apr-Sep', Year=years)[['VPD', 'precip']].copy()
    d['SPEI1'] = seasonal_spei1(args.raw_dir, d, years)
    count = len(groups)
    rows = len(CLIMATE_ROWS)
    fig = plt.figure(figsize=(8.2 * count, 4.95 * rows))
    fig.subplots_adjust(left=0.049, right=0.925, bottom=0.06, top=0.941,
                        wspace=0.06, hspace=0.25)
    for row, (name, label) in enumerate(CLIMATE_ROWS):
        for col, group in enumerate(groups):
            score = group['score']
            k = row * count + col
            text = f'({chr(97 + k)}) {group["id"]}: {label}'
            ax = map_axis(fig, (rows, count, k + 1), args, text)
            stat = field_stats(score, d[name])
            artist = shade(ax, d, stat)
            plot_group_members(ax, r, group)
    bottom = fig.axes[-1].get_position().y0
    top = fig.axes[0].get_position().y1
    bar = fig.colorbar(artist, cax=fig.add_axes([0.941, bottom, 0.011, top-bottom]),
                       ticks=[-1, -0.5, 0, 0.5, 1])
    bar.set_label('r', fontsize=30.0)
    save_figure(fig, args.output_dir / 'Fig. 5.png')
    plt.close(fig)
    if args.diagnostics:
        diagnostics(args, r, ds, d)
if __name__ == '__main__':
    main()
