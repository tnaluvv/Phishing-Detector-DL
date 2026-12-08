"""Recreate the November 2026 external URL pilot from pinned provider snapshots.

Only the three fixed source publications below are fetched. Listed URLs are data.
Run with the project's Python environment from the repository root.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

from phishing_detector.urls import domain_group, normalize_url


OBSERVED = '2026-11-10'
REVISION = 'e19b194b2d23f6c6ab532cf880c99b306992473e'
SOURCES = {
    'JPCERT/CC confirmed URLs, January 2026': (
        'jpcert-202601.csv',
        f'https://raw.githubusercontent.com/JPCERTCC/phishurl-list/{REVISION}/2026/202601.csv',
        '4f32ac3f1f0a371a8578d2420984360d71f909ee921fb4d0ec653ff7ddcee368',
    ),
    'Japan FSA regional bank disclosure pages': (
        'fsa-regional-banks.xlsx',
        'https://www.fsa.go.jp/policy/chusho/shihyou/zenkoku/2026-1.xlsx',
        '14ae5af45a6d46509beec3976c2c6a936dce9de8593b05528b211b2b9678650a',
    ),
    'Regional Banks Association of Japan directory': (
        'bank-directory.html',
        'https://www.chiginkyo.or.jp/regional_banks/list/',
        'a6489f0ee940b0cca79ef6ad86a50beb547cce23c2d1990896d8842053eda771',
    ),
}
FIELDS = ('url', 'label', 'source', 'observed_at')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save_once(path, data):
    """Publish complete bytes; reruns reuse a byte-identical existing file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as staging:
        temporary = Path(staging) / 'content'
        temporary.write_bytes(data)
        try:
            path.hardlink_to(temporary)
        except FileExistsError:
            if path.read_bytes() != data:
                raise ValueError(f'Different content already exists at {path}')


def snapshot(cache, source):
    name, location, expected = SOURCES[source]
    path = cache / name
    if path.is_file():
        data = path.read_bytes()
    else:
        request = Request(location, headers={'User-Agent': 'Phishing-URL-Thesis-Pilot/1.0'})
        with urlopen(request, timeout=45) as response:
            data = response.read(4_000_001)
    if digest(data) != expected:
        raise ValueError(f'Source {name} has changed. Supply the original snapshot with SHA-256 {expected} in {cache}.')
    if not path.exists():
        save_once(path, data)
    return data


def phishing_addresses(data):
    rows = csv.DictReader(io.StringIO(data.decode('utf-8-sig'), newline=''))
    for row in rows:
        date = datetime.strptime(row['date'], '%Y/%m/%d %H:%M:%S').date()
        if (date.year, date.month) != (2026, 1):
            raise ValueError('Unexpected confirmation month in JPCERT/CC snapshot')
        yield row['URL'], date.isoformat()


def disclosure_addresses(data):
    # The FSA's March 2026 table labels column H "Disclosure (Web)".
    ns = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(io.BytesIO(data)) as workbook:
        strings = ET.fromstring(workbook.read('xl/sharedStrings.xml'))
        values = [''.join(t.text or '' for t in node.findall('.//s:t', ns)) for node in strings]
        sheet = ET.fromstring(workbook.read('xl/worksheets/sheet1.xml'))
    for cell in sheet.findall('.//s:c', ns):
        if cell.get('t') == 's' and re.fullmatch(r'H[0-9]+', cell.attrib['r']):
            value = values[int(cell.findtext('s:v', namespaces=ns))].strip()
            if value.startswith(('https://', 'http://')):
                yield value, OBSERVED


class BankDirectory(HTMLParser):
    """Member-site links appear in the definition terms of the bank directory."""
    def __init__(self):
        super().__init__()
        self.in_term = False
        self.addresses = []

    def handle_starttag(self, tag, attrs):
        if tag == 'dt':
            self.in_term = True
        elif self.in_term and tag == 'a':
            url = dict(attrs).get('href', '')
            if url.startswith(('http://', 'https://')):
                self.addresses.append((url, OBSERVED))

    def handle_endtag(self, tag):
        if tag == 'dt':
            self.in_term = False


def member_addresses(data):
    parser = BankDirectory()
    parser.feed(data.decode('utf-8'))
    return parser.addresses


def collect(cache, output):
    sources = list(SOURCES)
    records = []
    counts = Counter()
    invalid = Counter()
    for source, label, parse in zip(sources, (1, 0, 0), (phishing_addresses, disclosure_addresses, member_addresses)):
        for raw, date in parse(snapshot(cache, source)):
            counts[source] += 1
            try:
                normalized = normalize_url(raw)
            except ValueError:
                invalid[source] += 1
                continue
            records.append((normalized, label, source, date, raw))

    labels = {}
    for normalized, label, *_ in records:
        labels.setdefault(normalized, set()).add(label)
    conflicting_urls = {url for url, values in labels.items() if len(values) > 1}
    # Ranking is fixed in advance, independent of the model, verdicts and PWD2021.
    records.sort(key=lambda row: (digest(row[0].encode('utf-8')), row[2], row[3], row[4]))
    rows = []
    groups = {0: set(), 1: set()}
    for normalized, label, source, date, raw in records:
        if normalized in conflicting_urls or (label == 1 and len(groups[1]) >= 200):
            continue
        group = domain_group(normalized)
        if group not in groups[label]:
            groups[label].add(group)
            rows.append((raw, label, source, date))

    buffer = io.StringIO(newline='')
    writer = csv.writer(buffer, lineterminator='\n')
    writer.writerow(FIELDS)
    writer.writerows(rows)
    csv_data = buffer.getvalue().encode('utf-8')
    provenance = {
        'observed_at': OBSERVED,
        'date_semantics': 'Phishing: date JPCERT/CC confirmed the URL. Legitimate: date the official directory snapshot was collected.',
        'sampling': 'Ascending SHA-256 of normalized URL; one address per class and registered domain; all eligible legitimate domains and up to 200 phishing domains before PWD2021 overlap exclusions.',
        'sources': {name: {'snapshot_url': url, 'filename': filename, 'sha256': expected,
                           'candidates': counts[name], 'invalid': invalid[name]}
                    for name, (filename, url, expected) in SOURCES.items()},
        'conflicting_urls_excluded': len(conflicting_urls),
        'class_counts': {label: len(domains) for label, domains in groups.items()},
        'csv_sha256': digest(csv_data),
    }
    metadata = (json.dumps(provenance, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
    metadata_path = output.with_suffix('.provenance.json')
    if metadata_path == output:
        raise ValueError('CSV and provenance paths must be distinct')
    # Check both existing siblings before publishing either one.
    for path, content in ((output, csv_data), (metadata_path, metadata)):
        if path.exists() and path.read_bytes() != content:
            raise ValueError(f'Different content already exists at {path}')
    save_once(metadata_path, metadata)
    save_once(output, csv_data)
    return provenance


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-dir', type=Path, default=Path('data/raw/external-pilot-2026'))
    parser.add_argument('--output', type=Path, default=Path('data/processed/external-pilot-2026.csv'))
    args = parser.parse_args()
    print(json.dumps(collect(args.raw_dir, args.output), indent=2))
