FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.lock .
RUN python -m pip --isolated install --index-url https://pypi.org/simple --no-cache-dir --only-binary=:all: --require-hashes -r requirements.lock
COPY . .
RUN useradd --create-home kazy && chown -R kazy:kazy /app
USER kazy
EXPOSE 8000
CMD ["sh", "/app/entrypoint.sh"]
