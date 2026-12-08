"""Read PWD2021 phpMyAdmin INSERT data as text, never execute SQL.

This importer deliberately accepts the published format: an INSERT header on
its own line followed by one tuple per physical line. Demonstration domains are
reserved as a separate holdout with source labels intact, not treated as safe.
"""
import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from .artifacts import file_hash
from .urls import domain_group, normalize_url

EXCLUDED_DOMAINS = frozenset({'coursera.org', 'google.com', 'wikipedia.org', 'github.com', 'example.com'})
SOURCE = 'https://data.mendeley.com/datasets/n96ncsr5g4/1'
CITATION = ('Ariyadasa, Subhash; Fernando, Shantha; Fernando, Subha (2021), '
            '"Phishing Websites Dataset", Mendeley Data, V1, doi:10.17632/n96ncsr5g4.1.')
_HEADER = re.compile(
    r'INSERT\s+INTO\s+`index`\s*\(\s*`rec_id`\s*,\s*`url`\s*,\s*`website`\s*,'
    r'\s*`result`\s*,\s*`created_date`\s*\)\s+VALUES\s*', re.IGNORECASE)
_TOKEN = re.compile(r"'(?:[^'\\]|\\.|'')*'|[+-]?\d+|NULL", re.IGNORECASE)


def _decode_string(token: str) -> str:
    value, i = [], 1
    escapes = {'0': '\0', 'b': '\b', 'n': '\n', 'r': '\r', 't': '\t', 'Z': '\x1a'}
    while i < len(token) - 1:
        if token[i] == '\\':
            i += 1
            char = token[i]
            value.append('\\' + char if char in '%_' else escapes.get(char, char))
        elif token[i:i + 2] == "''":
            value.append("'")
            i += 1
        else:
            value.append(token[i])
        i += 1
    return ''.join(value)


def _parse_row(line: str) -> tuple:
    if not line.startswith('(') or not line.endswith(('),', ');')):
        raise ValueError('Malformed SQL tuple or row terminator')
    body, values, position = line[1:-2], [], 0
    while position < len(body):
        while position < len(body) and body[position].isspace():
            position += 1
        match = _TOKEN.match(body, position)
        if not match:
            raise ValueError('Malformed SQL value')
        token = match.group()
        values.append(_decode_string(token) if token.startswith("'") else
                      None if token.upper() == 'NULL' else int(token))
        position = match.end()
        while position < len(body) and body[position].isspace():
            position += 1
        if position == len(body):
            break
        if body[position] != ',' or position + 1 == len(body):
            raise ValueError('Malformed SQL value separator')
        position += 1
    if (len(values) != 5 or type(values[0]) is not int
            or not all(isinstance(values[i], str) for i in (1, 2, 4))):
        raise ValueError('SQL tuple must match rec_id, url, website, result, created_date')
    if type(values[3]) is not int or values[3] not in (0, 1):
        raise ValueError('PWD2021 result label must be 0 or 1')
    return tuple(values)


def _source_rows(source: Path):
    active, found = False, False
    with source.open(encoding='utf-8-sig') as stream:
        for number, raw in enumerate(stream, 1):
            line = raw.strip()
            if not line or line.startswith('--'):
                continue
            if re.match(r'INSERT\b', line, re.IGNORECASE):
                if active or not _HEADER.fullmatch(line):
                    raise ValueError(f'Unexpected INSERT table/schema at line {number}')
                active, found = True, True
            elif active:
                yield number, line
                if line.endswith(';'):
                    active = False
    if active or not found:
        raise ValueError('Missing or unterminated INSERT data')


def _write_csv(path: Path, headers, rows):
    with path.open('x', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(headers)
        writer.writerows(rows)


def convert(source: Path, output: Path) -> dict:
    source, output = Path(source), Path(output)
    provenance = output.with_suffix('.provenance.json')
    rejected = output.with_suffix('.rejected.csv')
    holdout = output.with_suffix('.holdout.csv')
    if any(path.exists() for path in (output, provenance, rejected, holdout)):
        raise ValueError('Import output already exists')
    records, failures, total = defaultdict(list), [], 0
    for source_row, raw in _source_rows(source):
        total += 1
        source_id, raw_url, label = '', raw, ''
        try:
            source_id, raw_url, _, label, _ = _parse_row(raw)
            url = normalize_url(raw_url)
        except ValueError as exc:
            failures.append((source_row, source_id, raw_url, label, str(exc)))
            continue
        records[url].append((source_row, source_id, raw_url, label))
    invalid = len(failures)
    exported, reserved, duplicates, conflicting_urls, conflicting_rows = [], [], 0, 0, 0
    for url, occurrences in records.items():
        labels = {row[3] for row in occurrences}
        if len(labels) > 1:
            conflicting_urls += 1
            conflicting_rows += len(occurrences)
            failures.extend((*row, 'Conflicting labels for normalized URL') for row in occurrences)
            continue
        label = occurrences[0][3]
        duplicates += len(occurrences) - 1
        destination = reserved if domain_group(url) in EXCLUDED_DOMAINS else exported
        destination.append((url, label))
    if not exported:
        raise ValueError('No training URLs remain after import and holdout reservation')
    output.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(output, ['url', 'label'], exported)
    _write_csv(holdout, ['url', 'label'], reserved)
    _write_csv(rejected, ['source_row', 'source_id', 'url', 'label', 'reason'], failures)
    report = {
        'source': SOURCE, 'citation': CITATION, 'license': 'CC BY 4.0',
        'source_format': 'PWD2021 phpMyAdmin index.sql; five-column INSERT tuples; parsed as text only',
        'source_sha256': file_hash(source), 'converted_sha256': file_hash(output),
        'holdout_sha256': file_hash(holdout), 'source_rows': total,
        'valid_rows': len(exported), 'invalid_rows': invalid, 'rejected_rows': len(failures),
        'conflicting_urls': conflicting_urls, 'conflicting_rows': conflicting_rows,
        'duplicates_removed': duplicates, 'holdout_rows': len(reserved),
        'excluded_domains': sorted(EXCLUDED_DOMAINS),
        'holdout_purpose': 'Manual regression holdout excluded from training; original labels retained',
        'label_mapping': {'0': 0, '1': 1},
        'class_counts': {str(label): sum(item[1] == label for item in exported) for label in (0, 1)},
    }
    with provenance.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write('\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(convert(args.source, args.output), indent=2))


if __name__ == '__main__':
    main()
