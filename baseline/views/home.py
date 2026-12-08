"""The entry page explains the tool before inviting a URL check."""
import streamlit as st

with st.container(key='home_hero'):
    intro, visual = st.columns([1.2, 1], gap='large', vertical_alignment='center')
    with intro:
        st.html('''<div class="eyebrow hero-eyebrow"><span class="status-dot"></span> MACHINE LEARNING. EVERYDAY AWARENESS.</div>
            <h1 class="hero-title">Assess a link<br>before you <span>click.</span></h1>
            <p class="hero-copy">A closer look at the links you receive.<br class="desktop-break">
            Check URL patterns for signs of phishing with machine learning.</p>''')
        with st.container(key='home_actions', horizontal=True, vertical_alignment='center', gap='medium'):
            if st.button('Check a URL', type='primary', icon=':material/arrow_forward:', icon_position='right', key='open_checker'):
                st.switch_page('views/checker.py')
            st.html('<a class="quiet-link" href="#how-it-works">How it works <span aria-hidden="true">↗</span></a>')
        st.html('<p class="hero-note"><span aria-hidden="true">◇</span> URL-only analysis. The website is never opened.</p>')
    with visual:
        st.html('''<div class="anatomy-scene" aria-label="Illustration of a URL broken into its scheme, hostname and path">
            <div class="scene-orbit orbit-one"></div><div class="scene-orbit orbit-two"></div>
            <div class="anatomy-window">
                <div class="window-top"><span class="window-dots" aria-hidden="true"><i></i><i></i><i></i></span><span>LOOK BEYOND THE LINK</span><span aria-hidden="true">↗</span></div>
                <div class="window-body"><span class="detail-label">EVERY ADDRESS HAS A STRUCTURE</span>
                    <div class="illustrated-url"><span class="url-scheme">https://</span><strong>example.com</strong><span class="url-path">/learn</span></div>
                    <div class="anatomy-rows">
                        <div><span><i class="tiny-dot dot-muted"></i>Scheme</span><code>https</code></div>
                        <div class="host-row"><span><i class="tiny-dot"></i>Hostname</span><code>example.com</code></div>
                        <div><span><i class="tiny-dot dot-blue"></i>Path</span><code>/learn</code></div>
                    </div>
                    <div class="illustration-caption"><span class="small-shield" aria-hidden="true">◇</span><span>Structure becomes features.<br><strong>Features inform a prediction.</strong></span></div>
                </div>
            </div><div class="illustration-label">ILLUSTRATIVE URL · NO PREDICTION SHOWN</div>
            </div>''')

st.html('''<div class="principles-strip"><span><b>01</b> No site visits</span><span><b>02</b> Machine learning analysis</span><span><b>03</b> Transparent research</span></div>''')

st.html('''<section class="section-heading" id="how-it-works"><div class="eyebrow">FROM LINK TO INSIGHT</div>
    <h2>A little context before the click.</h2><p>Three steps to a more informed decision.</p></section>''')

steps = st.columns(3, gap='medium')
for column, number, title, body in zip(steps, ['01', '02', '03'], ['Paste a link', 'Analyze its patterns', 'Review the estimate'], [
    'Copy the full address, including https:// or http://. There is no need to open the website.',
    'The model examines structural features such as URL length, hostname and query parameters.',
    'See a clear result and the address it describes. A prediction is an estimate, not a safety guarantee.',
]):
    with column:
        st.html(f'<article class="step-card"><span class="step-number">{number}</span><h3>{title}</h3><p>{body}</p></article>')

with st.container(key='research_invite'):
    text, action = st.columns([2.7, 1], gap='large', vertical_alignment='center')
    with text:
        st.html('''<div class="eyebrow">BUILT ON RESEARCH</div><h2 class="invite-heading">The evidence behind the estimate.</h2>
            <p class="section-copy">Explore the models, measured results and limitations of this thesis project.</p>''')
    with action:
        st.page_link('views/research.py', label='Explore the research', icon=':material/arrow_forward:')
