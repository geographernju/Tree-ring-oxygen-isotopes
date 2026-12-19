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
DATA_ROOT = Path('D:/data')
RESULT_ROOT = Path('D:/result')
MAP_ROOT = DATA_ROOT / 'Map'
import argparse
import sys
sys.dont_write_bytecode = True
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from scipy.stats import pearsonr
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
SPECIES = {'Picea crassifolia': ('MNOP', 'IJKL'), 'Pinus tabuliformis': ('CDGH', 'ABEF')}
INPUTS = {'C': ('C/3. Helan_d13C_Suess.csv', '$δ^{13}C$')}
def read(path):
    d = pd.read_csv(path, float_precision='round_trip')
    years = pd.to_numeric(d.Year, errors='raise')
    assert years.notna().all() and (years == np.floor(years)).all()
    assert not years.duplicated().any()
    d['Year'] = years.astype(int)
    d = d.set_index('Year').sort_index().apply(pd.to_numeric, errors='raise')
    assert not np.isinf(d.to_numpy()).any()
    return d
def load(folder):
    data = {iso: read(folder / filename) for iso, (filename, _) in INPUTS.items()}
    assert all(set('ABCDEFGHIJKLMNOP').issubset(d.columns) for d in data.values())
    years = np.arange(1960, max(int(d.index.max()) for d in data.values()) + 1)
    return {iso: d.reindex(years) for iso, d in data.items()}
import matplotlib.patheffects as pe
from matplotlib.gridspec import GridSpec
COLORS = {'Living': '#197d72', 'Dead': '#c45e28'}
def summarize(data):
    means = {}
    counts = {}
    for iso, frame in data.items():
        means[iso] = pd.DataFrame(index=frame.index)
        counts[iso] = pd.DataFrame(index=frame.index)
        for species, groups in SPECIES.items():
            for state, ids in zip(['Living', 'Dead'], groups):
                key = species + ' / ' + state
                means[iso][key] = frame[list(ids)].mean(axis=1)
                counts[iso][key] = frame[list(ids)].count(axis=1)
                assert counts[iso][key].between(0, 4).all()
                assert means[iso][key].isna().equals(counts[iso][key].eq(0))
    return (means, counts)
def set_style():
    plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 18.8, 'mathtext.fontset': 'custom', 'axes.labelsize': 21.2, 'axes.linewidth': 0.9, 'axes.edgecolor': '#444444', 'xtick.labelsize': 17.5, 'ytick.labelsize': 17.5, 'xtick.major.size': 3.5, 'ytick.major.size': 3.5, 'xtick.major.width': 0.7, 'ytick.major.width': 0.7, 'text.color': '#222222', 'axes.labelcolor': '#222222', 'xtick.color': '#444444', 'ytick.color': '#444444', 'lines.solid_capstyle': 'round', 'savefig.facecolor': 'white'})
def style_axis(ax):
    ax.spines[['top', 'right']].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis='y', color='#edf0f2', linewidth=0.5)
    ax.tick_params(pad=5)
def signal_metrics(window):
    window = window.dropna(how='all')
    if len(window) < 10:
        return np.nan, np.nan
    window = window.loc[:, window.notna().sum() >= 3]
    if window.shape[1] < 2:
        return np.nan, np.nan
    n = float(window.notna().sum(axis=1).mean())
    corr = window.corr(min_periods=3).to_numpy()
    pairs = corr[np.triu_indices(len(corr), 1)]
    pairs = pairs[np.isfinite(pairs)]
    if len(pairs) == 0 or n < 2:
        return np.nan, np.nan
    rbar = float(pairs.mean())
    eps = n * rbar / (n * rbar + 1 - rbar) if rbar > 0 else np.nan
    assert not np.isfinite(eps) or 0 < eps <= 1 + 1e-12
    return eps, rbar
def diagnostics(frame, annual):
    eps = pd.DataFrame(index=frame.index)
    rbar = pd.DataFrame(index=frame.index)
    for species, groups in SPECIES.items():
        for ids, state in zip(groups, ['Living', 'Dead']):
            key = species + ' / ' + state
            metrics = [signal_metrics(frame[list(ids)].loc[y - 15:y + 15]) for y in frame.index]
            eps[key], rbar[key] = np.array(metrics).T
    paired = annual.where(annual.notna().all(axis=1), axis=0)
    sd = paired.rolling(21, center=True, min_periods=18).std(ddof=1)
    sd.iloc[:10] = np.nan
    sd.iloc[-10:] = np.nan
    return eps, rbar, sd
PAIR_PERIOD = (1961, 2021)
def pair_annotation(annual, species):
    start, end = PAIR_PERIOD
    columns = [species + ' / ' + status for status in ('Living', 'Dead')]
    pairs = annual.loc[start:end, columns].dropna()
    if len(pairs) < 3 or (pairs.nunique() < 2).any():
        raise ValueError(f'Insufficient paired variation for {species} in {start}–{end}')
    r, p = pearsonr(pairs.iloc[:, 0], pairs.iloc[:, 1], alternative='two-sided')
    p_text = '$p < 0.001$' if p < 0.001 else f'$p = {p:.3f}$'
    return f'$r = {r:.2f}$, {p_text}'
