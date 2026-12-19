import sys
sys.dont_write_bytecode = True
from pathlib import Path
DATA_ROOT = Path('D:/data')
RESULT_ROOT = Path('D:/result')
import argparse
import numpy as np
import pandas as pd
from scipy.stats import t as student_t
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator
SPECIES = ['Picea crassifolia', 'Pinus tabuliformis']
GROUPS = [(SPECIES[0], 'Living', 'MNOP'), (SPECIES[0], 'Dead', 'IJKL'), (SPECIES[1], 'Living', 'CDGH'), (SPECIES[1], 'Dead', 'ABEF')]
METRICS = ['Delta13C_permil', 'Ci_Ca', 'Ci_ppm', 'Ca_minus_Ci_ppm', 'iWUE_umol_mol']
COLORS = {'Living': '#2676ac', 'Dead': '#c94e40'}
A, B, DIFFUSIVITY, REFERENCE = (4.4, 27.0, 1.6, -6.61)
def configure():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--data-dir', type=Path, default=DATA_ROOT)
    p.add_argument('--output-dir', type=Path, default=RESULT_ROOT)
    args = p.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 23.8, 'axes.labelsize': 26.2, 'xtick.labelsize': 21.2, 'ytick.labelsize': 21.2, 'mathtext.fontset': 'stix', 'axes.unicode_minus': False, 'savefig.dpi': 300, 'axes.linewidth': 0.9})
    return args
def read(path):
    d = pd.read_csv(path, float_precision='round_trip')
    years = pd.to_numeric(d.Year, errors='raise')
    if years.isna().any() or not np.equal(years, np.floor(years)).all() or years.duplicated().any():
        raise ValueError(f'Invalid or duplicate calendar years: {path}')
    d['Year'] = years.astype(int)
    return d.set_index('Year').sort_index()
def calculate(folder):
    raw = read(folder / '1. Helan_d13C_raw.csv').apply(pd.to_numeric, errors='raise')
    suess = read(folder / '3. Helan_d13C_Suess.csv').apply(pd.to_numeric, errors='raise')
    expected_means = read(folder / '4. Helan_d13C_Suess_means.csv')
    atm = read(folder / '2. CO2_d13C.csv')
    if set(raw.columns) != set('ABCDEFGHIJKLMNOP'):
        raise ValueError('Expected individual sample series A-P')
    if not raw.index.equals(suess.index) or not raw.columns.equals(suess.columns):
        raise ValueError('Raw and corrected carbon dimensions differ')
    years = pd.Index(range(1960, int(raw.index.max()) + 1), name='Year')
    raw, suess = (raw.reindex(years), suess.reindex(years))
    atm = atm.reindex(years)
    if not np.isfinite(atm[['CO2_ppm', 'd13C_atm']].to_numpy(dtype=float)).all():
        raise ValueError('Atmospheric record does not cover all calculation years')
    correction = REFERENCE - atm.d13C_atm
    recovered = suess.sub(correction, axis=0)
    np.testing.assert_allclose(recovered.to_numpy(), raw.to_numpy(), atol=1e-09, rtol=0, equal_nan=True)
    rows = []
    for species, status, identifiers in GROUPS:
        supplied = expected_means[species + ' ' + ('live' if status == 'Living' else 'dead')].reindex(years)
        np.testing.assert_allclose(suess[list(identifiers)].mean(axis=1), supplied, atol=1e-09, rtol=0, equal_nan=True)
        for identifier in identifiers:
            frame = pd.DataFrame({'d13C_raw_permil': recovered[identifier], 'd13C_suess_permil': suess[identifier], 'Suess_adjustment_permil': correction, 'd13C_atm_permil': atm.d13C_atm, 'Ca_ppm': atm.CO2_ppm})
            frame['Delta13C_permil'] = (frame.d13C_atm_permil - frame.d13C_raw_permil) / (1 + frame.d13C_raw_permil / 1000)
            frame['Ci_Ca'] = (frame.Delta13C_permil - A) / (B - A)
            frame['Ci_ppm'] = frame.Ca_ppm * frame.Ci_Ca
            frame['Ca_minus_Ci_ppm'] = frame.Ca_ppm - frame.Ci_ppm
            frame['iWUE_umol_mol'] = frame.Ca_minus_Ci_ppm / DIFFUSIVITY
            frame.insert(0, 'Sample', identifier)
            frame.insert(0, 'Status', status)
            frame.insert(0, 'Species', species)
            rows.append(frame.reset_index())
    individual = pd.concat(rows, ignore_index=True)
    valid = individual[individual.Ci_Ca.notna()]
    if not valid.Ci_Ca.between(0, 1, inclusive='neither').all() or not valid.iWUE_umol_mol.gt(0).all():
        raise ValueError('Nonphysical calculated carbon parameters')
    annual_rows = []
    for (species, status, year), d in individual.groupby(['Species', 'Status', 'Year'], sort=False):
        row = dict(Species=species, Status=status, Year=int(year), N_series=int(d.d13C_raw_permil.count()), Ca_ppm=float(d.Ca_ppm.iloc[0]), d13C_atm_permil=float(d.d13C_atm_permil.iloc[0]))
        for metric in ['d13C_raw_permil', 'd13C_suess_permil'] + METRICS:
            row[metric] = d[metric].mean()
            row[metric + '_SD'] = d[metric].std(ddof=1)
        annual_rows.append(row)
    annual = pd.DataFrame(annual_rows)
    pivot = annual.pivot(index='Year', columns=['Species', 'Status'], values='iWUE_umol_mol')
    common = pivot.dropna().index
    return annual, common

