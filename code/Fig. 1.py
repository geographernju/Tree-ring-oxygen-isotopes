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
DATA_ROOT = Path('D:/data')
RESULT_ROOT = Path('D:/result')
MAP_ROOT = DATA_ROOT / 'Map'
import numpy as np
import pandas as pd
import xarray as xr
import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
import cartopy.crs as ccrs
ROOT = RESULT_ROOT
DATA = MAP_ROOT
LAND_COVER = DATA / 'land_cover.nc'
SITE_METADATA = DATA_ROOT / '08. regional_tree_ring_d18O_sites.csv'
MONSOON_BOUNDARY = Path('D:/data/Map/monsoon_boundary_smooth.shp')
EXTENT = [96.0, 118.0, 32.0, 46.0]
LATITUDE_TICKS = list(range(32, 47, 2))
LONGITUDE_TICKS = [96, 100, 104, 108, 112, 116, 118]
INSET_EXTENT = [60, 150, 0, 65]
STUDY_LON, STUDY_LAT = (105.912572, 38.735911)
COLORS = ['#9fc497', '#d0dc9d', '#e9d68c', '#dcc29f', '#80b8d5']
CLASSES = {'Forest': [50, 60, 61, 62, 70, 71, 72, 80, 81, 82, 90, 100, 160, 170], 'Grassland': [40, 110, 120, 121, 122, 130, 140, 180], 'Cropland': [10, 11, 12, 20, 30, 190], 'Desert': [150, 151, 152, 153, 200, 201, 202], 'Water': [210]}
O_COLOR = '#176ba0'
def inside(lon, lat):
    return EXTENT[0] <= lon <= EXTENT[1] and EXTENT[2] <= lat <= EXTENT[3]
def load_vector(layer):
    return gpd.read_file(DATA / 'map_layers.gpkg', layer=layer).to_crs('EPSG:4326')
def prepare_sites():
    sites = pd.read_csv(SITE_METADATA, usecols=['map_label', 'longitude', 'latitude'])
    sites = sites.rename(columns={'map_label': 'Label', 'longitude': 'Longitude', 'latitude': 'Latitude'})
    if sites.isna().any().any() or not sites.apply(lambda row: inside(row.Longitude, row.Latitude), axis=1).all():
        raise ValueError('Missing or out-of-range station coordinates')
    sites = sites.sort_values(['Longitude', 'Latitude']).reset_index(drop=True)
    if sites.Label.tolist() != [f'O{i}' for i in range(1, 17)]:
        raise ValueError('Expected O1–O16 ordered from west to east')
    return sites
def landcover(ax):
    with xr.open_dataset(LAND_COVER) as dataset:
        da = dataset.land_cover
        ax.pcolormesh(da.lon.values, da.lat.values, da.values, cmap=ListedColormap(COLORS), norm=BoundaryNorm(np.arange(-0.5, 5.5), 5), transform=ccrs.PlateCarree(), shading='auto', rasterized=True, zorder=0)
def label_sites(fig, ax, sites):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    trans = ccrs.PlateCarree()._as_mpl_transform(ax)
    centers = trans.transform(sites[['Longitude', 'Latitude']].to_numpy())
    study = trans.transform([[STUDY_LON, STUDY_LAT]])[0]
    marker_boxes = []
    from matplotlib.transforms import Bbox
    city_positions = np.array([(x, y) for _, x, y in CAPITALS if inside(x, y)])
    city_centers = trans.transform(city_positions)
    for x, y in np.vstack([centers, study, city_centers]):
        marker_boxes.append(Bbox.from_bounds(x - 9, y - 9, 18, 18))
    occupied = [t.get_window_extent(renderer).expanded(1.08, 1.12) for t in ax.texts]
    occupied.append(Bbox.from_bounds(ax.bbox.x0, ax.bbox.y1 - ax.bbox.height * 0.34, ax.bbox.width * 0.32, ax.bbox.height * 0.34))
    if ax.get_legend() is not None:
        occupied.append(ax.get_legend().get_window_extent(renderer))
    offsets = [(9, 8), (9, -12), (-9, 8), (-9, -12), (16, 19), (-16, 19), (19, -23), (-19, -23), (35, 7), (-35, 7), (4, 35), (4, -35), (45, 27), (-45, -27)]
    manual_offsets = {}
    for (_, row), (x, y) in zip(sites.iterrows(), centers):
        best = None
        candidates = [manual_offsets[row.Label]] if row.Label in manual_offsets else offsets
        for dx, dy in candidates:
            t = ax.annotate(row.Label, (row.Longitude, row.Latitude), xycoords=trans, xytext=(dx, dy), textcoords='offset points', ha='center' if dx == 0 else 'left' if dx > 0 else 'right', va='center', fontsize=14.0, color=O_COLOR, fontweight='bold', zorder=15, bbox=dict(facecolor='white', alpha=0.84, edgecolor='none', pad=0.7))
            box = t.get_window_extent(renderer).expanded(1.12, 1.18)
            overlap = sum((box.overlaps(b) for b in occupied + marker_boxes))
            outside = not (ax.bbox.x0 <= box.x0 and box.x1 <= ax.bbox.x1 and (ax.bbox.y0 <= box.y0) and (box.y1 <= ax.bbox.y1))
            score = (overlap + int(outside)) * 10000 + dx * dx + dy * dy
            if best is None or score < best[0]:
                best = (score, dx, dy, box)
            t.remove()
        _, dx, dy, box = best
        t = ax.annotate(row.Label, (row.Longitude, row.Latitude), xycoords=trans, xytext=(dx, dy), textcoords='offset points', ha='center' if dx == 0 else 'left' if dx > 0 else 'right', va='center', fontsize=14.0, color=O_COLOR, fontweight='bold', zorder=15, bbox=dict(facecolor='white', alpha=0.86, edgecolor='none', pad=0.7), arrowprops=dict(arrowstyle='-', color='.35', lw=0.55, shrinkA=2, shrinkB=5))
        occupied.append(box)
