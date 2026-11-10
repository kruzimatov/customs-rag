"""Demo chat. Run from the project root: streamlit run ui/streamlit_app.py"""
import sys
import uuid
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make the app package importable

from app.graph import ask, build, postgres_checkpointer  # noqa: E402

STATUS = {
    "answered": "Answered",
    "not_found": "Not found in the documents",
    "clarification_needed": "Clarification needed",
}


@st.cache_resource
def get_graph():
    return build(postgres_checkpointer())


def show(msg):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] != "assistant" or "status" not in msg:
            return
        st.caption(STATUS[msg["status"]])
        if msg["sources"]:
            with st.expander(f"Sources ({len(msg['sources'])})"):
                for s in msg["sources"]:
                    st.markdown(f"**{s['id']}**  \n{s['path']}  \n[lex.uz/docs/{s['lex_id']}](https://lex.uz/docs/{s['lex_id']})")


st.set_page_config(page_title="Customs RAG demo")
st.title("Customs regulations Q&A")
st.caption("Answers only from 301 lex.uz documents, with citations to the exact пункт.")

if "conversation_id" not in st.session_state or st.sidebar.button("New chat"):
    st.session_state.conversation_id = str(uuid.uuid4())
    st.session_state.messages = [{"role": "assistant", "content": "Задайте вопрос о таможенном регулировании."}]
st.sidebar.caption(f"conversation_id: {st.session_state.conversation_id}")

for msg in st.session_state.messages:
    show(msg)

if prompt := st.chat_input("Ваш вопрос"):
    user = {"role": "user", "content": prompt}
    st.session_state.messages.append(user)
    show(user)
    with st.spinner("Searching the documents..."):
        r = ask(get_graph(), prompt, st.session_state.conversation_id)
    cited = {cid for s in r["answer"] for cid in s["citation_ids"]}
    reply = {
        "role": "assistant",
        "content": r["text"],
        "status": r["status"],
        "sources": [s for s in r["sources"] if s["id"] in cited],
    }
    st.session_state.messages.append(reply)
    show(reply)
