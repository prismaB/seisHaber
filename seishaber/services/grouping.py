"""Explainable candidate grouping based only on retained article metadata."""

from datetime import datetime
from difflib import SequenceMatcher
import re
import unicodedata

STOP = {"ve", "ile", "icin", "bir", "bu", "yeni", "olarak", "olan", "daha", "sonra", "gibi",
        "hakkinda", "haberi", "teknoloji", "turkiye", "icin", "artık", "dedi", "acikladi"}


def normalize(value: str) -> str:
    value = value.replace("ı", "i").replace("İ", "I")
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return " ".join(re.findall(r"[a-z0-9]+", value))


def terms(title: str) -> set[str]:
    return {word for word in normalize(title).split() if len(word) > 2 and word not in STOP}


def named_terms(title: str) -> set[str]:
    candidates = re.findall(r"\b(?:[A-ZÇĞİÖŞÜ][\wÇĞİÖŞÜçğıöşü]+|[A-ZÇĞİÖŞÜ]{2,}|\w*\d\w*)\b", title)
    return {normalize(word) for word in candidates if normalize(word) not in STOP}


def similarity(left: dict, right: dict) -> float:
    if left["source_id"] == right["source_id"]:
        return 0.0
    left_date, right_date = left.get("published_at"), right.get("published_at")
    if left_date and right_date:
        if isinstance(left_date, str): left_date = datetime.fromisoformat(left_date)
        if isinstance(right_date, str): right_date = datetime.fromisoformat(right_date)
        if abs((left_date - right_date).total_seconds()) > 72 * 3600:
            return 0.0
    words_a, words_b = terms(left["title"]), terms(right["title"])
    shared = words_a & words_b
    names = named_terms(left["title"]) & named_terms(right["title"])
    if len(shared) < 2 or (len(shared) < 3 and not names):
        return 0.0
    jaccard = len(shared) / len(words_a | words_b) if words_a | words_b else 0.0
    sequence = SequenceMatcher(None, normalize(left["title"]), normalize(right["title"])).ratio()
    score = 0.45 * jaccard + 0.35 * sequence + 0.15 * bool(names) + 0.05 * bool(left_date and right_date)
    return round(score, 3) if score >= 0.48 else 0.0
