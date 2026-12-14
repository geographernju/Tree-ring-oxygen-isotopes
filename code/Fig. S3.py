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
def _standalone_cohort_style():
    COHORTS = ['Picea crassifolia live', 'Picea crassifolia dead',
               'Pinus tabuliformis live', 'Pinus tabuliformis dead']
    SHORT_LABELS = ['Picea · Living', 'Picea · Dead', 'Pinus · Living', 'Pinus · Dead']
    COLORS = ['#1565C0', '#E65100', '#2E7D32', '#8E24AA']
    COLOR_BY_PAIR = {(sp, state): color for sp, state, color in zip(
        ['Picea crassifolia', 'Picea crassifolia', 'Pinus tabuliformis', 'Pinus tabuliformis'],
        ['Living', 'Dead', 'Living', 'Dead'], COLORS)}
    def legend_label(species, state):
        return r'$\mathit{' + species.replace(' ', r'\ ') + '}$ · ' + state
    FULL_LABELS = [legend_label(species, state) for species, state in [
        ('Picea crassifolia', 'Living'), ('Picea crassifolia', 'Dead'),
        ('Pinus tabuliformis', 'Living'), ('Pinus tabuliformis', 'Dead')]]
    return COHORTS, FULL_LABELS, COLORS
COHORTS, FULL_LABELS, COHORT_COLORS = _standalone_cohort_style()
del _standalone_cohort_style
DATA_ROOT = Path('D:/data')
RESULT_ROOT = Path('D:/result')
MAP_ROOT = DATA_ROOT / 'Map'
import re
import numpy as np
import pandas as pd
import xarray as xr
from scipy.stats import pearsonr
from scipy.special import betainc
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator
import cartopy.crs as ccrs
import cartopy.io.shapereader as shapereader
BASE = Path(__file__).resolve().parent
DATA = DATA_ROOT
MAP_DATA = DATA / 'Map'
TARGETS = {'O': DATA / '02. Helan_tree_ring_d18O_group_means.csv'}
GRID_FILE = DATA / '07. monthly_precipitation_d18O_grid.nc'
GROUPS = list(COHORTS) + ['All']
LABELS = list(FULL_LABELS) + ['ALL']
LON, LAT = (105.912572, 38.735911)
STATION_RADIUS, GRID_RADIUS, MIN_N = (3000.0, 1500.0, 10)
START_YEAR = 1960
GRID_MONTHS = (7, 8)
GRID_MONTH_OFFSET = 0
plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 30.0, 'mathtext.fontset': 'custom', 'mathtext.rm': 'Times New Roman', 'mathtext.it': 'Times New Roman:italic', 'mathtext.bf': 'Times New Roman:bold', 'savefig.dpi': 300, 'axes.unicode_minus': False})
def haversine(lon, lat):
    a = np.sin(np.radians(np.asarray(lat) - LAT) / 2) ** 2 + np.cos(np.radians(LAT)) * np.cos(np.radians(lat)) * np.sin(np.radians(np.asarray(lon) - LON) / 2) ** 2
    return 12742.0 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
def target_data(path):
    d = pd.read_csv(path, float_precision='round_trip').set_index('Year').sort_index()
    if d.index.duplicated().any() or not set(GROUPS).issubset(d.columns):
        raise ValueError(f'Invalid target table: {path}')
    return d.loc[d.index >= START_YEAR, GROUPS].apply(pd.to_numeric, errors='raise')
