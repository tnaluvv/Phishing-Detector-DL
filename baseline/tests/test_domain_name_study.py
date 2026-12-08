"""Regression tests for the offline domain-name study."""

from math import log

import pytest

from phishing_detector.data import Record
from phishing_detector.urls import domain_group
from scripts.experiment_domain_name import (
    fit_training_feature, first_label, score_group, validation_slice,
)


def test_mean_surprisal_counts_start_end_and_leaves_unseen_context_uniform():
    row = Record('https://a.com', 0, 'a.com')
    model, training = fit_training_feature([row])
    assert training[0] == pytest.approx(log(38))
    assert score_group('a.net', model) == pytest.approx(-log(2 / 39))
    assert score_group('b.net', model) == pytest.approx(-(log(1 / 39) + log(1 / 38)) / 2)


def test_one_contribution_per_legitimate_group_and_none_from_phishing_only_groups():
    rows = [Record('https://a.com', 0, 'a.com'), Record('https://sub.a.com', 0, 'a.com'),
            Record('https://a.net', 0, 'a.net'), Record('https://b.com', 1, 'b.com')]
    model, training = fit_training_feature(rows)
    assert score_group('a.org', model) == pytest.approx(-log(3 / 40))
    assert training[:3] == pytest.approx([-log(2 / 39)] * 3)
    assert training[3] == pytest.approx(-(log(1 / 40) + log(1 / 38)) / 2)


def test_every_row_of_mixed_group_matches_rebuild_without_the_group():
    rows = [Record('https://aaaa.com', 0, 'aaaa.com'),
            Record('https://sub.aaaa.com/login', 1, 'aaaa.com'),
            Record('https://aaaa.com/other', 0, 'aaaa.com'),
            Record('https://aaaa.net', 0, 'aaaa.net'),
            Record('https://abab.com', 0, 'abab.com')]
    model, training = fit_training_feature(rows)
    for row, value in zip(rows, training, strict=True):
        independent_model, _ = fit_training_feature([r for r in rows if r.group != row.group])
        assert value == pytest.approx(score_group(row.group, independent_model))
        assert value > score_group(row.group, model)


@pytest.mark.parametrize(('url', 'expected'), [
    ('https://sub.Ab-C12.co.uk/x', 'ab-c12'),
    ('https://sub.Ab-C12.blogspot.com/x', 'ab-c12'),
    ('https://shop.bücher.de', 'xn--bcher-kva'),
    ('https://192.0.2.17/foo', None), ('https://[2001:db8::a]/foo', None),
])
def test_registered_label_preserves_idna_digits_hyphens_and_skips_ips(url, expected):
    group = domain_group(url)
    assert first_label(group) == expected
    if expected is None:
        model, values = fit_training_feature([Record(url, 0, group)])
        assert values[0] == 0.0
        assert score_group(group, model) == 0.0
        assert score_group('a.net', model) == pytest.approx(log(38))


@pytest.mark.parametrize(('url', 'expected'), [
    ('https://alpha.com/', 'plain_root'), ('https://alpha.com/#hash-1', 'plain_root'),
    ('https://alpha.com:8443', 'marked_root'), ('https://u-ser@alpha.com', 'marked_root'),
    ('https://alpha.com/?x=1', 'nonroot'), ('https://alpha.com/folder', 'nonroot'),
])
def test_january_root_marker_uses_the_entire_normalized_url(url, expected):
    assert validation_slice(url) == expected

@pytest.mark.parametrize('url', [
    'https://co.uk', 'https://blogspot.com', 'https://a.b.unknown-suffix',
])
def test_no_registrable_label_is_excluded_from_corpus_and_gets_zero(url):
    group = domain_group(url)
    model, values = fit_training_feature([Record(url, 0, group)])
    assert first_label(group) is None
    assert values[0] == 0.0
    assert score_group(group, model) == 0.0
    assert score_group('a.net', model) == pytest.approx(log(38))


def test_extracts_the_registered_label_for_a_psl_exception_rule():
    assert first_label(domain_group('https://store.city.kawasaki.jp')) == 'city'
