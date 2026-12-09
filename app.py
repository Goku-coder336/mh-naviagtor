"""
Mental Health Navigator: Streamlit wrapper.

Two pages:
- Navigator: the whole site (design, pages and the Jarvis guide) lives in index.html and is shown
  inside Streamlit. To change the site, edit index.html.
- Ask the Navigator: a prototype chat assistant that answers only from the fixed list of
  checked public pages in sources/sources.csv (see the assistant/ folder).

Run with:  streamlit run app.py
"""

import os

import streamlit as st
import streamlit.components.v1 as components

from assistant.answer import BANNER

st.set_page_config(page_title="Mental Health Navigator", page_icon="🧭", layout="wide", initial_sidebar_state="collapsed")

HERE = os.path.dirname(os.path.abspath(__file__))


def site_page():
    with open(os.path.join(HERE, "index.html"), encoding="utf-8") as handle:
        site = handle.read()
    # Hide Streamlit's own footer and padding, and let the site fill the window under the menu.
    st.markdown(
        """
        <style>
          footer, #MainMenu, [data-testid="stDecoration"] { display: none !important; }
          .block-container, [data-testid="stMainBlockContainer"] { padding: 0.5rem 0 0 0 !important; max-width: 100% !important; }
          iframe { height: 100vh !important; width: 100% !important; border: 0 !important; display: block; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.caption(BANNER)
    components.html(site, height=900, scrolling=True)


st.navigation(
    [st.Page(site_page, title="Navigator", default=True), st.Page("ask_the_navigator.py", title="Ask the Navigator", url_path="ask")],
    position="top",
).run()
