import argparse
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
    return COLORS,
COHORT_COLORS, = _standalone_cohort_style()
del _standalone_cohort_style
DATA_ROOT = Path('D:/data')
RESULT_ROOT = Path('D:/result')
MAP_ROOT = DATA_ROOT / 'Map'
import sys
sys.dont_write_bytecode = True
import re
import numpy as np
import pandas as pd
from scipy.stats import pearsonr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
SPECIES = ['Picea crassifolia', 'Pinus tabuliformis']
GROUPS = [s + ' ' + state for s in SPECIES for state in ['live', 'dead']]
DISPLAY_GROUPS = GROUPS + ['All']
DISPLAY_COLORS = list(COHORT_COLORS) + ['#333333']
FACTORS = []
ALL_FACTORS = []
ALPHA = 0.05
DISPLAY_FACTORS = ('T2M', 'STL1', 'VPD', 'TP', 'SWVL1', 'RH', 'SPEI1', 'SPEI3', 'SPEI6', 'SPEI12', 'scPDSI')
SYMBOLS = {'O': r'$\delta^{18}O$', 'C': r'$\delta^{13}C$'}
LIVE, DEAD = ('#258476', '#c26b37')
FONT_SCALE = 1.38
SELECTED_WINDOW = None
def windows(iso):
    assert SELECTED_WINDOW is not None
    return {f: SELECTED_WINDOW for f in ALL_FACTORS}
def select_common_window(climate, isotopes):
    global FACTORS, ALL_FACTORS
    years = np.arange(1960, min([int(climate.index.max())] + [int(d.index.max()) for d in isotopes.values()]) + 1)
    c = climate.reindex(years)
    discovered = list(dict.fromkeys((m.group(1) for col in c.columns if (m := re.fullmatch('(.+)_M[0-9]{2}', col)))))
    discovered = [f for f in discovered if all((f'{f}_M{m:02}' in c for m in range(4, 10)))]
    changes = pd.DataFrame({f: c[[f'{f}_M{m:02}' for m in range(4, 10)]].mean(axis=1, skipna=False) for f in discovered}, index=years).diff()
    outcomes = {iso: d.reindex(years)[GROUPS].diff() for iso, d in isotopes.items()}
    eligible = np.logical_and.reduce([d.notna().all(axis=1).to_numpy() for d in [changes] + list(outcomes.values())])
    assert eligible.sum() >= 30
    scores = {}
    directions = {}
    for f in discovered:
        correlations = [float(pearsonr(changes.loc[eligible, f], y.loc[eligible, g]).statistic) for y in outcomes.values() for g in GROUPS]
        scores[f] = float(np.mean(np.abs(correlations)))
        directions[f] = float(np.mean(correlations))
    ALL_FACTORS = sorted(discovered, key=lambda f: (-scores[f], f))
    predictor_corr = changes.loc[eligible].corr()
    FACTORS = []
    for f in ALL_FACTORS:
        if f.startswith('STL') and any((g.startswith('STL') for g in FACTORS)):
            continue
        if any((abs(predictor_corr.at[f, g]) >= 0.9 for g in FACTORS)):
            continue
        FACTORS.append(f)
        if len(FACTORS) == 6:
            break
    assert len(FACTORS) == 6
    if 'RH' not in FACTORS:
        FACTORS.append('RH')
    display_order = ['STL1', 'T2M', 'VPD', 'RH', 'SPEI3', 'SPEI12', 'scPDSI']
    priority = {f: i for i, f in enumerate(display_order)}
    FACTORS.sort(key=lambda f: (directions[f] < 0, priority.get(f, 99), -scores[f], f))
    if 'TP' not in FACTORS:
        FACTORS.append('TP')
    print('Apr-Sep screening; analysis starts in 1960. Ranked mean |r|:', [(f, round(scores[f], 6)) for f in ALL_FACTORS], flush=True)
    print('Selected representative factors:', FACTORS, flush=True)
    return ((4, 9), scores, pd.Index(years[eligible]))
def label(iso, factor):
    a, b = windows(iso)[factor]
    months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    return f'{factor} ({months[a - 1]}–{months[b - 1]})'
def read_years(path):
    d = pd.read_csv(path, float_precision='round_trip')
    d.columns = d.columns.str.strip()
    d = d.rename(columns={d.columns[0]: 'Year'})
    yy = pd.to_numeric(d.Year, errors='raise')
    assert yy.notna().all() and (yy == np.floor(yy)).all() and (not yy.duplicated().any()), path
    d['Year'] = yy.astype(int)
    d = d.set_index('Year').sort_index().apply(pd.to_numeric, errors='raise')
    assert not np.isinf(d.to_numpy()).any(), path
    return d
def ols(x, y):
    xc = x - x.mean()
    yc = y - y.mean(axis=0)
    beta = (xc[:, None] * yc).sum(axis=0) / (xc * xc).sum()
    intercept = y.mean(axis=0) - x.mean() * beta
    return (beta, intercept)
