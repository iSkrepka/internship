import streamlit as st
from app.config import DOCS_DIR, GROQ_API_KEY
from app.loader import load_all_from_folder, extract_text_from_docx, extract_text_from_url, chunk_law_text
from app.vector_store import LawVectorStore
from app.rag_engine import generate_legal_answer

st.set_page_config(
    page_title="ИИ-ассистент по законам РК (Страхование)",
    layout="wide",
)

st.title("ИИ-ассистент по законам РК в сфере страхования")
st.caption("Внутренний RAG-консультант по нормативно-правовым актам Республики Казахстан")

with st.sidebar:
    st.header("База знаний")
    store = LawVectorStore()

    if store.count() == 0:
        with st.spinner("Первичная индексация законов из папки docs/..."):
            initial_chunks = load_all_from_folder(DOCS_DIR)
            if initial_chunks:
                added = store.add_chunks(initial_chunks)
                st.success(f"Проиндексировано фрагментов: {added}")

    st.metric("Фрагментов статей в базе", store.count())

    indexed_sources = store.get_indexed_sources()
    with st.expander(f"Загруженные законы ({len(indexed_sources)})", expanded=True):
        if indexed_sources:
            for src in indexed_sources:
                st.write(f"- `{src}`")
        else:
            st.info("Документы ещё не проиндексированы.")

    st.divider()
    st.subheader("Обновить базу знаний")

    uploaded_files = st.file_uploader(
        "Загрузить новые законы (.docx или .txt)",
        type=["docx", "txt"],
        accept_multiple_files=True,
    )
    if uploaded_files and st.button("Добавить файлы в базу", use_container_width=True):
        with st.spinner("Обработка и векторизация документов..."):
            total_added = 0
            for uf in uploaded_files:
                save_path = DOCS_DIR / uf.name
                DOCS_DIR.mkdir(parents=True, exist_ok=True)
                save_path.write_bytes(uf.getvalue())

                if uf.name.lower().endswith(".docx"):
                    text = extract_text_from_docx(save_path)
                else:
                    text = uf.getvalue().decode("utf-8", errors="ignore")

                chunks = chunk_law_text(text, uf.name, save_path.stem)
                total_added += store.add_chunks(chunks)
            st.success(f"Готово! Добавлено фрагментов: {total_added}")
            st.rerun()

    law_url = st.text_input("Или добавить закон по ссылке (adilet.zan.kz)", placeholder="https://adilet.zan.kz/rus/docs/...")
    if law_url and st.button("Загрузить по ссылке", use_container_width=True):
        with st.spinner("Скачивание и индексация текста закона..."):
            try:
                title, text = extract_text_from_url(law_url)
                chunks = chunk_law_text(text, law_url, title)
                added = store.add_chunks(chunks)
                st.success(f"Закон «{title[:40]}...» добавлен ({added} фрагм.)")
                st.rerun()
            except Exception as e:
                st.error(f"Ошибка при загрузке ссылки: {e}")

st.markdown("**Примеры вопросов для проверки:**")
cols = st.columns(3)
sample_questions = [
    "В течение какого срока страховая организация обязана осуществить страховую выплату по ОГПО ВТС?",
    "Каковы обязанности туриста при наступлении страхового случая за рубежом?",
    "Какие объекты подлежат обязательному экологическому страхованию в РК?",
]
for idx, q in enumerate(sample_questions):
    if cols[idx].button(q, use_container_width=True):
        st.session_state["prefill_query"] = q

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("Использованные статьи и цитаты из законов РК"):
                for s in msg["sources"]:
                    st.markdown(f"**{s['law_title']} — {s['article']}** *(файл: `{s['source']}`, релевантность: `{s['score']}`)*")
                    st.caption(s["text"])

user_query = st.chat_input("Задайте вопрос по законам РК о страховании...")
if "prefill_query" in st.session_state:
    user_query = st.session_state.pop("prefill_query")

if user_query:
    if not GROQ_API_KEY:
        st.error("Не задан GROQ_API_KEY в файле .env.")
    else:
        st.session_state.messages.append({"role": "user", "content": user_query})
        with st.chat_message("user"):
            st.markdown(user_query)

        with st.chat_message("assistant"):
            with st.spinner("Ищу нужные статьи в законах РК и формирую ответ..."):
                try:
                    hits = store.search(user_query, top_k=5)
                    answer = generate_legal_answer(user_query, hits, api_key=GROQ_API_KEY)
                    st.markdown(answer)
                    with st.expander("Использованные статьи и цитаты из законов РК"):
                        for s in hits:
                            st.markdown(f"**{s['law_title']} — {s['article']}** *(файл: `{s['source']}`, релевантность: `{s['score']}`)*")
                            st.caption(s["text"])
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer,
                        "sources": hits,
                    })
                except Exception as e:
                    st.error(f"Произошла ошибка: {e}")