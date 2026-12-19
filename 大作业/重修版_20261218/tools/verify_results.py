"""Independent integrity checks for the course project outputs."""
from pathlib import Path
import hashlib
import sys

import numpy as np
import pandas as pd
from PIL import Image, ImageStat
from sklearn.metrics import confusion_matrix, roc_auc_score


ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / 'results'
FIG = ROOT / 'figures'
EXPECTED_SHA = '90653a5753a4f17dbbb76be9ead85f15186069952be973b73e41e2b34e1ecb2a'


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print('PASS', message)


def main():
    source = ROOT / 'data' / 'full_training_set_146pmhc.csv'
    check(hashlib.sha256(source.read_bytes()).hexdigest() == EXPECTED_SHA,
          'source CSV matches the pinned SHA-256')

    raw = pd.read_csv(source, keep_default_na=False)
    check(len(raw) == 17715, 'raw table has 17,715 records')
    pairs = raw[['cdr3_TRA', 'cdr3_TRB']].drop_duplicates()
    check(len(pairs) == 14144, 'pair-level deduplication yields 14,144 rows')

    counts = pd.read_csv(RES / 'counts.csv')
    c = counts.set_index(['scope', 'human'])
    check(int(counts.query("scope=='all'").rows.sum()) == 17715, 'counts: raw rows close at 17,715')
    check(int(counts.query("scope=='all'").pairs.sum()) == 14144, 'counts: pairs close at 14,144')
    check(int(counts.query("scope=='all'").single.sum()) == 14064, 'counts: main single-epitope pairs close at 14,064')
    check(int(counts.query("scope=='MHCI'").single.sum()) == 9670, 'counts: MHC-I single-epitope pairs close at 9,670')
    check(abs(c.loc[('MHCII', 0), 'largest'] / c.loc[('MHCII', 0), 'single'] - 3645 / 3735) < 1e-12,
          'counts: MHC-II mouse largest-group share is 3,645/3,735')

    audit = pd.read_csv(RES / 'audit.csv')
    check(audit.shared_pairs.sum() == 0, 'audit: no CDR3 pair is shared across train and test in any fold')
    check(audit.query("scenario!='random'").shared_peptides.sum() == 0,
          'audit: peptide-grouped scenarios have zero shared epitopes across folds')
    check((audit.query("scenario=='random'").shared_peptides > 0).all(),
          'audit: random split intentionally shares epitopes across folds')

    oof = pd.read_csv(RES / 'oof.csv')
    expected = {'grouped': 14064, 'random': 14064, 'MHCI': 9670, 'drop': 10419}
    for scenario, n in expected.items():
        z = oof[oof.scenario == scenario]
        check(len(z) == n and z.row.nunique() == n and z.fold.notna().all(),
              f'oof: {scenario} has one prediction per record and a fold label')
        if scenario != 'random':
            check(z.groupby('group').fold.nunique().max() == 1,
                  f'oof: {scenario} keeps every epitope group inside one fold')

    scores = pd.read_csv(RES / 'scores.csv')
    for scenario in expected:
        z = oof[oof.scenario == scenario]
        for model in ['majority', 'length', 'logistic', 'forest']:
            y = z.y.to_numpy()
            pred = (z[model].to_numpy() >= 0.5).astype(int)
            tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
            ba = (tp / (tp + fn) + tn / (tn + fp)) / 2
            ok = (pred == y)
            frame = pd.DataFrame({'y': y, 'g': z.group.to_numpy(), 'ok': ok})
            eq = frame.groupby(['y', 'g']).ok.mean().groupby(level=0).mean().mean()
            auc = roc_auc_score(y, z[model].to_numpy())
            got = scores[(scores.scenario == scenario) & (scores.model == model) & (scores.fold == 0)].iloc[0]
            check(all(abs(a - b) < 1e-8 for a, b in [(ba, got.ba), (eq, got.equal_ba), (auc, got.auc)]),
                  f'scores recomputed from oof: {scenario}/{model}')

    boot = pd.read_csv(RES / 'bootstrap.csv')
    check(len(boot) == 16 and (boot.ba_low <= boot.ba_high).all() and (boot.equal_ba_low <= boot.equal_ba_high).all(),
          'bootstrap: all 16 intervals are ordered')
    contrasts = pd.read_csv(RES / 'contrasts.csv')
    check(len(contrasts) == 16 and (contrasts.low <= contrasts.delta).all() and (contrasts.delta <= contrasts.high).all(),
          'contrasts: point differences fall inside reported intervals')

    figs = sorted(FIG.glob('fig*.png'))
    check(len(figs) == 5, 'figures: five main PNG files exist')
    for p in figs:
        im = Image.open(p).convert('RGB')
        st = ImageStat.Stat(im)
        spread = max(st.stddev)
        check(min(im.size) >= 800 and spread > 15, f'figure nonblank and high resolution: {p.name} {im.size}')

    print('ALL CHECKS PASSED')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('FAILED', exc)
        sys.exit(1)
