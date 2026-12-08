FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
COPY public ./public
ENV PORT=8000 DB_PATH=/data/codigo_verde.sqlite3 COOKIE_SECURE=1 PYTHONUNBUFFERED=1
VOLUME ["/data"]
EXPOSE 8000
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 8 --timeout 30 server:application"]
