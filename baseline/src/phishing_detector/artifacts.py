"""Load only trusted local joblib files; validation is not a pickle sandbox."""
import hashlib
import json
import importlib.metadata
import warnings
from pathlib import Path
import joblib
from sklearn.exceptions import InconsistentVersionWarning
from .features import FEATURE_NAMES
from .contracts import PREPROCESSING_VERSION


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def load_model(path: Path) -> dict:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', InconsistentVersionWarning)
            payload = joblib.load(path)
    except InconsistentVersionWarning as exc:
        raise ValueError('Model version is incompatible; retrain using the current environment') from exc
    if not isinstance(payload, dict) or payload.get('schema_version') != 1:
        raise ValueError('Unsupported model artifact schema')
    if payload.get('preprocessing_version') != PREPROCESSING_VERSION:
        raise ValueError('Preprocessing version changed; retrain the model with the current URL rules')
    if tuple(payload.get('feature_names', ())) != FEATURE_NAMES:
        raise ValueError('Model feature schema does not match this application')
    if not hasattr(payload.get('estimator'), 'predict') or not payload.get('dataset_sha256'):
        raise ValueError('Incomplete model artifact')
    return payload


def verified_run(run_dir: Path) -> tuple[dict, dict]:
    manifest = json.loads((run_dir / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('schema_version') != 1:
        raise ValueError('Unsupported run schema')
    if manifest.get('preprocessing_version') != PREPROCESSING_VERSION:
        raise ValueError('Preprocessing version changed; retrain the model with the current URL rules')
    dependencies = manifest.get('dependencies', {})
    for name in ('scikit-learn', 'numpy', 'joblib', 'tldextract', 'idna'):
        if dependencies.get(name) != importlib.metadata.version(name):
            raise ValueError(f'Version mismatch for {name}; restore the locked environment or retrain')
    for filename, key in [('model.joblib', 'model_sha256'), ('splits.csv', 'split_sha256')]:
        if file_hash(run_dir / filename) != manifest.get(key):
            raise ValueError(f'Run integrity check failed: {filename}')
    payload = load_model(run_dir / 'model.joblib')
    if payload['dataset_sha256'] != manifest.get('dataset_sha256'):
        raise ValueError('Model and dataset manifest do not match')
    if payload.get('training_coverage') != manifest.get('training_coverage') or not isinstance(manifest.get('training_coverage'), dict):
        raise ValueError('Training coverage is missing or does not match the model')
    return manifest, payload


def load_prediction_run(model_path: Path) -> tuple[dict, dict]:
    model_path = Path(model_path)
    if model_path.name != 'model.joblib':
        raise ValueError('Use model.joblib from a locally generated run directory')
    manifest, payload = verified_run(model_path.parent)
    if not isinstance(manifest.get('winner'), str) or not isinstance(manifest.get('synthetic'), bool):
        raise ValueError('Model metadata is incomplete')
    if manifest['winner'] != payload.get('model_name') or manifest['synthetic'] != payload.get('synthetic'):
        raise ValueError('Model metadata does not match the run manifest')
    return manifest, payload
