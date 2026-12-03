FROM python:3.13-slim-bookworm AS dependencies
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.13-slim-bookworm
ARG VIDEO_DIR=/data/videos
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
RUN groupadd --gid 10001 catalog && useradd --uid 10001 --gid catalog catalog \
    && mkdir -p "$VIDEO_DIR" && chown catalog:catalog "$VIDEO_DIR"
WORKDIR /app
COPY --from=dependencies /opt/venv /opt/venv
COPY . .
USER catalog
EXPOSE 8000
CMD ["python", "start.py"]
