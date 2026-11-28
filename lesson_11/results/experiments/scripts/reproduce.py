"""Reproduce the classroom evidence using the supplied data copies."""
from pathlib import Path
import importlib.util
import json
import platform
import argparse
import numpy as np
import pandas as pd
import sklearn
from threadpoolctl import threadpool_limits

base = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--experiment', default='all', choices=['all', 'E1', 'E2', 'E3', 'E4', 'E5', 'E6', 'E7'])
parser.add_argument('--output', type=Path, default=base / 'rerun')
args = parser.parse_args()
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
spec = importlib.util.spec_from_file_location('course', base / 'scripts/course_experiments.py')
course = importlib.util.module_from_spec(spec)
spec.loader.exec_module(course)
course.DATA = base / 'data'
with threadpool_limits(limits=1):
    for i in range(1, 8):
        if args.experiment in ['all', f'E{i}']:
            getattr(course, f'e{i}')(out)
            print(f'E{i} completed', flush=True)
    if args.experiment == 'all':
        course.summarize(out)
        for k in [5, 50]:
            extra = out / f'modified_k{k}'
            extra.mkdir(exist_ok=True)
            course.K_SELECT = k
            course.e4(extra)
            print(f'E4 k={k} completed', flush=True)
    case_file = out / 'E2-case-deletion.csv'
    if case_file.exists():
        top3 = pd.read_csv(case_file).sort_values(
            ['mean_absolute_probability_change', 'removed_train_index'], ascending=[False, True]).head(3)
        top3.to_csv(out / 'Q3-top3-correct-tie-order.csv', index=False)
        summary_file = out / 'summary.json'
        if summary_file.exists():
            summary = json.loads(summary_file.read_text(encoding='utf-8'))
            summary['E2-case-deletion'] = top3.to_dict('records')
            summary_file.write_text(json.dumps(summary, indent=2), encoding='utf-8')
(out / 'environment.json').write_text(json.dumps({
    'python': platform.python_version(), 'numpy': np.__version__,
    'pandas': pd.__version__, 'sklearn': sklearn.__version__, 'seed': 1111,
}, indent=2), encoding='utf-8')
print(f'Evidence written to {out}')
