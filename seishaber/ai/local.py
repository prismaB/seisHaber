"""Conservative Turkish extractive summarization of retained metadata.

No translation model is used. English source titles stay in their original form.
"""

NAME = "local-extractive"
VERSION = "1"


def summarize(article):
    title = article["title"].strip()
    if not title:
        raise ValueError("Article has no title")
    description = article.get("description")
    detail = description.strip() if isinstance(description, str) and description.strip() else None
    return {
        "article_id": article["id"],
        "title_tr": f"Teknoloji haberi: {title}",
        "short_summary": f"Kaynak başlığı: {title}",
        "detailed_summary": detail or "Kaynak yalnızca başlık sağlıyor; ayrıntı doğrulanamadı.",
        "why_it_matters": "Teknik önemi, ek kaynak içeriği olmadan belirlenemiyor.",
        "category": "Teknoloji",
        "tags": [],
        "verification_required": True,
    }
