FROM tailscale/tailscale:v1.106.6 AS tailscale

FROM python:3.14-slim-trixie
ARG BUILD_VERSION=dev
ENV BUILD_VERSION=${BUILD_VERSION} \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    MALLOC_ARENA_MAX=2 \
    LANG=C.UTF-8

RUN apt-get update \
 && apt-get install -y --no-install-recommends git tini ca-certificates tzdata \
 && rm -rf /var/lib/apt/lists/*

# Tailscale nur für den Fernzugriff; läuft ohne Sonderrechte und ist standardmäßig aus.
COPY --from=tailscale /usr/local/bin/tailscale /usr/local/bin/tailscaled /usr/local/bin/

COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt && rm /tmp/requirements.txt

RUN useradd --system --uid 1000 --no-create-home --home-dir /nonexistent gedaechtnis \
 && useradd --system --uid 1001 --no-create-home --home-dir /nonexistent netz \
 && useradd --system --uid 1002 --no-create-home --home-dir /nonexistent haus

COPY app /app
WORKDIR /app
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python3", "-u", "/app/start.py"]
