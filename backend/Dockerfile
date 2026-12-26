# Deno solves YouTube's JavaScript challenges for yt-dlp (enabled by default)
FROM denoland/deno:bin AS deno

FROM python:3.11-slim-bookworm

RUN apt-get update \
	&& apt-get install -y --no-install-recommends ffmpeg ca-certificates curl \
	&& rm -rf /var/lib/apt/lists/*

COPY --from=deno /deno /usr/local/bin/deno

WORKDIR /app

ENV PIP_NO_WARN_SCRIPT_LOCATION=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt --disable-pip-version-check

RUN useradd --create-home app && mkdir -p /tmp/downloads && chown app:app /tmp/downloads

# Owned by the app user, so it works whatever permissions the source files have
COPY --chown=app:app . .
USER app

EXPOSE 8000

# One worker: download progress and rate limits are kept in memory.
# The API is only reachable through Caddy, so its forwarded headers are trusted.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
