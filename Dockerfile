FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.15 /uv /usr/local/bin/uv
WORKDIR /service
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
ENV PATH="/service/.venv/bin:$PATH"
COPY app app
COPY bank bank
COPY control control
COPY db db
COPY data/organiser/*.xlsx data/organiser/
CMD ["sh","-c","python -m bank.seed && exec uvicorn app.main:app --host 0.0.0.0 --no-access-log"]
