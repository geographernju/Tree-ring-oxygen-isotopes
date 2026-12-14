from pathlib import Path
import argparse
import re
import numpy as np
import pandas as pd
import xarray as xr
from scipy.stats import pearsonr
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
import cartopy.crs as ccrs
from cartopy.io.shapereader import Reader
from cartopy.mpl.ticker import LongitudeFormatter, LatitudeFormatter
DATA = Path("D:/data")
OUT = Path("D:/result")
START, END = 1960, 2024
MONTHS = (7, 8)
MIN_N, ALPHA = 10, 0.05
EXTENT = (96, 118, 32, 46)
DPI = 320
SITES = [f"O{i}" for i in range(1, 17)]
CRS = ccrs.PlateCarree()
CMAP = plt.get_cmap("RdBu_r")
NORM = Normalize(-1, 1)
INK = "#191a1d"
PURPLE = "#67458c"
plt.rcParams.update({"font.family":"Times New Roman", "text.color":INK,
    "axes.edgecolor":"#333333", "axes.linewidth":0.72, "axes.unicode_minus":True,
    "mathtext.fontset":"custom", "mathtext.it":"Times New Roman:italic",
    "mathtext.rm":"Times New Roman", "mathtext.bf":"Times New Roman:bold"})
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
def read_sites(data):
    meta = pd.read_csv(data / '08. regional_tree_ring_d18O_sites.csv', keep_default_na=False).set_index('map_label', verify_integrity=True)
    if set(meta.index) != set(SITES):
        raise ValueError('Expected station metadata for O1–O16')
    wide = read_regional_series(data / '09. regional_tree_ring_d18O_series.csv', SITES)
    return meta.loc[SITES], wide.loc[START:END]
def read_grid(data):
    with xr.open_dataset(data / "07. monthly_precipitation_d18O_grid.nc", decode_times=False) as ds:
        base = re.search(r"months\s+since\s+(\d{4})-(\d{1,2})",ds.time.attrs["units"],re.I)
        offsets = np.asarray(ds.time.values)
        if base is None or not np.isfinite(offsets).all() or not np.allclose(offsets,np.rint(offsets)):
            raise ValueError("Check month offsets in 07. monthly_precipitation_d18O_grid.nc")
        idx = int(base[1])*12 + int(base[2])-1 + np.rint(offsets).astype(int)
        if np.unique(idx).size != idx.size:
            raise ValueError("Duplicate precipitation months")
        years, months = idx//12, idx%12+1
        ids = np.flatnonzero(np.isin(months, MONTHS) & (years>=START) & (years<=END))
        x0,x1,y0,y1 = EXTENT
        grid = ds.d18Op.isel(time=ids).sortby("lat").sortby("lon")
        grid = grid.sel(lon=slice(x0,x1),lat=slice(y0,y1)).assign_coords(Year=("time",years[ids]))
        grouped = grid.groupby("Year")
        return grouped.mean("time",skipna=False).where(grouped.count("time")==len(MONTHS)).transpose("Year","lat","lon").load()
def distance(lon,lat,x,y):
    h = np.sin(np.deg2rad(lat-y)/2)**2 + np.cos(np.deg2rad(lat))*np.cos(np.deg2rad(y))*np.sin(np.deg2rad(lon-x)/2)**2
    return 12742*np.arcsin(np.sqrt(np.clip(h,0,1)))
def calculate(data):
    meta,wide = read_sites(data)
    annual = read_grid(data)
    xx,yy = np.meshgrid(annual.lon.values,annual.lat.values)
    arr = annual.values.astype(float)
    arr[:,distance(xx,yy,105.912572,38.735911)>1500] = np.nan
    series = wide.reindex(annual.Year.values)
    outputs = []
    for key,row in meta.iterrows():
        lon,lat = float(row.longitude),float(row.latitude)
        if not (EXTENT[0]<=lon<=EXTENT[1] and EXTENT[2]<=lat<=EXTENT[3]):
            raise ValueError(f"{key} lies outside the map")
        record = series[key].to_numpy(float)
        r,p = np.full(xx.shape,np.nan),np.full(xx.shape,np.nan)
        flat = arr.reshape(len(record),-1)
        patterns, group = np.unique((np.isfinite(flat) & np.isfinite(record[:,None])).T,axis=0,return_inverse=True)
        for k,mask in enumerate(patterns):
            if mask.sum()<MIN_N or np.ptp(record[mask])==0:
                continue
            cells = np.flatnonzero(group.ravel()==k)
            block = flat[mask][:,cells]
            good = np.ptp(block,axis=0)>0
            if not good.any():
                continue
            rr,pp = pearsonr(block[:,good], record[mask,None],axis=0)
            r.flat[cells[good]],p.flat[cells[good]] = rr,pp
        if not np.isfinite(r).any():
            raise ValueError(f"No valid cells for {key}")
        km = distance(xx,yy,lon,lat)
        ij = np.unravel_index(np.argmin(np.where(np.isfinite(r),km,np.inf)),xx.shape)
        paired = np.isfinite(arr[:,ij[0],ij[1]]) & np.isfinite(record)
        yrs = annual.Year.values[paired]
        site = dict(key=key, lon=lon, lat=lat, r=r, p=p, ij=ij, yrs=yrs)
        print(f"{key:3s} {yrs[0]}-{yrs[-1]} n={len(yrs)}  nearest {xx[ij]:.3f}E {yy[ij]:.3f}N "
              f"({km[ij]:.1f} km) r={r[ij]:+.4f} p={p[ij]:.5f}",flush=True)
        outputs.append(site)
    return xx,yy,outputs
