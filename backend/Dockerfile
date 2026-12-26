# Official Python 3.12 image based on supported Alpine 3.25; patched APKs pinned.
FROM python:3.12-alpine@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
# Alpine 3.25 signed main repository: fixes for CVE-2026-124747 and CVE-2026-119586.
# Exact versions fail closed if the official repository no longer provides them.
RUN apk add --no-cache --upgrade \
      busybox=1.38.0-r13 busybox-binsh=1.38.0-r13 ssl_client=1.38.0-r13 \
      sqlite-libs=3.54.1-r1
COPY requirements-alpine.lock .
RUN python -m pip --isolated install --index-url https://pypi.org/simple --no-cache-dir --only-binary=:all: --require-hashes -r requirements-alpine.lock \
    && python -m pip uninstall -y setuptools \
    && python -m pip check \
    && python -m pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.12/ensurepip \
    && python -c "import importlib.util; assert all(importlib.util.find_spec(p) is None for p in ('setuptools', 'pip', 'ensurepip'))"
COPY . .
RUN addgroup -S -g 10001 kazy && adduser -S -D -u 10001 -G kazy kazy && chown -R kazy:kazy /app
USER kazy
EXPOSE 8000
CMD ["sh", "/app/entrypoint.sh"]
