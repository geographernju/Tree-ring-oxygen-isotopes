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
from scipy.stats import linregress, pearsonr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
BASE = Path(__file__).resolve().parent
PRIMARY = [f'O{i}' for i in range(1, 17)]
SPECIES = ['Picea crassifolia', 'Pinus tabuliformis']
RAW_GROUPS = [s + ' ' + status for s in SPECIES for status in ['live', 'dead']]
GROUPS = ['Helan composite']
LABELS = ['Helan composite']
COLORS = ['#287b83']
HELON, HELAT = (105.912572, 38.735911)
def configure():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-dir', type=Path, default=DATA_ROOT)
    p.add_argument('--output-dir', type=Path, default=RESULT_ROOT)
    p.add_argument('--diagnostics', action='store_true')
    args = p.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 23.8, 'axes.labelsize': 27.5, 'xtick.labelsize': 21.2, 'ytick.labelsize': 21.2, 'mathtext.fontset': 'custom', 'axes.unicode_minus': False, 'savefig.dpi': 400})
    return args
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
def diagnostics(folder, r):
    network_diagnostics(folder, r)
def clean(ax):
    ax.spines[['top', 'right']].set_visible(False)
    ax.tick_params(direction='out')
def draw(args, r):
    import cartopy.crs as ccrs
    import cartopy.io.shapereader as shp
    from matplotlib.ticker import FixedLocator
    fig = plt.figure(figsize=(20, 8.6))
    ax = fig.add_axes([0.045, 0.15, 0.466, 0.69], projection=ccrs.PlateCarree())
    ax.set_extent([96, 118, 32, 46])
    for filename, color, width in [('ne_110m_admin_0_boundary_lines_land.shp', '.35', 0.7), ('china_province_boundaries.shp', '.5', 0.45)]:
        ax.add_geometries(shp.Reader(args.data_dir / 'Map' / filename).geometries(), ccrs.PlateCarree(), facecolor='none', edgecolor=color, linewidth=width, zorder=1)
    set_geographic_ticks(ax, [96, 100, 104, 108, 112, 116], [32, 36, 40, 44], fontsize=20)
    pos = r['positions']
    palette = {g['id']: g['color'] for g in r['regional_groups']}
    palette['Unassigned'] = '#b8b8b8'
    for label in pos.index:
        row = pos.loc[label]
        marker = ax.scatter(row.Longitude, row.Latitude, c=palette[r['membership'][label]], s=110, edgecolors='.25', linewidths=0.6, transform=ccrs.PlateCarree(), zorder=3)
        if label == 'Helan':
            marker.set_gid('helan-group-member')
    handles = [Line2D([], [], marker='o', ls='none', mfc=g['color'], mec='.25', ms=8, label=g['id'] + ': ' + ', '.join(g['members'])) for g in r['regional_groups']]
    handles.append(Line2D([], [], marker='o', ls='none', mfc=palette['Unassigned'], mec='.25', ms=8, label='Unassigned'))
    ax.legend(handles=handles, loc='upper left', frameon=True, fontsize=20.0)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    from matplotlib.transforms import Bbox
    trans = ccrs.PlateCarree()._as_mpl_transform(ax)
    centers = trans.transform(pos[['Longitude', 'Latitude']].to_numpy())
    occupied = [Bbox.from_bounds(x - 8, y - 8, 16, 16) for x, y in centers]
    occupied.append(ax.get_legend().get_window_extent(renderer).expanded(1.02, 1.04))
    hx, hy = trans.transform([[HELON, HELAT]])[0]
    occupied.append(Bbox.from_bounds(hx - 12, hy - 12, 24, 24))
    offsets = [(6, 9), (6, -12), (-6, 9), (-6, -12), (20, 18), (-20, 18), (22, -20), (-22, -20), (0, 28), (0, -28)]
    for row in pos.itertuples():
        choices = []
        for dx, dy in offsets:
            text = ax.annotate(row.Index, (row.Longitude, row.Latitude), xycoords=trans, xytext=(dx, dy), textcoords='offset points', ha='left' if dx >= 0 else 'right', va='center', fontsize=20.0)
            box = text.get_window_extent(renderer).expanded(1.1, 1.15)
            outside = not (ax.bbox.x0 <= box.x0 and box.x1 <= ax.bbox.x1 and (ax.bbox.y0 <= box.y0) and (box.y1 <= ax.bbox.y1))
            score = 10000 * (sum((box.overlaps(b) for b in occupied)) + int(outside)) + dx * dx + dy * dy
            choices.append((score, dx, dy, box))
            text.remove()
        _, dx, dy, box = min(choices, key=lambda v: v[0])
        occupied.append(box)
        ax.annotate(row.Index, (row.Longitude, row.Latitude), xycoords=trans, xytext=(dx, dy), textcoords='offset points', ha='left' if dx >= 0 else 'right', va='center', fontsize=20.0, color='black', zorder=7, bbox=dict(facecolor='white', edgecolor='none', alpha=0.7, pad=0.2), arrowprops=dict(arrowstyle='-', color='.45', lw=0.5, shrinkA=2, shrinkB=4))
    ax.text(0, 1.035, '(a) Correlation groups', transform=ax.transAxes, fontsize=31.2)
    other = fig.add_axes([0.59, 0.15, 0.2967, 0.69])
    order = [label for g in r['regional_groups'] for label in g['members']] + r['membership'][r['membership'].eq('Unassigned')].index.tolist()
    corr = r['pair_r'].loc[order, order].to_numpy()
    artist = other.imshow(corr, cmap='RdBu_r', vmin=-1, vmax=1, aspect='equal')
    labels = order
    other.set_xticks(range(len(labels)), labels, rotation=90, ha='center', va='top', rotation_mode='default', fontsize=20.0)
    other.tick_params(axis='x', pad=7)
    other.set_yticks(range(len(labels)), labels, fontsize=20.0)
    other.tick_params(length=0)
    from matplotlib.patches import Rectangle
    offset = 0
    for group in r['regional_groups']:
        n = len(group['members'])
        other.add_patch(Rectangle((offset - 0.5, offset - 0.5), n, n, fill=False, edgecolor=group['color'], lw=2.4, zorder=5))
        offset += n
    for tick, label in zip(other.get_xticklabels(), labels):
        tick.set_color(palette[r['membership'][label]])
    for tick, label in zip(other.get_yticklabels(), labels):
        tick.set_color(palette[r['membership'][label]])
    for i in range(len(labels)):
        for j in range(len(labels)):
            other.text(j, i, f'{corr[i, j]:.2f}', ha='center', va='center', fontsize=12, color='white' if abs(corr[i, j]) > 0.58 else '.18')
    other.set_xticks(np.arange(-0.5, len(labels), 1), minor=True)
    other.set_yticks(np.arange(-0.5, len(labels), 1), minor=True)
    other.set_xlim(-0.5, len(labels)-0.5)
    other.set_ylim(len(labels)-0.5, -0.5)
    other.grid(which='minor', color='white', lw=0.7)
    other.tick_params(which='minor', length=0)
    other.text(0, 1.035, '(b) Correlation (r)', transform=other.transAxes, fontsize=31.2)
    bar = fig.colorbar(artist, cax=fig.add_axes([0.91, 0.20, 0.012, 0.58]), ticks=[-1, -0.5, 0, 0.5, 1])
    bar.ax.set_title('r', fontsize=28.8, pad=10)
    save_figure(fig, args.output_dir / 'Fig. 4.png')
    plt.close(fig)
def main():
    args = configure()
    r = load(args.data_dir)
    draw(args, r)
    if args.diagnostics:
        diagnostics(args.data_dir, r)
if __name__ == '__main__':
    main()
