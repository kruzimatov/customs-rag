"""Demo chat. Run from the project root: streamlit run ui/streamlit_app.py"""
import sys
import uuid
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make the app package importable

from app.graph import ask, build, group_sentences, postgres_checkpointer  # noqa: E402

STATUS = {
    "answered": "Answered",
    "not_found": "Not found in the documents",
    "clarification_needed": "Clarification needed",
}

EXAMPLES = [
    "Какие документы перевозчик представляет при ввозе товаров автомобильным транспортом?",
    "Какие перевозки признаются транзитными?",
    "Какие виды таможенных пошлин существуют?",
    "Какие товары освобождаются от таможенных пошлин?",
]


@st.cache_resource
def get_graph():
    return build(postgres_checkpointer())


def numbered(r):
    """Replace citation IDs with [1], [2]... and return (text, numbered sources)."""
    if r["status"] != "answered":
        return r["text"], []
    num = {}
    for s in r["answer"]:
        for cid in s["citation_ids"]:
            num.setdefault(cid, len(num) + 1)
    text = " ".join(
        f"{' '.join(texts)} [{', '.join(str(num[c]) for c in ids)}]" for texts, ids in group_sentences(r["answer"])
    )
    by_id = {s["id"]: s for s in r["sources"]}
    return text, [{**by_id[c], "n": n} for c, n in num.items() if c in by_id]


def show(msg):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] != "assistant" or "status" not in msg:
            return
        st.caption(STATUS[msg["status"]])
        for s in msg["sources"]:
            st.markdown(
                f"**[{s['n']}]** {s['path']}  \n"
                f"[lex.uz/docs/{s['lex_id']}](https://lex.uz/docs/{s['lex_id']}) · `{s['id']}`"
            )
            with st.expander("Текст пункта"):
                st.text(s["text"])


st.set_page_config(page_title="Customs RAG demo")
st.title("Customs regulations Q&A")
st.caption("Answers only from 301 lex.uz documents, with citations to the exact пункт.")

if "conversation_id" not in st.session_state or st.sidebar.button("New chat"):
    st.session_state.conversation_id = str(uuid.uuid4())
    st.session_state.messages = [{"role": "assistant", "content": "Задайте вопрос о таможенном регулировании."}]
st.sidebar.caption(f"conversation_id: {st.session_state.conversation_id}")

for msg in st.session_state.messages:
    show(msg)

prompt = st.chat_input("Ваш вопрос")
examples = st.empty()
if len(st.session_state.messages) == 1:  # new chat: offer one-click questions
    with examples.container():
        st.caption("Примеры вопросов")
        cols = st.columns(2)
        for i, q in enumerate(EXAMPLES):
            if cols[i % 2].button(q, key=f"example-{i}", width="stretch"):
                prompt = q

if prompt:
    examples.empty()
    user = {"role": "user", "content": prompt}
    st.session_state.messages.append(user)
    show(user)
    with st.spinner("Searching the documents..."):
        r = ask(get_graph(), prompt, st.session_state.conversation_id)
    text, sources = numbered(r)
    reply = {"role": "assistant", "content": text, "status": r["status"], "sources": sources}
    st.session_state.messages.append(reply)
    show(reply)
