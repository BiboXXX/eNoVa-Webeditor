FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/workspace/.home
RUN apt-get update && apt-get install -y --no-install-recommends git bash ca-certificates build-essential \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10000 project && useradd --uid 10000 --gid 10000 --no-create-home project
WORKDIR /opt/project-mcp
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY jobs.py server.py egress.py ops_client.py ./
USER 10000:10000
CMD ["python", "/opt/project-mcp/server.py"]
