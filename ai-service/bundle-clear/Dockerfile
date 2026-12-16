# Gunakan base image Python 3.13 slim agar ringan
FROM python:3.13-slim

# Set direktori kerja di dalam container
WORKDIR /app

# Mencegah Python membuat file .pyc dan memperlancar log terminal
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Salin dan install dependencies terlebih dahulu (memanfaatkan cache Docker)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Salin seluruh kode sumber (app.py, src/, dan data/)
COPY app.py .
COPY src/ ./src/
COPY data/ ./data/

# Buka port 8001 untuk FastAPI
EXPOSE 8001

# Jalankan server Uvicorn saat container aktif
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8001"]