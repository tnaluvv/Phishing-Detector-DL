"""Validated datasets and reproducible domain-isolated partitions."""
import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from sklearn.model_selection import GroupShuffleSplit
from .urls import normalize_url, domain_group


@dataclass(frozen=True)
class Record:
    url: str
    label: int
    group: str


@dataclass(frozen=True)
class Dataset:
    records: tuple[Record, ...]
    sha256: str
    duplicates_removed: int


def load_dataset(path: Path) -> Dataset:
    records = {}
    duplicates = 0
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if not {'url', 'label'} <= set(fields) or len(fields) != len(set(fields)):
            raise ValueError('CSV requires unique url and label headers')
        for number, row in enumerate(reader, 2):
            try:
                if None in row or row['label'] not in ('0', '1'):
                    raise ValueError('Label must be 0 or 1 and rows must match headers')
                url = normalize_url(row['url'])
                label = int(row['label'])
                if url in records:
                    if records[url].label != label:
                        raise ValueError('Conflicting labels for normalized URL')
                    duplicates += 1
                else:
                    records[url] = Record(url, label, domain_group(url))
            except (ValueError, TypeError) as exc:
                raise ValueError(f'Row {number}: {exc}') from exc
    if not records:
        raise ValueError('Dataset must contain records')
    ordered = tuple(records[url] for url in sorted(records))
    serialized = json.dumps([(r.url, r.label) for r in ordered], ensure_ascii=False, separators=(',', ':'))
    return Dataset(ordered, hashlib.sha256(serialized.encode()).hexdigest(), duplicates)


def split_dataset(dataset: Dataset, seed: int = 42) -> dict[str, tuple[Record, ...]]:
    records = dataset.records
    if len({r.group for r in records}) < 5:
        raise ValueError('At least five independent domain groups are required')
    remaining, test = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=seed).split(
        records, groups=[r.group for r in records]))
    rest = tuple(records[i] for i in remaining)
    train, validation = next(GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed).split(
        rest, groups=[r.group for r in rest]))
    parts = {'train': tuple(rest[i] for i in train), 'validation': tuple(rest[i] for i in validation),
             'test': tuple(records[i] for i in test)}
    if any({r.label for r in part} != {0, 1} for part in parts.values()):
        raise ValueError('Every partition needs both labels; supply more independent data or revise the split explicitly')
    return parts
