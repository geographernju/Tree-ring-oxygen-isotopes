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
def _standalone_map_style():
    HELAN_COLOR = '#67458c'
    HELAN_LONGITUDE = 105.912572
    HELAN_LATITUDE = 38.735911
    def draw_helan_site(ax, size=190, linewidth=1.4, zorder=9,
                        label=False, label_offset=(9, 12), fontsize=21):
        import cartopy.crs as ccrs
        marker = ax.scatter(HELAN_LONGITUDE, HELAN_LATITUDE, marker='*', s=size,
                            facecolors='none', edgecolors=HELAN_COLOR,
                            linewidths=linewidth, transform=ccrs.PlateCarree(), zorder=zorder)
        marker.set_gid('helan-study-site')
        if label:
            text = ax.annotate('Helan', xy=(HELAN_LONGITUDE, HELAN_LATITUDE),
                               xycoords=ccrs.PlateCarree()._as_mpl_transform(ax),
                               xytext=label_offset, textcoords='offset points',
                               ha='left' if label_offset[0] >= 0 else 'right', va='center',
                               fontsize=fontsize, fontfamily='Times New Roman', fontweight='bold',
                               color=HELAN_COLOR, zorder=zorder+1,
                               bbox={'facecolor':'white','edgecolor':'none','alpha':0.75,'pad':0.2},
                               arrowprops={'arrowstyle':'-','color':HELAN_COLOR,'lw':0.7,
                                           'shrinkA':2,'shrinkB':6})
            text.set_gid('helan-study-site-label')
        return marker
    return draw_helan_site, HELAN_COLOR
draw_helan_site, HELAN_COLOR = _standalone_map_style()
del _standalone_map_style
def _standalone_helan_series():
    from pathlib import Path
    import numpy as np
    import pandas as pd
    SOURCE_RELATIVE = Path('O/2. Helan_d18O_means.csv')
    def load_helan_all(data_root, start_year=1961, end_year=2021, source=SOURCE_RELATIVE):
        path = Path(data_root) / source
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
import argparse
import numpy as np
import pandas as pd
import xarray as xr
from scipy.stats import t as student_t
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.io.shapereader as shp
from matplotlib.ticker import FixedLocator
DATA_ROOT = Path('D:/data')
RESULT_ROOT = Path('D:/result')
HELON, HELAT = (105.912572, 38.735911)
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
    if not index.index.is_unique or not index.index.is_monotonic_increasing:
        raise ValueError('Expected unique years in ascending order')
    calendar = np.arange(index.index.min(), index.index.max() + 1)
    delta = index.reindex(calendar).astype(float).diff().dropna()
    years = delta.index.to_numpy(int)
    if len(years) < 20 or delta.std() <= 1e-12:
        raise ValueError('At least 20 nonconstant annual changes required')
    grid = field.reindex(Year=calendar).astype('float64').diff('Year', label='upper')
    a = grid.sel(Year=years).transpose('Year', 'latitude', 'longitude').values
    shape = a.shape[1:]
    flat = a.reshape(len(years), -1)
    valid = np.isfinite(flat).all(axis=0)
    valid[valid] = np.std(flat[:, valid], axis=0) > 1e-12
    answer = {key: np.full(flat.shape[1], np.nan) for key in ['r', 'beta', 'p', 'q']}
    if not valid.any():
        return {k: v.reshape(shape) for k, v in answer.items()}
    x = delta.to_numpy()[:, None]
    x /= x.std(ddof=1)
    y = flat[:, valid]
    rr = np.clip(corr_columns(x, y), -0.999999999, 0.999999999)
    beta = (x * y).sum(axis=0) / (x * x).sum()
    adjacent = np.diff(years) == 1
    if adjacent.sum() >= 3:
        rho_x = corr_columns(x[:-1][adjacent], x[1:][adjacent])[0]
        rho_y = corr_columns(y[:-1][adjacent], y[1:][adjacent])
        product = np.clip(rho_x * rho_y, -0.95, 0.95)
        neff = np.clip(len(years) * (1 - product) / (1 + product), 4, len(years))
        pp = 2 * student_t.sf(abs(rr) * np.sqrt((neff - 2) / (1 - rr * rr)), neff - 2)
    else:
        pp = np.full_like(rr, np.nan)
    for key, value in [('r', rr), ('beta', beta), ('p', pp)]:
        answer[key][valid] = value
    answer['q'] = bh(answer['p'])
    return {k: v.reshape(shape) for k, v in answer.items()}
