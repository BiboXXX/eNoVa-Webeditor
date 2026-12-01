FROM python:3.12-slim-bookworm
ARG SOURCE_COMMIT=development
ARG UPSTREAM_COMMIT=unknown
LABEL org.opencontainers.image.source="https://github.com/BiboXXX/eNoVa-Webeditor" \
      org.opencontainers.image.revision=$SOURCE_COMMIT
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/web UPSTREAM_COMMIT=$UPSTREAM_COMMIT
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY web/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && groupadd --gid 10001 web && useradd --uid 10001 --gid 10001 --no-create-home web
COPY LICENSE Input.htm Output.htm codelists.properties decision-config.xml answer-transform.xsl schriftgutobjekte.xml ./
COPY codelists ./codelists
COPY web/enova_web ./web/enova_web
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "enova_web.app:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log", "--limit-concurrency", "16"]