def cohort(annual, species, status):
    return annual[annual.Species.eq(species) & annual.Status.eq(status)].set_index('Year').sort_index()
def trend(years, values, lag=3):
    years, values = (np.asarray(years, dtype=int), np.asarray(values, dtype=float))
    mask = np.isfinite(values)
    years, values = (years[mask], values[mask])
    X = np.column_stack([np.ones(len(years)), (years - 1960) / 10.0])
    inv = np.linalg.inv(X.T @ X)
    coef = inv @ X.T @ values
    residual = values - X @ coef
    score = X * residual[:, None]
    meat = score.T @ score
    positions = {int(year): i for i, year in enumerate(years)}
    for distance in range(1, lag + 1):
        cross = np.zeros((2, 2))
        for i, year in enumerate(years):
            if int(year - distance) in positions:
                cross += np.outer(score[i], score[positions[int(year - distance)]])
        meat += (1 - distance / (lag + 1)) * (cross + cross.T)
    covariance = inv @ meat @ inv * len(years) / (len(years) - 2)
    se = np.sqrt(max(float(covariance[1, 1]), 0))
    critical = student_t.ppf(0.975, len(years) - 2)
    total = np.sum((values - values.mean()) ** 2)
    return dict(N_years=len(years), First_year=int(years.min()), Last_year=int(years.max()), Intercept_at_1960=float(coef[0]), Slope_per_decade=float(coef[1]), Slope_HAC_SE=float(se), Slope_CI95_low=float(coef[1] - critical * se), Slope_CI95_high=float(coef[1] + critical * se), P_HAC=float(2 * student_t.sf(abs(coef[1] / se), len(years) - 2)) if se else np.nan, R_squared=float(1 - np.sum(residual ** 2) / total) if total else np.nan, HAC_calendar_lag=lag)

# Report annual group means. Fit both groups and their paired difference
# over the same calendar years, using a three-year calendar HAC lag.
def stars(p):
    return '*' if p < 0.05 else ''