def map_axis(fig, position, args, label, extent=[65, 145, 10, 55]):
    ax = fig.add_subplot(*position, projection=ccrs.PlateCarree()) if isinstance(position, tuple) else fig.add_subplot(position, projection=ccrs.PlateCarree())
    ax.set_extent(extent, crs=ccrs.PlateCarree())
    ax.set_facecolor('#f1f1f1')
    for file, width, color in [('coastline.shp', 0.65, '.3'), ('borders.shp', 0.55, '.35'), ('provinces.shp', 0.35, '.5')]:
        ax.add_geometries(shp.Reader(args.data_dir / 'Map' / file).geometries(), ccrs.PlateCarree(), facecolor='none', edgecolor=color, linewidth=width, zorder=4)
    set_geographic_ticks(ax, [60, 80, 100, 120, 140], [10, 20, 30, 40, 50], fontsize=28)
    draw_helan_site(ax, size=310, zorder=9, label=True, fontsize=27)
    ax.text(0, 1.02, label, transform=ax.transAxes, va='bottom', fontsize=32, zorder=10)
    return ax
def shade(ax, ds, stats, field='r', bound=1, cmap='RdBu_r', dots=True):
    artist = ax.pcolormesh(ds.longitude, ds.latitude, stats[field], cmap=cmap, vmin=-bound, vmax=bound, shading='auto', transform=ccrs.PlateCarree(), zorder=1)
    if dots:
        lon, lat = np.meshgrid(ds.longitude, ds.latitude)
        mask = np.isfinite(stats['p']) & (stats['p'] < 0.05)
        ax.scatter(lon[mask], lat[mask], s=6, c='black', edgecolors='none', transform=ccrs.PlateCarree(), zorder=5)
    return artist
def configure():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-dir', type=Path, default=DATA_ROOT)
    parser.add_argument('--output-dir', type=Path, default=RESULT_ROOT)
    parser.add_argument('--raw-dir', type=Path, default=RAW_ROOT)
    parser.add_argument('--diagnostics', action='store_true')
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 23.8, 'axes.labelsize': 27.5, 'xtick.labelsize': 20.0, 'ytick.labelsize': 20.0, 'mathtext.fontset': 'custom', 'axes.unicode_minus': False, 'savefig.dpi': 350, 'savefig.facecolor': 'white'})
    return args
