# syntax=docker/dockerfile:1

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app/backend

# Install Python dependencies separately so Docker can cache this layer.
COPY backend/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy the Flask backend and the static frontend.
COPY backend/ .
COPY frontend/ ../frontend/

# Train the severity model inside the image so the pickle always matches the
# scikit-learn version installed here.
RUN python ai/train_severity_model.py --fast

EXPOSE 5000

# Create/update the database schema and migrations before starting Flask.
CMD ["sh", "-c", "python init_db.py && python migrate_db.py && gunicorn --bind 0.0.0.0:5000 --workers ${WEB_CONCURRENCY:-2} --worker-class gthread --threads ${GUNICORN_THREADS:-4} --timeout 30 --graceful-timeout 10 --keep-alive 5 --limit-request-line 4094 --limit-request-fields 100 --limit-request-field_size 8190 --max-requests 2000 --max-requests-jitter 200 app:app"]
