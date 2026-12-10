FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 seishaber
COPY alembic.ini .
COPY collectors collectors
COPY config config
COPY migrations migrations
COPY seis_haber seis_haber
COPY seishaber seishaber
USER seishaber
CMD ["python", "-m", "seis_haber.collect", "--help"]
