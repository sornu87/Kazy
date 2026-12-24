FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir pip==26.3.1 && python -m pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home kazy && chown -R kazy:kazy /app
USER kazy
EXPOSE 8000
CMD ["sh", "/app/entrypoint.sh"]
