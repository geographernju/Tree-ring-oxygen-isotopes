# Tree-ring oxygen isotopes reveal water-use differences associated with tree mortality in the Helan Mountains

This project compares tree-ring cellulose δ¹⁸O in living and dead trees of two conifer species in the Helan Mountains, China. It examines how the isotope chronologies vary with growing-season climate. Ring width and basal area increment (BAI) provide complementary measures of growth.

The regional analysis combines the Helan Mountains chronology with 16 published tree-ring δ¹⁸O records (O1–O16) to identify common patterns of variability and their relationships with moisture availability, atmospheric circulation, and moisture transport.

## Project structure

| Directory | Contents |
| --- | --- |
| [code](../code/) | One Python script per figure |
| [data](../data/) | Datasets 01–11, data preparation scripts, and [map layers](../data/Map/) |
| [result](./) | Seven main figures, seven supplementary figures, and this README |

## Data sources

- Land surface climate data come from [ERA5-Land monthly means](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-monthly-means).
- Atmospheric circulation data come from [ERA5 monthly means on pressure levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-pressure-levels-monthly-means).
- The Standardized Precipitation Evapotranspiration Index (SPEI) comes from the [Copernicus Climate Data Store](https://cds.climate.copernicus.eu/datasets/derived-drought-historical-monthly).
- Station observations of precipitation δ¹⁸O come from the International Atomic Energy Agency’s [WISER database](https://nucleus.iaea.org/wiser/explore/).
- Gridded precipitation δ¹⁸O data come from the [National Tibetan Plateau Data Center](https://data.tpdc.ac.cn/zh-hans/data/52a18df0-bb08-4787-b80c-e23468e701cc).

Dataset 08 lists the sources of the 16 published regional chronologies. Dataset 10 contains tree-ring δ¹⁸O and ring-width series digitized from Figs. 3 and 4 of Sun et al. (2022).

## Study design

Each group contains four trees. The letters identify individual trees in dataset 01.

| Species | Elevation | Living | Dead |
| --- | --- | --- | --- |
| Qinghai spruce (*Picea crassifolia*) | 2,334 m | P, O, N, M | L, K, J, I |
| Chinese pine (*Pinus tabuliformis*) | 2,010 m | H, D, G, C | B, A, E, F |

**Helan chronology.** The `All` column in dataset 02 is the annual mean of all individual trees with a measured δ¹⁸O value that year. Each available tree receives equal weight. Sample size varies by year, and blank cells indicate missing observations.

**Tree growth.** The analysis averages annual ring widths across cores from the same tree before calculating group means. BAI is the difference between successive annual stem cross-sectional areas (cm²). The calculation starts with a radius of zero at the inner edge of the earliest measured ring and includes all available pre-1961 widths. Fig. S1 displays estimates from 1961 onward.

**Tree status.** Fig. 7 distinguishes living and dead trees at Helan from healthy trees and trees with crown dieback in Sun et al. (2022). The latter were alive at sampling, although their column names in dataset 10 contain `Dead`. Regional record O16 represents healthy *Populus simonii* trees only.

## Figure index

Select a figure to view the PNG or a script to inspect the analysis.

| Figure | Script | Analysis |
| --- | --- | --- |
| [Fig. 1](Fig.%201.png) | [Fig. 1.py](../code/Fig.%201.py) | Study area, Helan sampling site, and regional tree-ring δ¹⁸O sites |
| [Fig. 2](Fig.%202.png) | [Fig. 2.py](../code/Fig.%202.py) | Living and dead tree chronologies, annual sample depth, and 31-year moving estimates of expressed population signal (EPS) and mean interseries correlation (Rbar) |
| [Fig. 3](Fig.%203.png) | [Fig. 3.py](../code/Fig.%203.py) | Correlations between year-to-year changes in tree-ring δ¹⁸O and seven growing-season climate variables |
| [Fig. 4](Fig.%204.png) | [Fig. 4.py](../code/Fig.%204.py) | Regional clusters, site locations, and pairwise correlations among chronologies |
| [Fig. 5](Fig.%205.png) | [Fig. 5.py](../code/Fig.%205.py) | Spatial correlations of regional PC1 scores with April–September vapor pressure deficit, precipitation, and one-month SPEI |
| [Fig. 6](Fig.%206.png) | [Fig. 6.py](../code/Fig.%206.py) | Regional PC1 scores and anomalies in 500 hPa geopotential height, 500 hPa vertical velocity, and 850 hPa moisture transport |
| [Fig. 7](Fig.%207.png) | [Fig. 7.py](../code/Fig.%207.py) | Tree-ring δ¹⁸O and ring width in four species from Helan and Sun et al. (2022) |
| [Fig. S1](Fig.%20S1.png) | [Fig. S1.py](../code/Fig.%20S1.py) | Annual basal area increment of living and dead trees at Helan |
| [Fig. S2](Fig.%20S2.png) | [Fig. S2.py](../code/Fig.%20S2.py) | Spatial correlations between first differences of the Helan chronology and six growing-season climate variables |
| [Fig. S3](Fig.%20S3.png) | [Fig. S3.py](../code/Fig.%20S3.py) | Correlations of the four Helan groups and the composite chronology with gridded July–August precipitation δ¹⁸O |
| [Fig. S4](Fig.%20S4.png) | [Fig. S4.py](../code/Fig.%20S4.py) | Correlations of Helan chronologies with July–August precipitation δ¹⁸O at monitoring stations |
| [Fig. S5](Fig.%20S5.png) | [Fig. S5.py](../code/Fig.%20S5.py) | Correlations between annual values of the Helan chronologies and O1–O16 |
| [Fig. S6](Fig.%20S6.png) | [Fig. S6.py](../code/Fig.%20S6.py) | Spatial correlations of O1–O16 with gridded July–August precipitation δ¹⁸O |
| [Fig. S7](Fig.%20S7.png) | [Fig. S7.py](../code/Fig.%20S7.py) | Individual chronologies, PC1 scores, and variance explained for each regional group |

## Data inventory

| ID | File | Description |
| --- | --- | --- |
| 01 | [01. Helan_tree_ring_d18O_individual.csv](../data/01.%20Helan_tree_ring_d18O_individual.csv) | Annual tree-ring cellulose δ¹⁸O (‰) for 16 trees, identified by columns A–P |
| 02 | [02. Helan_tree_ring_d18O_group_means.csv](../data/02.%20Helan_tree_ring_d18O_group_means.csv) | Annual means for the four groups, both species, and all trees combined (`All`), 1957–2024 |
| 03 | [03. Helan_tree_and_core_inventory.csv](../data/03.%20Helan_tree_and_core_inventory.csv) | Tree and core identifiers, group assignments, and record spans for 16 trees and 30 cores |
| 04 | [04. Helan_tree_ring_width.rwl](../data/04.%20Helan_tree_ring_width.rwl) | Ring widths linked to individual trees through `Core_IDs` in dataset 03 |
| 05 | [05. Helan_monthly_climate.csv](../data/05.%20Helan_monthly_climate.csv) | Monthly climate variables at Helan. Column names encode the variable and month, e.g., `T2M_M04` for April air temperature |
| 06 | [06. GNIP_precipitation_d18O_stations.xlsx](../data/06.%20GNIP_precipitation_d18O_stations.xlsx) | Station observations from the Global Network of Isotopes in Precipitation (GNIP), `Observations` worksheet |
| 07 | [07. monthly_precipitation_d18O_grid.nc](../data/07.%20monthly_precipitation_d18O_grid.nc) | Monthly gridded precipitation δ¹⁸O (`d18Op`), 1870–2017 |
| 08 | [08. regional_tree_ring_d18O_sites.csv](../data/08.%20regional_tree_ring_d18O_sites.csv) | Site coordinates, species, references, and notes keyed by `map_label` |
| 09 | [09. regional_tree_ring_d18O_series.csv](../data/09.%20regional_tree_ring_d18O_series.csv) | Annual regional records with `Year` in the first column and one column per site (O1–O16) |
| 10 | [10. Sun_2022_tree_ring_d18O_and_width.csv](../data/10.%20Sun_2022_tree_ring_d18O_and_width.csv) | Digitized δ¹⁸O and ring-width series for *Populus simonii* and *Pinus sylvestris* var. *mongolica* from Sun et al. (2022) |
| 11 | [11. regional_seasonal_climate_and_circulation.nc](../data/11.%20regional_seasonal_climate_and_circulation.nc) | April–September and June–August climate and atmospheric circulation fields, 1960–2024 |

The data preparation scripts calculate [annual δ¹⁸O means](../data/02.%20Helan_tree_ring_d18O_group_means.py), extract [monthly climate data](../data/05.%20Helan_monthly_climate.py), and aggregate [seasonal climate and circulation fields](../data/11.%20regional_seasonal_climate_and_circulation.py).

## Analysis methods

### Climate and precipitation isotopes

Fig. 3 uses April–September means of monthly values and calculates Pearson correlations between first differences of tree-ring δ¹⁸O and climate variables. The plot labels precipitation (`PRE` in dataset 05) as `TP`. Figs. 5 and S2 use seasonal precipitation totals. Fig. S2 also uses first differences.

Figs. S3 and S6 require precipitation δ¹⁸O values for both July and August and at least 10 paired years per grid cell. Fig. S4 averages the available observations for July and August, retaining years with a single observed month and requiring at least four paired years per station.

### Regional patterns

Fig. 4 uses overlapping observations within 1961–2021. Each pair of chronologies is linearly detrended over its shared years before calculating Pearson’s *r*. Average-linkage clustering uses a distance of 1 − *r* and a cutoff of 0.6. Retained groups contain at least three records with at least 30 years in common.

For each group, the analysis detrends and standardizes the member chronologies over their common years and extracts the first principal component (PC1).

| Group | Members | Common years | Variance explained by PC1 |
| --- | --- | --- | ---: |
| G1 | O1, O2, O3 | 1961–2011 | 79.8% |
| G2 | O6, O7, O11, O12, O13, Helan | 1961–2003 | 60.2% |
| G3 | O9, O10, O14 | 1961–2011 | 69.3% |

O4, O5, O8, O15, and O16 remain in the correlation analysis but fall outside the three retained groups. O11 is a standardized chronology, so its absolute values are not directly comparable with δ¹⁸O values expressed in per mille.

Fig. 5 uses each group’s common years. Fig. 6 uses 1961–2003, the period shared by all three groups. Anomalies are relative to the April–September mean for 1991–2020. Geopotential height and vertical velocity are expressed as differences from this mean, and moisture transport magnitude as a percentage departure. Shading shows detrended correlations. Arrows show the change in moisture transport components per standard deviation of PC1.

## Running the scripts

The scripts were tested with Python 3.12.6 on Windows. The figures use Times New Roman. The default directories are `D:\code`, `D:\data`, and `D:\result`.

### Python packages

```powershell
python -m pip install numpy==2.1.2 pandas==2.2.3 scipy==1.14.1 matplotlib==3.9.2 xarray==2025.11.0 netCDF4==1.7.3 openpyxl==3.1.5 cartopy==0.24.1 geopandas==1.0.1 shapely==2.0.6 pyogrio==0.10.0
```

### Preview one figure

This command saves Fig. 3 to a temporary directory.

```powershell
python "D:\code\Fig. 3.py" --output-dir "$env:TEMP\Helan-preview"
```

### Generate all figures

Each script runs independently. The following PowerShell commands replace the corresponding PNG files in `D:\result`.

```powershell
$ids = @(1, 2, 3, 4, 5, 6, 7, 'S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7')
foreach ($id in $ids) {
    python "D:\code\Fig. $id.py"
    if ($LASTEXITCODE -ne 0) { throw "Fig. $id failed" }
}
```

Fig. 1 and Fig. S4 use fixed paths. The remaining scripts support `--output-dir`. Fig. 3 accepts `--source-dir` for input data, and the other configurable scripts use `--data-dir`.