from scipy.sparse import csr_matrix
RAW_ROOT = Path('H:/Climatic data')
YEARS = np.arange(1961, 2022)
LAT = np.arange(0., 61.)
LON = np.arange(60., 151.)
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
def growing_season_field(path, name):
    with xr.open_dataset(path, cache=False) as ds:
        time = 'valid_time' if 'valid_time' in ds.dims else 'time'
        dates = (pd.DatetimeIndex(ds[time].values) if np.issubdtype(ds[time].dtype, np.datetime64)
                 else pd.to_datetime(ds[time].values.astype(str), format='%Y%m'))
        months = pd.date_range('1961-01-01', '2021-12-01', freq='MS')
        months = months[(months.month >= 4) & (months.month <= 9)]
        idx = dates.get_indexer(months)
        if (idx < 0).any() or not dates.is_monotonic_increasing:
            raise ValueError(f'{name}: incomplete or unordered time axis')
        da = ds[name].transpose(time, 'latitude', 'longitude')
        def bounds(coords, target):
            select = np.flatnonzero((coords >= target[0]-0.6) & (coords <= target[-1]+0.6))
            return slice(int(select.min()), int(select.max())+1)
        ys = bounds(da.latitude.values, LAT)
        xs = bounds(da.longitude.values, LON)
        wy = coordinate_weights(da.latitude.values[ys], LAT, 1, True)
        wx = coordinate_weights(da.longitude.values[xs], LON, 1)
        season = np.empty((len(months), len(LAT), len(LON)), dtype=np.float32)
        chunk = (da.encoding.get('chunksizes') or (12,))[0]
        step = max(12, chunk)
        for part in np.unique(idx // step):
            use = np.flatnonzero(idx // step == part)
            lo, hi = idx[use[0]], idx[use[-1]]+1
            sub = da.isel({time:slice(lo, hi), 'latitude':ys, 'longitude':xs}).values
            v = sub[idx[use] - lo]
            v = np.where(np.abs(v) > 1e15, np.nan, v)
            if da.attrs.get('units') == 'K':
                v = v - 273.15
            season[use] = coarse(v, wy, wx)
        weights = months.days_in_month.to_numpy().reshape(len(YEARS), 6, 1, 1)
        shaped = season.reshape(len(YEARS), 6, len(LAT), len(LON))
        result = (shaped * weights).sum(axis=1) / weights.sum(axis=1)
        return xr.DataArray(result, dims=('Year','latitude','longitude'),
                            coords={'Year':YEARS,'latitude':LAT,'longitude':LON}, name=name)
CARBON_SOURCE = Path('C/4. Helan_d13C_Suess_means.csv')
CARBON_FACTORS = ('STL1', 'SPEI12', 'scPDSI')
SOURCES = {
    'STL1': ('ERA5/soil.nc', 'stl1'),
    'SPEI12': ('SPEI/SPEI2025month/SPEI_0.5deg.nc', 'SPEI12'),
    'scPDSI': ('scPDSI/scPDSI2024.nc', 'scpdsi'),
    'SPEI1': ('SPEI/SPEI2025month/SPEI_0.5deg.nc', 'SPEI1'),
    'SWVL1': ('ERA5/soil.nc', 'swvl1'),
    'T2M': ('ERA5/mixed.nc', 't2m'),
}
PANELS = [('T2M', 'T2M'),
          ('VPD', 'VPD'),
          ('precip', 'TP'),
          ('SWVL1', 'SWVL1'),
          ('RH', 'RH'),
          ('SPEI1', 'SPEI1')] + [(name, name) for name in CARBON_FACTORS]
def read_fields(folder, raw_dir=RAW_ROOT):
    path = folder / '4. Climate_circulation.nc'
    with xr.open_dataset(path) as ds:
        if ds.attrs.get('version') != 'regional-circulation-v1':
            raise ValueError(f'Unexpected seasonal product: {path}')
        fields = ds[['precip', 'RH', 'VPD']].sel(season='Apr-Sep', Year=YEARS).load()
    np.testing.assert_array_equal(fields.latitude.values, LAT)
    np.testing.assert_array_equal(fields.longitude.values, LON)
    for name, _ in PANELS:
        if name not in fields:
            filename, key = SOURCES[name]
            fields[name] = growing_season_field(raw_dir / filename, key)
    return fields
def prepare(folder, raw_dir=RAW_ROOT):
    series = load_helan_all(folder, 1961, 2021)
    if series.isna().any():
        raise ValueError('Expected a complete Helan All series for 1961-2021')
    carbon = load_helan_all(folder, 1961, 2021, source=CARBON_SOURCE)
    if carbon.isna().any():
        raise ValueError('Incomplete Helan carbon series for 1961-2021')
    fields = read_fields(folder, raw_dir)
    stats = {name: field_stats(carbon if name in CARBON_FACTORS else series, fields[name]) for name, _ in PANELS}
    return fields, stats
def draw(args, fields, stats):
    fig = plt.figure(figsize=(27.6, 17.35))
    grid = fig.add_gridspec(3, 3, left=0.056, right=0.914, bottom=0.061,
                            top=0.929, wspace=0.070, hspace=0.265)
    axes = []
    for k, (name, label) in enumerate(PANELS):
        symbol = r'$\delta^{13}C$' if name in CARBON_FACTORS else r'$\delta^{18}O$'
        ax = map_axis(fig, grid[k // 3, k % 3], args, f'({chr(97+k)}) {symbol} vs {label}')
        axes.append(ax)
        artist = shade(ax, fields, stats[name])
    low, high = axes[-1].get_position().y0, axes[0].get_position().y1
    bar = fig.colorbar(artist, cax=fig.add_axes([0.931, low, 0.012, high-low]),
                       ticks=[-1, -0.5, 0, 0.5, 1])
    bar.ax.tick_params(labelsize=28)
    bar.set_label('r', fontsize=32)
    path = args.output_dir / (Path(__file__).stem + '.png')
    save_figure(fig, path)
    plt.close(fig)
    print('Saved:', path)
def main():
    args = configure()
    fields, stats = prepare(args.data_dir, args.raw_dir)
    draw(args, fields, stats)
    if args.diagnostics:
        iy = int(np.argmin(np.abs(LAT - HELAT)))
        ix = int(np.argmin(np.abs(LON - HELON)))
        for name, _ in PANELS:
            s = stats[name]
            print(name, 'Helan grid', LON[ix], LAT[iy], 'r', s['r'][iy, ix],
                  'p', s['p'][iy, ix], 'n', len(YEARS) - 1,
                  'P < 0.05 cells', int((s['p'] < 0.05).sum()))
if __name__ == '__main__':
    main()
