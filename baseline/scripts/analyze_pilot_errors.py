"""Reproduce the aggregate error profiles of the frozen Japanese pilot, offline."""
import csv
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from experiment_path_token import has_path_token
from phishing_detector.artifacts import file_hash, verified_run
from phishing_detector.coverage import url_category
from phishing_detector.evaluation import predict_labels
from phishing_detector.external_report import load_external_reports
from phishing_detector.urls import domain_group, normalize_url


RUN = Path('artifacts/pwd2021-v2')
PILOT = 'japan-2026-pilot'
INPUT = Path('data/processed/external-pilot-2026.csv')
PREDICTION_SHA256 = 'ccd014a53d0ab54fdfc2080193c6f79782dec8a2845e8b517458de709f3f2bab'


def csv_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def verified_predictions():
    manifest, payload = verified_run(RUN)
    reports, _ = load_external_reports(RUN / 'model.joblib')
    report = reports[PILOT]
    if file_hash(INPUT) != report['input_sha256']:
        raise ValueError('External input differs from the published run')
    inputs = csv_rows(INPUT)
    path = RUN / 'external' / PILOT / 'predictions.csv'
    if file_hash(path) != PREDICTION_SHA256:
        raise ValueError('Prediction rows differ from the frozen pilot')
    rows = csv_rows(path)
    if len(rows) != report['overall']['n_records'] or len(inputs) != report['input_rows']:
        raise ValueError('External population differs from the published run')

    groups = set()
    counts = Counter()
    predictions = predict_labels([row['url'] for row in rows], manifest, payload)
    for row, prediction in zip(rows, predictions, strict=True):
        index = int(row['input_row']) - 2
        if not 0 <= index < len(inputs):
            raise ValueError('Invalid input row reference')
        ref = inputs[index]
        url = normalize_url(ref['url'])
        group = domain_group(url)
        if (row['url'] != url or group in groups or row['category'] != url_category(url)
                or any(row[field] != ref[field] for field in ('source', 'observed_at', 'label'))):
            raise ValueError('URL, reference evidence or domain uniqueness differs from pilot')
        if prediction is None:
            raise ValueError('The original pilot has complete coverage')
        verdict = 'phishing' if prediction == 1 else 'legitimate'
        if row['prediction'] != verdict:
            raise ValueError('Could not reproduce a saved pilot prediction')
        groups.add(group)
        counts[(int(ref['label']), prediction)] += 1
    confusion = {(0, 0): 'true_negatives', (0, 1): 'false_positives',
                 (1, 0): 'false_negatives', (1, 1): 'true_positives'}
    if any(counts[key] != report['overall'][field] for key, field in confusion.items()):
        raise ValueError('Class outcomes differ from the external report')
    return rows, PREDICTION_SHA256


def describe(rows):
    profiles = {}
    for row in rows:
        url = row['url']
        category = row['category']
        host = urlsplit(url).hostname
        slices = [category]
        if category == 'root':
            marked = '-' in url or any(char.isdigit() for char in url)
            slices.append('root with digit or hyphen' if marked else 'root without digit or hyphen')
        if category == 'path':
            slices.append('path with candidate token' if has_path_token(url) else 'path without candidate token')
            slices.append('path with hyphen' if '-' in url else 'path without hyphen')
        if host.count('.') == 3:
            slices.append('hostname with exactly three dots')
        if host.startswith('www.'):
            slices.append('hostname starts with www.')
        for name in slices:
            counts = profiles.setdefault(name, Counter())
            phishing = row['label'] == '1'
            alarm = row['prediction'] == 'phishing'
            counts['phishing' if phishing else 'legitimate'] += 1
            counts['missed_phishing'] += int(phishing and not alarm)
            counts['false_alarms'] += int(not phishing and alarm)
    return {name: {key: counts[key] for key in ('phishing', 'missed_phishing', 'legitimate', 'false_alarms')}
            for name, counts in profiles.items()}


if __name__ == '__main__':
    records, fingerprint = verified_predictions()
    print(json.dumps({'pilot': PILOT, 'prediction_sha256': fingerprint, 'profiles': describe(records)}, indent=2))
