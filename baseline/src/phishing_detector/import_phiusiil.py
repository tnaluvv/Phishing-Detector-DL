"""Convert UCI PhiUSIIL labels and retain only URL-derived input."""
import argparse
import json
from pathlib import Path
import pandas as pd
from .artifacts import file_hash, write_json
from .urls import normalize_url


def convert(source: Path, output: Path) -> dict:
    source, output = Path(source), Path(output)
    provenance = output.with_suffix('.provenance.json')
    rejected = output.with_suffix('.rejected.csv')
    if any(path.exists() for path in (output, provenance, rejected)):
        raise ValueError('Import output already exists')
    frame = pd.read_csv(source, usecols=['URL', 'label'], dtype={'URL': str})
    if not frame['label'].isin([0, 1]).all():
        raise ValueError('PhiUSIIL labels must be 0 or 1')
    records, failures = [], []
    for index, row in frame.iterrows():
        try:
            records.append((normalize_url(row['URL']), 1 - int(row['label'])))
        except ValueError as exc:
            failures.append((index + 2, str(row['URL']), str(exc)))
    if not records:
        raise ValueError('No valid URLs remain after import')
    output.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(records, columns=['url', 'label']).to_csv(output, index=False)
    pd.DataFrame(failures, columns=['source_row', 'url', 'reason']).to_csv(rejected, index=False)
    report = {'source': 'https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset',
              'license': 'CC BY 4.0', 'source_sha256': file_hash(source),
              'converted_sha256': file_hash(output), 'source_rows': len(frame),
              'valid_rows': len(records), 'invalid_rows': len(failures), 'label_mapping': {'0': 1, '1': 0}}
    write_json(provenance, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(convert(args.source, args.output), indent=2))


if __name__ == '__main__':
    main()
