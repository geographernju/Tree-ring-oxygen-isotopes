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
    return save_figure,
save_figure, = _standalone_figure_style()
del _standalone_figure_style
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
from scipy.stats import pearsonr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE = Path(__file__).resolve().parent
DATA = DATA_ROOT
TARGETS = {'O': DATA / '02. Helan_tree_ring_d18O_group_means.csv'}
GROUPS = list(COHORTS) + ['All']
LABELS = list(FULL_LABELS) + ['ALL']
TARGET_COLORS = list(COHORT_COLORS) + ['#333333']
LON, LAT = (105.912572, 38.735911)
STATION_RADIUS, GRID_RADIUS, MIN_N = (3000.0, 1500.0, 10)
START_YEAR = 1960
STATION_MAP_RADIUS = 1000.0
EXTENT = [96.0, 118.0, 32.0, 46.0]
plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 30.0, 'mathtext.fontset': 'custom', 'mathtext.rm': 'Times New Roman', 'mathtext.it': 'Times New Roman:italic', 'mathtext.bf': 'Times New Roman:bold', 'savefig.dpi': 300, 'axes.unicode_minus': False})
def haversine(lon, lat):
    a = np.sin(np.radians(np.asarray(lat) - LAT) / 2) ** 2 + np.cos(np.radians(LAT)) * np.cos(np.radians(lat)) * np.sin(np.radians(np.asarray(lon) - LON) / 2) ** 2
    return 12742.0 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
def target_data(path):
    d = pd.read_csv(path, float_precision='round_trip').set_index('Year').sort_index()
    if d.index.duplicated().any() or not set(GROUPS).issubset(d.columns):
        raise ValueError(f'Invalid target table: {path}')
    return d.loc[d.index >= START_YEAR, GROUPS].apply(pd.to_numeric, errors='raise')
def paired_stats(x, y):
    pair = pd.concat([x.rename('Reference'), y.rename('Target')], axis=1).replace([np.inf, -np.inf], np.nan).dropna()
    n = len(pair)
    result = dict(N=n, First_year=int(pair.index.min()) if n else np.nan, Last_year=int(pair.index.max()) if n else np.nan, Reference_min=float(pair.Reference.min()) if n else np.nan, Reference_max=float(pair.Reference.max()) if n else np.nan, Target_min=float(pair.Target.min()) if n else np.nan, Target_max=float(pair.Target.max()) if n else np.nan, r=np.nan, P=np.nan)
    if n >= MIN_N and pair.nunique().min() > 1:
        result['r'], result['P'] = map(float, pearsonr(pair.Reference, pair.Target))
    return result
def read_regional_series(path, labels):
    frame = pd.read_csv(path).set_index('Year', verify_integrity=True)
    if set(frame.columns) != set(labels):
        raise ValueError(f'Expected one column for each site O1–O16 in {path}')
    if not pd.api.types.is_integer_dtype(frame.index.dtype):
        raise ValueError(f'Expected integer years in {path}')
    values = frame.loc[:, list(labels)].apply(pd.to_numeric, errors='raise').sort_index()
    if np.isinf(values.to_numpy()).any():
        raise ValueError(f'Infinite value in {path}')
    return values
def consolidated_references(isotope, start, end):
    metadata = pd.read_csv(DATA / '08. regional_tree_ring_d18O_sites.csv', keep_default_na=False)
    labels = [f'O{i}' for i in range(1, 17)]
    if isotope != 'O' or not metadata.map_label.is_unique or set(metadata.map_label) != set(labels):
        raise ValueError('Expected one metadata row per site O1–O16')
    filename = '09. regional_tree_ring_d18O_series.csv'
    annual = read_regional_series(DATA / filename, labels).loc[start:end]
    refs = []
    for row in metadata.itertuples(index=False):
        series = annual[row.map_label].dropna()
        if len(series) < MIN_N:
            continue
        lon, lat = (float(row.longitude), float(row.latitude))
        if not (EXTENT[0] <= lon <= EXTENT[1] and EXTENT[2] <= lat <= EXTENT[3]):
            continue
        refs.append(dict(Station=row.map_label,
                         Latitude=lat, Longitude=lon, Distance_km=float(haversine(lon, lat)),
                         Input_file=filename, Reference=row.reference, Local_site=row.site_name,
                         Values=series))
    return refs
def oxygen_references(start, end):
    return consolidated_references('O', start, end)
def digitized_references():
    return []
def station_results(targets):
    rows = []
    for isotope, target in targets.items():
        refs = consolidated_references(isotope, int(target.index.min()), int(target.index.max()))
        for ref in refs:
            common = pd.concat([ref['Values'].rename('_reference'), target[COHORTS]], axis=1).replace([np.inf, -np.inf], np.nan).dropna()
            for group in GROUPS:
                row = {k: v for k, v in ref.items() if k != 'Values'}
                if group == 'All':
                    stats = paired_stats(ref['Values'], target['All'])
                else:
                    stats = paired_stats(common['_reference'], common[group])
                row.update(Isotope=isotope, Target_group=group, **stats)
                row['Mapped'] = np.isfinite(row['r'])
                rows.append(row)
        print(f'{isotope}: {len(refs)} reference series', flush=True)
    result = pd.DataFrame(rows)
    assert result[result.Target_group.isin(COHORTS)].groupby(['Isotope', 'Station']).N.nunique().eq(1).all()
    return result
def station_heatmap(results, out):
    labels_y = list(LABELS)
    fig, axes = plt.subplots(1, 1, figsize=(23, 7), squeeze=False)
    axes = axes.ravel()
    fig.subplots_adjust(left=0.22, right=0.9, bottom=0.14, top=0.94, hspace=0.48)
    for k, (ax, isotope) in enumerate(zip(axes, ['O'])):
        selected = results[results.Isotope.eq(isotope)]
        labels = sorted(selected.Station.unique(), key=lambda x: int(x[1:]))
        matrix = selected.pivot(index='Target_group', columns='Station', values='r').reindex(index=GROUPS, columns=labels).to_numpy()
        ns = selected.groupby('Station').N.first()
        cmap = plt.get_cmap('RdBu_r').copy()
        cmap.set_bad('.9')
        artist = ax.imshow(np.ma.masked_invalid(matrix), cmap=cmap, vmin=-1, vmax=1, aspect='auto')
        ax.set_yticks(range(len(GROUPS)), labels_y, fontsize=26)
        for tick, color in zip(ax.get_yticklabels(), TARGET_COLORS):
            tick.set_color(color)
        ax.set_xticks(range(len(labels)), labels, fontsize=23)
        for i in range(len(GROUPS)):
            for j in range(len(labels)):
                r = matrix[i, j]
                ax.text(j, i, f'{r:.2f}' if np.isfinite(r) else 'NA', ha='center', va='center', fontsize=24.5, color='white' if abs(r) > 0.58 else 'black')
        ax.set_xticks(np.arange(-0.5, len(labels), 1), minor=True)
        ax.set_yticks(np.arange(-0.5, len(GROUPS), 1), minor=True)
        ax.grid(which='minor', color='white', linewidth=1)
        ax.tick_params(which='minor', length=0)
    bar = fig.colorbar(artist, cax=fig.add_axes([0.925, 0.17, 0.012, 0.66]), ticks=[-1, -0.5, 0, 0.5, 1])
    bar.set_label('Pearson r', fontsize=28.8)
    save_figure(fig, out / 'Fig. S5.png')
    plt.close(fig)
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
    results = station_results({k: target_data(p) for k, p in TARGETS.items()})
    station_heatmap(results, out)
if __name__ == '__main__':
    main()
