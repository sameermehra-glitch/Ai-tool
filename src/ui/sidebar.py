# src/ui/sidebar.py
import streamlit as st
from pathlib import Path

def render_language_selector():
    langs = {"en": "English", "hi": "हिन्दी"}
    if "lang" not in st.session_state:
        st.session_state.lang = "en"
    st.session_state.lang = st.selectbox("Language / भाषा", list(langs.keys()), format_func=lambda x: langs[x])

def render_theme_toggle():
    if "dark_mode" not in st.session_state:
        st.session_state.dark_mode = False
    st.session_state.dark_mode = st.checkbox("🌙 Dark mode", value=st.session_state.dark_mode)

def render_bgm_selector():
    bgm_folder = Path("assets/bgm")
    options = ["None"] + [p.name for p in bgm_folder.glob("*.mp3")]
    if "bgm" not in st.session_state:
        st.session_state.bgm = "None"
    st.session_state.bgm = st.selectbox("Background music", options)

def render_sidebar():
    with st.sidebar:
        render_language_selector()
        render_theme_toggle()
        render_bgm_selector()
        st.markdown("---")
        st.caption("🛠️ Built with Streamlit, Replicate & FFmpeg")
