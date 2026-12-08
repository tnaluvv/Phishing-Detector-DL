"""Presentation helpers; user-controlled text is escaped before HTML rendering."""
from html import escape
from urllib.parse import urlsplit

import streamlit as st

from .settings import ROOT, configured_model_path


def apply_style() -> None:
    css = (ROOT / 'assets' / 'interface.css').read_text(encoding='utf-8')
    st.html(f'<style>{css}</style>')


def page_intro(kicker: str, title: str, description: str) -> None:
    st.html(f'<div class="eyebrow page-eyebrow">{escape(kicker)}</div>')
    st.title(title)
    st.markdown(description)


def result_card(result: dict) -> None:
    state = result['prediction']
    title, icon, explanation = {
        'legitimate': ('Likely legitimate', '✓', 'The URL patterns resemble legitimate examples in the training data.'),
        'phishing': ('Potential phishing', '!', 'The URL patterns resemble phishing examples in the training data. Treat this link with caution.'),
        'inconclusive': ('Inconclusive', '?', result.get('reason') or 'The checker could not assess this address.'),
    }[state]
    label = 'CHECK RESULT' if state == 'inconclusive' else 'MODEL ESTIMATE'
    safe_url = escape(result['url'])
    hostname = escape(urlsplit(result['url']).hostname or '')
    st.html(f'''<section class="result-card result-{state}" role="status" aria-live="polite">
        <div class="result-top"><span class="result-symbol" aria-hidden="true">{icon}</span>
        <span class="eyebrow">{label}</span></div>
        <h2>{title}</h2><p>{escape(explanation)}</p>
        <div class="checked-address"><span class="detail-label">CHECKED URL</span><code>{safe_url}</code></div>
        <div class="domain-line"><span class="detail-label">ACTUAL HOSTNAME</span><code>{hostname}</code></div>
        <p class="result-limitation">{escape(result['limitation'])}</p>
        </section>''')


def footer() -> None:
    st.html('''<footer class="site-footer"><span>PHISHING DETECTOR <span class="footer-dot">/</span> Research prototype</span>
        <span>URL analysis. Informed decisions.</span></footer>''')
