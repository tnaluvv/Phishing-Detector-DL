"""Freeze the second external cohort from two checksummed catalogs, without scoring.

Run from the repository root with the project environment. All candidate addresses
are read as data. Only the two fixed provider publications below can be fetched.
"""
import argparse
import csv
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

from collect_external_pilot import FIELDS, digest, save_once
from phishing_detector.import_pwd2021 import EXCLUDED_DOMAINS
from phishing_detector.urls import domain_group, normalize_url


OBSERVED = '2026-11-10'
JPCERT = 'JPCERT/CC confirmed URLs, July 2026'
NCES = 'US NCES IPEDS HD2024 active-institution directory'
SOURCES = {
    JPCERT: {
        'filename': 'jpcert-202607.csv',
        'url': 'https://raw.githubusercontent.com/JPCERTCC/phishurl-list/e19b194b2d23f6c6ab532cf880c99b306992473e/2026/202607.csv',
        'sha256': '4e591f6c63626a18af8c070f8645dae0d8e55f9c29a1ebe2126c739119f0c389',
        'publication_evidence': 'July confirmation file added on 2026-10-16 (commit 2619119bf55ec0ceb87d0589517d7c8159f7a195).',
        'documentation': 'https://github.com/JPCERTCC/phishurl-list',
    },
    NCES: {
        'filename': 'HD2024.zip',
        'url': 'https://nces.ed.gov/ipeds/datacenter/data/HD2024.zip',
        'sha256': 'd98425c123d7c0e872aec6e83960dfb501884818bf17385c340790f3d1f28345',
        'publication_evidence': '2024 survey directory. NCES archive Last-Modified: 2025-09-21 20:40:58 GMT.',
        'documentation': 'https://nces.ed.gov/ipeds/datacenter/DataFiles.aspx?gotoReportId=7&rtid=1&year=2024',
    },
}
SPLITS_SHA = 'f7a0002a7c20ce083bbb8b8147aa53cd410a65ab9c397c43c5e1c4a300f35527'
PILOT_SHA = 'fd14e48c30a3339cc11c266367c39985600186d5b6046a630f6a44961dc17f79'
IPEDS_FIELDS = ('WEBADDR', 'ADMINURL', 'FAIDURL', 'APPLURL', 'NPRICURL', 'VETURL', 'ATHURL', 'DISAURL')
# Published before the comparison: exact, bounded tokens in the once-decoded path.
TOKEN = re.compile(r'(?<![a-z0-9])(?:login|logon|signin|sign-in|auth|authenticate|account|verify|verification)(?![a-z0-9])')


def verified_bytes(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f'Unexpected checksum for {path}. Expected SHA-256 {expected}.')
    return data


def source_bytes(cache, spec):
    path = cache / spec['filename']
    if path.exists():
        return verified_bytes(path, spec['sha256'])
    request = Request(spec['url'], headers={'User-Agent': 'Phishing-URL-Thesis-Cohort/1.0'})
    with urlopen(request, timeout=45) as response:
        data = response.read(4_000_001)
    if digest(data) != spec['sha256']:
        raise ValueError(f"Provider snapshot changed. Supply the pinned {path.name} in {cache}.")
    save_once(path, data)
    return data


def read_csv(data):
    return csv.DictReader(io.StringIO(data.decode('utf-8-sig'), newline=''))


def candidates(cache):
    for row in read_csv(source_bytes(cache, SOURCES[JPCERT])):
        confirmed = datetime.strptime(row['date'], '%Y/%m/%d %H:%M:%S').date()
        if (confirmed.year, confirmed.month) != (2026, 7):
            raise ValueError('Unexpected confirmation month in JPCERT/CC snapshot')
        yield row['URL'], 1, JPCERT, confirmed.isoformat()

    with zipfile.ZipFile(io.BytesIO(source_bytes(cache, SOURCES[NCES]))) as archive:
        for row in read_csv(archive.read('HD2024.csv')):
            if row['CYACTIVE'] != '1':
                continue
            for field in IPEDS_FIELDS:
                raw = row[field]
                if raw.lower().startswith(('https://', 'http://')):
                    yield raw, 0, NCES, OBSERVED


def url_stratum(normalized):
    parts = urlsplit(normalized)
    if TOKEN.search(unquote(parts.path).lower()):
        return 'token'
    return 'query' if parts.query else 'ordinary'


