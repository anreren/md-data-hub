FROM node:22-slim AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ ./backend/
COPY --from=frontend-build /app/backend/static ./backend/static
COPY .env.example ./.env.example

ENV HOST=0.0.0.0
ENV PORT=8000
ENV DATA_DIR=/app/data
ENV PYTHONPATH=/app/backend

EXPOSE 8000
VOLUME ["/app/data"]
CMD ["python", "backend/run_server.py"]
