"""Fit only on training records; select using validation records only."""
import csv
import hashlib
import importlib.metadata
import importlib.resources
import platform
import subprocess
import warnings
from pathlib import Path

import joblib
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from . import __version__
from .artifacts import file_hash, write_json
from .data import Record, load_dataset, split_dataset
from .features import FEATURE_NAMES
from .contracts import PREPROCESSING_VERSION
from .coverage import training_coverage
from .metrics import matrix, scores


def fit_candidates(records: tuple[Record, ...], seed: int) -> dict:
    models = {
        'dummy': DummyClassifier(strategy='most_frequent'),
        'logistic_regression': Pipeline([('scale', StandardScaler()), ('classifier', LogisticRegression(max_iter=2000, random_state=seed))]),
        'random_forest': RandomForestClassifier(n_estimators=200, random_state=seed, n_jobs=1),
        'gradient_boosting': GradientBoostingClassifier(random_state=seed),
    }
    x, y = matrix(records), [r.label for r in records]
    with warnings.catch_warnings():
        warnings.simplefilter('error', ConvergenceWarning)
        for model in models.values():
            model.fit(x, y)
    return models


def train(csv_path: Path, output_dir: Path, seed: int = 42, synthetic: bool = False) -> Path:
    csv_path, output_dir = Path(csv_path), Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError('Output directory must be new or empty')
    dataset = load_dataset(csv_path)
    parts = split_dataset(dataset, seed)
    coverage = training_coverage(parts['train'])
    models = fit_candidates(parts['train'], seed)
    x_val, y_val = matrix(parts['validation']), [r.label for r in parts['validation']]
    validation = {name: scores(y_val, model.predict(x_val)) for name, model in models.items()}
    candidates = ['logistic_regression', 'random_forest', 'gradient_boosting']
    winner = max(candidates, key=lambda name: (validation[name]['f1'], validation[name]['recall'], -candidates.index(name)))
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = {'schema_version': 1, 'preprocessing_version': PREPROCESSING_VERSION,
               'feature_names': FEATURE_NAMES, 'estimator': models[winner],
               'dataset_sha256': dataset.sha256, 'model_name': winner, 'synthetic': synthetic,
               'training_coverage': coverage}
    joblib.dump(payload, output_dir / 'model.joblib')
    with (output_dir / 'splits.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['url', 'label', 'group', 'split'])
        for name, records in parts.items():
            writer.writerows((r.url, r.label, r.group, name) for r in records)
    try:
        revision = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, timeout=5, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        revision = None
    parameters = {}
    for name, model in models.items():
        parameters[name] = {k: v if isinstance(v, (str, int, float, bool, type(None))) else repr(v)
                            for k, v in model.get_params(deep=True).items()}
    manifest = {'schema_version': 1, 'preprocessing_version': PREPROCESSING_VERSION,
        'winner': winner, 'seed': seed, 'synthetic': synthetic,
        'training_coverage': coverage,
        'dataset_sha256': dataset.sha256, 'raw_sha256': file_hash(csv_path),
        'duplicates_removed': dataset.duplicates_removed,
        'split_sha256': file_hash(output_dir / 'splits.csv'), 'model_sha256': file_hash(output_dir / 'model.joblib'),
        'split_counts': {name: len(rows) for name, rows in parts.items()},
        'feature_names': FEATURE_NAMES, 'validation_metrics': validation, 'parameters': parameters,
        'python': platform.python_version(), 'package_version': __version__, 'git_revision': revision,
        'dependencies': {name: importlib.metadata.version(name) for name in ('scikit-learn', 'numpy', 'tldextract', 'joblib', 'pandas', 'idna')},
        'psl_sha256': hashlib.sha256(importlib.resources.files('tldextract').joinpath('.tld_set_snapshot').read_bytes()).hexdigest()}
    write_json(output_dir / 'validation-metrics.json', validation)
    write_json(output_dir / 'manifest.json', manifest)
    return output_dir / 'manifest.json'
