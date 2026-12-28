FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY genelens ./genelens
RUN pip install --no-cache-dir .
RUN useradd --create-home --uid 10001 genelens
USER genelens
EXPOSE 8000
CMD ["uvicorn", "genelens.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-server-header"]