def make_figure(frame, annual, eps, rbar, sd=None):
    annual = annual.copy()
    annual.loc[annual.index < 1961, :] = np.nan
    eps = eps.copy()
    eps.loc[eps.index < 1961, :] = np.nan
    rbar = rbar.copy()
    rbar.loc[rbar.index < 1961, :] = np.nan
    set_style()
    plt.rcParams.update({'font.size': 17, 'axes.labelsize': 20,
                         'xtick.labelsize': 18, 'ytick.labelsize': 18})
    fig = plt.figure(figsize=(14, 11.2))
    fig.subplots_adjust(left=0.095, right=0.975, bottom=0.085, top=0.94)
    outer = fig.add_gridspec(2, 2, height_ratios=[1.93, 1], hspace=0.32, wspace=0.20)
    upper = [outer[0, col].subgridspec(2, 1, height_ratios=[1.65, 0.40], hspace=0.065)
             for col in range(2)]
    axes = np.empty((3, 2), dtype=object)
    for col in range(2):
        axes[0, col] = fig.add_subplot(upper[col][0])
    for col in range(2):
        axes[1, col] = fig.add_subplot(upper[col][1], sharex=axes[0, col])
    for col in range(2):
        axes[2, col] = fig.add_subplot(outer[1, col], sharex=axes[0, col])
    finite = annual.to_numpy()[np.isfinite(annual.to_numpy())]
    low, high = float(finite.min()), float(finite.max())
    span = max(high-low, 0.01)
    for col, (species, groups) in enumerate(SPECIES.items()):
        ax = axes[0, col]
        panel_handles = []
        for ids, state in zip(groups, ['Living', 'Dead']):
            key = species + ' / ' + state
            color = COLOR_BY_PAIR[species, state]
            panel_handles.append(Line2D([], [], color=color, ls='-', lw=2.3,
                                        label=legend_label(species, state)))
            ax.plot(frame.index, annual[key], color=color, ls='-', lw=2.1)
            depth = frame[list(ids)].count(axis=1).astype(float).where(frame.index >= 1961)
            depth = depth.loc[depth.index >= 1961]
            axes[1, col].step(depth.index, depth, where='mid',
                              color=color, ls='-', lw=1.6)
            for metric_ax, table in [(axes[2, 0], eps), (axes[2, 1], rbar)]:
                metric_ax.plot(table.index, table[key], color=color, ls='-', lw=2.1)
        ax.legend(handles=panel_handles, loc='upper left', frameon=False, fontsize=16,
                  handlelength=1.5, handletextpad=0.5, borderaxespad=0.15)
        ax.text(0.975, 0.03, pair_annotation(annual, species),
                transform=ax.transAxes, ha='right', va='bottom', fontsize=17)
        ax.set_ylim(low-0.04*span, high+0.085*span)
        ax.set_ylabel(r'$\delta^{13}C$ (‰)', labelpad=10)
        if col == 1:
            ax.tick_params(axis='y', left=True, labelleft=True)
            ax.spines['left'].set_visible(True)
        axes[1, col].set_ylim(-0.1, 4.3)
        axes[1, col].set_yticks([0, 2, 4])
        axes[1, col].tick_params(axis='y', labelsize=18)
        axes[1, col].set_ylabel('Trees (n)', fontsize=20, labelpad=10)
        ax.text(0.015, 1.015, f'({chr(97+col)})', transform=ax.transAxes,
                fontsize=20, ha='left', va='bottom')
    axes[2, 0].set_ylabel('EPS', labelpad=10)
    eps_low = max(0, np.floor((np.nanmin(eps.to_numpy())-0.05)*10)/10)
    axes[2, 0].set_ylim(eps_low, 1.01)
    axes[2, 0].set_yticks(np.arange(eps_low, 1.001, 0.1))
    axes[2, 1].set_ylabel('Rbar', labelpad=10)
    r_low = max(-1, np.floor((np.nanmin(rbar.to_numpy())-0.05)*10)/10)
    r_high = min(1, np.ceil((np.nanmax(rbar.to_numpy())+0.05)*10)/10)
    axes[2, 1].set_ylim(r_low, r_high)
    axes[2, 1].set_yticks(np.arange(r_low, r_high+0.001, 0.1))
    for col in range(2):
        axes[2, col].text(0.015, 1.015, f'({chr(99+col)})', transform=axes[2, col].transAxes,
                         fontsize=20, ha='left', va='bottom')
    for row in range(3):
        for col in range(2):
            ax = axes[row, col]
            style_axis(ax); ax.grid(False)
            ax.set_xlim(1960, int(frame.index.max())+1)
            ax.set_xticks(np.arange(1960, int(frame.index.max())+1, 10))
            if row < 2:
                ax.tick_params(axis='x', bottom=True, labelbottom=(row == 1))
                ax.spines['bottom'].set_visible(True)
    fig.align_ylabels(axes[:, 0])
    fig.align_ylabels(axes[:, 1])
    for col in range(2):
        axes[1, col].set_xlabel('Year', fontsize=20)
        axes[2, col].set_xlabel('Year', fontsize=20)
    return fig
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=DATA_ROOT)
    parser.add_argument('--output-dir', type=Path, default=RESULT_ROOT)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    data = load(args.data_dir)
    means, _ = summarize(data)
    eps, rbar, sd = diagnostics(data['C'], means['C'])
    fig = make_figure(data['C'], means['C'], eps, rbar, sd)
    path = args.output_dir / (Path(__file__).stem + '.png')
    save_figure(fig, path, dpi=600, facecolor='white')
    plt.close(fig)
    print('Saved:', path, '; annual Suess-corrected carbon, EPS and rbar; 4 panels')
if __name__ == '__main__':
    main()

