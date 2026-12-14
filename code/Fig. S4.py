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
import numpy as np
import pandas as pd
from scipy.stats import pearsonr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE = RESULT_ROOT
DATA = DATA_ROOT
START_YEAR, MIN_N, ALPHA = (1960, 4, 0.05)
GROUPS = list(COHORTS) + ['All']
LABELS = list(FULL_LABELS) + ['ALL']
TARGET_COLORS = list(COHORT_COLORS) + ['#333333']
plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 30.0, 'mathtext.fontset': 'custom', 'mathtext.rm': 'Times New Roman', 'mathtext.it': 'Times New Roman:italic', 'mathtext.bf': 'Times New Roman:bold', 'savefig.dpi': 300, 'axes.unicode_minus': False})
def read_inputs():
    tree = pd.read_csv(DATA / '02. Helan_tree_ring_d18O_group_means.csv', float_precision='round_trip').set_index('Year').sort_index()
    if tree.index.duplicated().any() or not set(GROUPS).issubset(tree.columns):
        raise ValueError('Invalid tree-ring input table')
    tree = tree.loc[tree.index >= START_YEAR, GROUPS].apply(pd.to_numeric, errors='raise')
    raw = pd.read_excel(DATA / '06. GNIP_precipitation_d18O_stations.xlsx', sheet_name='Observations', engine='openpyxl')
    raw = raw[raw['Measurand Symbol'].eq('O18')].copy()
    time = raw['Sample Name'].astype(str).str.strip().str.replace('\\.0$', '', regex=True).str.replace('[^0-9]', '', regex=True).str[:6]
    raw['Date'] = pd.to_datetime(time, format='%Y%m', errors='coerce')
    raw['Value'] = pd.to_numeric(raw['Measurand Amount'], errors='coerce')
    raw['Latitude'] = pd.to_numeric(raw['Latitude'], errors='coerce')
    raw = raw.dropna(subset=['Sample Site Name', 'Date', 'Value', 'Latitude'])
    raw['Site'] = raw['Sample Site Name'].astype(str).str.strip()
    raw['Year'], raw['Month'] = (raw.Date.dt.year, raw.Date.dt.month)
    raw = raw[raw.Year.ge(START_YEAR) & ~raw.Site.isin(['LANZHOU', 'ZHANGYE'])]
    monthly = raw.groupby(['Site', 'Year', 'Month'], as_index=False).Value.mean()
    order = raw.groupby('Site').Latitude.mean().sort_values(ascending=False).index.tolist()
    if monthly.empty:
        raise ValueError('No valid precipitation oxygen isotope observations')
    return (tree, monthly, order)
def correlation(tree, reference):
    pair = pd.concat([tree.rename('Tree'), reference.rename('Precipitation')], axis=1).replace([np.inf, -np.inf], np.nan).dropna()
    n = len(pair)
    if n < MIN_N or pair.nunique().min() < 2:
        return (np.nan, np.nan, n)
    r, p = pearsonr(pair.Tree, pair.Precipitation)
    check = np.corrcoef(pair.Tree, pair.Precipitation)[0, 1]
    assert np.isclose(r, check, atol=1e-12)
    return (float(r), float(p), n)
def calculate(tree, monthly, order):
    summer = monthly[monthly.Month.isin([7, 8])].groupby(['Site', 'Year'], as_index=False).agg(Value=('Value', 'mean'), Available_months=('Month', 'nunique'))
    values = []
    for site in order:
        reference = summer[summer.Site.eq(site)].set_index('Year').Value
        r, p, n = ([], [], [])
        for group in GROUPS:
            result = correlation(tree[group], reference)
            r.append(result[0])
            p.append(result[1])
            n.append(result[2])
        if np.isfinite(r).any():
            values.append((site, r, p, n))
    if not values:
        raise ValueError('No station meets the minimum overlapping-year requirement')
    sites = [row[0] for row in values]
    return (sites, np.array([row[1] for row in values]).T, np.array([row[2] for row in values]).T, np.array([row[3] for row in values]).T)
def draw(sites, r, p, n):
    fig, ax = plt.subplots(figsize=(22, 10.8), layout='constrained')
    cmap = plt.get_cmap('RdBu_r').copy()
    cmap.set_bad('.9')
    image = ax.imshow(np.ma.masked_invalid(r), cmap=cmap, vmin=-1, vmax=1, aspect='auto')
    ax.set_xticks(range(len(sites)), sites, rotation=90, ha='center', va='top', rotation_mode='default', fontsize=32.5)
    ax.tick_params(axis='x', pad=9, direction='out')
    ax.set_xlim(-0.5, len(sites)-0.5)
    ax.set_ylim(len(GROUPS)-0.5, -0.5)
    ax.set_yticks(range(len(GROUPS)), LABELS, fontsize=32.5)
    for tick, color in zip(ax.get_yticklabels(), TARGET_COLORS):
        tick.set_color(color)
    for i in range(len(GROUPS)):
        for j in range(len(sites)):
            if np.isfinite(r[i, j]):
                mark = '*' if r[i, j] > 0 and p[i, j] < ALPHA else ''
                text = f'{r[i, j]:.2f}{mark}\n(n={n[i, j]})'
            else:
                text = f'NA\n(n={n[i, j]})'
            ax.text(j, i, text, ha='center', va='center', fontsize=32.5, color='white' if np.isfinite(r[i, j]) and abs(r[i, j]) > 0.58 else 'black')
    ax.set_xticks(np.arange(-0.5, len(sites), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(GROUPS), 1), minor=True)
    ax.grid(which='minor', color='white', linewidth=1.2)
    ax.tick_params(which='minor', length=0)
    bar = fig.colorbar(image, ax=ax, fraction=0.025, pad=0.02, ticks=[-1, -0.5, 0, 0.5, 1])
    bar.set_label('Pearson r', fontsize=37.5)
    bar.ax.tick_params(labelsize=32.5)
    save_figure(fig, BASE / 'Fig. S4.png')
    plt.close(fig)
def main():
    tree, monthly, order = read_inputs()
    sites, r, p, n = calculate(tree, monthly, order)
    draw(sites, r, p, n)
    print(f'Saved: Fig. S4.png; stations={len(sites)}, minimum_n={MIN_N}')
    print('July-August means use both months when present and the available month otherwise.')
if __name__ == '__main__':
    main()
