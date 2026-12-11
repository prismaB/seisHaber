"""Summarize stored records without fetching external content."""

from seishaber.ai import local
from seishaber.operations import open_repository


def summarize_article(article_id, *, force=False, provider=local):
    with open_repository(exclusive=True) as (repository, check_lock):
        existing = repository.get_summary(article_id)
        if existing and not force:
            return existing
        article = repository.get_article(article_id)
        if article is None:
            raise ValueError(f"Article {article_id} does not exist")
        # Source descriptions are not retained by the current seishaber.sources.
        content = {"id": article["id"], "title": article["title"]}
        try:
            result = provider.summarize(content)
            if not all(isinstance(result.get(key), str) and result[key].strip()
                       for key in ("title_tr", "short_summary", "detailed_summary", "why_it_matters")):
                raise ValueError("Provider returned an incomplete summary")
            check_lock()
            repository.save_summary(article_id, result, provider.NAME, provider.VERSION)
        except Exception as exc:
            repository.record_summary_failure(article_id, str(exc))
            raise
        return repository.get_summary(article_id)


def summarize_pending(limit=20):
    with open_repository() as repository:
        ids = repository.pending_summary_ids(limit)
    results = []
    for article_id in ids:
        try:
            results.append({"article_id": article_id, "status": "succeeded",
                            "summary": summarize_article(article_id)})
        except Exception as exc:
            results.append({"article_id": article_id, "status": "failed", "error": str(exc)})
    return results
