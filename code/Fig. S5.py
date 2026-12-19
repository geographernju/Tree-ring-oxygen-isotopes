import sys
sys.dont_write_bytecode = True
from pathlib import Path
import argparse
import re
import os
import tempfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator, MaxNLocator
DATA_DIR = Path('D:/data')
LITERATURE_CSV = Path('O/5. Sun2022_d18O_width.csv')
OUTPUT_DIR = Path('D:/result')
DISPLAY_START = 1961
FIGURE_SIZE = (23.0, 16.3)
OUTPUT_DPI = 350
FONT_SIZE = 22
LABEL_SIZE = 24
TICK_SIZE = 22
LEGEND_SIZE = 22
LINE_WIDTH = 1.8
MAJOR_YEAR_STEP = 10
LEFT_MARGIN, RIGHT_MARGIN = 0.062, 0.987
BOTTOM_MARGIN, TOP_MARGIN = 0.075, 0.96
ROW_SPACING, COLUMN_SPACING = 0.34, 0.275
METRICS = ['Oxygen', 'Carbon', 'Ring width']
SPECIES = [
    dict(name='Picea crassifolia', source='This study', states=('Living', 'Dead'),
         oxygen=['Picea crassifolia live', 'Picea crassifolia dead'],
         width=['Picea crassifolia / Living', 'Picea crassifolia / Dead'],
         colors=['#1565C0', '#E65100'], legend_location='best', y_limits=[None, None, None]),
    dict(name='Pinus tabuliformis', source='This study', states=('Living', 'Dead'),
         oxygen=['Pinus tabuliformis live', 'Pinus tabuliformis dead'],
         width=['Pinus tabuliformis / Living', 'Pinus tabuliformis / Dead'],
         colors=['#2E7D32', '#8E24AA'], legend_location='best', y_limits=[None, None, None]),
    dict(name='Populus simonii', source='Sun et al., 2022', states=('Healthy', 'Dieback'),
         oxygen=['Poplar_Living_d18O_permil', 'Poplar_Dead_d18O_permil'],
         width=['Poplar_Living_ring_width_mm', 'Poplar_Dead_ring_width_mm'],
         colors=['#D81B60', '#00ACC1'], legend_location='best', y_limits=[None, None, None]),
    dict(name='Pinus sylvestris var. mongolica', source='Sun et al., 2022', states=('Healthy', 'Dieback'),
         oxygen=['Mongolian_pine_Living_d18O_permil', 'Mongolian_pine_Dead_d18O_permil'],
         width=['Mongolian_pine_Living_ring_width_mm', 'Mongolian_pine_Dead_ring_width_mm'],
         colors=['#B8860B', '#424242'], legend_location='best', y_limits=[None, None, None]),
]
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
            for species in ['Picea crassifolia', 'Pinus tabuliformis', 'Populus simonii',
                            'Pinus sylvestris', 'mongolica']:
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
    return save_figure,
save_figure, = _standalone_figure_style()
del _standalone_figure_style
def annual_csv(path):
    table = pd.read_csv(path, float_precision='round_trip')
    if 'Year' not in table:
        raise ValueError(f'A Year column is required: {path}')
    years = pd.to_numeric(table.pop('Year'), errors='raise')
    if years.isna().any() or not np.isfinite(years).all() or not np.equal(years, np.floor(years)).all() or years.duplicated().any():
        raise ValueError(f'Invalid or duplicate years: {path}')
    table.index = pd.Index(years.astype(int), name='Year')
    table = table.apply(pd.to_numeric, errors='raise').sort_index()
    if np.isinf(table.to_numpy()).any():
        raise ValueError(f'Infinite measurement: {path}')
    return table
def read_rwl(path):
    sequences = {}
    for line_number, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        if not line.strip():
            continue
        identifier = line[:8].strip()
        if not re.fullmatch(r'(AAA|BBB)\d{3}[A-Z]', identifier):
            raise ValueError(f'Unexpected core ID at line {line_number}: {identifier}')
        year = int(line[8:12])
        tail = line[12:]
        fields = [tail[i:i+6].strip() for i in range(0, len(tail), 6)]
        values = [int(x) for x in fields if x]
        assert values and len(values) <= 10-year % 10, (line_number, year, values)
        seq = sequences.setdefault(identifier, [])
        if seq:
            assert seq[-1][1] not in (999, -9999), ('Record after terminator', identifier)
            assert year == seq[-1][0]+1, ('Nonconsecutive year', identifier, year)
        seq.extend((year+i, value) for i, value in enumerate(values))
    records = []
    for identifier, seq in sequences.items():
        stop = seq[-1][1]
        assert stop in (999, -9999), ('Missing precision/end marker', identifier)
        factor = 0.01 if stop == 999 else 0.001
        match = re.fullmatch(r'(AAA|BBB)(\d{3})([A-Z])', identifier)
        tree = ('A' if match[1]=='AAA' else 'B')+match[2]
        for year, value in seq[:-1]:
            assert value not in (999, -9999), ('Interior end marker', identifier, year)
            records.append(dict(Core_ID=identifier, Tree_ID=tree, Year=year,
                                Raw_width=value, Width_mm=value*factor if value>=0 else np.nan))
    frame = pd.DataFrame(records)
    assert not frame.duplicated(['Core_ID', 'Year']).any()
    return frame
