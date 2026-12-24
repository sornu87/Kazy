FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.* ./
ARG REQUIRE_LOCK=0
RUN if [ -f requirements.lock ]; then python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r requirements.lock; elif [ "$REQUIRE_LOCK" = 0 ]; then python -m pip install --no-cache-dir pip==26.3.1 && python -m pip install --no-cache-dir -r requirements.txt; else echo 'Reviewed hash lock required' >&2; exit 1; fi
COPY . .
RUN useradd --create-home kazy && chown -R kazy:kazy /app
USER kazy
EXPOSE 8000
CMD ["sh", "/app/entrypoint.sh"]
