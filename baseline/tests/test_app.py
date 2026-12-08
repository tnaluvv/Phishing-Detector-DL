"""Exercise real navigation, form handling and per-session prediction state."""
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parents[1] / 'app.py')


def open_app():
    return AppTest.from_file(APP, default_timeout=20).run()


def open_checker():
    return open_app().switch_page('views/checker.py').run()


@pytest.fixture
def model_run(training_csv, tmp_path, monkeypatch):
    from phishing_detector.training import train
    run = tmp_path / 'run'
    train(training_csv, run, synthetic=True)
    monkeypatch.setenv('PHISHING_MODEL_PATH', str(run / 'model.joblib'))
    return run


def test_home_is_available_without_a_model_and_opens_checker(monkeypatch, tmp_path):
    monkeypatch.setenv('PHISHING_MODEL_PATH', str(tmp_path / 'model.joblib'))
    app = open_app()
    assert not app.exception and not app.error
    assert not app.text_input
    app.button(key='open_checker').click().run()
    assert not app.exception
    assert app.warning
    assert app.button(key='analyze_url').disabled


def test_checker_rejects_invalid_url_and_displays_estimate(model_run):
    app = open_checker()
    app.text_input(key='checker_url').set_value('invalid')
    app.button(key='analyze_url').click().run()
    assert app.error and not app.exception
    assert app.session_state['scan_result'] is None
    app.text_input(key='checker_url').set_value('https://example.com/about')
    app.button(key='analyze_url').click().run()
    assert not app.exception and not app.error
    assert app.session_state['scan_result']['url'] == 'https://example.com/about'
    assert any('synthetic' in item.value.lower() for item in app.warning)


@pytest.mark.parametrize('invalid', ['', 'not a URL'])
def test_invalid_submission_clears_previous_verdict(model_run, invalid):
    app = open_checker()
    app.text_input(key='checker_url').set_value('https://example.com/about')
    app.button(key='analyze_url').click().run()
    assert app.session_state['scan_result'] is not None
    app.text_input(key='checker_url').set_value(invalid)
    app.button(key='analyze_url').click().run()
    assert app.session_state['scan_result'] is None
    assert app.error and not app.exception


def test_sample_fills_without_submitting_or_leaving_an_old_verdict(model_run):
    app = open_checker()
    app.text_input(key='checker_url').set_value('https://example.com/about')
    app.button(key='analyze_url').click().run()
    app.button(key='sample_phishing').click().run()
    assert '.test/' in app.text_input(key='checker_url').value
    assert app.session_state['scan_result'] is None
    assert not app.exception


def test_last_submission_survives_navigation(model_run):
    app = open_checker()
    app.text_input(key='checker_url').set_value('https://example.com/about')
    app.button(key='analyze_url').click().run()
    result = dict(app.session_state['scan_result'])
    app.switch_page('views/home.py').run()
    app.switch_page('views/checker.py').run()
    assert app.session_state['scan_result'] == result
    assert app.text_input(key='checker_url').value == 'https://example.com/about'
    assert not app.exception


def test_checker_reports_insufficient_coverage_without_phishing_claim(training_csv, tmp_path, monkeypatch):
    from phishing_detector.training import train
    training_csv.write_text('url,label\n' + ''.join(f'https://site{i}.com,{i % 2}\n' for i in range(80)))
    run = tmp_path / 'run'
    train(training_csv, run, synthetic=True)
    monkeypatch.setenv('PHISHING_MODEL_PATH', str(run / 'model.joblib'))
    app = open_checker()
    app.text_input(key='checker_url').set_value('https://www.coursera.org/learn/cyber-threat-hunting?lang=en')
    app.button(key='analyze_url').click().run()
    assert not app.exception
    assert app.session_state['scan_result']['prediction'] == 'inconclusive'
    assert app.session_state['scan_result']['predicted_label'] is None
    assert any(app.session_state['scan_result']['reason'] in item.proto.body for item in app.get('html'))


def test_research_is_useful_without_reports(monkeypatch, tmp_path):
    monkeypatch.setenv('PHISHING_MODEL_PATH', str(tmp_path / 'model.joblib'))
    app = open_app().switch_page('views/research.py').run()
    assert not app.exception
    assert app.info or app.warning
    assert not app.metric


def test_invalid_url_details_are_plain_text_not_markdown_links(model_run):
    app = open_checker()
    app.text_input(key='checker_url').set_value('https://example.com:<https:evil.test>')
    app.button(key='analyze_url').click().run()
    assert app.error and not app.exception
    assert any('<https:evil.test>' in item.value for item in app.text)
    assert not any('<https:evil.test>' in item.value for item in app.error)
    assert app.session_state['scan_result'] is None
