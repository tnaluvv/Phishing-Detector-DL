"""The research feature is defined on the once-decoded path only."""
from scripts.experiment_path_token import has_path_token


def test_accounts_in_host_query_and_longer_words_do_not_trigger_feature():
    assert not has_path_token('https://account.example.test/prelogin?next=/login')
    assert not has_path_token('https://example.test/path#signin')


def test_path_token_boundaries_and_exactly_one_decode():
    assert has_path_token('https://example.test/a/%4cOGIN.html')
    assert has_path_token('https://example.test/a/sign-in/start')
    assert not has_path_token('https://example.test/a/%254cOGIN.html')
    assert not has_path_token('https://example.test/a/account2')
