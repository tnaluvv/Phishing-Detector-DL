"""Paired, validation-only domain-name study. Run from the repository root:

python -m scripts.experiment_domain_name --output artifacts/research/domain-name-v1
"""
import argparse
from collections import Counter
import hashlib
from importlib.resources import files
import json
from math import log
from pathlib import Path
import platform
from string import ascii_lowercase, digits
from tempfile import TemporaryDirectory

import joblib
import numpy as np
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier

from phishing_detector.artifacts import file_hash, verified_run, write_json
from phishing_detector.coverage import training_coverage, unsupported_reason, url_category
from phishing_detector.features import FEATURE_NAMES
from phishing_detector.metrics import matrix, scores
from phishing_detector.urls import _extract, normalize_url
from scripts.experiment_path_token import (
    FROZEN_MODEL, FROZEN_SPLITS, compare, partition_details, read_partitions,
)


EXPERIMENT = 'pwd2021-v2-domain-name-v1'
FEATURE = 'registered_label_mean_trigram_surprisal'
ALPHABET = ascii_lowercase + digits + '-$'
FEATURE_SPEC = {
    'name': FEATURE,
    'input': 'First label of the frozen normalized registrable-domain group, including IDNA encoding.',
    'training_corpus': 'One contribution per distinct registrable training group with a legitimate row.',
    'training_scoring': 'Subtract the entire contribution of the scored group, if present.',
    'validation_scoring': 'Use the complete frozen training counts.',
    'start': '^^', 'end': '$', 'next_symbols': ALPHABET, 'additive_smoothing': 1,
    'aggregation': 'Mean negative natural log probability across label characters and the end marker.',
    'no_registrable_label_score': 0.0,
    'no_registrable_label_cases': ['IP address', 'public/private suffix itself', 'unknown suffix'],
}


def first_label(group: str) -> str | None:
    """Consume Record.group (domain_group(url) for a new URL)."""
    extracted = _extract(group)
    return extracted.domain if extracted.top_domain_under_public_suffix else None


def trigrams(label):
    padded = '^^' + label + '$'
    return [padded[index:index + 3] for index in range(len(padded) - 2)]


def score_group(group, model, *, subtract_group=False):
    """Set subtract_group only for groups that contributed to the training corpus."""
    label = first_label(group)
    if label is None:
        return 0.0
    grams = trigrams(label)
    # Repeated contexts/trigrams can occur multiple times even within a single label.
    own_grams = Counter(grams) if subtract_group else Counter()
    own_contexts = Counter(gram[:2] for gram in grams) if subtract_group else Counter()
    total = 0.0
    for gram in grams:
        count = model['trigrams'][gram] - own_grams[gram]
        context = model['contexts'][gram[:2]] - own_contexts[gram[:2]]
        total -= log((count + 1) / (context + len(ALPHABET)))
    return total / len(grams)


def fit_training_feature(rows):
    """Return portable full-corpus counts and the group-excluded score of each training row."""
    legitimate = {row.group for row in rows if row.label == 0}
    eligible = {group for group in legitimate if first_label(group) is not None}
    grams, contexts = Counter(), Counter()
    for group in sorted(eligible):
        observations = trigrams(first_label(group))
        grams.update(observations)
        contexts.update(gram[:2] for gram in observations)
    model = {'trigrams': grams, 'contexts': contexts, 'training_domains': len(eligible)}
    by_group = {
        group: score_group(group, model, subtract_group=group in eligible)
        for group in {r.group for r in rows}
    }
    return model, np.array([by_group[row.group] for row in rows])


def validation_slice(url):
    url = normalize_url(url)
    if url_category(url) != 'root':
        return 'nonroot'
    marked = '-' in url or any(char.isdigit() for char in url)
    return 'marked_root' if marked else 'plain_root'


def evaluate_strata(rows, covered, y, old, new):
    kinds = np.array([validation_slice(r.url) for r in rows])
    masks = {'overall': np.ones(len(y), dtype=bool)}
    masks.update({key: kinds == key for key in ('plain_root', 'marked_root', 'nonroot')})
    strata = {}
    for name, mask in masks.items():
        result = compare(mask, covered, y, old, new)
        grouped = [set(), set()]
        for row, selected in zip(rows, mask, strict=True):
            if selected:
                grouped[row.label].add(row.group)
        result['independent_domains'] = {
            'total': len(grouped[0] | grouped[1]), 'legitimate': len(grouped[0]),
            'phishing': len(grouped[1]), 'both_labels': len(grouped[0] & grouped[1]),
        }
        strata[name] = result
    return strata


def forwarding_gate(strata, baseline_covered, candidate_covered):
    plain, overall = strata['plain_root'], strata['overall']
    checks = {}
    for name, data, field, higher in (
        ('higher_plain_root_tp', plain, 'tp', True),
        ('no_increase_in_plain_root_fp', plain, 'fp', False),
        ('no_increase_in_overall_fp', overall, 'fp', False),
        ('higher_overall_phishing_f1', overall, 'f1', True),
    ):
        old, new = data['baseline'][field], data['candidate'][field]
        checks[name] = {'baseline': old, 'candidate': new, 'passed': new > old if higher else new <= old}
    differences = int(np.count_nonzero(baseline_covered != candidate_covered))
    checks['identical_coverage'] = {
        'baseline': int(baseline_covered.sum()), 'candidate': int(candidate_covered.sum()),
        'out_of': len(baseline_covered), 'different_rows': differences, 'passed': differences == 0,
    }
    return {'checks': checks, 'passed': all(check['passed'] for check in checks.values())}