def boundaries(data):
    layers = []
    for name,width in [("china_province_boundaries",0.43),("ne_110m_coastline",0.55),
                       ("ne_110m_admin_0_boundary_lines_land",0.60)]:
        reader = Reader(data/"Map"/(name+".shp"))
        geoms = [g for g in reader.geometries() if g.bounds[2]>=EXTENT[0] and
                 g.bounds[0]<=EXTENT[1] and g.bounds[3]>=EXTENT[2] and g.bounds[1]<=EXTENT[3]]
        layers.append((geoms,width))
    return layers
def numeric(r):
    return f"{r:.3f}".replace("-","−")
def draw_panel(fig,box,xx,yy,item,layers,idx):
    ax = fig.add_axes(box,projection=CRS)
    ax.set_extent(EXTENT,crs=CRS)
    ax.set_facecolor("#e9eaeb")
    ax.pcolormesh(xx,yy,item["r"],norm=NORM,cmap=CMAP,shading="auto",zorder=1)
    for geoms,lw in layers:
        ax.add_geometries(geoms,CRS,facecolor="none",edgecolor="#55565a",
                          linewidth=lw,zorder=2)
    sig = item["p"]<ALPHA
    ax.scatter(xx[sig],yy[sig],s=3.6,linewidths=0,c="black",zorder=3)
    star = 154
    for lw,color in [(2.8,"white"),(1.5,PURPLE)]:
        ax.scatter(item["lon"],item["lat"],marker="*",s=star,facecolor="none",
                   edgecolor=color,linewidth=lw,zorder=5)
    ax.set_xticks([96,100,104,108,112,116],crs=CRS)
    ax.set_yticks(np.arange(32,47,2),crs=CRS)
    ax.xaxis.set_major_formatter(LongitudeFormatter())
    ax.yaxis.set_major_formatter(LatitudeFormatter())
    ax.tick_params(direction="out",length=3.4,width=.75,
                   top=False,right=False,labelsize=12.5,
                   labelleft=idx%4==0,labelbottom=idx>=12,pad=4)
    key = item["key"]
    label = f"({chr(97+idx)}) " + key
    ax.text(0,1.036,label,fontsize=15.5,ha="left",va="bottom",transform=ax.transAxes)
    point = item["ij"]
    right = r"$r$ = " + numeric(item["r"][point])
    ax.text(1,1.036,right,fontsize=14.5,ha="right",va="bottom",transform=ax.transAxes)
    return ax
def scale(fig,box):
    cax = fig.add_axes(box)
    cb = fig.colorbar(ScalarMappable(norm=NORM,cmap=CMAP),cax=cax,ticks=[-1,-.5,0,.5,1])
    cb.ax.set_title("r",fontstyle="italic",pad=7,fontsize=20)
    cb.ax.tick_params(labelsize=15,direction="out",length=4)
    cb.outline.set_linewidth(.7)
def save(fig,path):
    fig.savefig(path,dpi=DPI,bbox_inches="tight",pad_inches=.13,facecolor="white")
    plt.close(fig)
def overview(xx,yy,items,layers,out):
    width, height = 4.42, 4.42*14/22
    dx,dy = width+.25,height+.55
    W,H = 20.35,14.55
    fig = plt.figure(figsize=(W,H))
    for i,item in enumerate(items):
        x,y = .74+(i%4)*dx,1.02+(3-i//4)*dy
        draw_panel(fig,(x/W,y/H,width/W,height/H),xx,yy,item,layers,i)
    scale(fig,(19.45/W,2.53/H,.20/W,9.6/H))
    save(fig,out/"Fig. S6.png")
def main():
    ap = argparse.ArgumentParser(description='Map O1–O16 tree-ring δ18O against July–August precipitation δ18O.\nRun: python "Fig. S6.py"  (default data: D:/data; output: D:/result).\nRequires numpy, pandas, scipy, xarray, netCDF4, matplotlib and cartopy.\nThe site labels follow Table S1. Read records by map_label, never by column order.\nThe dates, grid and test match Fig. S3, with each record paired independently.\nNo original series or other figures are written. Only Fig. S6.png is exported.\n')
    ap.add_argument("--data-dir",type=Path,default=DATA)
    ap.add_argument("--output-dir",type=Path,default=OUT)
    args = ap.parse_args()
    args.output_dir.mkdir(exist_ok=True,parents=True)
    xx,yy,items = calculate(args.data_dir)
    layers = boundaries(args.data_dir)
    overview(xx,yy,items,layers,args.output_dir)
if __name__ == "__main__":
    main()
