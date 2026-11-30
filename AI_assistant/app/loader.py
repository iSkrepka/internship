import re
from pathlib import Path
from typing import List, Dict
import docx
import requests
from bs4 import BeautifulSoup

LAW_TITLES_MAP = {
    "ОГПОВТС.docx": "Закон РК «Об обязательном страховании гражданско-правовой ответственности владельцев транспортных средств»",
    "Нотариусы.docx": "Закон РК «Об обязательном страховании гражданско-правовой ответственности частных нотариусов»",
    "туриста.docx": "Закон РК «Об обязательном страховании туриста»",
    "объекты.docx": "Закон РК «Об обязательном страховании гражданско-правовой ответственности владельцев объектов, деятельность которых связана с опасностью причинения вреда третьим лицам»",
    "экологии.docx": "Закон РК «Об обязательном экологическом страховании»",
    "пассажирами.docx": "Закон РК «Об обязательном страховании гражданско-правовой ответственности перевозчика перед пассажирами»",
}


def extract_text_from_docx(file_path: Path) -> str:
    doc = docx.Document(str(file_path))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    return "\n".join(paragraphs)


def extract_text_from_url(url: str) -> tuple[str, str]:
    headers = {"User-Agent": "Mozilla/5.0"}
    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    title_tag = soup.find("h1") or soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else url

    article_block = soup.find("article") or soup.find("div", class_="text") or soup.body
    paragraphs = [p.get_text(" ", strip=True) for p in article_block.find_all(["p", "h2", "h3"])]
    clean_text = "\n".join([p for p in paragraphs if len(p) > 2])
    return title, clean_text


def chunk_law_text(text: str, source_name: str, law_title: str, max_chars: int = 1600, overlap: int = 200) -> List[Dict]:
    article_pattern = re.compile(r"(?=(?:^|\n)\s*Статья\s+\d+[\.\-\s])", re.IGNORECASE)
    raw_sections = [s.strip() for s in article_pattern.split(text) if s.strip()]

    chunks = []
    for section in raw_sections:
        header_match = re.match(r"^(Статья\s+\d+[^\n]*)", section, re.IGNORECASE)
        article_header = header_match.group(1).strip() if header_match else "Общие положения / Преамбула"

        if len(section) <= max_chars:
            chunks.append({
                "text": f"[{law_title} | {article_header}]\n{section}",
                "source": source_name,
                "law_title": law_title,
                "article": article_header,
            })
        else:
            start = 0
            part = 1
            while start < len(section):
                end = start + max_chars
                slice_text = section[start:end]
                chunks.append({
                    "text": f"[{law_title} | {article_header} (часть {part})]\n{slice_text}",
                    "source": source_name,
                    "law_title": law_title,
                    "article": f"{article_header} (ч. {part})",
                })
                start += max_chars - overlap
                part += 1

    return chunks


def load_all_from_folder(docs_dir: Path) -> List[Dict]:
    all_chunks = []
    if not docs_dir.exists():
        return all_chunks

    for file_path in sorted(docs_dir.iterdir()):
        if file_path.suffix.lower() == ".docx":
            text = extract_text_from_docx(file_path)
            law_title = LAW_TITLES_MAP.get(file_path.name, file_path.stem)
            all_chunks.extend(chunk_law_text(text, file_path.name, law_title))
        elif file_path.suffix.lower() == ".txt":
            text = file_path.read_text(encoding="utf-8", errors="ignore")
            all_chunks.extend(chunk_law_text(text, file_path.name, file_path.stem))

    return all_chunks