def bootstrap_slopes(xfull, yfull, indices):
    xb = xfull[indices]
    yb = yfull[indices]
    valid = np.isfinite(xb) & np.isfinite(yb).all(axis=2)
    n = valid.sum(axis=1)
    xx = np.where(valid, xb, 0.0)
    yy = np.where(valid[:, :, None], yb, 0.0)
    sx = xx.sum(axis=1)
    sy = yy.sum(axis=1)
    sxx = (xx * xx).sum(axis=1) - sx * sx / n
    sxy = (xx[:, :, None] * yy).sum(axis=1) - sx[:, None] * sy / n[:, None]
    assert (n >= 20).all() and (sxx > 0).all()
    return sxy / sxx[:, None]
def analyze(args):
    global SELECTED_WINDOW
    climate = read_years(args.source_dir / '3. Helan_climate.csv')
    tp_months = [f'TP_M{month:02}' for month in range(4, 10)]
    if not set(tp_months).issubset(climate.columns):
        precipitation = {f'PRE_M{month:02}': f'TP_M{month:02}' for month in range(1, 13)}
        if not all(f'PRE_M{month:02}' in climate for month in range(4, 10)):
            raise ValueError('April–September precipitation requires complete TP or PRE monthly columns.')
        climate = climate.drop(columns=[column for column in precipitation.values() if column in climate])
        climate = climate.rename(columns=precipitation)
    else:
        climate = climate.drop(columns=[column for column in climate if re.fullmatch(r'PRE_M[0-9]{2}', column)])
    paths = {'O': args.source_dir / 'O/2. Helan_d18O_means.csv',
             'C': args.source_dir / 'C/4. Helan_d13C_Suess_means.csv'}
    isotopes = {iso: read_years(path) for iso, path in paths.items()}
    result = {}
    for iso, path in paths.items():
        isotope = isotopes[iso]
        # Preserve the original oxygen sample even if carbon has different gaps.
        SELECTED_WINDOW, _, eligible_years = select_common_window(climate, {iso: isotope})
        print(iso, 'eligible years:', eligible_years.tolist())
        assert set(DISPLAY_GROUPS).issubset(isotope.columns)
        years = np.arange(1960, min(int(climate.index.max()), int(isotope.index.max())) + 1)
        c = climate.reindex(years)
        seasonal = pd.DataFrame({f: c[[f'{f}_M{m:02}' for m in range(a, b + 1)]].mean(axis=1, skipna=False) for f, (a, b) in windows(iso).items()}, index=years)
        dx = seasonal.diff()
        all_dx = dx.copy()
        all_dy = isotope.reindex(years)['All'].diff()
        dy = isotope.reindex(years)[GROUPS].diff()
        eligible = pd.Series(np.isin(years, eligible_years), index=years)
        assert dx.loc[eligible].notna().all().all() and dy.loc[eligible].notna().all().all()
        selected = years[eligible]
        assert len(selected) >= 30
        first, last = (int(selected.min()), int(selected.max()))
        dx = dx.loc[first:last].where(eligible, axis=0)
        dy = dy.loc[first:last].where(eligible, axis=0)
        assert args.block_length >= 1 and args.block_length < len(dx)
        rng = np.random.default_rng(20261201)
        nblocks = int(np.ceil(len(dx) / args.block_length))
        starts = rng.integers(0, len(dx), size=(args.resamples, nblocks))
        indices = ((starts[:, :, None] + np.arange(args.block_length)) % len(dx)).reshape(args.resamples, -1)[:, :len(dx)]
        iso_result = {}
        for factor in ALL_FACTORS:
            raw = dx[factor].dropna()
            mean, scale = (float(raw.mean()), float(raw.std(ddof=1)))
            assert scale > 0
            xx = (dx[factor] - mean) / scale
            data = pd.concat([xx.rename('climate'), dy], axis=1).dropna()
            x = data.climate.to_numpy()
            y = data[GROUPS].to_numpy()
            beta, intercept = ols(x, y)
            tests = [pearsonr(x, series, alternative='two-sided') for series in y.T]
            rr = np.array([test.statistic for test in tests])
            pp = np.array([test.pvalue for test in tests])
            for g in range(4):
                np.testing.assert_allclose(np.polyfit(x, y[:, g], 1), [beta[g], intercept[g]], rtol=1e-10, atol=1e-10)
                np.testing.assert_allclose(np.corrcoef(x, y[:, g])[0, 1], rr[g], atol=1e-12)
            contrast = np.array([[-1, 1, 0, 0], [0, 0, -1, 1], [1, 0, -1, 0], [0, 1, 0, -1]])
            point = contrast @ beta
            np.testing.assert_allclose(ols(x, y @ contrast.T)[0], point, atol=1e-10)
            ci = None
            if factor in FACTORS or factor in DISPLAY_FACTORS:
                boot = bootstrap_slopes(xx.to_numpy(), dy.to_numpy(), indices)
                ci = np.quantile(boot @ contrast.T, [0.025, 0.975], axis=0).T
            all_pair = pd.concat([all_dx[factor].rename('climate'), all_dy.rename('All')], axis=1).loc[first:last].dropna()
            assert len(all_pair) >= 30
            all_corr = pearsonr(all_pair.climate, all_pair.All, alternative='two-sided')
            all_result = {'r':float(all_corr.statistic), 'p':float(all_corr.pvalue),
                          'n':len(all_pair), 'years':all_pair.index.to_numpy()}
            iso_result[factor] = {'x': x, 'y': y, 'years': data.index.to_numpy(), 'beta': beta, 'intercept': intercept, 'r': rr, 'p': pp, 'n': len(data), 'contrasts': point, 'ci': ci, 'scale': scale, 'all':all_result}
            print(iso, label(iso, factor), 'n=', len(data), 'r=', np.round(rr, 3), 'slopes=', np.round(beta, 3), 'contrasts=', np.round(point, 3), 'CI=', None if ci is None else np.round(ci, 3), flush=True)
        result[iso] = iso_result
    return result
