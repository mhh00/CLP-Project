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
CMD ["sh", "-c", "python init_db.py && python migrate_db.py && python app.py"]
