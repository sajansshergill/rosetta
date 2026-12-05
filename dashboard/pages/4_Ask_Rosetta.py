"""Chat with the tool-restricted revenue assistant."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from assistant.agent import ask
from dashboard import data_access as da

st.set_page_config(page_title="Ask Rosetta", layout="wide")
st.header("Ask Rosetta")
st.caption("Tool-only assistant — answers only through governed metric contracts.")

if not da.ready():
    st.warning("Run `make pipeline` first.")
    st.stop()

if "chat" not in st.session_state:
    st.session_state.chat = []

for role, text in st.session_state.chat:
    with st.chat_message(role):
        st.markdown(text)

prompt = st.chat_input("What was revenue last week?")
if prompt:
    st.session_state.chat.append(("user", prompt))
    with st.chat_message("user"):
        st.markdown(prompt)
    answer = ask(prompt)
    st.session_state.chat.append(("assistant", answer))
    with st.chat_message("assistant"):
        st.markdown(answer)
