"""Focused checking workflow; links are processed locally, never visited."""
import streamlit as st

from phishing_detector.web_ui import configured_model_path, page_intro, result_card

SAMPLES = {
    'course': 'https://www.coursera.org/learn/cyber-threat-hunting',
    'phishing': 'http://secure-account-verify-login.test/login?account=123456&verify=1',
}


def fill_sample(name: str) -> None:
    st.session_state['checker_url'] = SAMPLES[name]
    st.session_state['last_input'] = SAMPLES[name]
    st.session_state['scan_result'] = None
    st.session_state['scan_error'] = None


model_path = configured_model_path()
for key, value in [('last_input', ''), ('scan_result', None), ('scan_error', None)]:
    st.session_state.setdefault(key, value)
st.session_state.setdefault('checker_url', st.session_state['last_input'])

page_intro('LOOK BEFORE YOU CLICK', 'Give your link a closer look.',
           'Paste an address to check its URL patterns for signs of phishing.')

main, aside = st.columns([2.15, 1], gap='large')
with main:
    ready = model_path.is_file()
    if not ready:
        st.session_state['scan_result'] = None
        st.warning('The checker is unavailable because no trained model was found. See the README for setup instructions.')
    with st.container(key='scanner_panel'):
        st.html('<div class="eyebrow">URL CHECKER</div>')
        with st.form('url-check', border=False):
            url = st.text_input('Website URL', placeholder='https://example.com', key='checker_url',
                                help='Paste the complete HTTP or HTTPS address. The website will not be opened.')
            submitted = st.form_submit_button('Analyze URL', type='primary', icon=':material/search:',
                                             key='analyze_url', disabled=not ready, width='stretch')
        st.caption('Only the address is analyzed. The website is not visited.')
        st.html('<div class="sample-label">Try an example</div>')
        with st.container(horizontal=True, gap='small'):
            st.button('Course page', key='sample_course', on_click=fill_sample, args=('course',), icon=':material/school:')
            st.button('Fictional phishing URL', key='sample_phishing', on_click=fill_sample, args=('phishing',), icon=':material/science:')
        st.caption('Examples fill the field only. The phishing example uses the reserved .test domain.')

    if submitted:
        st.session_state['scan_result'] = None
        st.session_state['scan_error'] = None
        st.session_state['last_input'] = url
        try:
            if not url.strip():
                raise ValueError('Enter a URL beginning with https:// or http://.')
            with st.spinner('Analyzing URL features…'):
                from phishing_detector.evaluation import predict
                st.session_state['scan_result'] = predict(url, model_path)
        except (ValueError, OSError, KeyError) as exc:
            st.session_state['scan_error'] = f'Cannot check this URL: {exc}'

    if st.session_state['scan_error']:
        st.error('The check could not be completed.')
        # Parser exceptions may echo user text. Native plain text prevents
        # Markdown autolinks from turning an invalid address into a live link.
        st.text(st.session_state['scan_error'])
    result = st.session_state['scan_result']
    if result:
        if result['synthetic']:
            st.warning('Demonstration model trained on synthetic data. Do not use it for real decisions.')
        result_card(result)
    elif not st.session_state['scan_error'] and ready:
        st.html('''<div class="empty-result"><span class="empty-symbol" aria-hidden="true">↗</span>
            <div><h3>Your result will appear here.</h3><p>Enter a link above, then select Analyze URL.</p></div></div>''')

with aside:
    st.html('''<aside class="guidance-card"><div class="eyebrow">A MORE INFORMED CLICK</div>
        <h2>Read the result<br>with context.</h2>
        <div class="guidance-item"><span class="guide-marker mint">✓</span><div><h3>Likely legitimate</h3><p>Patterns resemble legitimate URLs. This is not a guarantee of safety.</p></div></div>
        <div class="guidance-item"><span class="guide-marker coral">!</span><div><h3>Potential phishing</h3><p>Patterns resemble phishing URLs. Verify the source before proceeding.</p></div></div>
        <div class="guidance-item"><span class="guide-marker amber">?</span><div><h3>Inconclusive</h3><p>The checker could not assess the address. The result explains why.</p></div></div>
        <div class="guidance-foot">The model reads the address, not the page content. It can make mistakes.</div></aside>''')
    st.page_link('views/research.py', label='See the research & limitations', icon=':material/arrow_forward:')