RWL_NAME = '2. Helan_width.rwl'
INVENTORY = Path('1. Helan_samples.csv')
def tree_widths(rwl, inventory):
    samples = pd.read_csv(inventory, dtype={'Sample': str}).set_index('Sample', verify_integrity=True).sort_index()
    if samples.index.tolist() != list('ABCDEFGHIJKLMNOP') or not samples.Tree_ID.is_unique:
        raise ValueError('Expected one unique tree for each sample A–P')
    roster = samples.assign(Core_ID=samples.Core_IDs.str.split(';')).explode('Core_ID')
    if roster.Core_ID.duplicated().any() or not roster.groupby(level=0).size().eq(samples.Number_of_cores).all():
        raise ValueError('Duplicate or inconsistent core assignments in the tree inventory')
    measurements = read_rwl(rwl)
    actual = measurements[['Core_ID','Tree_ID']].drop_duplicates().set_index('Core_ID')
    expected = roster.set_index('Core_ID').Tree_ID
    if not actual.Tree_ID.reindex(expected.index).equals(expected):
        raise ValueError('Core IDs in the inventory do not match the RWL file')
    selected = measurements.loc[measurements.Core_ID.isin(expected.index)]
    trees = selected.groupby(['Year', 'Tree_ID']).Width_mm.mean().unstack('Tree_ID')
    trees = trees.loc[:,samples.Tree_ID]
    trees.columns = samples.index.rename(None)
    trees = trees.reindex(range(int(trees.index.min()), int(trees.index.max()) + 1))
    if not (trees.apply(pd.Series.first_valid_index).eq(samples.Width_first_year).all()
            and trees.apply(pd.Series.last_valid_index).eq(samples.Width_last_year).all()):
        raise ValueError('Ring-width periods differ from the sample inventory')
    groups = {f'{sp} / {state}': sub.index.tolist()
              for (sp, state), sub in samples.groupby(['Species', 'Status'], sort=True)}
    if len(groups) != 4 or any(len(letters) != 4 for letters in groups.values()):
        raise ValueError('Expected four species/status groups of four trees each')
    return trees, groups
def group_means(values, groups):
    return pd.DataFrame({key: values[letters].mean(axis=1) for key,letters in groups.items()})
def load(data_dir=DATA_DIR, literature_csv=None):
    oxygen_path = data_dir / 'O/2. Helan_d18O_means.csv'
    carbon_path = data_dir / 'C/4. Helan_d13C_Suess_means.csv'
    carbon = annual_csv(carbon_path)
    # Sun et al. (2022), Fig. 4A,C. The published series already account
    # for changes in atmospheric d13C. Red points = healthy, blue = dieback.
    published_c_path = data_dir / 'C/5. Sun2022_d13C.csv'
    published_c = annual_csv(published_c_path)
    width_path = data_dir / RWL_NAME
    trees, groups = tree_widths(width_path, data_dir / INVENTORY)
    oxygen = annual_csv(oxygen_path)
    width = group_means(trees, groups)
    literature_csv = literature_csv or data_dir / LITERATURE_CSV
    literature = annual_csv(literature_csv)
    series = {}
    for group in SPECIES:
        for status_index, state in enumerate(group['states']):
            for metric in METRICS:
                key = 'oxygen' if metric == 'Oxygen' else 'width'
                column = group[key][status_index]
                if group['source'] == 'This study':
                    table, source_file = (oxygen, oxygen_path) if metric == 'Oxygen' else (width, width_path)
                else:
                    table, source_file = literature, literature_csv
                if metric == 'Carbon':
                    if group['source'] == 'This study':
                        table, source_file = carbon, carbon_path
                        column = group['oxygen'][status_index]
                    else:
                        table, source_file = published_c, published_c_path
                        stem = 'Poplar' if group['name']=='Populus simonii' else 'Mongolian_pine'
                        column = f'{stem}_{state}_d13C_permil'
                if column not in table:
                    raise ValueError(f'Missing column {column}: {source_file}')
                values = table[column].loc[table.index >= DISPLAY_START].copy()
                if metric == 'Ring width' and (values.dropna() < 0).any():
                    raise ValueError('Negative ring width')
                series[(group['name'], state, metric)] = values
    return series
