# Image for the Wiremit transfers API.
# Small official Python base image (Debian "slim" variant).
FROM python:3.13-slim

# Don't write .pyc files; print logs immediately (no buffering).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first, in their own layer: Docker reuses this
# cached layer on rebuilds unless requirements.txt itself changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Then copy the application code.
COPY app/ ./app/

# Run as an unprivileged user, not root.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# Let Docker know whether the API is healthy (uses Python, so no curl
# needs to be installed in the image).
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status == 200 else 1)"

# 0.0.0.0 so the API is reachable from outside the container.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
