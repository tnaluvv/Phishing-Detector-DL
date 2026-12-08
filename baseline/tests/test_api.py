from fastapi.testclient import TestClient
import pytest

from phishing_detector.api import create_app
from phishing_detector.evaluation import predict
from phishing_detector.training import train


def test_api_serves_the_verified_run_for_its_lifetime(training_csv, tmp_path):
    run = tmp_path / 'run'
    train(training_csv, run, synthetic=True)
    urls = [
        'https://www.coursera.org/learn/cyber-threat-hunting',
        'http://secure-account-verify-login.test/login?account=123456&verify=1',
        'https://www.coursera.org/',
        'https://www.coursera.org',
    ]
    model = run / 'model.joblib'
    expected = [predict(url, model) for url in urls]
    with TestClient(create_app(model)) as client:
        assert client.get('/api/v1/health').json() == {'model_ready': True}
        # This process should keep serving the model it verified at startup.
        model.rename(run / 'moved.joblib')
        answers = [client.post('/api/v1/check', json={'url': url}) for url in urls]
    for response, prediction, hostname in zip(answers, expected, [
        'www.coursera.org', 'secure-account-verify-login.test', 'www.coursera.org', 'www.coursera.org'
    ], strict=True):
        assert response.status_code == 200
        assert response.headers['Cache-Control'] == 'no-store'
        assert response.json() == {
            'normalized_url': prediction['url'],
            'hostname': hostname,
            'verdict': prediction['prediction'],
            'model_name': prediction['model_name'],
            'synthetic': True,
            'reason': prediction.get('reason'),
            'limitation': prediction['limitation'],
        }
    assert answers[-2].json() == answers[-1].json()


def test_api_preserves_an_inconclusive_result(training_csv, tmp_path):
    # Keep only root and path examples so the deployed rule abstains on queries.
    rows = training_csv.read_text().splitlines()
    training_csv.write_text('\n'.join(row for row in rows if '?' not in row) + '\n')
    run = tmp_path / 'run'
    train(training_csv, run, synthetic=True)
    model = run / 'model.joblib'
    address = 'https://example.test/course?q=1'
    expected = predict(address, model)
    with TestClient(create_app(model)) as client:
        result = client.post('/api/v1/check', json={'url': address})
    assert result.status_code == 200
    assert result.json()['verdict'] == 'inconclusive'
    assert result.json()['reason'] == expected['reason']


def test_checker_does_not_classify_its_own_loopback_url(training_csv, tmp_path):
    run = tmp_path / 'run'
    train(training_csv, run, synthetic=True)
    url = 'http://127.0.0.1:5173/checker'
    with TestClient(create_app(run / 'model.joblib')) as client:
        response = client.post('/api/v1/check', json={'url': url})
    assert response.status_code == 200
    body = response.json()
    assert body['verdict'] == 'inconclusive'
    assert body['hostname'] == '127.0.0.1' and body['normalized_url'] == url
    assert 'local' in body['reason'].lower()


@pytest.mark.parametrize('body', [
    {}, {'url': 123}, {'url': 'file:///tmp/invalid'}, {'url': ''},
    {'url': 'https://example.test', 'model_path': 'untrusted.joblib'},
])
def test_api_rejects_invalid_input_with_a_plain_message(body, tmp_path):
    with TestClient(create_app(tmp_path / 'model.joblib')) as client:
        response = client.post('/api/v1/check', json=body)
    assert response.status_code == 422
    assert isinstance(response.json()['detail'], str)


def test_missing_or_corrupt_run_does_not_produce_a_verdict(tmp_path, training_csv):
    model = tmp_path / 'run' / 'model.joblib'
    for state in ('missing', 'corrupt'):
        if state == 'corrupt':
            train(training_csv, model.parent, synthetic=True)
            (model.parent / 'splits.csv').write_text('damaged')
        with TestClient(create_app(model)) as client:
            assert client.get('/api/v1/health').json() == {'model_ready': False}
            response = client.post('/api/v1/check', json={'url': 'https://example.test'})
            assert response.status_code == 503
            assert isinstance(response.json()['detail'], str)


def test_check_rejects_unpaired_unicode_surrogate(tmp_path):
    with TestClient(create_app(tmp_path / 'model.joblib')) as client:
        response = client.post(
            '/api/v1/check',
            headers={'Content-Type': 'application/json'},
            content=b'{"url":"https://example.test/\\ud800"}',
        )
    assert response.status_code == 422


def test_documented_failures_match_the_http_responses(tmp_path):
    with TestClient(create_app(tmp_path / 'model.joblib')) as client:
        schema = client.get('/openapi.json').json()
        for path, method, code, options in [
            ('/api/v1/check', 'post', 422, {'json': {}}),
            ('/api/v1/check', 'post', 503, {'json': {'url': 'https://example.test'}}),
            ('/api/v1/research', 'get', 503, {}),
        ]:
            response = client.request(method, path, **options)
            documented = schema['paths'][path][method]['responses'][str(code)]
            ref = documented['content']['application/json']['schema']['$ref']
            model = schema['components']['schemas'][ref.split('/')[-1]]
            assert model['required'] == ['detail']
            assert model['properties']['detail']['type'] == 'string'
            assert response.status_code == code
            assert isinstance(response.json()['detail'], str)