def draw(annual, common, out, dpi=350):
    plt.rcParams.update({'font.size':25,'axes.labelsize':27,'xtick.labelsize':23,
                         'ytick.labelsize':23,'axes.unicode_minus':True,'text.color':'#202020'})
    fig,axes=plt.subplots(2,3,figsize=(22.6,13.6))
    fig.subplots_adjust(left=.078,right=.988,bottom=.105,top=.823,hspace=.61,wspace=.46)
    specs=[
        ('iWUE_umol_mol',r'iWUE ($\mu$mol mol$^{-1}$)',(78,184),20,2),
        ('Ci_ppm',r'$C_i$ (ppm)',(108,208),20,2),
        ('Ci_Ca',r'$C_i/C_a$',(.30,.56),.05,4)]
    for i,sp in enumerate(SPECIES):
        groups={status:cohort(annual,sp,status) for status in COLORS}
        for j,(metric,title,ylim,step,precision) in enumerate(specs):
            ax=axes[i,j]
            if j==1:
                # Leave room for the secondary atmospheric CO2 axis.
                box=ax.get_position()
                ax.set_position([box.x0-.028,box.y0,box.width,box.height])
            ax.spines[['top','right']].set_visible(False)
            ax.set(xlim=(1960,2025),ylim=ylim,ylabel=title)
            ax.set_xticks(range(1960,2025,10))
            ax.xaxis.set_minor_locator(MultipleLocator(5))
            ax.yaxis.set_major_locator(MultipleLocator(step))
            ax.tick_params(direction='out',length=4,pad=5)
            if i==1: ax.set_xlabel('Year',labelpad=6)
            a=chr(97+3*i+j)
            species=r'$\it{'+sp.replace(' ',r'\ ')+'}$'
            ax.text(0,1.19,f'({a})  '+species,transform=ax.transAxes,fontsize=26,va='bottom')
            delta=groups['Dead'].loc[common,metric]-groups['Living'].loc[common,metric]
            test=trend(common,delta)
            prob=test['P_HAC']
            print(a,metric,sp,'p_diff',prob)
            ax.text(1,1.19,rf'$p_{{\mathrm{{diff}}}} = {prob:.3f}$',transform=ax.transAxes,
                    fontsize=23,ha='right',va='bottom')
            for k,(status,d) in enumerate(groups.items()):
                c=COLORS[status]
                fit=trend(common,d.loc[common,metric])
                slope=fit['Slope_per_decade']
                print(status,slope,fit['P_HAC'])
                if j==0:
                    ax.errorbar(d.index,d[metric],yerr=d[metric+'_SD'],fmt='none',color=c,
                                alpha=.52,elinewidth=.8,capsize=1.4,capthick=.8,zorder=1)
                ax.plot(d.index,d[metric],color=c,marker='o',ms=3.4,lw=1.45,alpha=.88,zorder=2)
                xx=np.array([common.min(),common.max()])
                yy=fit['Intercept_at_1960']+(xx-1960)*slope/10
                ax.plot(xx,yy,color=c,lw=2.35,ls=(0,(5,3)),zorder=4)
                value=f'{slope:+.{precision}f}'.replace('-','−')+stars(fit['P_HAC'])
                ax.text(k,1.035,status+' '+value,transform=ax.transAxes,
                        va='bottom',fontsize=25,ha='right' if k else 'left',color=c)
            if j==1:
                twin=ax.twinx()
                ca=groups['Living'].Ca_ppm
                twin.plot(ca.index,ca,color='.31',ls=':',lw=1.9)
                twin.set_ylim(300,440)
                twin.yaxis.set_major_locator(MultipleLocator(40))
                twin.set_ylabel(r'$C_a$ (ppm)',fontsize=26,color='.28')
                twin.tick_params(axis='y',labelsize=23,colors='.28')
                twin.spines['top'].set_visible(False)
    handles=[Line2D([],[],color=c,marker='o',ms=8,lw=2.1,label=status) for status,c in COLORS.items()]
    handles.extend([Line2D([],[],color='.28',ls='--',lw=2,label='Linear trend'),
                    Line2D([],[],color='.31',ls=':',lw=2,label=r'Atmospheric $C_a$')])
    fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.52,.998),
               frameon=False,ncol=4,fontsize=27,columnspacing=1.65)
    fig.savefig(out/'Fig. 5.png',dpi=dpi,bbox_inches='tight',pad_inches=.18,facecolor='white')
    plt.close(fig)

def main():
    args=configure()
    annual,common=calculate(args.data_dir/'C')
    draw(annual,common,args.output_dir)

if __name__=='__main__':
    main()
