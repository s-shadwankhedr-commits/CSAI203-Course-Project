# Shared Expense & Budget Tracker - container image
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    DATABASE_URL=sqlite:////data/expenses.db

WORKDIR /app

# Install dependencies first so Docker can cache this layer
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code
COPY app.py config.py ./
COPY src ./src

# Run as a normal user; /data holds the SQLite database
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser
VOLUME /data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

# SECRET_KEY must be supplied at run time:  docker run -e SECRET_KEY=... -p 8000:8000 ...
CMD ["gunicorn", "--preload", "-w", "4", "--threads", "2", "-b", "0.0.0.0:8000", "app:create_app()"]