def make_axes(extent, reference_size=360):
    fig = plt.figure(figsize=(19, 16.4))
    fig.subplots_adjust(left=0.06, right=0.89, bottom=0.055, top=0.95)
    grid = fig.add_gridspec(3, 4, wspace=0.30, hspace=0.28)
    slots = [grid[0, :2], grid[0, 2:], grid[1, :2], grid[1, 2:], grid[2, :2]]
    axes = np.array([fig.add_subplot(slot, projection=ccrs.PlateCarree()) for slot in slots])
    province_file = MAP_DATA / 'china_province_boundaries.shp'
    if not province_file.exists():
        raise FileNotFoundError(f'Missing province boundary data: {province_file}')
    provinces = [g for g in shapereader.Reader(province_file).geometries() if g.bounds[2] >= extent[0] and g.bounds[0] <= extent[1] and (g.bounds[3] >= extent[2]) and (g.bounds[1] <= extent[3])]
    for i, (ax, label) in enumerate(zip(axes.flat, LABELS)):
        ax.set_extent(extent, crs=ccrs.PlateCarree())
        ax.add_geometries(shapereader.Reader(MAP_DATA / 'ne_110m_land.shp').geometries(), ccrs.PlateCarree(), facecolor='.95', edgecolor='none', zorder=0)
        ax.add_geometries(shapereader.Reader(MAP_DATA / 'ne_110m_coastline.shp').geometries(), ccrs.PlateCarree(), facecolor='none', edgecolor='black', linewidth=0.7, zorder=3.2)
        ax.add_geometries(shapereader.Reader(MAP_DATA / 'ne_110m_admin_0_boundary_lines_land.shp').geometries(), ccrs.PlateCarree(), facecolor='none', linewidth=0.65, edgecolor='.35', zorder=3.2)
        ax.add_geometries(provinces, ccrs.PlateCarree(), facecolor='none', edgecolor='.35', linewidth=0.55, zorder=3)
        set_geographic_ticks(ax, [96, 100, 104, 108, 112, 116], [32, 34, 36, 38, 40, 42, 44, 46], fontsize=22)
        if i == 3:
            ax.tick_params(axis='x', labelbottom=True)
            ax._geographic_tick_policy['bottom_labels'] = True
        ax.text(0, 1.02, f'({chr(97 + i)}) {label}', transform=ax.transAxes, va='bottom', fontsize=26, zorder=10)
        draw_helan_site(ax, size=reference_size, zorder=8, label=True)
    return (fig, axes)
def finish_map(fig, axes, artist, out, significance_marker=None):
    bar = fig.colorbar(artist, cax=fig.add_axes([0.925, 0.19, 0.014, 0.64]), ticks=[-1, -0.5, 0, 0.5, 1])
    bar.set_label('Pearson r', fontsize=28.8)
    bar.ax.tick_params(labelsize=25.0)
    save_figure(fig, out)
    plt.close(fig)
