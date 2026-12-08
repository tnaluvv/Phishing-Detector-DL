import json
import joblib
import numpy as np
import pytest
from phishing_detector.training import train
from phishing_detector.artifacts import load_model
from phishing_detector.data import load_dataset, split_dataset
from phishing_detector.features import extract_features


def test_training_is_reproducible_and_does_not_score_test(training_csv, tmp_path):
    paths = [train(training_csv, tmp_path / name, synthetic=True) for name in ['a', 'b']]
    manifests = [json.loads(p.read_text()) for p in paths]
    assert manifests[0]['winner'] == manifests[1]['winner']
    assert manifests[0]['split_sha256'] == manifests[1]['split_sha256']
    assert set(manifests[0]['validation_metrics']) == {'dummy', 'logistic_regression', 'random_forest', 'gradient_boosting'}
    assert manifests[0]['synthetic'] is True
    assert not (paths[0].parent / 'test-metrics.json').exists()
    models = [load_model(p.parent / 'model.joblib') for p in paths]
    features = [list(extract_features('https://example.com/login').values())]
    assert models[0]['estimator'].predict(features).tolist() == models[1]['estimator'].predict(features).tolist()
    assert manifests[0]['psl_sha256']
    assert manifests[0]['dependencies']['scikit-learn']


def test_scaler_sees_training_only(training_csv, tmp_path):
    from phishing_detector.training import fit_candidates
    parts = split_dataset(load_dataset(training_csv))
    models = fit_candidates(parts['train'], 42)
    means = np.mean([list(extract_features(r.url).values()) for r in parts['train']], axis=0)
    np.testing.assert_allclose(models['logistic_regression'].named_steps['scale'].mean_, means)


def test_existing_output_is_preserved(training_csv, tmp_path):
    output = tmp_path / 'existing'
    output.mkdir()
    (output / 'keep.txt').write_text('keep')
    with pytest.raises(ValueError):
        train(training_csv, output)
    assert (output / 'keep.txt').read_text() == 'keep'


def test_artifact_validation(tmp_path):
    path = tmp_path / 'bad.joblib'
    for payload in [{'schema_version': 99}, {'schema_version': 1, 'feature_names': []}]:
        joblib.dump(payload, path)
        with pytest.raises(ValueError):
            load_model(path)


def test_incompatible_runtime_is_rejected(training_csv, tmp_path):
    from phishing_detector.artifacts import verified_run
    path = train(training_csv, tmp_path / 'run')
    manifest = json.loads(path.read_text())
    manifest['dependencies']['scikit-learn'] = '0.0.0'
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='[Vv]ersion'):
        verified_run(path.parent)


def test_old_sklearn_pickle_is_rejected(tmp_path, monkeypatch):
    import sklearn.base
    from sklearn.dummy import DummyClassifier
    from phishing_detector.features import FEATURE_NAMES
    model = DummyClassifier().fit([[0], [1]], [0, 1])
    path = tmp_path / 'old.joblib'
    with monkeypatch.context() as patch:
        patch.setattr(sklearn.base, '__version__', '0.0.0')
        joblib.dump({'schema_version': 1, 'feature_names': FEATURE_NAMES,
                    'dataset_sha256': 'test', 'estimator': model}, path)
    with pytest.raises(ValueError, match='[Vv]ersion'):
        load_model(path)
