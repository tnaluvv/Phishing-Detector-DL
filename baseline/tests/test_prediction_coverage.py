import csv
import json
from phishing_detector.training import train
from phishing_detector.evaluation import predict


def test_root_only_legitimate_training_cannot_judge_coursera_path(tmp_path):
    source = tmp_path / 'biased.csv'
    with source.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['url', 'label'])
        for i in range(120):
            writer.writerow([f'https://site{i}.com' + ('/login' if i % 2 else ''), i % 2])
    manifest_path = train(source, tmp_path / 'run', synthetic=True)
    result = predict('https://www.coursera.org/learn/cyber-threat-hunting', manifest_path.parent / 'model.joblib')
    assert result['prediction'] == 'inconclusive'
    assert result['predicted_label'] is None
    assert 'training' in result['reason'].lower()
    manifest = json.loads(manifest_path.read_text())
    assert manifest['training_coverage']['path']['0'] == 0


def test_root_slash_has_identical_prediction(training_csv, tmp_path):
    path = train(training_csv, tmp_path / 'run', synthetic=True)
    a = predict('https://www.coursera.org', path.parent / 'model.joblib')
    b = predict('https://www.coursera.org/', path.parent / 'model.joblib')
    assert a == b

def test_batch_keeps_unsupported_urls_in_their_original_positions():
    from sklearn.tree import DecisionTreeClassifier
    from phishing_detector.evaluation import predict_labels
    from phishing_detector.features import extract_features

    samples = ['https://example.test', 'https://example.test/login']
    features = [list(extract_features(url).values()) for url in samples]
    estimator = DecisionTreeClassifier(random_state=0).fit(features, [0, 1])
    manifest = {'training_coverage': {'root': {'0': 5, '1': 5}, 'path': {'0': 5, '1': 5}}}
    query = 'https://example.test/search?q=example'

    assert predict_labels([query, samples[1], query, samples[0]], manifest, {'estimator': estimator}) == [None, 1, None, 0]
    assert predict_labels([query], manifest, {'estimator': estimator}) == [None]
