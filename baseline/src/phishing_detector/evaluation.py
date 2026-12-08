"""Evaluate the recorded test partition, never an arbitrary replacement dataset."""
import csv
from pathlib import Path
from .artifacts import load_prediction_run, verified_run, write_json
from .data import load_dataset
from .features import extract_features
from .metrics import matrix, scores
from .urls import normalize_url
from .coverage import unsupported_reason


def evaluate(csv_path: Path, run_dir: Path) -> Path:
    run_dir = Path(run_dir)
    report = run_dir / 'test-metrics.json'
    if any((run_dir / name).exists() for name in ('test-metrics.json', 'test-predictions.csv', 'errors.csv')):
        raise ValueError('Test evaluation already exists; do not reuse test data for tuning')
    manifest, payload = verified_run(run_dir)
    dataset = load_dataset(Path(csv_path))
    if dataset.sha256 != manifest['dataset_sha256']:
        raise ValueError('Dataset does not match the recorded experiment')
    with (run_dir / 'splits.csv').open(encoding='utf-8', newline='') as stream:
        assignments = list(csv.DictReader(stream))
    known = {r.url: r for r in dataset.records}
    if len(assignments) != len(known) or {r['url'] for r in assignments} != set(known):
        raise ValueError('Saved split does not cover the dataset exactly')
    test_urls = {r['url'] for r in assignments if r['split'] == 'test'}
    rows = tuple(r for r in dataset.records if r.url in test_urls)
    predictions = payload['estimator'].predict(matrix(rows))
    metrics = scores([r.label for r in rows], predictions)
    metrics.update({'synthetic': manifest['synthetic'], 'model_name': manifest['winner'],
                    'dataset_sha256': dataset.sha256,
                    'model_sha256': manifest['model_sha256'],
                    'split_sha256': manifest['split_sha256'],
                    'unsupported_records': sum(unsupported_reason(r.url, manifest['training_coverage']) is not None for r in rows),
                    'metrics_scope': 'Raw classifier predictions; deployment may abstain for unsupported URL categories.'})
    for name, errors_only in [('test-predictions.csv', False), ('errors.csv', True)]:
        with (run_dir / name).open('x', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(['url', 'true_label', 'predicted_label'])
            writer.writerows((r.url, r.label, int(p)) for r, p in zip(rows, predictions) if not errors_only or r.label != p)
    write_json(report, metrics)
    return report


def predict_labels(urls: list[str], manifest: dict, payload: dict) -> list[int | None]:
    """Apply the deployed classifier and its coverage rule to normalized URLs."""
    labels: list[int | None] = [None] * len(urls)
    supported = []
    features = []
    for index, url in enumerate(urls):
        if unsupported_reason(url, manifest['training_coverage']) is None:
            supported.append(index)
            features.append(list(extract_features(url).values()))
    if features:
        predictions = payload['estimator'].predict(features)
        for index, prediction in zip(supported, predictions, strict=True):
            labels[index] = int(prediction)
    return labels


def predict(url: str, model_path: Path) -> dict:
    url = normalize_url(url)
    return predict_normalized(url, *load_prediction_run(model_path))


def predict_normalized(url: str, manifest: dict, payload: dict) -> dict:
    """Build the shared verdict for a normalized URL and a verified run."""
    label = predict_labels([url], manifest, payload)[0]
    if label is None:
        reason = unsupported_reason(url, manifest['training_coverage'])
        return {'url': url, 'predicted_label': None, 'prediction': 'inconclusive',
                'model_name': manifest['winner'], 'synthetic': manifest['synthetic'],
                'reason': reason, 'limitation': 'No phishing or safety verdict was issued for this address.'}
    return {'url': url, 'predicted_label': label, 'prediction': 'phishing' if label else 'legitimate',
            'model_name': manifest['winner'], 'synthetic': manifest['synthetic'],
            'limitation': 'Model estimate only; this is not a guarantee of website safety.'}
