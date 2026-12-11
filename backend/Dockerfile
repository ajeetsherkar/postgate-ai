FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

COPY tests ./tests

COPY alembic.ini ./backend/alembic.ini

COPY alembic ./backend/alembic

COPY start.sh ./start.sh

RUN chmod +x /app/start.sh

CMD ["/app/start.sh"]
