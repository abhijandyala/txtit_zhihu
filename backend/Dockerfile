# Txtit backend. One uvicorn worker on purpose: live call feeds, rehearsals and the background loops
# (inbox, daily briefing, demo guest cleanup, stuck calls) live in this one process's memory.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN useradd --system --uid 10001 bridge && chown -R bridge /app
USER bridge

EXPOSE 8010
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT', '8010'), timeout=4).status == 200 else 1)"
# PORT and UVICORN_HOST are unset in docker-compose (0.0.0.0:8010). On Railway UVICORN_HOST=:: so the private
# network (IPv6) reaches it too.
CMD ["sh", "-c", "exec uvicorn server:app --host \"${UVICORN_HOST:-0.0.0.0}\" --port \"${PORT:-8010}\" --workers 1 --proxy-headers --forwarded-allow-ips '*'"]