def collect(cache, output, splits, pilot):
    split_rows = read_csv(verified_bytes(splits, SPLITS_SHA))
    prior_groups = {r['group'] for r in split_rows}
    pilot_rows = list(read_csv(verified_bytes(pilot, PILOT_SHA)))
    pilot_groups = {domain_group(r['url']) for r in pilot_rows}
    excluded = prior_groups | pilot_groups | EXCLUDED_DOMAINS
    # One candidate per normalized address within each group and class. Ties retain
    # the earliest observed date followed by the original spelling of the URL.
    by_class = {0: defaultdict(dict), 1: defaultdict(dict)}
    counts = {s: Counter() for s in SOURCES}
    for raw, label, source, date in candidates(cache):
        count = counts[source]
        count['original_candidate_rows'] += 1
        try:
            normalized = normalize_url(raw)
            group = domain_group(normalized)
        except ValueError:
            count['invalid_rows'] += 1
            continue
        if label == 0 and not group.endswith('.edu'):
            count['outside_edu_rows'] += 1
            continue
        if group in excluded:
            count['prior_or_reserved_rows'] += 1
            continue
        members = by_class[label][group]
        if normalized in members:
            count['duplicate_normalized_rows'] += 1
        members[normalized] = min(members.get(normalized, (date, raw)), (date, raw))

    conflicts = by_class[0].keys() & by_class[1].keys()
    for label in (0, 1):
        for group in conflicts:
            del by_class[label][group]
    rows = []
    selections = Counter()
    for label, source in ((0, NCES), (1, JPCERT)):
        groups = by_class[label]
        ranked = sorted(groups, key=lambda group: (digest(group.encode()), group))
        used = set()
        # Fixed caps: enrich ordinary .edu traffic with actual login/account and
        # query controls. Unused token/query places are filled by ordinary links.
        strata = [('token', 25), ('query', 75), ('ordinary', 200)] if label == 0 else [('all', 200)]
        for stratum, limit in strata:
            selected = 0
            for group in ranked:
                if len(used) >= 200 or selected >= limit:
                    break
                if group in used:
                    continue
                options = [u for u in groups[group] if stratum == 'all' or url_stratum(u) == stratum]
                if options:
                    url = min(options, key=lambda u: (digest(u.encode()), u))
                    date, raw = groups[group][url]
                    rows.append((raw, label, source, date))
                    used.add(group)
                    selected += 1
                    selections[f'{label}:{stratum}'] += 1

    csv_file = io.StringIO(newline='')
    writer = csv.writer(csv_file, lineterminator='\n')
    writer.writerow(FIELDS)
    writer.writerows(rows)
    csv_data = csv_file.getvalue().encode('utf-8')
    provenance = {
        'collected_at': OBSERVED,
        'date_semantics': 'Phishing: date of original confirmation. Legitimate: date of access to the NCES archive; the 2024 survey links can predate the July confirmations.',
        'label_evidence': 'Phishing confirmed by JPCERT/CC. Legitimate controls are original absolute HTTP(S) addresses on US .edu domains reported in eight website fields for active NCES institutions. Directory listing is a proxy for legitimacy, without live target verification.',
        'source_scope': 'One Japanese reporting feed and US higher education. Intentional class balance and control enrichment; the rows do not estimate deployment prevalence.',
        'sources': {s: {**SOURCES[s], **dict(counts[s])} for s in SOURCES},
        'institutional_fields': IPEDS_FIELDS,
        'exclusions': {
            'pwd2021_splits_sha256': SPLITS_SHA, 'pwd2021_groups': len(prior_groups),
            'january_input_sha256': PILOT_SHA, 'january_input_rows': len(pilot_rows),
            'january_input_groups': len(pilot_groups), 'reserved_groups': sorted(EXCLUDED_DOMAINS),
            'cross_label_groups_excluded': len(conflicts),
        },
        'selection': 'Exclusions and normalized-URL deduplication precede sampling. Remove entire groups appearing in both classes. Within each stratum rank groups by SHA-256(UTF-8 registered domain), then choose the lowest SHA-256(UTF-8 normalized URL) from that group. Preserve the exact provider URL in the output. One row per group globally. No scores used.',
        'strata': 'Phishing: up to 200 groups without enrichment. Legitimate: first up to 25 groups with a bounded path token, then up to 75 additional groups with a nonempty query and no token, then fill remaining places up to 200 with no-token/no-query groups. Each stage uses still-unselected groups and URLs matching that stage.',
        'token_pattern': TOKEN.pattern,
        'token_input': 'Lowercase URL path after one percent decoding.',
        'eligible_domain_counts': {label: len(groups) for label, groups in by_class.items()},
        'selected_by_stratum': selections, 'class_counts': Counter(r[1] for r in rows),
        'query_rows': Counter(r[1] for r in rows if urlsplit(normalize_url(r[0])).query),
        'token_rows': Counter(r[1] for r in rows if url_stratum(normalize_url(r[0])) == 'token'),
        'csv_sha256': digest(csv_data),
    }
    metadata = (json.dumps(provenance, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
    metadata_path = output.with_suffix('.provenance.json')
    if output == metadata_path:
        raise ValueError('CSV and metadata paths must differ')
    for path, data in ((output, csv_data), (metadata_path, metadata)):
        if path.exists() and path.read_bytes() != data:
            raise ValueError(f'Different content already exists at {path}')
    save_once(metadata_path, metadata)
    save_once(output, csv_data)
    return {'csv_sha256': digest(csv_data), 'provenance_sha256': digest(metadata),
            'class_counts': provenance['class_counts'], 'selected_by_stratum': selections}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-dir', type=Path, default=Path('data/raw/external-followup-2026'))
    parser.add_argument('--output', type=Path, default=Path('data/processed/external-followup-2026.csv'))
    parser.add_argument('--splits', type=Path, default=Path('artifacts/pwd2021-v2/splits.csv'))
    parser.add_argument('--pilot', type=Path, default=Path('data/processed/external-pilot-2026.csv'))
    args = parser.parse_args()
    print(json.dumps(collect(args.raw_dir, args.output, args.splits, args.pilot), indent=2))
