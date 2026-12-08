import csv
import pytest
from phishing_detector.data import load_dataset, split_dataset


def write_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['url', 'label'])
        writer.writerows(rows)
    return path


@pytest.fixture
def dataset_csv(tmp_path):
    return write_csv(tmp_path / 'input.csv', [
        (f'https://site{i}.com/' + ('login-123?verify=1' if i % 2 else 'about'), i % 2)
        for i in range(80)
    ])


def test_deduplication_and_conflict(tmp_path):
    path = write_csv(tmp_path / 'x.csv', [('HTTPS://EXAMPLE.COM/#a', 0), ('https://example.com/', 0)])
    dataset = load_dataset(path)
    assert len(dataset.records) == 1
    assert dataset.duplicates_removed == 1
    write_csv(path, [('https://example.com/', 0), ('HTTPS://EXAMPLE.COM/#x', 1)])
    with pytest.raises(ValueError, match='[Cc]onflict'):
        load_dataset(path)


@pytest.mark.parametrize('content', ['', 'url,label\n', 'url,url,label\na,b,0',
    'wrong,label\na,0', 'url,label\nhttps://x.com,2', 'url,label\n,0',
    'url,label\nhttps://x.com,', 'url,label\ninvalid,0', 'url,label\nhttps://x.com,0,extra'])
def test_bad_csv_rejected(tmp_path, content):
    path = tmp_path / 'bad.csv'
    path.write_text(content, encoding='utf-8')
    with pytest.raises(ValueError):
        load_dataset(path)


def test_partition_integrity_and_reproducibility(dataset_csv):
    dataset = load_dataset(dataset_csv)
    parts = split_dataset(dataset)
    assert parts == split_dataset(dataset)
    assert set(parts) == {'train', 'validation', 'test'}
    groups = [{r.group for r in part} for part in parts.values()]
    assert not groups[0] & groups[1] and not groups[0] & groups[2] and not groups[1] & groups[2]
    assert sorted(r.url for part in parts.values() for r in part) == sorted(r.url for r in dataset.records)
    assert all({r.label for r in part} == {0, 1} for part in parts.values())


def test_fingerprint_ignores_row_order(tmp_path):
    rows = [('https://a.com', 0), ('https://b.com', 1)]
    a = load_dataset(write_csv(tmp_path / 'a.csv', rows))
    b = load_dataset(write_csv(tmp_path / 'b.csv', list(reversed(rows))))
    assert a.sha256 == b.sha256


def test_insufficient_or_single_class_groups_rejected(tmp_path):
    for rows in [[('https://a.com', 0), ('https://b.com', 1)],
                 [(f'https://site{i}.com', 0) for i in range(20)]]:
        with pytest.raises(ValueError):
            split_dataset(load_dataset(write_csv(tmp_path / 'x.csv', rows)))
