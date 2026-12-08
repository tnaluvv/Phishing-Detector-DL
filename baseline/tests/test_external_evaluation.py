import csv
import json
from collections import Counter

import pytest

from phishing_detector.cli import main
from phishing_detector.evaluation import predict
from phishing_detector.training import train


def write_input(path, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['url', 'label', 'source', 'observed_at'])
        writer.writerows(rows)


def arguments(source, run, name='pilot'):
    return ['evaluate-external', '--csv', str(source), '--run', str(run), '--name', name]


@pytest.fixture(scope='module')
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp('external-model')
    source = folder / 'training.csv'
    with source.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['url', 'label'])
        for i in range(120):
            writer.writerow([f'https://site{i}.com' + ('/login' if i % 2 else '/about'), i % 2])
    return train(source, folder / 'run', synthetic=True).parent


def test_cli_external_reports_checker_decisions_and_excludes_seen_domains(run, tmp_path):
    date = '2026-10-01'
    with (run / 'splits.csv').open(newline='', encoding='utf-8') as stream:
        original = {row['split']: row['group'] for row in csv.DictReader(stream)}
    assert len(original) == 3
    records = [
        ('https://new-site.net/about', 0, 'publisher', date),
        ('https://NEW-SITE.net/about#section', 0, 'publisher', date),
        ('https://new-site.net/search?q=1', 0, 'publisher', date),
        ('https://new-landing.net/login', 1, 'incident-list', date),
        ('https://new-landing.net/search?q=1', 1, 'incident-list', date),
        ('https://disputed.net', 0, 'publisher', date),
        ('https://disputed.net/', 1, 'incident-list', date),
        ('https://www.google.com/something', 0, 'publisher', date),
        *((f'https://sub.{group}/never-seen-before', 0, 'publisher', date)
          for group in original.values()),
    ]
    source = tmp_path / 'input.csv'
    write_input(source, records)
    assert main(arguments(source, run)) == 0
    output = run / 'external' / 'pilot'
    report = json.loads((output / 'report.json').read_text())
    assert report['input_rows'] == len(records)
    assert report['exclusions'] == {'duplicates': 1, 'conflicts': 2, 'overlap': 3, 'reserved': 1}
    assert report['overall']['n_records'] == 4
    assert report['overall']['inconclusive_legitimate'] == report['overall']['inconclusive_phishing'] == 1
    assert report['overall']['coverage'] == .5
    assert report['by_category']['query']['accuracy'] is None
    assert report['by_category']['root']['coverage'] is None
    assert sum(entry['n_records'] for entry in report['sources']) == 4
    with (output / 'predictions.csv').open(encoding='utf-8', newline='') as stream:
        decisions = list(csv.DictReader(stream))
    assert len(decisions) == 4
    for row in decisions:
        expected = predict(row['url'], run / 'model.joblib')['prediction']
        assert row['prediction'] == expected
    counts = Counter((row['label'], row['prediction']) for row in decisions)
    for key, pair in (
        ('true_positives', ('1', 'phishing')), ('false_negatives', ('1', 'legitimate')),
        ('false_positives', ('0', 'phishing')), ('true_negatives', ('0', 'legitimate')),
    ):
        assert report['overall'][key] == counts[pair]
    with (output / 'exclusions.csv').open(encoding='utf-8', newline='') as stream:
        assert len(list(csv.DictReader(stream))) == len(records) - 4
    result_bytes = (output / 'report.json').read_bytes()
    assert main(arguments(source, run)) == 2
    assert (output / 'report.json').read_bytes() == result_bytes


@pytest.mark.parametrize('failure', ['missing-class', 'bad-date', 'bad-label', 'missing-source',
                                     'invalid-url', 'unsafe-name'])
def test_invalid_external_experiment_does_not_publish(run, tmp_path, failure):
    source = tmp_path / 'input.csv'
    trials = {
        'missing-class': ('https://site12.com/login', 1, 'new-feed', '2026-10-01'),
        'bad-date': ('https://new-phish.net/login', 1, 'new-feed', '2026-02-30'),
        'bad-label': ('https://new-phish.net/login', 'phishing', 'new-feed', '2026-10-01'),
        'missing-source': ('https://new-phish.net/login', 1, '   ', '2026-10-01'),
        'invalid-url': ('httpx://new-phish.net/', 1, 'new-feed', '2026-10-01'),
        'unsafe-name': ('https://new-phish.net/login', 1, 'new-feed', '2026-10-01'),
    }
    write_input(source, [('https://new-legit.net/path', 0, 'official', '2026-10-01'), trials[failure]])
    name = '../escape' if failure == 'unsafe-name' else failure
    assert main(arguments(source, run, name)) == 2
    assert not (run / 'external' / name / 'report.json').exists()


def test_malformed_csv_header_is_a_cli_data_error(run, tmp_path, capsys):
    source = tmp_path / 'damaged.csv'
    source.write_text('"unfinished header\n', encoding='utf-8')
    assert main(arguments(source, run, 'broken-csv')) == 2
    assert 'CSV' in capsys.readouterr().err


def test_interrupted_publication_can_retry(run, tmp_path, monkeypatch):
    from phishing_detector import external_evaluation

    source = tmp_path / 'input.csv'
    write_input(source, [('https://official-new.net/path', 0, 'official', '2026-10-01'),
                         ('https://incident-new.net/path', 1, 'incident', '2026-10-01')])

    def interrupt(path, report):
        path.write_text('partial', encoding='utf-8')
        raise OSError('I/O interrupted')

    with monkeypatch.context() as patch:
        patch.setattr(external_evaluation, 'write_json', interrupt)
        assert main(arguments(source, run, 'retry')) == 2
    assert not (run / 'external' / 'retry').exists()
    assert main(arguments(source, run, 'retry')) == 0
