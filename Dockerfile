FROM python:3.11-slim

WORKDIR /app

# Install backend + ML dependencies from repo root so `-r ../ml_models/requirements.txt` resolves.
COPY ml_models/requirements.txt ./ml_models/requirements.txt
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copy backend, ML models, and fraud engine packages.
COPY ml_models ./ml_models
COPY fraud_engine ./fraud_engine
COPY backend ./backend

# Train the risk model artifact (gitignored) so ML endpoints work out of the box.
RUN python -m ml_models.generate_data && python -m ml_models.train_model

# Ensure private_storage directories exist and run as non-root user for Hugging Face Spaces.
RUN mkdir -p /app/backend/private_storage/proofs /app/backend/private_storage/selfies \
    && useradd -m -u 1000 user \
    && chown -R user:user /app

USER user
WORKDIR /app/backend

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
