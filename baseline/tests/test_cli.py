import json
import pytest
from phishing_detector.cli import main
from phishing_detector.training import train
from phishing_detector.evaluation import evaluate, predict


def test_end_to_end(training_csv, tmp_path, capsys):
    run = tmp_path / 'run'
    assert main(['train', '--csv', str(training_csv), '--output', str(run), '--synthetic']) == 0
    capsys.readouterr()
    assert main(['evaluate', '--csv', str(training_csv), '--run', str(run)]) == 0
    report = json.loads((run / 'test-metrics.json').read_text())
    assert report['label_order'] == [0, 1]
    assert sum(map(sum, report['confusion_matrix'])) == report['n_records']
    assert (run / 'test-predictions.csv').exists()
    assert (run / 'errors.csv').exists()
    assert main(['predict', '--url', 'https://example.com', '--model', str(run / 'model.joblib')]) == 0
    result = predict('https://example.com/about', run / 'model.joblib')
    assert result['predicted_label'] in (0, 1)
    assert result['synthetic'] is True
    with pytest.raises(ValueError, match='already'):
        evaluate(training_csv, run)


def test_cli_errors(tmp_path, capsys):
    assert main(['predict', '--url', 'https://example.com', '--model', str(tmp_path / 'missing')]) == 2
    assert 'Error:' in capsys.readouterr().err


@pytest.mark.parametrize('tamper', ['dataset', 'splits', 'model'])
def test_tampering_is_rejected(training_csv, tmp_path, tamper):
    run = tmp_path / 'run'
    train(training_csv, run, synthetic=True)
    path = {'dataset': training_csv, 'splits': run / 'splits.csv', 'model': run / 'model.joblib'}[tamper]
    if tamper == 'dataset':
        path.write_text(path.read_text().replace('site0.com', 'changed.com'))
    else:
        with path.open('ab') as stream:
            stream.write(b'changed')
    with pytest.raises(ValueError):
        evaluate(training_csv, run)
