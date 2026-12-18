FROM python:3.12-slim AS obd-python
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir uv==0.13.15
WORKDIR /opt/vehicle-upstreams/python
RUN git init && git remote add origin https://github.com/GO-AI-HQ/obd-mcp-server.git && git fetch --depth 1 origin d317182138804af555214321bb57e9ec7139abfc && git checkout --detach FETCH_HEAD && test "$(git rev-parse HEAD)" = d317182138804af555214321bb57e9ec7139abfc && uv sync --locked --no-dev --python /usr/local/bin/python && rm -rf .git

FROM node:24-bookworm-slim AS obd-node
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/vehicle-upstreams/node
RUN git init && git remote add origin https://github.com/GO-AI-HQ/obd2-mcp.git && git fetch --depth 1 origin fa378ac836adef077ff0b0cef63bb6f38d06168a && git checkout --detach FETCH_HEAD && test "$(git rev-parse HEAD)" = fa378ac836adef077ff0b0cef63bb6f38d06168a && npm ci --include=optional && npm run build && npm prune --omit=dev --omit=optional && rm -rf .git

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 && rm -rf /var/lib/apt/lists/*
COPY --from=obd-python /opt/vehicle-upstreams/python /opt/vehicle-upstreams/python
COPY --from=obd-node /opt/vehicle-upstreams/node /opt/vehicle-upstreams/node
COPY --from=obd-node /usr/local/bin/node /usr/local/bin/node
COPY upstream/manifest.json /opt/vehicle-upstreams/manifest.json
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m mechanic && mkdir /app/data && chown mechanic:mechanic /app/data
COPY mechanic mechanic
COPY web web
# Normalize source permissions even when the build context was created under umask 077.
# Application source remains root-owned; only the data directory is writable by mechanic.
RUN chmod 755 /app && find /app/mechanic /app/web -type d -exec chmod 755 {} + && find /app/mechanic /app/web -type f -exec chmod 644 {} + && chmod -R a+rX /opt/vehicle-upstreams && chmod 700 /app/data
USER mechanic
RUN python -c "from mechanic.api import app"
EXPOSE 8080
CMD ["uvicorn","mechanic.api:app","--host","0.0.0.0","--port","8080"]