def source_hashes():
    root = Path(__file__).resolve().parents[1]
    sources = ['scripts/experiment_domain_name.py', 'scripts/experiment_path_token.py',
               'src/phishing_detector/artifacts.py', 'src/phishing_detector/contracts.py',
               'src/phishing_detector/coverage.py', 'src/phishing_detector/data.py',
               'src/phishing_detector/features.py', 'src/phishing_detector/metrics.py',
               'src/phishing_detector/urls.py']
    return {name: file_hash(root / name) for name in sources}


def run(baseline_dir, output):
    baseline_dir, output = baseline_dir.resolve(), output.resolve()
    if output.exists() or output.is_relative_to(baseline_dir):
        raise ValueError('Choose a new output directory outside the frozen baseline')
    manifest, payload = verified_run(baseline_dir)
    if manifest['model_sha256'] != FROZEN_MODEL or manifest['split_sha256'] != FROZEN_SPLITS:
        raise ValueError('This experiment requires the frozen PWD2021 v2 model and splits')
    baseline = payload['estimator']
    if not isinstance(baseline, RandomForestClassifier) or baseline.get_params() != manifest['parameters']['random_forest']:
        raise ValueError('Unexpected frozen estimator or parameters')
    psl_hash = hashlib.sha256(files('tldextract').joinpath('.tld_set_snapshot').read_bytes()).hexdigest()
    if psl_hash != manifest['psl_sha256']:
        raise ValueError('Public suffix snapshot differs from the frozen baseline')
    parts = read_partitions(baseline_dir / 'splits.csv', manifest['split_counts'])
    train, validation = parts['train'], parts['validation']
    if {r.group for r in train} & {r.group for r in validation}:
        raise ValueError('Overlapping train and validation domain groups')
    coverage = training_coverage(train)
    if coverage != manifest['training_coverage']:
        raise ValueError('Reconstructed training coverage differs from the baseline')
    covered = np.array([unsupported_reason(r.url, coverage) is None for r in validation])
    x_val = np.asarray(matrix(validation))
    y_val = np.array([r.label for r in validation])
    old = baseline.predict(x_val)
    reproduced = scores(y_val, old)
    if reproduced != manifest['validation_metrics']['random_forest']:
        raise ValueError('Baseline predictions do not reproduce the manifest validation metrics')

    name_model, train_feature = fit_training_feature(train)
    candidate = clone(baseline)
    candidate.fit(np.column_stack((matrix(train), train_feature)), [r.label for r in train])
    val_feature = np.array([score_group(r.group, name_model) for r in validation])
    new = np.full(len(y_val), -1, dtype=int)
    new[covered] = candidate.predict(np.column_stack((x_val[covered], val_feature[covered])))
    strata = evaluate_strata(validation, covered, y_val, old, new)
    gate = forwarding_gate(strata, covered, new != -1)
    provenance = {
        'dataset_sha256': manifest['dataset_sha256'], 'split_sha256': FROZEN_SPLITS,
        'baseline_model_sha256': FROZEN_MODEL, 'baseline_manifest_sha256': file_hash(baseline_dir / 'manifest.json'),
        'preprocessing_version': manifest['preprocessing_version'], 'psl_sha256': psl_hash,
        'python': platform.python_version(), 'verified_baseline_dependencies': manifest['dependencies'],
        'source_sha256': source_hashes(),
    }
    report = {
        'experiment': EXPERIMENT, 'decision_partition': 'validation',
        'decision_rule': 'Unchanged random forest predict with the baseline coverage rule.',
        'provenance': provenance, 'parameters': candidate.get_params(),
        'feature_names': [*FEATURE_NAMES, FEATURE], 'added_feature': FEATURE_SPEC,
        'partitions': {name: partition_details(rows) for name, rows in parts.items()},
        'train_validation_domain_overlap': 0, 'training_language_model_domains': name_model['training_domains'],
        'training_coverage': coverage, 'frozen_validation_metrics_reproduced': True,
        'frozen_validation_metrics': reproduced, 'strata': strata, 'gate': gate,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / 'run'
        staged.mkdir()
        model_path = staged / 'research-candidate.joblib'
        joblib.dump({
            'research_schema': EXPERIMENT, 'estimator': candidate, 'language_model': name_model,
            'feature_names': report['feature_names'], 'added_feature': FEATURE_SPEC,
            'training_coverage': coverage, 'provenance': provenance,
        }, model_path, compress=3)
        report['candidate_model_sha256'] = file_hash(model_path)
        write_json(staged / 'report.json', report)
        staged.rename(output)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=Path('artifacts/pwd2021-v2'))
    parser.add_argument('--output', type=Path, required=True, help='New directory for the research package and report')
    args = parser.parse_args()
    report = run(args.baseline, args.output)
    print(json.dumps({'report': str(args.output / 'report.json'), 'gate': report['gate'],
                      'strata': report['strata']}, indent=2))
