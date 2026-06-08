FROM alpine:latest

WORKDIR /app

RUN apk add --no-cache python3 py3-pip

COPY pyproject.toml ./
COPY README.md ./
COPY src ./src
COPY scripts ./scripts

RUN adduser -D appuser \
    && mkdir -p /app/data /app/scripts \
    && chown -R appuser:appuser /app

ENV PYTHONPATH=/app/src

USER appuser

CMD ["python3", "-m", "coinglass_monitor.cli", "run-loop", "--interval-seconds", "300"]
