"""Sample microservice used to demonstrate the CI/CD pipeline.

All environment-specific values come from environment variables, which
Kubernetes injects from a per-environment ConfigMap / Secret. Nothing
environment-specific is baked into the image.
"""
import os

from flask import Flask, jsonify

app = Flask(__name__)

APP_VERSION = os.getenv("APP_VERSION", "dev")
APP_ENV = os.getenv("APP_ENV", "local")
GREETING = os.getenv("GREETING", "hello")
# Used to simulate a bad release when demonstrating rollback.
FAIL_HEALTH = os.getenv("FAIL_HEALTH", "false").lower() == "true"


def add(a: int, b: int) -> int:
    return a + b


@app.get("/")
def index():
    return jsonify(message=GREETING, env=APP_ENV, version=APP_VERSION)


@app.get("/healthz")
def healthz():
    """Liveness probe."""
    if FAIL_HEALTH:
        return jsonify(status="unhealthy"), 500
    return jsonify(status="ok")


@app.get("/readyz")
def readyz():
    """Readiness probe."""
    if FAIL_HEALTH:
        return jsonify(status="not-ready"), 503
    return jsonify(status="ready")


@app.get("/api/add/<int:a>/<int:b>")
def api_add(a: int, b: int):
    return jsonify(result=add(a, b))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