def clean(ax):
    ax.spines[['top', 'right']].set_visible(False)
    ax.tick_params(direction='out')
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir', type=Path, default=Path('D:/data'))
    parser.add_argument('--output-dir', type=Path, default=RESULT_ROOT)
    parser.add_argument('--block-length', type=int, default=5)
    parser.add_argument('--resamples', type=int, default=5000)
    args = parser.parse_args()
    assert args.resamples >= 1000
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 15.5, 'mathtext.fontset': 'custom'})
    results = analyze(args)
    fig = make_figure(results, args)
    fig.canvas.draw()
    for text_artist in fig.findobj(match=matplotlib.text.Text):
        text_artist.set_fontsize(text_artist.get_fontsize() * FONT_SCALE)
    path = args.output_dir / (Path(__file__).stem + '.png')
    save_figure(fig, path, dpi=300, facecolor='white')
    plt.close(fig)
    print('Saved:', path)
FULL_SCREEN = False
def make_figure(results, args):
    factors = ALL_FACTORS if FULL_SCREEN else DISPLAY_FACTORS
    fig, axes = plt.subplots(1, 2, figsize=(21.2, 13.5 if FULL_SCREEN else 11.65), squeeze=False)
    axes = axes.ravel()
    fig.subplots_adjust(left=0.086, right=0.903, bottom=0.12 if FULL_SCREEN else 0.195, top=0.945 if FULL_SCREEN else 0.902, wspace=0.045)
    size = 14 if FULL_SCREEN else 21
    for panel, (ax, (iso, d)) in enumerate(zip(axes, results.items())):
        ax.text(0, 1, f'({chr(97+panel)}) {SYMBOLS[iso]}', transform=ax.transAxes, fontsize=18)
        values = np.array([np.append(d[f]['r'], d[f]['all']['r']) for f in factors])
        pvalues = np.array([np.append(d[f]['p'], d[f]['all']['p']) for f in factors])
        im = ax.imshow(values, cmap='RdBu_r', vmin=-1, vmax=1, aspect='auto')
        for i in range(len(factors)):
            for j in range(len(DISPLAY_GROUPS)):
                color = '.1'
                label = ax.text(j, i, f'{values[i, j]:+.2f}', ha='center', va='center',
                                fontsize=size, color=color)
                if pvalues[i, j] < ALPHA:
                    ax.annotate('*', xy=(1.025, 0.99), xycoords=label, ha='left',
                                va='top', fontsize=0.84 * size, color=color)
        ax.set_xticks(range(len(DISPLAY_GROUPS)), ['$\\it{Picea}$\n$\\it{crassifolia}$\nLiving', '$\\it{Picea}$\n$\\it{crassifolia}$\nDead', '$\\it{Pinus}$\n$\\it{tabuliformis}$\nLiving', '$\\it{Pinus}$\n$\\it{tabuliformis}$\nDead', 'ALL'], fontsize=17)
        for tick, color in zip(ax.get_xticklabels(), DISPLAY_COLORS):
            tick.set_color(color)
        ax.set_yticks(range(len(factors)), factors if panel == 0 else [''] * len(factors), fontsize=17)
        ax.axvline(1.5, color='white', lw=2)
        ax.axvline(3.5, color='white', lw=2)
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
    cax = fig.add_axes([0.922, axes[0].get_position().y0, 0.011, axes[0].get_position().height])
    fig.colorbar(im, cax=cax, ticks=[-1, -.5, 0, .5, 1])
    cax.set_title('r', fontsize=18, pad=8)
    return fig
if __name__ == '__main__':
    main()
