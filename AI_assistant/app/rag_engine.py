from typing import List, Dict
from openai import OpenAI
from app.config import GROQ_API_KEY, GROQ_BASE_URL, LLM_MODEL

SYSTEM_PROMPT = """Ты — профессиональный ИИ-ассистент по законодательству Республики Казахстан в сфере страхования, созданный для внутренних консультаций сотрудников страховой компании.

ПРАВИЛА РАБОТЫ:
1. Отвечай ИСКЛЮЧИТЕЛЬНО на основе переданных ниже фрагментов нормативно-правовых актов Республики Казахстан.
2. Запрещено додумывать нормы закона, сроки, размеры МРП/выплат или исключения, которых нет в контексте.
3. Если в предоставленных фрагментах нет прямого ответа на вопрос, честно напиши: «В загруженной базе нормативных документов РК нет точной информации по данному вопросу» и укажи, какие смежные темы есть в контексте.
4. В каждом ответе обязательно ссылайся на точное название Закона РК и номер Статьи / пункта из контекста.
5. Структурируй ответ чётко и понятно для сотрудника страховой компании:
   - **Краткий вывод** (1–2 предложения)
   - **Детальное разъяснение по закону** (списком, со ссылками на статьи, сроки, условия, исключения)
   - **Правовое основание** (перечень использованных законов и статей)
"""


def _get_groq_models(client: OpenAI) -> List[str]:
    candidates = [LLM_MODEL]
    try:
        models = client.models.list().data
        for m in models:
            mid = m.id
            low = mid.lower()
            if not any(bad in low for bad in ("whisper", "guard", "tts", "embed", "vision")):
                if mid not in candidates:
                    candidates.append(mid)
    except Exception:
        pass
    return candidates


def generate_legal_answer(query: str, retrieved_chunks: List[Dict], api_key: str = None) -> str:
    key = api_key or GROQ_API_KEY
    if not key:
        raise ValueError("Не задан GROQ_API_KEY в файле .env.")

    if not retrieved_chunks:
        return "База знаний пуста. Пожалуйста, проиндексируйте документы в левой панели."

    context_blocks = []
    for i, ch in enumerate(retrieved_chunks, 1):
        context_blocks.append(
            f"--- ИСТОЧНИК №{i} (Файл: {ch['source']} | {ch['law_title']} | {ch['article']}) ---\n{ch['text']}"
        )
    context_str = "\n\n".join(context_blocks)

    user_message = (
        f"КОНТЕКСТ ИЗ ЗАКОНОВ РЕСПУБЛИКИ КАЗАХСТАН:\n{context_str}\n\n"
        f"ВОПРОС СОТРУДНИКА СТРАХОВОЙ КОМПАНИИ:\n{query}"
    )

    client = OpenAI(api_key=key, base_url=GROQ_BASE_URL)
    models_to_try = _get_groq_models(client)
    last_error = None

    for model_name in models_to_try:
        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                temperature=0.1,
            )
            return response.choices[0].message.content
        except Exception as e:
            last_error = e
            if any(code in str(e) for code in ("404", "model_not_found", "400", "429", "503")):
                continue
            raise e

    raise RuntimeError(f"Не удалось получить ответ от Groq: {last_error}")