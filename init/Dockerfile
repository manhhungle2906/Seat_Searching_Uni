FROM python:3.12-slim

WORKDIR /opt/campusreserve
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r ./backend/requirements.txt

COPY backend/app ./backend/app
COPY database/migrations ./database/migrations
COPY database/seeds ./database/seeds
COPY scripts/init-db.py ./scripts/init-db.py

ENTRYPOINT ["python", "scripts/init-db.py"]
