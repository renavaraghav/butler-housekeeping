FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /opt/butler
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/butler PORT=10000
COPY requirements.txt ./
COPY deploy/requirements-render.txt ./deploy/
RUN pip install --no-cache-dir -r deploy/requirements-render.txt
COPY backend ./backend
COPY deploy/start-render.py ./deploy/
COPY --from=frontend /build/dist ./frontend/dist
USER 10001
EXPOSE 10000
CMD ["python", "deploy/start-render.py"]