def decode_months(time):
    match = re.search('months\\s+since\\s+(\\d{4})-(\\d{1,2})', str(time.attrs.get('units', '')), re.I)
    if not match:
        raise ValueError('Expected explicit months-since time units')
    offset = np.asarray(time.values, dtype=float)
    if not np.isfinite(offset).all() or not np.allclose(offset, np.rint(offset)):
        raise ValueError('Noninteger month offsets')
    total = int(match[1]) * 12 + int(match[2]) - 1 + np.rint(offset).astype(int) + GRID_MONTH_OFFSET
    return (total // 12, total % 12 + 1)
def grid_correlations(x, y):
    shape = x.shape[1:]
    a = x.reshape(len(y), -1)
    valid = np.isfinite(a) & np.isfinite(y[:, None])
    n = valid.sum(axis=0)
    xx, yy = (np.where(valid, a, 0.0), np.where(valid, y[:, None], 0.0))
    with np.errstate(divide='ignore', invalid='ignore'):
        sx = (xx * xx).sum(axis=0) - xx.sum(axis=0) ** 2 / n
        sy = (yy * yy).sum(axis=0) - yy.sum(axis=0) ** 2 / n
        cov = (xx * yy).sum(axis=0) - xx.sum(axis=0) * yy.sum(axis=0) / n
        r = cov / np.sqrt(sx * sy)
    r[(n < MIN_N) | (sx <= 0) | (sy <= 0)] = np.nan
    r = np.clip(r, -1, 1)
    p = betainc((n - 2) / 2, 0.5, 1 - r * r)
    return (r.reshape(shape), p.reshape(shape), n.reshape(shape))
def oxygen_grid(target, out):
    extent = [96.0, 118.0, 32.0, 46.0]
    with xr.open_dataset(GRID_FILE, decode_times=False) as ds:
        years, months = decode_months(ds.time)
        d = ds.d18Op.assign_coords(lon=(ds.lon + 180) % 360 - 180).sortby('lon').sortby('lat')
        d = d.sel(lon=slice(extent[0], extent[1]), lat=slice(extent[2], extent[3]))
        selected = np.flatnonzero(np.isin(months, GRID_MONTHS) & (years >= target.index.min()) & (years <= target.index.max()))
        d = d.isel(time=selected).assign_coords(Year=('time', years[selected]))
        counts = d.groupby('Year').count('time')
        annual = d.groupby('Year').mean('time', skipna=False).where(counts == len(GRID_MONTHS)).transpose('Year', 'lat', 'lon').load()
        time_units = str(ds.time.attrs.get('units', ''))
    lon, lat = (annual.lon.values, annual.lat.values)
    lon2d, lat2d = np.meshgrid(lon, lat)
    radius = haversine(lon2d, lat2d) <= GRID_RADIUS
    target = target.replace([np.inf, -np.inf], np.nan)
    target.loc[:, COHORTS] = target[COHORTS].where(target[COHORTS].notna().all(axis=1), axis=0)
    aligned = target.reindex(annual.Year.values)
    arrays = annual.values.copy()
    arrays[:, ~radius] = np.nan
    fig, axes = make_axes(extent)
    for ax, group in zip(axes.flat, GROUPS):
        y = aligned[group].to_numpy(dtype=float)
        r, p, n = grid_correlations(arrays, y)
        valid = np.isfinite(r)
        if not valid.any():
            raise ValueError(f'No valid grids for {group}')
        test_indices = np.flatnonzero(valid)
        for index in test_indices[[0, len(test_indices) // 2, -1]]:
            i, j = np.unravel_index(index, r.shape)
            mask = np.isfinite(arrays[:, i, j]) & np.isfinite(y)
            check = pearsonr(arrays[mask, i, j], y[mask])
            assert np.isclose(check.statistic, r[i, j], atol=1e-12)
            assert np.isclose(check.pvalue, p[i, j], atol=1e-12)
        artist = ax.pcolormesh(lon, lat, r, cmap='RdBu_r', vmin=-1, vmax=1, shading='auto', transform=ccrs.PlateCarree(), zorder=2)
        significant = valid & np.isfinite(p) & (p < 0.05)
        ax.scatter(lon2d[significant], lat2d[significant], marker='o', s=8, facecolors='black', edgecolors='none', transform=ccrs.PlateCarree(), zorder=6)
        print(f'{group}: {int(significant.sum())} P<0.05 cells ({int((significant & (r > 0)).sum())} positive, {int((significant & (r < 0)).sum())} negative)', flush=True)
    finish_map(fig, axes, artist, out / 'Fig. S3.png', significance_marker='.')
import argparse
def configure():
    global DATA, TARGETS, MAP_DATA, GRID_FILE, TARGET_FILE
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-dir', type=Path, default=DATA_ROOT)
    parser.add_argument('--output-dir', type=Path, default=RESULT_ROOT)
    args = parser.parse_args()
    DATA = args.data_dir
    MAP_DATA = DATA / 'Map'
    GRID_FILE = DATA / '07. monthly_precipitation_d18O_grid.nc'
    TARGET_FILE = DATA / '02. Helan_tree_ring_d18O_group_means.csv'
    TARGETS = {'O': TARGET_FILE}
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.size': 25.0, 'mathtext.fontset': 'custom'})
    return args.output_dir
def main():
    out = configure()
    oxygen_grid(target_data(TARGETS['O']), out)
if __name__ == '__main__':
    main()
