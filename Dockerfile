FROM python:3.12-slim AS deps
COPY --from=ghcr.io/astral-sh/uv:0.12.15 /uv /usr/local/bin/uv
WORKDIR /service
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --extra demo --no-cache --no-build

FROM python:3.12-slim AS voices
COPY voice/install_piper.py /install_piper.py
RUN PIPER_DIR=/opt/piper python /install_piper.py

FROM python:3.12-slim
COPY --from=voices /opt/piper /opt/piper
ENV PIPER_DIR=/opt/piper
RUN apt-get update && apt-get install -y --no-install-recommends libespeak-ng1 ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -m 700 -o 10001 -g 10001 /state
ENV PATH="/service/.venv/bin:$PATH" PYTHONPATH=/service PYTHONDONTWRITEBYTECODE=1 HOME=/state
WORKDIR /service
COPY --from=deps /service/.venv .venv
COPY app app
COPY bank bank
COPY control control
COPY db db
COPY dialogue dialogue
COPY kb kb
COPY scripts/index_kb.py scripts/
COPY voice voice
COPY web web
COPY data data
COPY bench/eval-07c/public-manifest.json bench/eval-07c/public-manifest.json
USER 10001:10001
CMD ["sh","-c","cd /state && python -m bank.seed && cd /service && exec python -m app.serve"]
