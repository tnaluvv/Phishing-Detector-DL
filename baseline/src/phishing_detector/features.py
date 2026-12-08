"""The same fixed lexical feature schema is used in training and prediction."""
import ipaddress
from urllib.parse import urlsplit
from .urls import normalize_url

FEATURE_NAMES = ('url_length', 'host_length', 'path_length', 'query_length',
    'digit_count', 'hyphen_count', 'dot_count', 'at_sign_count',
    'query_parameter_count', 'https', 'has_ip', 'has_userinfo')


def extract_features(url: str) -> dict[str, float]:
    url = normalize_url(url)
    parts = urlsplit(url)
    try:
        ipaddress.ip_address(parts.hostname)
        has_ip = True
    except ValueError:
        has_ip = False
    values = (len(url), len(parts.hostname), len(parts.path), len(parts.query),
        sum(c.isdigit() for c in url), url.count('-'), url.count('.'), url.count('@'),
        sum(bool(item) for item in parts.query.split('&')), parts.scheme == 'https',
        has_ip, parts.username is not None)
    return dict(zip(FEATURE_NAMES, map(float, values)))
