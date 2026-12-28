FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY requirements-render.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r requirements-render.txt && python -m pip check
COPY scripts/prepare_viewer.py scripts/
RUN mkdir -p genelens/static && python scripts/prepare_viewer.py
COPY genelens ./genelens
RUN useradd --create-home --uid 10001 genelens
USER genelens
EXPOSE 8000
CMD ["uvicorn", "genelens.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-server-header", "--ws", "none"]
