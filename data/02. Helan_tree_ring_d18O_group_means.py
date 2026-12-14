import sys
sys.dont_write_bytecode = True
from pathlib import Path
import argparse
import pandas as pd
import numpy as np
ROOT = Path('D:/data')
GROUPS = {'Picea crassifolia': list('PONMLKJI'), 'Picea crassifolia live': list('PONM'), 'Picea crassifolia dead': list('LKJI'), 'Pinus tabuliformis': list('HDGCBAEF'), 'Pinus tabuliformis live': list('HDGC'), 'Pinus tabuliformis dead': list('BAEF'), 'All': list('ABCDEFGHIJKLMNOP')}
def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output-dir', type=Path, default=Path('D:/data'))
    out = p.parse_args().output_dir
    out.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(ROOT / '01. Helan_tree_ring_d18O_individual.csv', float_precision='round_trip').set_index('Year').apply(pd.to_numeric, errors='raise')
    assert d.index.is_unique
    frame = pd.DataFrame({label: d[ids].mean(axis=1, skipna=True) for label, ids in GROUPS.items()}, index=d.index)
    frame = frame[['Picea crassifolia live', 'Picea crassifolia dead', 'Picea crassifolia', 'Pinus tabuliformis live', 'Pinus tabuliformis dead', 'Pinus tabuliformis', 'All']]
    frame.sort_index(ascending=False).rename_axis('Year').to_csv(out / '02. Helan_tree_ring_d18O_group_means.csv', encoding='utf-8-sig', na_rep='')
if __name__ == '__main__':
    main()
