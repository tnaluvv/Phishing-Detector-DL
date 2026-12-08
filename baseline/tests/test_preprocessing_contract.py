"""A saved estimator must use the same URL interpretation as inference."""
import json
import pytest
from phishing_detector.training import train
from phishing_detector.artifacts import verified_run


def test_manifest_records_preprocessing_and_rejects_older_rules(training_csv, tmp_path):
    path = train(training_csv, tmp_path / 'run', synthetic=True)
    manifest = json.loads(path.read_text())
    assert manifest['preprocessing_version'] == 2
    manifest.pop('preprocessing_version')
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='[Pp]reprocessing'):
        verified_run(path.parent)


def test_model_payload_must_match_preprocessing(training_csv, tmp_path):
    import joblib
    from phishing_detector.artifacts import file_hash
    path = train(training_csv, tmp_path / 'run', synthetic=True)
    model_path = path.parent / 'model.joblib'
    payload = joblib.load(model_path)
    payload['preprocessing_version'] = 1
    joblib.dump(payload, model_path)
    manifest = json.loads(path.read_text())
    manifest['model_sha256'] = file_hash(model_path)
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='[Pp]reprocessing'):
        verified_run(path.parent)
