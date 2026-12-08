"""Read local research evidence without loading or executing a model artifact."""
import json
import math
from pathlib import Path

from .contracts import PREPROCESSING_VERSION


def _read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise ValueError('Expected a JSON object')
    return value


def _metrics(value: dict, expected_count: int) -> dict:
    if not isinstance(value, dict) or value.get('label_order') != [0, 1]:
        raise ValueError('Invalid class order')
    count = value.get('n_records')
    matrix, support = value.get('confusion_matrix'), value.get('support')
    if type(count) is not int or count != expected_count or count <= 0:
        raise ValueError('Unexpected sample count')
    if (not isinstance(matrix, list) or len(matrix) != 2
            or any(not isinstance(row, list) or len(row) != 2 for row in matrix)
            or any(type(cell) is not int or cell < 0 for row in matrix for cell in row)):
        raise ValueError('Invalid confusion matrix')
    if (not isinstance(support, dict)
            or any(type(support.get(str(i))) is not int
                   or support[str(i)] != sum(matrix[i]) for i in (0, 1))
            or sum(map(sum, matrix)) != count):
        raise ValueError('Inconsistent class counts')
    tn, fp = matrix[0]
    fn, tp = matrix[1]
    expected = {
        'precision': tp / (tp + fp) if tp + fp else 0.0,
        'recall': tp / (tp + fn) if tp + fn else 0.0,
        'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        'accuracy': (tn + tp) / count,
    }
    for name, derived in expected.items():
        score = value.get(name)
        if (type(score) not in (int, float) or not math.isfinite(score)
                or not 0 <= score <= 1
                or not math.isclose(score, derived, rel_tol=1e-8, abs_tol=1e-8)):
            raise ValueError('Invalid or inconsistent metric')
    return value


def load_research_report(model_path: Path, *, manifest: dict | None = None) -> dict:
    """Return comparable validation/test evidence from the configured run.

    A missing or unusable manifest makes the research view unavailable. An absent
    or mismatched optional test report does not hide valid validation evidence.
    These are experiment records, not verification of an installed model binary.
    """
    run = Path(model_path).parent
    try:
        if manifest is None:
            manifest = _read_json(run / 'manifest.json')
        splits = manifest.get('split_counts')
        validation = manifest.get('validation_metrics')
        fingerprint = manifest.get('dataset_sha256')
        if (manifest.get('schema_version') != 1
                or manifest.get('preprocessing_version') != PREPROCESSING_VERSION
                or type(manifest.get('synthetic')) is not bool
                or not isinstance(fingerprint, str) or len(fingerprint) != 64
                or any(char not in '0123456789abcdef' for char in fingerprint)
                or not isinstance(splits, dict)
                or any(type(splits.get(part)) is not int or splits[part] <= 0
                       for part in ('train', 'validation', 'test'))
                or not isinstance(validation, dict) or not validation
                or not isinstance(manifest.get('winner'), str)
                or manifest['winner'] not in validation):
            raise ValueError('Incomplete experiment metadata')
        for metrics in validation.values():
            _metrics(metrics, splits['validation'])
        populations = {(metrics['support']['0'], metrics['support']['1'])
                       for metrics in validation.values()}
        if len(populations) != 1:
            raise ValueError('Models must be compared on the same validation population')
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise ValueError('Experiment report unavailable. Train a compatible model to view its results.') from exc

    test, notes = None, []
    try:
        candidate = _read_json(run / 'test-metrics.json')
        if (candidate.get('dataset_sha256') != fingerprint
                or any(not isinstance(candidate.get(key), str)
                       or len(candidate[key]) != 64
                       or any(char not in '0123456789abcdef' for char in candidate[key])
                       or candidate[key] != manifest.get(key)
                       for key in ('model_sha256', 'split_sha256'))
                or candidate.get('model_name') != manifest['winner']
                or type(candidate.get('synthetic')) is not bool
                or candidate['synthetic'] != manifest['synthetic']
                or type(candidate.get('unsupported_records')) is not int
                or not 0 <= candidate['unsupported_records'] <= splits['test']):
            raise ValueError('Test report does not match this experiment')
        test = _metrics(candidate, splits['test'])
    except FileNotFoundError:
        notes.append('Held-out test results are not available yet. Validation scores are shown separately.')
    except (OSError, UnicodeError, ValueError, TypeError):
        notes.append('Held-out test results are unavailable because the report is unreadable, inconsistent, or belongs to another experiment.')
    return {
        'model_name': manifest['winner'], 'synthetic': manifest['synthetic'],
        'validation': validation, 'test': test, 'notes': notes,
        'split_counts': {part: splits[part] for part in ('train', 'validation', 'test')},
    }