CAPITALS = [('Beijing', 116.4074, 39.9042), ('Tianjin', 117.2, 39.1333), ('Shijiazhuang', 114.5149, 38.0428), ('Taiyuan', 112.5492, 37.857), ('Hohhot', 111.7492, 40.8427), ('Shenyang', 123.4315, 41.8057), ('Changchun', 125.3235, 43.8171), ('Harbin', 126.6424, 45.7567), ('Shanghai', 121.4737, 31.2304), ('Nanjing', 118.7969, 32.0603), ('Hangzhou', 120.1551, 30.2741), ('Hefei', 117.2272, 31.8206), ('Fuzhou', 119.2965, 26.0745), ('Nanchang', 115.8582, 28.6829), ('Jinan', 117.1201, 36.6512), ('Zhengzhou', 113.6254, 34.7466), ('Wuhan', 114.3054, 30.5931), ('Changsha', 112.9388, 28.2282), ('Guangzhou', 113.2644, 23.1291), ('Nanning', 108.3669, 22.817), ('Haikou', 110.3312, 20.031), ('Chongqing', 106.5516, 29.563), ('Chengdu', 104.0665, 30.5728), ('Guiyang', 106.6302, 26.647), ('Kunming', 102.8329, 24.8801), ('Lhasa', 91.1322, 29.6604), ("Xi'an", 108.9398, 34.3416), ('Lanzhou', 103.8343, 36.0611), ('Xining', 101.7782, 36.6171), ('Yinchuan', 106.2309, 38.4872), ('Urumqi', 87.6168, 43.8256), ('Taipei', 121.5654, 25.033)]
STUDY_COLOR = '#67458c'
def precipitation_boundaries():
    rain = gpd.read_file(DATA / 'precipitation_boundaries.geojson').to_crs('EPSG:4326')
    if sorted(rain.level_mm.tolist()) != [200, 400, 600] or rain.geometry.apply(lambda value: value.is_ring).any():
        raise ValueError('Expected exactly three open precipitation boundaries')
    return rain
def capital_markers(ax):
    selected = []
    offsets = {'Beijing': (-9, 10), 'Tianjin': (-10, -8), 'Shijiazhuang': (7, 9), 'Taiyuan': (-7, -8), 'Yinchuan': (8, -4), 'Lanzhou': (8, 9), 'Jinan': (-5, -9), 'Zhengzhou': (-5, -9), 'Hohhot': (8, 7), "Xi'an": (-9, 12)}
    for name, x, y in CAPITALS:
        if not inside(x, y):
            continue
        selected.append(name)
        for size, width in [(54, 0.95), (16, 0.75)]:
            ax.scatter(x, y, s=size, facecolors='white', edgecolors='.22', marker='o', linewidths=width, transform=ccrs.PlateCarree(), zorder=20)
        dx, dy = offsets.get(name, (7, -10))
        ax.annotate(name, (x, y), xycoords=ccrs.PlateCarree()._as_mpl_transform(ax), xytext=(dx, dy), textcoords='offset points', fontsize=14.3, ha='right' if dx < 0 else 'left', va='center', color='.15', zorder=21, bbox=dict(facecolor='white', edgecolor='none', alpha=0.78, pad=0.5))
    return selected
