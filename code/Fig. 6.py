from pathlib import Path
import argparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator

SPECIES=['Picea crassifolia','Pinus tabuliformis']
STYLES={'Living':('#216aa3','o'),'Dead':('#c74836','^')}
YEARS=pd.Index(range(1961,2022),name='Year')

def calculate(root):
    def annual(filename):
        return pd.read_csv(root/filename, float_precision='round_trip').set_index('Year',verify_integrity=True).reindex(YEARS)
    meta=pd.read_csv(root/'1. Helan_samples.csv').set_index('Sample',verify_integrity=True)
    oxygen=annual('O/1. Helan_d18O.csv')[meta.index]
    carbon=annual('C/3. Helan_d13C_Suess.csv')[meta.index]
    paired=np.isfinite(oxygen)&np.isfinite(carbon)
    climate=annual('3. Helan_climate.csv')
    groups={(s,t):meta.index[(meta.Species==s)&(meta.Status==t)] for s in SPECIES for t in STYLES}
    assert all(len(ids)==4 for ids in groups.values())
    common=np.logical_and.reduce([paired[ids].any(axis=1).values for ids in groups.values()])
    rows=[]
    for factor in ('T2M','VPD','PRE','SPEI12'):
        v=climate[[f'{factor}_M{m:02}' for m in range(4,10)]].mean(axis=1,skipna=False).loc[common]
        assert v.notna().all() and v.is_unique
        # Rank only years shared across cohorts. Select 15 years at each end.
        rank=v.sort_values(ascending=(factor in ('SPEI12','PRE')))
        dry,wet=rank.index[:15],rank.index[-15:]
        assert len(rank)>=30
        print(factor,len(v),'years; dry:',sorted(dry),'wet:',sorted(wet))
        for (species,status),ids in groups.items():
            for sample in ids:
                a=pd.DataFrame({'O':oxygen[sample],'C':carbon[sample]}).where(paired[sample],axis=0)
                d,w=a.loc[dry].dropna(),a.loc[wet].dropna()
                assert min(len(d),len(w))>0
                # Within-tree contrasts followed by equal weights across trees.
                change=d.mean()-w.mean()
                rows.append(dict(Species=species,Status=status,Sample=sample,Factor=factor,
                                 Dry=len(d),Wet=len(w),O=change.O,C=change.C))
    return pd.DataFrame(rows)

def draw(data,out,dpi=350,compact=False):
    factors=('T2M','VPD') if compact else ('T2M','VPD','PRE','SPEI12')
    n=len(factors)
    plt.rcParams.update({'font.family':'Times New Roman','mathtext.fontset':'stix',
                         'font.size':25,'axes.labelsize':29,'axes.linewidth':.9,
                         'axes.edgecolor':'#474747','text.color':'#202020'})
    fig,axes=plt.subplots(2,n,figsize=(2.6+6.0*n,11.5),sharex=True,sharey=True)
    left=2.43/fig.get_figwidth()
    fig.subplots_adjust(left=left,right=.985,bottom=.143,top=.802,hspace=.135,wspace=.115)
    center=(left+.985)/2
    for i,sp in enumerate(SPECIES):
        for j,factor in enumerate(factors):
            ax=axes[i,j]
            ax.set(xlim=(-1.09,2.18),ylim=(-.29,1.76))
            ax.set_aspect('equal',adjustable='box')
            ax.spines[['top','right']].set_visible(False)
            ax.xaxis.set_major_locator(MultipleLocator(.5))
            ax.yaxis.set_major_locator(MultipleLocator(.5))
            ax.tick_params(length=4,pad=5)
            for fun in (ax.axhline,ax.axvline):
                fun(0,color='#858b91',lw=1,ls=(0,(4,3)),zorder=0)
            ax.text(.033,.955,'('+chr(97+i*n+j)+')',transform=ax.transAxes,
                    fontsize=29,va='top')
            if i==0:
                direction='↑' if factor in ('T2M','VPD') else '↓'
                display='TP' if factor=='PRE' else factor
                ax.set_title(f'{display} {direction}',fontsize=31,pad=14)
            if j==0:
                ax.set_ylabel(r'Change in $\delta^{13}\mathrm{C}$ (‰)',labelpad=8)
                ax.text(-.335,.5,sp,fontstyle='italic',fontsize=37,rotation=90,
                        va='center',ha='center',transform=ax.transAxes)
            for status,(col,marker) in STYLES.items():
                sub=data[(data.Species==sp)&(data.Factor==factor)&(data.Status==status)]
                x,y=sub[['O','C']].mean()
                ax.scatter(sub.O,sub.C,marker=marker,s=107 if marker=='o' else 137,
                           edgecolors=col,facecolors='white',linewidths=1.7,zorder=2)
                ax.annotate('',(x,y),(0,0),arrowprops=dict(arrowstyle='-|>',lw=2.8,
                            color=col,mutation_scale=22,shrinkA=0,shrinkB=0),zorder=4)
            ax.scatter(0,0,s=24,color='#292929',zorder=5)
    handles=[Line2D([],[],color=c,marker=m,markerfacecolor='white',markeredgewidth=1.8,
                    ms=13,lw=0,label=t) for t,(c,m) in STYLES.items()]
    fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(center,.948),ncol=2,
               fontsize=29,columnspacing=2.0,handlelength=1,handletextpad=.45,frameon=False)
    fig.text(center,.052,r'Change in $\delta^{18}\mathrm{O}$ (‰)',ha='center',fontsize=30)
    filename='Fig. 6 compact.png' if compact else 'Fig. 6.png'
    fig.savefig(out/filename,dpi=dpi,bbox_inches='tight',pad_inches=.18,facecolor='white')
    plt.close(fig)

def main():
    parser=argparse.ArgumentParser(description='Paired tree-ring isotope contrasts in April–September climate extremes')
    parser.add_argument('--data-dir',type=Path,default=Path('D:/data'))
    parser.add_argument('--output-dir',type=Path,default=Path('D:/result'))
    parser.add_argument('--dpi',type=int,default=350)
    parser.add_argument('--compact', action='store_true',help='Export a separate T2M and VPD comparison')
    args=parser.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=True)
    data=calculate(args.data_dir)
    print(data.groupby(['Factor','Species','Status'])[['O','C']].mean())
    draw(data,args.output_dir,args.dpi,args.compact)
if __name__=='__main__':
    main()

