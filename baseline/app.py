"""Shared shell for the local research application."""
import streamlit as st
from phishing_detector.web_ui import ROOT, apply_style, footer

st.set_page_config(page_title='Phishing Website Detector', page_icon='🛡️', layout='wide')
apply_style()
st.logo(str(ROOT / 'assets' / 'logo.svg'), size='large')
page = st.navigation([
    st.Page('views/home.py', title='Home', default=True),
    st.Page('views/checker.py', title='URL Checker', url_path='checker'),
    st.Page('views/research.py', title='Research', url_path='research'),
], position='top')
page.run()
footer()
