# syntax=docker/dockerfile:1

# Selected main-branch base image from merged PR #13.
# Continue to run security scans and application/AI regression tests when it changes.
FROM python:3.12-alpine3.24

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app/backend

# Install Python dependencies. scikit-learn may need a source build on musl,
# so compiler/build packages are temporary; retain only native runtime libs.
COPY backend/requirements.txt .
RUN set -eux; \
    apk add --no-cache --virtual .build-deps \
        build-base \
        gfortran \
        linux-headers \
        openblas-dev; \
    apk add --no-cache \
        libgfortran \
        libgomp \
        libstdc++ \
        openblas; \
    pip install --no-cache-dir -r requirements.txt; \
    apk del .build-deps

# Copy the Flask backend and the static frontend.
COPY backend/ ./
COPY frontend/ ../frontend/

# Train the severity model using the same Python/scikit-learn environment
# that will be used at runtime.
RUN python ai/train_severity_model.py --fast

# Create the same unprivileged runtime identity and writable application dirs.
RUN addgroup -S -g 10001 helpdesk \
    && adduser -S -D -u 10001 -G helpdesk \
        -h /home/helpdesk -s /sbin/nologin helpdesk \
    && install -d -o helpdesk -g helpdesk -m 0750 \
        /app/backend/instance /app/backend/ai/models \
    && chown -R helpdesk:helpdesk /app/backend/ai/models

USER 10001:10001

EXPOSE 5000

# Keep the existing database initialization, migrations, and Gunicorn settings.
CMD ["sh", "-c", "python init_db.py && python migrate_db.py && exec gunicorn --bind 0.0.0.0:5000 --workers ${WEB_CONCURRENCY:-2} --worker-class gthread --threads ${GUNICORN_THREADS:-4} --timeout 30 --graceful-timeout 10 --keep-alive 5 --limit-request-line 4094 --limit-request-fields 100 --limit-request-field_size 8190 --max-requests 2000 --max-requests-jitter 200 app:app"]