def draw_precipitation(ax, rain):
    ax.figure.canvas.draw()
    renderer = ax.figure.canvas.get_renderer()
    transform = ccrs.PlateCarree()._as_mpl_transform(ax)
    for level in [200, 400, 600]:
        p = np.array(rain.loc[rain.level_mm.eq(level), 'geometry'].iloc[0].coords)
        valid = np.flatnonzero((p[:, 0] > 97) & (p[:, 0] < 103) & (p[:, 1] > 33) & (p[:, 1] < 40))
        k = valid[np.argmin(abs(p[valid, 0] - {200: 97.8, 400: 98.8, 600: 99.5}[level]))]
        pixels = transform.transform(p)
        distance = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pixels, axis=0), axis=1))]
        label = ax.text(*p[k], f'{level} mm', transform=ccrs.PlateCarree(), ha='center', va='center', fontsize=15.5, color='#315f77', zorder=9, rotation_mode='anchor')
        width = label.get_window_extent(renderer).width
        half = width * 0.58
        lo = max(0.0, distance[k] - half)
        hi = min(distance[-1], distance[k] + half)
        interp = lambda d: np.array([np.interp(d, distance, p[:, j]) for j in [0, 1]])
        first = np.vstack([p[distance < lo], interp(lo)])
        last = np.vstack([interp(hi), p[distance > hi]])
        for segment in [first, last]:
            ax.plot(segment[:, 0], segment[:, 1], transform=ccrs.PlateCarree(), color='#527f94', lw=1.15, linestyle='--', zorder=3)
        tangent = transform.transform([interp(lo), interp(hi)])
        angle = np.degrees(np.arctan2(*(tangent[1] - tangent[0])[::-1]))
        if angle > 90:
            angle -= 180
        if angle < -90:
            angle += 180
        label.set_rotation(angle)
def geographic_ticks(ax):
    from shapely.geometry import LineString
    left = LineString([(ax.get_xlim()[0], ax.get_ylim()[0]), (ax.get_xlim()[0], ax.get_ylim()[1])])
    bottom = LineString([(ax.get_xlim()[0], ax.get_ylim()[0]), (ax.get_xlim()[1], ax.get_ylim()[0])])
    count = {'longitude': 0, 'latitude': 0}
    for kind, values, edge in [('longitude', LONGITUDE_TICKS, bottom), ('latitude', LATITUDE_TICKS, left)]:
        for value in values:
            t = np.linspace(20, 60, 2001) if kind == 'longitude' else np.linspace(80, 135, 2001)
            lon = np.full_like(t, value) if kind == 'longitude' else t
            lat = t if kind == 'longitude' else np.full_like(t, value)
            points = ax.projection.transform_points(ccrs.PlateCarree(), lon, lat)[:, :2]
            hit = LineString(points).intersection(edge)
            if hit.is_empty:
                continue
            hits = [hit] if hit.geom_type == 'Point' else [g for g in getattr(hit, 'geoms', []) if g.geom_type == 'Point']
            for h in hits:
                x = (h.x - ax.get_xlim()[0]) / np.ptp(ax.get_xlim())
                y = (h.y - ax.get_ylim()[0]) / np.ptp(ax.get_ylim())
                if kind == 'longitude':
                    ax.plot([x, x], [0, -0.009], transform=ax.transAxes, color='black', lw=0.8, clip_on=False, zorder=40)
                    ax.text(x, -0.013, f'{value}°E', transform=ax.transAxes, ha='center', va='top', fontsize=15.5, clip_on=False)
                else:
                    ax.plot([0, -0.006], [y, y], transform=ax.transAxes, color='black', lw=0.8, clip_on=False, zorder=40)
                    ax.text(-0.009, y, f'{value}°N', transform=ax.transAxes, ha='right', va='center', fontsize=15.5, clip_on=False)
                count[kind] += 1
    return count
def draw_isotope_markers(ax, sites, scale=1.0):
    ax.scatter(sites.Longitude, sites.Latitude, s=56 * scale, marker='o', c=O_COLOR, edgecolors='white', linewidths=0.8, transform=ccrs.PlateCarree(), zorder=12)
