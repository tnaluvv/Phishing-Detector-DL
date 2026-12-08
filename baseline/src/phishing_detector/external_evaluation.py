"""Evaluate a frozen run on independently labelled URL observations."""
import csv
import hashlib
import io
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory

from .artifacts import verified_run, write_json
from .coverage import url_category
from .evaluation import predict_labels
from .import_pwd2021 import EXCLUDED_DOMAINS
from .urls import domain_group, normalize_url


@dataclass(frozen=True)
class Observation:
    row: int
    url: str
    label: int
    source: str
    observed_at: str


def _read_observations(input_bytes):
    reader = csv.DictReader(io.StringIO(input_bytes.decode('utf-8-sig'), newline=''), strict=True)
    observations = defaultdict(list)
    try:
        fields = reader.fieldnames or []
        required = {'url', 'label', 'source', 'observed_at'}
        if not required.issubset(fields) or len(fields) != len(set(fields)):
            raise ValueError('External CSV requires unique url, label, source and observed_at headers')
        for number, row in enumerate(reader, 2):
            try:
                if None in row or None in row.values() or row['label'] not in ('0', '1'):
                    raise ValueError('Labels must be 0 or 1 and row widths must match the headers')
                source = row['source'].strip()
                if not source or not source.isprintable():
                    raise ValueError('Source must be a nonempty printable identifier')
                observed = row['observed_at']
                if date.fromisoformat(observed).isoformat() != observed:
                    raise ValueError('observed_at must be a date in YYYY-MM-DD format')
                url = normalize_url(row['url'])
                observations[url].append(Observation(number, url, int(row['label']), source, observed))
            except ValueError as exc:
                raise ValueError(f'External CSV row {number}: {exc}') from exc
    except csv.Error as exc:
        raise ValueError(f'Malformed external CSV near line {reader.line_num}: {exc}') from exc
    return observations


def _select_observations(observations, previous_domains):
    selected = []
    excluded = []
    for url, matches in sorted(observations.items()):
        if len({record.label for record in matches}) > 1:
            excluded.extend((record, 'conflicts') for record in matches)
            continue

        # A repeated URL receives one vote. Keep its earliest dated source evidence.
        first, *copies = sorted(matches, key=lambda row: (row.observed_at, row.source, row.row))
        excluded.extend((record, 'duplicates') for record in copies)
        group = domain_group(url)
        if group in EXCLUDED_DOMAINS:
            excluded.append((first, 'reserved'))
        elif group in previous_domains:
            excluded.append((first, 'overlap'))
        else:
            selected.append(first)
    if {record.label for record in selected} != {0, 1}:
        raise ValueError('External evaluation requires both classes after exclusions')
    return selected, excluded


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _summarize(decisions):
    counts = Counter((record.label, label) for record, label in decisions)
    tn, fp = counts[0, 0], counts[0, 1]
    fn, tp = counts[1, 0], counts[1, 1]
    legitimate = tn + fp + counts[0, None]
    phishing = fn + tp + counts[1, None]
    decided = tn + fp + fn + tp
    return {
        'n_records': legitimate + phishing,
        'legitimate': legitimate, 'phishing': phishing,
        'true_positives': tp, 'false_negatives': fn,
        'false_positives': fp, 'true_negatives': tn,
        'inconclusive_legitimate': counts[0, None], 'inconclusive_phishing': counts[1, None],
        'coverage': _ratio(decided, legitimate + phishing),
        'precision': _ratio(tp, tp + fp), 'recall': _ratio(tp, tp + fn),
        'f1': _ratio(2 * tp, 2 * tp + fp + fn), 'accuracy': _ratio(tn + tp, decided),
    }


def _summarize_sources(selected):
    observation_dates = defaultdict(list)
    for record in selected:
        observation_dates[record.source, record.label].append(record.observed_at)
    return [
        {'source': source, 'label': label, 'n_records': len(dates),
         'first_observed': min(dates), 'last_observed': max(dates)}
        for (source, label), dates in sorted(observation_dates.items())
    ]


def _write_details(folder, decisions, excluded):
    fields = ('input_row', 'url', 'label', 'source', 'observed_at')
    with (folder / 'predictions.csv').open('x', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow((*fields, 'category', 'prediction'))
        names = {0: 'legitimate', 1: 'phishing', None: 'inconclusive'}
        for record, prediction in decisions:
            writer.writerow((record.row, record.url, record.label, record.source, record.observed_at,
                             url_category(record.url), names[prediction]))
    with (folder / 'exclusions.csv').open('x', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow((*fields, 'reason'))
        for record, reason in excluded:
            writer.writerow((record.row, record.url, record.label, record.source, record.observed_at, reason))


def evaluate_external(csv_path: Path, run_dir: Path, name: str) -> Path:
    """Publish a new named evaluation after successful scoring and artifact writes."""
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', name) or PureWindowsPath(name).is_reserved():
        raise ValueError('Name must be a portable directory name of up to 80 letters, digits, underscores or hyphens')
    run_dir = Path(run_dir)
    destination = run_dir / 'external' / name
    if destination.exists():
        raise ValueError('An external evaluation with this name already exists')
    manifest, payload = verified_run(run_dir)
    with (run_dir / 'splits.csv').open(encoding='utf-8', newline='') as stream:
        previous_domains = {assignment['group'] for assignment in csv.DictReader(stream)}
    raw = Path(csv_path).read_bytes()
    observations = _read_observations(raw)
    selected, excluded = _select_observations(observations, previous_domains)
    labels = predict_labels([record.url for record in selected], manifest, payload)
    decisions = list(zip(selected, labels, strict=True))
    by_category = defaultdict(list)
    for record, label in decisions:
        by_category[url_category(record.url)].append((record, label))
    exclusions = Counter(reason for _, reason in excluded)
    report = {
        'schema_version': 1, 'name': name, 'synthetic': manifest['synthetic'],
        'model_name': manifest['winner'], 'model_sha256': manifest['model_sha256'],
        'split_sha256': manifest['split_sha256'], 'training_dataset_sha256': manifest['dataset_sha256'],
        'input_sha256': hashlib.sha256(raw).hexdigest(), 'input_rows': len(selected) + len(excluded),
        'exclusions': {reason: exclusions[reason] for reason in ('duplicates', 'conflicts', 'overlap', 'reserved')},
        'sources': _summarize_sources(selected), 'overall': _summarize(decisions),
        'by_category': {name: _summarize(by_category[name]) for name in ('root', 'path', 'query')},
        'metrics_scope': 'Precision, recall, F1 and accuracy use decided URLs. Coverage includes all eligible URLs.',
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix='.external-') as staging:
        completed = Path(staging) / 'completed'
        completed.mkdir()
        _write_details(completed, decisions, excluded)
        write_json(completed / 'report.json', report)
        completed.rename(destination)
    return destination / 'report.json'
