"""Shared foundation for the seisHaber collection engine."""

from .contracts import (
    ArticleValidationError,
    CollectedArticle,
    Collector,
    CollectorResult,
    parse_datetime,
    validate_articles,
)
from .http import HttpClient, HttpClientError, HttpResponse

__all__ = [
    "ArticleValidationError",
    "CollectedArticle",
    "Collector",
    "CollectorResult",
    "HttpClient",
    "HttpClientError",
    "HttpResponse",
    "parse_datetime",
    "validate_articles",
]
