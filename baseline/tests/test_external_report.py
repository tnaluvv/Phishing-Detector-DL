"""External reports only appear for compatible runs and coherent populations."""
import copy
import json

import pytest

from phishing_detector.external_report import load_external_reports


def write_json(path, data):
    path.write_text(json.dumps(data), encoding='utf-8')


def make_summary(legitimate=0, phishing=0):
    # Both classes can abstain, so scores for issued verdicts have different denominators.
    has_records = legitimate + phishing > 0
    return {
        'n_records': legitimate + phishing, 'legitimate': legitimate, 'phishing': phishing,
        'true_negatives': int(has_records), 'false_positives': int(has_records),
        'true_positives': 2 * int(has_records), 'false_negatives': int(has_records),
        'inconclusive_legitimate': int(has_records), 'inconclusive_phishing': int(has_records),
        'coverage': 5 / 7 if has_records else None,
    }


@pytest.fixture
def pilot(tmp_path):
    manifest = {'winner': 'random_forest', 'synthetic': False, 'dataset_sha256': '1' * 64,
                'model_sha256': '2' * 64, 'split_sha256': '3' * 64}
    write_json(tmp_path / 'manifest.json', manifest)
    model_path = tmp_path / 'model.joblib'
    summary = make_summary(3, 4)
    candidate = {
        'schema_version': 1, 'name': 'pilot', 'model_name': 'random_forest', 'synthetic': False,
        'training_dataset_sha256': manifest['dataset_sha256'], 'model_sha256': manifest['model_sha256'],
        'split_sha256': manifest['split_sha256'], 'input_sha256': '4' * 64, 'input_rows': 9,
        'exclusions': {'duplicates': 1, 'conflicts': 0, 'overlap': 1, 'reserved': 0},
        'sources': [{'source': 'Catalog' if label == 0 else 'Incident reports', 'label': label,
                     'first_observed': '2026-05-01', 'last_observed': '2026-05-10', 'n_records': n}
                    for label, n in [(0, 3), (1, 4)]],
        'overall': summary,
        'by_category': {'root': make_summary(), 'path': copy.deepcopy(summary), 'query': make_summary()},
    }
    return model_path, candidate


def test_discovery_handles_legacy_runs_and_ignores_unpublished_staging(pilot):
    model_path, candidate = pilot
    assert load_external_reports(model_path) == ({}, 0)
    root = model_path.parent / 'external'
    staging = root / '.external-pending'
    staging.mkdir(parents=True)
    write_json(staging / 'report.json', candidate)
    published = root / 'pilot'
    published.mkdir()
    write_json(published / 'report.json', candidate)
    reports, invalid = load_external_reports(model_path)
    assert invalid == 0 and list(reports) == ['pilot']
    assert reports['pilot']['overall']['inconclusive_phishing'] == 1


@pytest.mark.parametrize('damage', ['run', 'sources', 'category', 'coverage', 'exclusions', 'name'])
def test_inconsistent_external_report_is_hidden(pilot, damage):
    model_path, candidate = pilot
    if damage == 'run':
        candidate['model_sha256'] = '8' * 64
    elif damage == 'sources':
        candidate['sources'][0]['label'] = 1
    elif damage == 'category':
        candidate['by_category']['query'] = candidate['overall']
    elif damage == 'coverage':
        candidate['overall']['coverage'] = 1.0
    elif damage == 'exclusions':
        candidate['exclusions']['duplicates'] = -1
    else:
        candidate['name'] = 'some-other-pilot'
    target = model_path.parent / 'external' / 'pilot'
    target.mkdir(parents=True)
    write_json(target / 'report.json', candidate)
    assert load_external_reports(model_path) == ({}, 1)


def test_research_displays_population_rates_even_with_inconclusive_cases(pilot, monkeypatch):
    from pathlib import Path
    from streamlit.testing.v1 import AppTest

    model_path, candidate = pilot
    manifest = json.loads((model_path.parent / 'manifest.json').read_text())
    valid = {'precision': 1, 'recall': 1, 'f1': 1, 'accuracy': 1, 'confusion_matrix': [[1, 0], [0, 1]],
             'label_order': [0, 1], 'n_records': 2, 'support': {'0': 1, '1': 1}}
    manifest.update(schema_version=1, preprocessing_version=2,
                    split_counts={'train': 10, 'validation': 2, 'test': 2},
                    validation_metrics={'random_forest': valid})
    write_json(model_path.parent / 'manifest.json', manifest)
    destination = model_path.parent / 'external' / 'pilot'
    destination.mkdir(parents=True)
    write_json(destination / 'report.json', candidate)
    monkeypatch.setenv('PHISHING_MODEL_PATH', str(model_path))

    app = AppTest.from_file(str(Path(__file__).parents[1] / 'app.py'), default_timeout=20)
    research = app.run().switch_page('views/research.py').run()
    assert not research.exception
    metrics = {item.label: item.value for item in research.metric}
    assert metrics['Phishing detected'] == '50.0%'
    assert metrics['Legitimate URLs flagged'] == '33.3%'
    assert metrics['Verdicts issued'] == '71.4%'
