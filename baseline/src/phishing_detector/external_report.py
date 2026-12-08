"""Read aggregate external evaluation reports without loading model or URL files."""
from datetime import date
import math
from pathlib import Path
import re

from .research_reports import _read_json


COUNT_FIELDS = (
    'n_records', 'legitimate', 'phishing', 'true_negatives', 'false_positives',
    'true_positives', 'false_negatives', 'inconclusive_legitimate', 'inconclusive_phishing',
)
CATEGORIES = ('root', 'path', 'query')
EXCLUSIONS = ('duplicates', 'conflicts', 'overlap', 'reserved')


def _counts(values, fields):
    if not isinstance(values, dict) or any(
        type(values.get(key)) is not int or values[key] < 0 for key in fields
    ):
        raise ValueError('Invalid row counts')


def _validate_summary(summary):
    _counts(summary, COUNT_FIELDS)
    legitimate = summary['true_negatives'] + summary['false_positives'] + summary['inconclusive_legitimate']
    phishing = summary['true_positives'] + summary['false_negatives'] + summary['inconclusive_phishing']
    count = summary['n_records']
    if (summary['legitimate'], summary['phishing'], count) != (legitimate, phishing, legitimate + phishing):
        raise ValueError('Verdict counts do not match the class totals')

    coverage = summary['coverage']
    if count == 0:
        if coverage is not None:
            raise ValueError('Empty category has a coverage score')
    else:
        decided = count - summary['inconclusive_legitimate'] - summary['inconclusive_phishing']
        if type(coverage) not in (int, float) or not math.isclose(coverage, decided / count):
            raise ValueError('Coverage does not match the verdict counts')


def _validate_report(report, manifest, name):
    if (type(report.get('schema_version')) is not int or report['schema_version'] != 1
            or report.get('name') != name or report.get('model_name') != manifest['winner']
            or type(report.get('synthetic')) is not bool or report['synthetic'] is not manifest['synthetic']):
        raise ValueError('Report belongs to another experiment')
    fingerprints = {
        'training_dataset_sha256': 'dataset_sha256',
        'model_sha256': 'model_sha256',
        'split_sha256': 'split_sha256',
    }
    for key in (*fingerprints, 'input_sha256'):
        value = report.get(key)
        if not isinstance(value, str) or not re.fullmatch(r'[a-f0-9]{64}', value):
            raise ValueError('Invalid fingerprint')
        if key in fingerprints and value != manifest.get(fingerprints[key]):
            raise ValueError('Fingerprints do not match the selected run')

    overall = report['overall']
    _validate_summary(overall)
    _counts(report, ('input_rows',))
    excluded = report['exclusions']
    _counts(excluded, EXCLUSIONS)
    if (min(overall['legitimate'], overall['phishing']) == 0
            or report['input_rows'] != overall['n_records'] + sum(excluded[k] for k in EXCLUSIONS)):
        raise ValueError('Invalid external sample population')

    groups = report['by_category']
    if not isinstance(groups, dict) or set(groups) != set(CATEGORIES):
        raise ValueError('Invalid set of URL categories')
    for group in groups.values():
        _validate_summary(group)
    if any(sum(group[k] for group in groups.values()) != overall[k] for k in COUNT_FIELDS):
        raise ValueError('Category counts do not match overall totals')

    if not isinstance(report['sources'], list):
        raise ValueError('Invalid provenance')
    by_label = [0, 0]
    for source in report['sources']:
        _counts(source, ('label', 'n_records'))
        label = source['label']
        if (label not in (0, 1) or not isinstance(source['source'], str) or not source['source'].strip()
                or not source['n_records'] or date.fromisoformat(source['first_observed'])
                > date.fromisoformat(source['last_observed'])):
            raise ValueError('Invalid provenance')
        by_label[label] += source['n_records']
    if by_label != [overall['legitimate'], overall['phishing']]:
        raise ValueError('Source counts do not match the class totals')


def load_external_reports(model_path: Path, *, manifest: dict | None = None) -> tuple[dict, int]:
    """Return valid published cohorts by name and the number of unusable reports."""
    run = Path(model_path).parent
    published = sorted(path for path in (run / 'external').glob('*/report.json')
                       if not path.parent.name.startswith('.'))
    if not published:
        return {}, 0
    errors = (OSError, UnicodeError, ValueError, TypeError, KeyError, OverflowError)
    try:
        if manifest is None:
            manifest = _read_json(run / 'manifest.json')
    except errors:
        return {}, len(published)

    reports, invalid = {}, 0
    for path in published:
        name = path.parent.name
        try:
            if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}', name):
                raise ValueError('Invalid evaluation name')
            report = _read_json(path)
            _validate_report(report, manifest, name)
            reports[name] = report
        except errors:
            invalid += 1
    return reports, invalid