def make_figure(series):
    plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': FONT_SIZE,
                         'axes.labelsize': LABEL_SIZE, 'xtick.labelsize': TICK_SIZE,
                         'ytick.labelsize': TICK_SIZE, 'axes.spines.top': False,
                         'axes.spines.right': False, 'axes.linewidth': 0.8,
                         'axes.unicode_minus': False})
    fig, axes = plt.subplots(len(SPECIES), len(METRICS), figsize=FIGURE_SIZE, sharex=True)
    fig.subplots_adjust(left=LEFT_MARGIN, right=RIGHT_MARGIN, bottom=BOTTOM_MARGIN,
                        top=TOP_MARGIN, wspace=COLUMN_SPACING, hspace=ROW_SPACING)
    years = np.arange(DISPLAY_START - 1, max(int(s.index.max()) for s in series.values()) + 1)
    for row, group in enumerate(SPECIES):
        handles = []
        for state, color in zip(group['states'], group['colors']):
            handles.append(Line2D([], [], color=color, lw=2.2, label=state))
            for col, metric in enumerate(METRICS):
                values = series[(group['name'], state, metric)].reindex(years)
                axes[row, col].plot(years, values, color=color, lw=LINE_WIDTH, solid_capstyle='round')
        axes[row, 0].legend(handles=handles, loc=group['legend_location'], frameon=False,
                            fontsize=LEGEND_SIZE, handlelength=1.3, handletextpad=0.35)
        for col, metric in enumerate(METRICS):
            ax = axes[row, col]
            suffix = group['name'] + ' (' + group['source'] + ')' if col == 0 else ''
            ax.text(0, 1.02, f'({chr(97 + row * len(METRICS) + col)})' + (' ' + suffix if suffix else ''),
                    transform=ax.transAxes, fontsize=LABEL_SIZE, va='bottom')
            ax.set_xlim(DISPLAY_START - 1, int(years[-1]) + 1)
            ax.set_xticks(np.arange((DISPLAY_START // MAJOR_YEAR_STEP) * MAJOR_YEAR_STEP,
                                   int(years[-1]) + 1, MAJOR_YEAR_STEP))
            ax.xaxis.set_minor_locator(MultipleLocator(5))
            ax.tick_params(axis='both', which='major', direction='out', length=4,
                           top=False, right=False)
            ax.tick_params(axis='x', which='minor', direction='out', length=2.5)
            ax.spines['left'].set_color('#777777'); ax.spines['bottom'].set_color('#777777')
            ax.yaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=4))
            ax.tick_params(axis='x', labelbottom=row == len(SPECIES) - 1)
            if row == len(SPECIES) - 1:
                ax.set_xlabel('Year')
            values = np.concatenate([series[(group['name'], state, metric)].dropna().to_numpy() for state in group['states']])
            custom = group['y_limits'][col]
            if custom is not None:
                ax.set_ylim(*custom)
            elif metric in ('Oxygen', 'Carbon'):
                margin = max(float(values.max() - values.min()), 0.1) * 0.07
                ax.set_ylim(float(values.min() - margin), float(values.max() + margin))
            else:
                ax.set_ylim(0, float(values.max()) * 1.07)
            ax.set_ylabel({'Oxygen':'$δ^{18}$O (‰)', 'Carbon':'$δ^{13}$C (‰)', 'Ring width':'Ring width (mm)'}[metric])
    return fig
def main():
    parser = argparse.ArgumentParser(description='Compare oxygen isotopes, atmospheric-corrected carbon isotopes and ring-width records from local CSV and RWL files.')
    parser.add_argument('--data-dir', type=Path, default=DATA_DIR)
    parser.add_argument('--literature-csv', type=Path)
    parser.add_argument('--output-dir', type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    series = load(args.data_dir, args.literature_csv)
    fig = make_figure(series)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / 'Fig. S5.png'
    with tempfile.NamedTemporaryFile(suffix='.png', prefix='.figS5-', dir=args.output_dir, delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        save_figure(fig, temp_path, dpi=OUTPUT_DPI, facecolor='white')
        os.replace(temp_path, path)
    finally:
        plt.close(fig)
        if temp_path.exists(): temp_path.unlink()
    print(f'Saved: {path}', flush=True)
if __name__ == '__main__':
    main()
