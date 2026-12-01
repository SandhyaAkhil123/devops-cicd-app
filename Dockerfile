FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Run as non-root
RUN useradd --uid 10001 --no-create-home appuser
USER 10001

EXPOSE 8080

# No environment-specific values here. Config arrives at runtime.
# FAIL_HEALTH exists ONLY for the rollback demo (Jenkins SIMULATE_BAD_RELEASE). Defaults to false.
ARG FAIL_HEALTH=false
ENV FAIL_HEALTH=${FAIL_HEALTH}
ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION}

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "app.main:app"]
