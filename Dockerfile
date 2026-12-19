FROM python:3.12-slim-bookworm AS obd-python
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir uv==0.13.15
WORKDIR /opt/vehicle-upstreams/python
RUN git init && git remote add origin https://github.com/GO-AI-HQ/obd-mcp-server.git && git fetch --depth 1 origin d317182138804af555214321bb57e9ec7139abfc && git checkout --detach FETCH_HEAD && test "$(git rev-parse HEAD)" = d317182138804af555214321bb57e9ec7139abfc && uv sync --locked --no-dev --python /usr/local/bin/python && rm -rf .git

FROM node:24-bookworm-slim AS obd-node
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/vehicle-upstreams/node
RUN git init && git remote add origin https://github.com/GO-AI-HQ/obd2-mcp.git && git fetch --depth 1 origin fa378ac836adef077ff0b0cef63bb6f38d06168a && git checkout --detach FETCH_HEAD && test "$(git rev-parse HEAD)" = fa378ac836adef077ff0b0cef63bb6f38d06168a && npm ci --include=optional && npm run build && npm prune --omit=dev --omit=optional && rm -rf .git

FROM python:3.12-slim-bookworm AS offline-sources
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir uv==0.13.15
COPY upstream/fetch_sources.py upstream/manifest.json /build/upstream/
RUN python /build/upstream/fetch_sources.py /opt/vehicle-upstreams
COPY upstream/obd2-mcp2-requirements.txt /build/
RUN uv venv /opt/vehicle-upstreams/OBD2-mcp2/.venv --python /usr/local/bin/python && uv pip install --python /opt/vehicle-upstreams/OBD2-mcp2/.venv/bin/python -r /build/obd2-mcp2-requirements.txt && uv pip install --python /opt/vehicle-upstreams/OBD2-mcp2/.venv/bin/python --no-deps /opt/vehicle-upstreams/OBD2-mcp2
RUN uv venv /opt/vehicle-upstreams/OpenVAG/.venv --python /usr/local/bin/python && uv pip install --python /opt/vehicle-upstreams/OpenVAG/.venv/bin/python /opt/vehicle-upstreams/OpenVAG httpx==0.28.1

FROM rust:1.90-bookworm AS offline-build
RUN apt-get update && apt-get install -y --no-install-recommends python3 qtbase5-dev pkg-config && rm -rf /var/lib/apt/lists/*
COPY --from=offline-sources /opt/vehicle-upstreams /sources
COPY upstream/workers /build
COPY upstream/prepare_workers.py /build/
WORKDIR /build
RUN python3 prepare_workers.py --sources /sources --output /build && cargo build --locked --release && cargo test --locked --quiet
RUN g++ -std=c++17 -fPIC -I/build vag_blocks_worker.cpp vag_blocks_decoder.cpp -o /build/target/release/vag-blocks-worker $(pkg-config --cflags --libs Qt5Core)

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 libqt5core5a && rm -rf /var/lib/apt/lists/*
COPY --from=obd-python /opt/vehicle-upstreams/python /opt/vehicle-upstreams/python
COPY --from=obd-node /opt/vehicle-upstreams/node /opt/vehicle-upstreams/node
COPY --from=obd-node /usr/local/bin/node /usr/local/bin/node
COPY --from=offline-sources /opt/vehicle-upstreams /opt/vehicle-upstreams
COPY --from=offline-build /build/target/release/kwp-worker /build/target/release/mcd-worker /build/target/release/obdium-worker /build/target/release/uds-worker /build/target/release/vag-blocks-worker /opt/vehicle-upstreams/workers/bin/
COPY --from=offline-build /build/sources /opt/vehicle-upstreams/workers/sources
COPY --from=offline-build /build/src /opt/vehicle-upstreams/workers/corresponding-source/src
COPY --from=offline-build /build/vendor /opt/vehicle-upstreams/workers/corresponding-source/vendor
COPY --from=offline-build /build/plain_label_loader.py /opt/vehicle-upstreams/workers/
COPY upstream/workers/Cargo.toml upstream/workers/Cargo.lock upstream/workers/vag_blocks_worker.cpp upstream/workers/vag_blocks_worker.h upstream/prepare_workers.py /opt/vehicle-upstreams/workers/corresponding-source/
COPY --from=offline-build /build/vag_blocks_decoder.cpp /opt/vehicle-upstreams/workers/corresponding-source/
COPY upstream/plain_label_worker.py upstream/openvag_worker.py /opt/vehicle-upstreams/workers/
COPY upstream/NOTICES.md /opt/vehicle-upstreams/workers/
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
