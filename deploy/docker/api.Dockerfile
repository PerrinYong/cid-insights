FROM python:3.12-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:0.10.2 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/cid-insights/venv
WORKDIR /build

COPY pyproject.toml uv.lock README.md ./
COPY pipeline ./pipeline
COPY apps/api ./apps/api
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim-bookworm AS runtime

ENV PATH="/opt/cid-insights/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    MALLOC_ARENA_MAX=2 \
    MALLOC_TRIM_THRESHOLD_=131072 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid 10001 cid-insights \
    && useradd --uid 10001 --gid cid-insights --no-create-home --shell /usr/sbin/nologin cid-insights
COPY --from=builder /opt/cid-insights/venv /opt/cid-insights/venv

# The sitemap and HTML renderer must check the same reviewed English editions.
COPY apps/web/src/english/reports.json /opt/cid-insights/reports.json
COPY apps/web/src/english/profiles.json /opt/cid-insights/profiles.json
COPY apps/web/src/english/values.json apps/web/src/english/introductions.json /opt/cid-insights/search/english/
COPY apps/web/src/taxonomy/values.json /opt/cid-insights/search/taxonomy/
ENV CID_SEARCH_ASSETS=/opt/cid-insights/search
ENV CID_REPORT_EDITIONS=/opt/cid-insights/reports.json

USER 10001:10001
EXPOSE 8080
CMD ["uvicorn", "cid_insights_api.app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips", "*"]
