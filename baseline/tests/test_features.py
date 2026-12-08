import pytest
from phishing_detector.features import extract_features, FEATURE_NAMES


def test_features_have_meaning_and_stable_order():
    features = extract_features('https://example.com/login?x=1')
    assert features['https'] == 1
    assert features['has_ip'] == 0
    assert features['query_parameter_count'] == 1
    assert features['host_length'] == 11
    assert features['path_length'] == 6
    assert features['digit_count'] == 1
    assert tuple(features) == FEATURE_NAMES
    other = extract_features('http://user@127.0.0.1/?a=1&&b=2')
    assert other['has_ip'] == 1
    assert other['has_userinfo'] == 1
    assert other['query_parameter_count'] == 2
    assert tuple(other) == FEATURE_NAMES


def test_invalid_url_cannot_be_featurized():
    with pytest.raises(ValueError):
        extract_features('javascript:alert(1)')


@pytest.mark.parametrize('base', ['https://www.google.com', 'https://www.coursera.org'])
@pytest.mark.parametrize('query', ['', '?q=Machine%20Learning&Token=AbC'])
def test_equivalent_root_urls_produce_identical_features(base, query):
    without_slash = extract_features(base + query)
    with_slash = extract_features(base + '/' + query + '#section')
    assert without_slash == with_slash
    assert with_slash['path_length'] == 0
