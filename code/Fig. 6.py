import sys
sys.dont_write_bytecode = True
from pathlib import Path
def _standalone_figure_style():
    import os,json,re
    from pathlib import Path
    import matplotlib as mpl
    from matplotlib.text import Text
    from matplotlib import font_manager,mathtext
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
        audit_dir=os.environ.get('FIGURE_AUDIT_DIR')
        if audit_dir:
            fig.canvas.draw();renderer=fig.canvas.get_renderer();parser=mathtext.MathTextParser('path')
            text_records=[];math_fonts=set()
            for artist in fig.findobj(match=Text):
                value=artist.get_text()
                if not artist.get_visible() or not value:continue
                if '$' in value:
                    for line in value.splitlines():
                        if '$' in line:
                            parsed=parser.parse(line,prop=artist.get_fontproperties())
                            math_fonts.update(glyph[0].postscript_name for glyph in parsed.glyphs)
                text_records.append({'text':value,'family':artist.get_fontname(), 'fontsize':artist.get_fontsize(),
                    'bounds':list(artist.get_window_extent(renderer).bounds)})
            axes=[]
            for ax in fig.axes:
                arrays=[]
                for artist in ax.images:
                    value=artist.get_array()
                    arrays.append(value.filled(float('nan')).tolist() if hasattr(value,'filled') else value.tolist())
                axes.append({'position':list(ax.get_position().bounds),'title':ax.get_title(),
                    'xlabel':ax.get_xlabel(),'ylabel':ax.get_ylabel(),'image_arrays':arrays,
                    'texts':[t.get_text() for t in ax.texts],
                    'legend_texts':[t.get_text() for t in ax.get_legend().texts] if ax.get_legend() else [],
                    'geographic_ticks':getattr(ax, '_geographic_tick_policy', None),
                    'xtick_marks':[bool(t.tick1line.get_visible()) for t in ax.xaxis.get_major_ticks()],
                    'ytick_marks':[bool(t.tick1line.get_visible()) for t in ax.yaxis.get_major_ticks()],
                    'top_tick_marks':[bool(t.tick2line.get_visible()) for t in ax.xaxis.get_major_ticks()],
                    'right_tick_marks':[bool(t.tick2line.get_visible()) for t in ax.yaxis.get_major_ticks()],
                    'xtick_directions':[t._tickdir for t in ax.xaxis.get_major_ticks()],
                    'ytick_directions':[t._tickdir for t in ax.yaxis.get_major_ticks()],
                    'is_map':hasattr(ax, 'projection'),
                    'colorbar':getattr(ax, '_colorbar', None) is not None,
                    'panel_labels':[{'text':t.get_text(), 'position':list(t.get_position()),
                        'bounds':list(t.get_window_extent(renderer).bounds),
                        'va':t.get_va(), 'ha':t.get_ha()}
                        for t in ax.texts if re.match(r'^\([a-z]\)', t.get_text())],
                    'xtick_labels':[{'text':t.get_text(), 'position':[float(v) for v in t.get_position()],
                        'rotation':t.get_rotation(), 'ha':t.get_ha(), 'va':t.get_va()}
                        for t in ax.get_xticklabels() if t.get_visible()],
                    'ylabel_style':ax.yaxis.label.get_fontstyle(),
                    'legend_fontsizes':[t.get_fontsize() for t in ax.get_legend().texts] if ax.get_legend() else []})
            output=Path(audit_dir);output.mkdir(parents=True,exist_ok=True)
            (output/(Path(path).stem+'.json')).write_text(json.dumps({'texts':text_records,
                'math_fonts':sorted(math_fonts),'axes':axes},ensure_ascii=False,indent=2),encoding='utf-8')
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
import time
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
def seasonal_fields(args):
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
def map_axis(fig, position, args, label, extent=[65, 145, 10, 55]):
    ax = fig.add_subplot(*position, projection=ccrs.PlateCarree()) if isinstance(position, tuple) else fig.add_subplot(position, projection=ccrs.PlateCarree())
    ax.set_extent(extent, crs=ccrs.PlateCarree())
    ax.set_facecolor('#f1f1f1')
    for file, width, color in [('ne_110m_coastline.shp', 0.65, '.3'), ('ne_110m_admin_0_boundary_lines_land.shp', 0.55, '.35'), ('china_province_boundaries.shp', 0.35, '.5')]:
        ax.add_geometries(shp.Reader(args.data_dir / 'Map' / file).geometries(), ccrs.PlateCarree(), facecolor='none', edgecolor=color, linewidth=width, zorder=4)
    set_geographic_ticks(ax, [60, 80, 100, 120, 140], [10, 20, 30, 40, 50], fontsize=21.5)
    ax.text(0, 1.02, label, transform=ax.transAxes, va='bottom', fontsize=25.0, zorder=10)
    return ax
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
def time_blocks(indices, chunk_length):
    breaks = np.flatnonzero(np.diff(indices//chunk_length))+1
    for block in np.split(indices,breaks):
        start, end = int(block[0]), int(block[-1])+1
        yield slice(start,end), block-start
GROWING_MONTHS = (4, 5, 6, 7, 8, 9)
GROWING_SEASON = 'Apr-Sep'
def growing_season_transport(args, years):
    lat = np.arange(10.,56.)
    lon = np.arange(65.,146.)
    dates = pd.DatetimeIndex([pd.Timestamp(year,month,1) for year in years for month in GROWING_MONTHS])
    with xr.open_dataset(args.raw_dir/'other/specific humidity.nc',cache=False) as humidity, \
         xr.open_dataset(args.raw_dir/'other/wind.nc',cache=False) as wind, \
         xr.open_dataset(args.raw_dir/'ERA5/mixed.nc',cache=False) as land:
        bounds = dict(latitude=slice(55.6,9.4),longitude=slice(64.4,145.6))
        q = humidity.q.sel(pressure_level=850, **bounds)
        u = wind.u.sel(pressure_level=850, **bounds)
        v = wind.v.sel(pressure_level=850, **bounds)
        q, u, v = xr.align(q,u,v,join='exact')
        month_indices = q.valid_time.to_index().get_indexer(dates)
        if (month_indices == -1).any():
            raise ValueError('Missing April-September months in the ERA5 pressure-level data')
        native_lat, native_lon = q.latitude.values,q.longitude.values
        wy = coordinate_weights(native_lat,lat,1,latitude=True)
        wx = coordinate_weights(native_lon,lon,1)
        sp = land.sp.sel(latitude=slice(55.9,9.1),longitude=slice(64.1,145.9))
        iy = sp.latitude.to_index().get_indexer(native_lat,method='nearest')
        ix = sp.longitude.to_index().get_indexer(native_lon,method='nearest')
        pressure_indices = sp.valid_time.to_index().get_indexer(dates)
        if (pressure_indices == -1).any():
            raise ValueError('Missing April-September months in the ERA5-Land surface pressure')
        below_ground = np.zeros((len(native_lat),len(native_lon)),dtype=bool)
        for span,subset in time_blocks(pressure_indices,sp.encoding['chunksizes'][0]):
            raw = sp.isel(valid_time=span).to_numpy()[np.ix_(subset,iy,ix)]
            below_ground |= (raw < 85000).any(axis=0)
        series = {name:[] for name in ('east','north')}
        for span,subset in time_blocks(month_indices,q.encoding['chunksizes'][0]):
            moisture = q.isel(valid_time=span).to_numpy()[subset] * 1000
            moisture[:,below_ground] = np.nan
            for name,wind_component in [('east',u),('north',v)]:
                component = wind_component.isel(valid_time=span).to_numpy()[subset]
                series[name].append(coarse(moisture*component,wy,wx))
            print(f'Computed 850 hPa transport for {len(subset)} months',flush=True)
    weights = dates.days_in_month.to_numpy(dtype=float).reshape(len(years), len(GROWING_MONTHS))
    weights /= weights.sum(axis=1,keepdims=True)
    season = {
        name:(np.concatenate(values).reshape(len(years),len(GROWING_MONTHS),len(lat),len(lon))
              * weights[:,:,None,None]).sum(axis=1)
        for name,values in series.items()
    }
    return xr.Dataset(
        {name:(('Year','latitude','longitude'),values) for name,values in season.items()},
        coords={'Year':years,'latitude':lat,'longitude':lon},
    )
from scipy.ndimage import label as label_clusters
ROW_COLORS = {
    'z500': 'RdBu_r',
    'w500': 'PuOr_r',
    'strength': 'BrBG',
}
def associations(fields, study_years, groups):
    fields = fields.astype(np.float64)
    normal = fields.sel(Year=np.arange(1991,2021)).mean('Year',skipna=False)
    annual = fields.sel(Year=study_years)-normal
    annual['strength'] = 100 * annual.strength/normal.strength.where(normal.strength>0)
    results = []
    for group in groups:
        score = group['score'].reindex(study_years)
        if score.isna().any():
            raise ValueError(f"Incomplete common-period PC1 for {group['id']}")
        stats = {variable:field_stats(score,series)
                 for variable,series in annual.data_vars.items()}
        for name in ('z500','w500','strength'):
            values = stats[name]
            print(group['id'],name,'p<.05:',int(np.count_nonzero(values['p']<.05)),
                  '/',int(np.isfinite(values['p']).sum()),flush=True)
        results.append((group,stats))
    return annual,results
def connected_significance(values, minimum_size=4):
    significant = values['p'] < .05
    keep = np.zeros_like(significant)
    for direction in (-1,1):
        ids,_ = label_clusters(significant & (direction*values['r']>0))
        sizes = np.bincount(ids.ravel())
        sizes[0] = 0
        keep |= sizes[ids]>=minimum_size
    return keep
def draw(args, network, grid, results):
    fig = plt.figure(figsize=(24.6,14.6))
    fig.subplots_adjust(left=.063,right=.89,bottom=.087,top=.955,wspace=.105,hspace=.17)
    rows = [('z500',r'$Z_{500}$'),('w500',r'$\omega_{500}$'),
            ('strength','850 hPa moisture transport')]
    step = slice(None,None,4)
    maximum = max(float(np.nanmax(np.hypot(stats['east']['beta'],stats['north']['beta'])))
                  for _,stats in results)
    vector_scale = max(1,maximum)*1.5
    row_artists, row_bounds = [], []
    for row,(variable,label) in enumerate(rows):
        cmap = ROW_COLORS[variable]
        for col,(group,stats) in enumerate(results):
            k = row*3+col
            ax = map_axis(fig,(3,3,k+1),args,
                                      f"({chr(97 + k)}) {group['id']}: {label}")
            values = stats[variable]
            artist = ax.pcolormesh(grid.longitude,grid.latitude,values['r'],
                                   cmap=cmap,vmin=-1,vmax=1,shading='auto',
                                   transform=ccrs.PlateCarree(),zorder=1)
            shown = connected_significance(values)
            print(group['id'],variable,'dots shown:',int(shown.sum()),flush=True)
            iy,ix = np.where(shown)
            ax.scatter(grid.longitude.values[ix],grid.latitude.values[iy],c='black',s=5,
                       transform=ccrs.PlateCarree(),zorder=5)
            if variable=='strength':
                ax.quiver(grid.longitude.values[step],grid.latitude.values[step],
                          stats['east']['beta'][step,step],stats['north']['beta'][step,step],
                          transform=ccrs.PlateCarree(),color='.20',width=.0028,
                          scale_units='inches',scale=vector_scale,zorder=7)
            plot_group_members(ax,network,group)
        row_artists.append(artist)
        row_bounds.append(ax.get_position())
    for artist, bounds in zip(row_artists,row_bounds):
        bar = fig.colorbar(artist,cax=fig.add_axes([.908,bounds.y0,.014,bounds.height]),
                           ticks=[-1,-.5,0,.5,1])
        bar.ax.set_title(r'$r$',fontsize=20,pad=8)
        bar.ax.tick_params(labelsize=17)
    save_figure(fig,args.output_dir/'Fig. 6.png',dpi=350,facecolor='white')
    plt.close(fig)
def main():
    parser = argparse.ArgumentParser(description='Figure 6. Regional tree-ring oxygen isotope PC1 and April-September circulation anomalies.\n\nUse the years shared by all regional scores. Climate departures are relative\nto 1991-2020. Shading shows detrended Pearson r. Arrows show regression\nslopes for eastward and northward moisture transport per SD of PC1.\n')
    parser.add_argument('--data-dir',type=Path,default=Path('D:/data'))
    parser.add_argument('--raw-dir',type=Path,default=Path('H:/Climatic data'))
    parser.add_argument('--output-dir',type=Path,default=Path('D:/result'))
    args = parser.parse_args()
    network = load(args.data_dir)
    groups = network['regional_groups']
    if [group['id'] for group in groups] != ['G1','G2','G3']:
        raise ValueError('Expected the existing G1–G3 regional modes')
    study_years = network['common'].to_numpy(dtype=int)
    data_years = np.union1d(study_years,np.arange(1991,2021))
    plt.rcParams.update({'font.family':'Times New Roman','axes.unicode_minus':False})
    transport = growing_season_transport(args,data_years)
    transport['strength'] = np.hypot(transport.east,transport.north)
    climate = seasonal_fields(args).sel(
        season=GROWING_SEASON,Year=data_years,latitude=transport.latitude,longitude=transport.longitude,
    )[['z500','w500']].drop_vars('season')
    fields = xr.merge([climate,transport],join='exact')
    grid,results = associations(fields,study_years,groups)
    args.output_dir.mkdir(parents=True,exist_ok=True)
    draw(args,network,grid,results)
if __name__ == '__main__':
    main()