def main():
    plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 15.5, 'axes.unicode_minus': False})
    sites = prepare_sites()
    rain = precipitation_boundaries()
    coast = load_vector('coastline')
    inset_land = load_vector('inset_land')
    monsoon = gpd.read_file(MONSOON_BOUNDARY).to_crs('EPSG:4326')
    if len(monsoon) != 1 or monsoon.geometry.iloc[0].geom_type != 'LineString' or monsoon.geometry.iloc[0].is_ring:
        raise ValueError('Expected the single open smoothed monsoon boundary')
    fig = plt.figure(figsize=(12, 8), facecolor='white')
    projection = ccrs.PlateCarree()
    ax = fig.add_axes([0.065, 0.055, 0.9, 0.93], projection=projection)
    ax.set_extent(EXTENT, crs=ccrs.PlateCarree())
    landcover(ax)
    ax.add_geometries(coast.geometry, ccrs.PlateCarree(), facecolor='none', edgecolor='.48', lw=0.5, zorder=2)
    draw_precipitation(ax, rain)
    gl = ax.gridlines(draw_labels=False, xlocs=LONGITUDE_TICKS, ylocs=LATITUDE_TICKS, color='.4', alpha=0.2, linestyle=':', linewidth=0.5, x_inline=False, y_inline=False)
    gl.top_labels = False
    gl.right_labels = False
    gl.rotate_labels = False
    gl.xlabel_style = {'size': 14.5}
    gl.ylabel_style = {'size': 14.5}
    ticks = geographic_ticks(ax)
    cities = capital_markers(ax)
    draw_isotope_markers(ax, sites)
    ax.scatter(STUDY_LON, STUDY_LAT, s=190, marker='*', facecolors='none', edgecolors=STUDY_COLOR, linewidths=1.4, transform=ccrs.PlateCarree(), zorder=25)
    ax.annotate('Helan', xy=(STUDY_LON, STUDY_LAT), xycoords=ccrs.PlateCarree()._as_mpl_transform(ax), xytext=(-63, 30), textcoords='offset points', fontsize=17.0, fontweight='bold', color=STUDY_COLOR, bbox=dict(facecolor='white', edgecolor='none', alpha=0.9, pad=1.5), arrowprops=dict(arrowstyle='-', color=STUDY_COLOR, lw=0.8), zorder=26)
    from matplotlib.legend_handler import HandlerTuple
    city_symbol = (Line2D([], [], marker='o', color='none', markerfacecolor='white', markeredgecolor='.22', markersize=7), Line2D([], [], marker='o', color='none', markerfacecolor='white', markeredgecolor='.22', markersize=3.8))
    handles = [Line2D([], [], marker='*', color='none', markerfacecolor='none', markeredgecolor=STUDY_COLOR, markeredgewidth=1.4, markersize=11, label='Study site'), Line2D([], [], marker='o', color='none', markerfacecolor=O_COLOR, markersize=6, label='Tree-ring $\\delta^{18}O$'), city_symbol, Line2D([], [], color='#527f94', linestyle='--', lw=1.15, label='Precipitation boundary')]
    labels = ['Study site', r'Tree-ring $\delta^{18}O$', 'Provincial capital', 'Precipitation boundary']
    handles.append(Line2D([], [], color='#b45b59', linestyle='-', lw=1.1, label='Monsoon boundary'))
    labels.append('Monsoon boundary')
    handles += [Patch(facecolor=c, edgecolor='none') for c in COLORS]
    labels += list(CLASSES)
    ax.legend(handles=handles, labels=labels, handler_map={tuple: HandlerTuple(ndivide=1, pad=0)}, loc='upper right', bbox_to_anchor=(0.985, 0.985), ncol=2, fontsize=14.3, frameon=True, facecolor='white', edgecolor='none', framealpha=0.98, handlelength=1.9, labelspacing=0.45, columnspacing=1.0, borderpad=0.5)
    label_sites(fig, ax, sites)
    fig.canvas.draw()
    box = ax.get_position()
    inset = fig.add_axes([box.x0, box.y1 - box.height * 0.34, box.width * 0.32, box.height * 0.34], projection=ccrs.PlateCarree())
    inset.set_anchor('NW')
    inset.set_extent(INSET_EXTENT, crs=ccrs.PlateCarree())
    inset.set_facecolor('#a4cbe2')
    inset.add_geometries([inset_land.geometry.union_all()], ccrs.PlateCarree(), facecolor='#e5e5e2', edgecolor='.6', lw=0.4)
    inset.add_geometries(monsoon.geometry, ccrs.PlateCarree(), facecolor='none', edgecolor='#b45b59', lw=1.1, linestyle='-', zorder=2.8)
    inset.add_patch(Rectangle((EXTENT[0], EXTENT[2]), EXTENT[1] - EXTENT[0], EXTENT[3] - EXTENT[2], fill=False, edgecolor='.2', lw=0.9, transform=ccrs.PlateCarree(), zorder=3))
    inset.scatter(STUDY_LON, STUDY_LAT, marker='*', s=115, facecolors='none', edgecolors=STUDY_COLOR, lw=1.2, transform=ccrs.PlateCarree(), zorder=4)
    fig.canvas.draw()
    inset_box = inset.get_position()
    assert abs(inset_box.x0 - box.x0) < 1e-08 and abs(inset_box.y1 - box.y1) < 1e-08
    save_figure(fig, ROOT / 'Fig. 1.png', dpi=450, facecolor='white')
    plt.close(fig)
    print('Saved:', ROOT / 'Fig. 1.png', '; oxygen sites:', len(sites), flush=True)
if __name__ == '__main__':
    main()
