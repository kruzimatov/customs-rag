"""Demo chat. Run from the project root: streamlit run ui/streamlit_app.py"""
import logging
import sys
import threading
import uuid
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make the app package importable

from app import config  # noqa: E402
from app.graph import ask, build, group_sentences, postgres_checkpointer  # noqa: E402
from app.rag import rerank  # noqa: E402

log = logging.getLogger(__name__)
UZBEK = set("ўқғҳЎҚҒҲ")  # letters Russian does not have

STATUS = {
    "answered": "Ответ из документов",
    "not_found": "В документах не найдено",
    "clarification_needed": "Нужно уточнение",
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


@st.cache_resource
def warm_reranker():
    """Start the Modal GPU in the background on first page load, so the first question skips the cold start."""
    def ping():
        try:
            rerank.scores("прогрев", ["прогрев"])
        except Exception:
            log.exception("reranker warm-up failed")

    if config.RERANK_BACKEND == "modal":
        threading.Thread(target=ping, daemon=True).start()


def short_path(path: str) -> str:
    """Act name in Russian and the пункт, e.g. 'Таможенный кодекс ... > п. 1'."""
    parts = path.split(" > ")
    if len(parts) > 2 and UZBEK & set(parts[0]):
        parts = parts[1:]
    return parts[0] if len(parts) == 1 else f"{parts[0]} > {parts[-1]}"


def numbered(r):
    """Replace citation IDs with [1], [2]... and return (text, numbered sources)."""
    if r["status"] != "answered":
        return r["text"], []
    num = {}
    for s in r["answer"]:
        for cid in s["citation_ids"]:
            num.setdefault(cid, len(num) + 1)
    text = "\n\n".join(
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
                f"**[{s['n']}]** {short_path(s['path'])}  \n"
                f"[lex.uz/docs/{s['lex_id']}](https://lex.uz/docs/{s['lex_id']}) · `{s['id']}`"
            )
            with st.expander("Текст пункта"):
                st.caption(s["path"])
                st.text(s["text"])


st.set_page_config(page_title="Таможенное регулирование: вопросы и ответы", initial_sidebar_state="collapsed")
st.title("Таможенное регулирование: вопросы и ответы")
st.caption("Ответы только по 301 документу с lex.uz, со ссылкой на точный пункт.")
warm_reranker()

if "conversation_id" not in st.session_state or st.sidebar.button("Новый чат"):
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
    with st.spinner("Ищу в документах..."):
        r = ask(get_graph(), prompt, st.session_state.conversation_id)
    text, sources = numbered(r)
    reply = {"role": "assistant", "content": text, "status": r["status"], "sources": sources}
    st.session_state.messages.append(reply)
    show(reply)
