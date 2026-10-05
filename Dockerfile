# =========================================================
# SECURE IT HELPDESK - DOCKER IMAGE
# =========================================================

FROM python:3.13-slim


# Prevent Python from writing .pyc files and buffer logs.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1


# Project root inside the container.
WORKDIR /app


# Install Python dependencies first so Docker can reuse
# this layer when application code changes.
COPY backend/requirements.txt /app/backend/requirements.txt


RUN python -m pip install --no-cache-dir     -r /app/backend/requirements.txt


# Copy application code.
COPY backend /app/backend
COPY frontend /app/frontend
COPY docker-entrypoint.py /app/docker-entrypoint.py


# The SQLite database and Flask secret are created in
# backend/instance and mounted from the host at runtime.
RUN mkdir -p /app/backend/instance


EXPOSE 5000


CMD ["python", "/app/docker-entrypoint.py"]
