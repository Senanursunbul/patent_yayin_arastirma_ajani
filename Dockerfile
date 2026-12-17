FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY uygulama/ ./uygulama/
COPY ajanlar/ ./ajanlar/
COPY araclar/ ./araclar/
COPY arayuz/ ./arayuz/
COPY degerlendirme/ ./degerlendirme/
COPY testler/ ./testler/
COPY pyproject.toml ./

EXPOSE 8000

CMD ["uvicorn", "uygulama.ana:uygulama", "--host", "0.0.0.0", "--port", "8000"]
