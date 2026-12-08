"""Research scores must belong to the configured run and describe valid counts."""
import copy
import json
from pathlib import Path

import pytest

from phishing_detector.research_reports import load_research_report


@pytest.fixture
def report_run(tmp_path):
    metrics = {
        'precision': 0.8181818181818182, 'recall': 0.9,
        'f1': 0.8571428571428571, 'accuracy': 0.85,
        'label_order': [0, 1], 'confusion_matrix': [[8, 2], [1, 9]],
        'support': {'0': 10, '1': 10}, 'n_records': 20,
    }
    manifest = {
        'schema_version': 1, 'preprocessing_version': 2,
        'winner': 'random_forest', 'synthetic': False,
        'dataset_sha256': 'a' * 64,
        'model_sha256': 'b' * 64, 'split_sha256': 'c' * 64,
        'split_counts': {'train': 60, 'validation': 20, 'test': 20},
        'validation_metrics': {'random_forest': copy.deepcopy(metrics)},
    }
    test = dict(metrics, model_name='random_forest', synthetic=False,
                dataset_sha256='a' * 64, model_sha256='b' * 64,
                split_sha256='c' * 64, unsupported_records=0,
                metrics_scope='Raw classifier predictions; deployment may abstain.')
    (tmp_path / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    (tmp_path / 'test-metrics.json').write_text(json.dumps(test), encoding='utf-8')
    return tmp_path / 'model.joblib', manifest, test


def save(model_path, filename, data):
    (model_path.parent / filename).write_text(json.dumps(data), encoding='utf-8')


def test_matching_report_loads_without_deserializing_a_model(report_run):
    path, _, _ = report_run
    assert not path.exists()
    report = load_research_report(path)
    assert report['model_name'] == 'random_forest'
    assert report['synthetic'] is False
    assert report['test']['confusion_matrix'] == [[8, 2], [1, 9]]
    assert report['validation']['random_forest']['f1'] == pytest.approx(0.8571428571)
    assert report['split_counts'] == {'train': 60, 'validation': 20, 'test': 20}
    assert report['notes'] == []


def test_missing_manifest_has_useful_unavailable_state(tmp_path):
    with pytest.raises(ValueError, match='[Ee]xperiment report'):
        load_research_report(tmp_path / 'model.joblib')


def test_absent_test_report_keeps_valid_validation_results(report_run):
    path, _, _ = report_run
    (path.parent / 'test-metrics.json').unlink()
    report = load_research_report(path)
    assert report['test'] is None
    assert report['validation']['random_forest']['n_records'] == 20
    assert report['notes']


@pytest.mark.parametrize('key,value', [
    ('dataset_sha256', 'b' * 64), ('model_name', 'gradient_boosting'),
    ('model_sha256', 'd' * 64), ('split_sha256', 'd' * 64),
    ('synthetic', True), ('synthetic', 'false'),
    ('n_records', 19), ('label_order', [1, 0]),
    ('accuracy', float('nan')), ('recall', 1.1), ('precision', True),
    ('confusion_matrix', [[8, -2], [1, 9]]),
    ('confusion_matrix', [[8, 2, 0], [1, 9]]),
    ('support', {'0': 9, '1': 10}), ('accuracy', 0.99),
    ('unsupported_records', 21),
])
def test_invalid_or_unrelated_test_scores_are_not_displayed(report_run, key, value):
    path, _, test = report_run
    test[key] = value
    save(path, 'test-metrics.json', test)
    report = load_research_report(path)
    assert report['test'] is None
    assert report['notes']
    assert report['validation']


def test_malformed_optional_json_does_not_hide_validation(report_run):
    path, _, _ = report_run
    (path.parent / 'test-metrics.json').write_text('{broken', encoding='utf-8')
    report = load_research_report(path)
    assert report['test'] is None
    assert report['validation']
    assert report['notes']


@pytest.mark.parametrize('damage', ['missing_winner', 'invalid_metric', 'wrong_count', 'bad_synthetic'])
def test_unusable_manifest_cannot_publish_scores(report_run, damage):
    path, manifest, _ = report_run
    if damage == 'missing_winner':
        manifest['winner'] = 'another_model'
    elif damage == 'invalid_metric':
        manifest['validation_metrics']['random_forest']['accuracy'] = 2
    elif damage == 'wrong_count':
        manifest['split_counts']['validation'] = 99
    else:
        manifest['synthetic'] = 'false'
    save(path, 'manifest.json', manifest)
    with pytest.raises(ValueError, match='[Ee]xperiment report'):
        load_research_report(path)


def test_synthetic_status_is_preserved_for_the_view(report_run):
    path, manifest, test = report_run
    manifest['synthetic'] = test['synthetic'] = True
    save(path, 'manifest.json', manifest)
    save(path, 'test-metrics.json', test)
    report = load_research_report(path)
    assert report['synthetic'] is True
    assert report['test']['synthetic'] is True


@pytest.mark.parametrize('missing', ['model_sha256', 'split_sha256'])
def test_legacy_report_without_run_identity_is_not_displayed(report_run, missing):
    path, _, test = report_run
    test.pop(missing)
    save(path, 'test-metrics.json', test)
    report = load_research_report(path)
    assert report['test'] is None
    assert report['notes']


def test_different_validation_populations_are_not_compared(report_run):
    path, manifest, _ = report_run
    manifest['validation_metrics']['logistic_regression'] = {
        'precision': 1.0, 'recall': 1.0, 'f1': 1.0, 'accuracy': 1.0,
        'label_order': [0, 1], 'confusion_matrix': [[1, 0], [0, 19]],
        'support': {'0': 1, '1': 19}, 'n_records': 20,
    }
    save(path, 'manifest.json', manifest)
    with pytest.raises(ValueError, match='[Ee]xperiment report'):
        load_research_report(path)


def test_new_evaluation_binds_report_to_model_and_split(training_csv, tmp_path):
    from phishing_detector.training import train
    from phishing_detector.evaluation import evaluate
    path = train(training_csv, tmp_path / 'evaluated', synthetic=True)
    test_path = evaluate(training_csv, path.parent)
    manifest = json.loads(path.read_text())
    metrics = json.loads(test_path.read_text())
    assert metrics['model_sha256'] == manifest['model_sha256']
    assert metrics['split_sha256'] == manifest['split_sha256']
    assert load_research_report(path.parent / 'model.joblib')['test'] is not None
