import json
import pandas as pd
import pytest
from phishing_detector.import_phiusiil import convert


def test_phiusiil_inverts_labels_and_reports_invalid(tmp_path):
    source = tmp_path / 'source.csv'
    pd.DataFrame({'URL': ['https://good.com', 'http://bad.com', 'broken'],
                  'label': [1, 0, 0], 'HTML': ['ignored'] * 3}).to_csv(source, index=False)
    output = tmp_path / 'converted.csv'
    report = convert(source, output)
    rows = pd.read_csv(output)
    assert list(rows.columns) == ['url', 'label']
    assert rows.label.tolist() == [0, 1]
    assert report['invalid_rows'] == 1
    assert json.loads(output.with_suffix('.provenance.json').read_text())['label_mapping'] == {'0': 1, '1': 0}
    with pytest.raises(ValueError):
        convert(source, output)


def test_unknown_labels_fail(tmp_path):
    source = tmp_path / 'source.csv'
    pd.DataFrame({'URL': ['https://good.com'], 'label': [2]}).to_csv(source, index=False)
    with pytest.raises(ValueError):
        convert(source, tmp_path / 'out.csv')
