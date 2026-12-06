FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir ".[api]"
RUN useradd --create-home app
USER app
EXPOSE 8000
ENTRYPOINT ["repoask"]
CMD ["serve", "--host", "0.0.0.0", "--port", "8000"]
