"""Research exposes verified aggregate evidence for the run selected by the API."""
import json

from fastapi.testclient import TestClient

from phishing_detector.artifacts import write_json
from phishing_detector.evaluation import evaluate
from phishing_detector.external_evaluation import evaluate_external
from phishing_detector.training import train
from phishing_detector.api import create_app


def test_research_binds_aggregates_to_the_loaded_run(training_csv, tmp_path):
    run = tmp_path / 'selected'
    manifest_path = train(training_csv, run, synthetic=True)
    model_path = run / 'model.joblib'
    test_path = evaluate(training_csv, run)
    external_csv = tmp_path / 'observations.csv'
    external_csv.write_text(
        'url,label,source,observed_at\n'
        'https://course-catalog.org/class,0,Catalog,2026-03-02\n'
        'https://sample-incident.org/account,1,Incident reports,2026-03-03\n',
        encoding='utf-8',
    )
    cohort_path = evaluate_external(external_csv, run, 'independent')
    cohort = json.loads(cohort_path.read_text())
    cohort['overall']['private_rows'] = ['https://private.example/secret']
    cohort['sources'][0]['private_rows'] = ['https://private.example/secret']
    write_json(cohort_path, cohort)
    metrics = json.loads(test_path.read_text())
    metrics['private_rows'] = ['https://private.example/secret']
    write_json(test_path, metrics)

    with TestClient(create_app(model_path)) as client:
        result = client.get('/api/v1/research')
        assert result.status_code == 200
        report = result.json()
        assert report['synthetic'] is True
        assert report['model_name'] in report['validation']
        assert report['test']['confusion_matrix'] == metrics['confusion_matrix']
        assert report['test']['n_records'] == report['split_counts']['test']
        assert report['unavailable_cohorts'] == 0
        assert [item['name'] for item in report['cohorts']] == ['independent']
        assert report['cohorts'][0]['overall']['phishing'] == 1
        assert report['cohorts'][0]['overall']['legitimate'] == 1
        assert {item['source'] for item in report['cohorts'][0]['sources']} == {'Catalog', 'Incident reports'}
        assert 'private.example' not in result.text and 'course-catalog.org' not in result.text

        # Replacing files on disk must not change which model the running API describes.
        manifest = json.loads(manifest_path.read_text())
        manifest['model_sha256'] = 'a' * 64
        cohort['model_sha256'] = metrics['model_sha256'] = manifest['model_sha256']
        write_json(manifest_path, manifest)
        write_json(cohort_path, cohort)
        write_json(test_path, metrics)
        changed = client.get('/api/v1/research').json()
        assert changed['validation'] == report['validation'] and changed['test'] is None
        assert changed['notes'] and changed['cohorts'] == [] and changed['unavailable_cohorts'] == 1


def test_research_can_read_reports_without_a_model_binary(training_csv, tmp_path):
    run = tmp_path / 'offline-results'
    train(training_csv, run, synthetic=True)
    model_path = run / 'model.joblib'
    model_path.unlink()
    with TestClient(create_app(model_path)) as client:
        response = client.get('/api/v1/research')
        assert response.status_code == 200
        report = response.json()
        assert report['validation'] and report['test'] is None
        assert report['notes'] and report['cohorts'] == [] and report['unavailable_cohorts'] == 0


def test_missing_manifest_returns_research_unavailable(tmp_path):
    with TestClient(create_app(tmp_path / 'model.joblib')) as client:
        response = client.get('/api/v1/research')
        assert response.status_code == 503
        assert 'research' in response.json()['detail'].lower()
