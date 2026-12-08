import csv
import json
import pytest
from phishing_detector.import_pwd2021 import convert

HEADER = 'INSERT INTO `index` (`rec_id`, `url`, `website`, `result`, `created_date`) VALUES\n'


def source_file(tmp_path, rows):
    path = tmp_path / 'input.sql'
    path.write_text('-- SQL data only\n' + HEADER + ',\n'.join(rows) + ';\n', encoding='utf-8')
    return path


def row(number, url, label=0):
    return f"({number}, '{url}', 'page.html', {label}, '2021-01-01 00:00:00')"


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def test_conversion_normalization_and_provenance(tmp_path):
    source = source_file(tmp_path, [row(1, 'HTTPS://GOOD.COM/'), row(2, 'https://bad.com/login', 1)])
    output = tmp_path / 'out.csv'
    report = convert(source, output)
    assert read_csv(output) == [{'url': 'https://good.com', 'label': '0'}, {'url': 'https://bad.com/login', 'label': '1'}]
    assert report['source_rows'] == 2
    assert report['valid_rows'] == 2
    assert report['label_mapping'] == {'0': 0, '1': 1}
    assert len(report['source_sha256']) == 64
    assert report['license'] == 'CC BY 4.0'
    assert json.loads(output.with_suffix('.provenance.json').read_text()) == report


def test_quoted_sql_values_are_data_and_escapes_are_decoded(tmp_path):
    source = source_file(tmp_path, [row(1, r"https://good.com/a\'b?q=(1,2);DROP-TABLE"), row(2, "https://other.com/it''s")])
    output = tmp_path / 'out.csv'
    convert(source, output)
    assert [r['url'] for r in read_csv(output)] == ["https://good.com/a'b?q=(1,2);DROP-TABLE", "https://other.com/it's"]


def test_invalid_rows_and_unknown_labels_are_rejected(tmp_path):
    source = source_file(tmp_path, [row(1, 'https://good.com'), row(2, 'example.net'), row(3, 'https://bad.com', 2), "(4, 'https://broken.com', 'missing')"])
    output = tmp_path / 'out.csv'
    report = convert(source, output)
    assert len(read_csv(output)) == 1
    assert report['invalid_rows'] == 3
    assert len(read_csv(output.with_suffix('.rejected.csv'))) == 3


def test_conflicting_normalized_urls_are_all_quarantined(tmp_path):
    source = source_file(tmp_path, [row(1, 'https://same.com'), row(2, 'https://same.com/'), row(3, 'HTTPS://SAME.COM/#x', 1), row(4, 'https://keep.com'), row(5, 'https://keep.com/')])
    output = tmp_path / 'out.csv'
    report = convert(source, output)
    assert read_csv(output) == [{'url': 'https://keep.com', 'label': '0'}]
    assert report['conflicting_urls'] == 1
    assert report['conflicting_rows'] == 3
    assert report['duplicates_removed'] == 1
    assert all('conflicting' in r['reason'].lower() for r in read_csv(output.with_suffix('.rejected.csv')))


def test_manual_holdout_excludes_whole_domain_and_retains_original_labels(tmp_path):
    domains = ['coursera.org', 'google.com', 'wikipedia.org', 'github.com', 'example.com']
    source = source_file(tmp_path, [row(1, 'https://keep.com')] + [row(i + 2, 'https://sub.' + domain + '/lesson?q=AbC', 1) for i, domain in enumerate(domains)])
    output = tmp_path / 'out.csv'
    report = convert(source, output)
    assert read_csv(output) == [{'url': 'https://keep.com', 'label': '0'}]
    holdout = read_csv(output.with_suffix('.holdout.csv'))
    assert len(holdout) == report['holdout_rows'] == 5
    assert all(r['label'] == '1' for r in holdout)
    assert set(report['excluded_domains']) == set(domains)


@pytest.mark.parametrize('header', [HEADER.replace('`index`', '`other`'), HEADER.replace('`url`, `website`', '`website`, `url`')])
def test_unexpected_insert_table_or_schema_is_rejected(tmp_path, header):
    source = tmp_path / 'input.sql'
    source.write_text(header + row(1, 'https://good.com') + ';\n')
    with pytest.raises(ValueError, match='INSERT'):
        convert(source, tmp_path / 'out.csv')
    assert not (tmp_path / 'out.csv').exists()


@pytest.mark.parametrize('suffix', ['.csv', '.provenance.json', '.rejected.csv', '.holdout.csv'])
def test_existing_outputs_are_never_overwritten(tmp_path, suffix):
    source = source_file(tmp_path, [row(1, 'https://good.com')])
    output = tmp_path / 'out.csv'
    existing = output.with_suffix(suffix)
    existing.write_text('preserve me')
    with pytest.raises(ValueError, match='exists'):
        convert(source, output)
    assert existing.read_text() == 'preserve me'
