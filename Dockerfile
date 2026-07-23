FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY referral_pipeline.py .
COPY data/ ./data/

RUN mkdir -p /app/output

CMD ["python", "referral_pipeline.py"]