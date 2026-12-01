FROM python:3.12-slim
WORKDIR /app
COPY *.py index.html /app/
RUN useradd -m codex && chown -R codex:codex /app
USER codex
ENV CODEX_BIND=0.0.0.0
EXPOSE 8765
CMD ["python","server.py"]
