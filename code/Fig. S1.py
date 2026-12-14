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
import argparse
import re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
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
    return COLOR_BY_PAIR, SHORT_LABELS, legend_label
COLOR_BY_PAIR, SHORT_LABELS, legend_label = _standalone_cohort_style()
del _standalone_cohort_style
DATA_ROOT = Path('D:/data')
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
RWL_NAME = '04. Helan_tree_ring_width.rwl'
INVENTORY = Path('03. Helan_tree_and_core_inventory.csv')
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
def calculate_bai(trees, groups):
    bai = pd.DataFrame(np.nan, index=trees.index, columns=trees.columns)
    for sample in trees:
        observed = trees[sample].dropna()
        if observed.empty:
            continue
        expected = np.arange(int(observed.index.min()), int(observed.index.max()) + 1)
        if not np.array_equal(observed.index.to_numpy(), expected):
            raise ValueError(f'Internal missing ring widths prevent radius accumulation: {sample}')
        if (observed < 0).any():
            raise ValueError(f'Negative ring width: {sample}')
        r = observed.cumsum()
        previous = r.shift(1, fill_value=0.0)
        bai.loc[observed.index, sample] = np.pi * (r.pow(2) - previous.pow(2)) / 100.0
    if not bai.notna().equals(trees.notna()):
        raise ValueError('BAI and width coverage differ')
    return group_means(bai, groups)
def make_figure(bai_means):
    shown = bai_means.loc[bai_means.index >= 1961]
    plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 17,
                         'axes.labelsize': 22, 'xtick.labelsize': 18, 'ytick.labelsize': 18,
                         'axes.spines.top': False, 'axes.spines.right': False})
    fig, axes = plt.subplots(1, 2, figsize=(14.8, 5.8), sharex=True, sharey=True)
    fig.subplots_adjust(left=0.085, right=0.98, bottom=0.18, top=0.865, wspace=0.12)
    for col, (ax, species) in enumerate(zip(axes, ("Picea crassifolia", "Pinus tabuliformis"))):
        for state in ('Living', 'Dead'):
            ax.plot(shown.index, shown[species + ' / ' + state],
                    color=COLOR_BY_PAIR[species, state], lw=1.9,
                    label=legend_label(species, state))
        ax.text(0, 1.02, f'({chr(97 + col)})', transform=ax.transAxes,
                fontsize=20, va='bottom')
        ax.legend(loc='lower right', bbox_to_anchor=(1, 1.035), ncol=2,
                  frameon=False, fontsize=16, handlelength=1.5, handletextpad=0.4,
                  borderaxespad=0, borderpad=0, columnspacing=0.95)
        ax.set_xlabel('Year')
        ax.set_xlim(1960, int(shown.index.max()) + 1)
        ax.set_xticks(np.arange(1960, int(shown.index.max()) + 1, 10))
        ax.tick_params(direction='out', length=4, top=False, right=False)
        ax.spines['left'].set_color('#777777')
        ax.spines['bottom'].set_color('#777777')
    axes[0].set_ylim(0, np.ceil(shown.max().max() * 1.04))
    axes[0].set_ylabel(r'BAI (cm$^{2}$ yr$^{-1}$)')
    return fig
def main():
    parser=argparse.ArgumentParser(description='Estimated BAI for 16 trees, using the full ring-width records to accumulate radii.')
    parser.add_argument('--rwl', type=Path)
    parser.add_argument('--data-dir', type=Path, default=DATA_ROOT,
                        help='Directory containing the numbered study data files')
    parser.add_argument('--inventory', type=Path)
    parser.add_argument('--output-dir', type=Path, default=Path('D:/result'))
    args = parser.parse_args()
    folder = args.data_dir
    rwl = args.rwl or folder / RWL_NAME
    inventory = args.inventory or folder / INVENTORY
    trees, groups = tree_widths(rwl, inventory)
    bai_means = calculate_bai(trees, groups)
    fig=make_figure(bai_means)
    args.output_dir.mkdir(parents=True,exist_ok=True)
    path=args.output_dir/(Path(__file__).stem+'.png')
    save_figure(fig, path,dpi=400,facecolor='white');plt.close(fig)
    print('Saved:',path)
if __name__=='__main__':
    main()
