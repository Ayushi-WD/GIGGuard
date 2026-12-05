# GIG-Guard — Hosting & Deployment Guide

This guide covers hosting the full GIG-Guard project (FastAPI backend + Next.js frontend + SQLite database).

## Architecture Overview

| Layer | Technology | Role |
|-------|-----------|------|
| Backend | Python + FastAPI | API, authentication, worker profiles, verification |
| Frontend | Next.js 16 + React 19 + Tailwind | User interface, onboarding, dashboard |
| Database | SQLite (file-based) | Worker/user profiles, policies, claims |
| File Storage | Local `private_storage/` | Selfies, platform proof images (base64-encoded) |
| ML Model | scikit-learn + joblib | Risk scoring (optional, cached locally) |

## Prerequisites

- **Python 3.10+** with `pip`
- **Node.js 20+** with **pnpm 11**
- Git

---

## Option 1: Local Development (Docker Compose — Recommended)

Create a `docker-compose.yml` at the repository root:

```yaml
version: "3.8"

services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    environment:
      - AUTH_SECRET=change-me-in-production
      - AUTH_ENFORCED=true
      - PYTHONUNBUFFERED=1
    volumes:
      - ./backend/private_storage:/app/private_storage
      - ./backend/gig_guard.db:/app/gig_guard.db
    restart: unless-stopped

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/backend
    depends_on:
      - backend
    restart: unless-stopped
```

Create `backend/Dockerfile`:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Create `frontend/Dockerfile`:
```dockerfile
FROM node:20-slim

WORKDIR /app

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN npm install -g pnpm@11 && pnpm install

COPY . .

ENV NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/backend

RUN pnpm build

EXPOSE 3000

CMD ["pnpm", "start"]
```

Run:
```bash
docker compose up --build
```

- Backend: http://localhost:8000
- Frontend: http://localhost:3000
- API docs: http://localhost:8000/docs

---

## Option 2: Manual Deployment (VPS / Bare Metal)

### Step 1: Clone the repository

```bash
git clone <your-repo-url>
cd GIGGuard
```

### Step 2: Deploy the backend

```bash
cd backend

# Create virtual environment
python -m venv .venv
.\.venv\Scripts\activate  # Windows
# or: source .venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Set environment variables (create a .env file)
echo "AUTH_SECRET=your-strong-secret-here" > .env
echo "AUTH_ENFORCED=true" >> .env

# Run with uvicorn (use gunicorn/uvicorn in production)
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

For production, use a process manager like **systemd** or **supervisord**, and put **nginx** in front as a reverse proxy.

Example systemd service (`/etc/systemd/system/gigguard-backend.service`):
```ini
[Unit]
Description=GIG-Guard Backend
After=network.target

[Service]
User=www-data
WorkingDirectory=/opt/gigguard/backend
Environment="AUTH_SECRET=your-strong-secret-here"
Environment="AUTH_ENFORCED=true"
ExecStart=/opt/gigguard/backend/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

### Step 3: Deploy the frontend

```bash
cd frontend

# Install dependencies
pnpm install

# Create environment file
echo "NEXT_PUBLIC_API_BASE_URL=https://your-api-domain.com/api/backend" > .env.local

# Build for production
pnpm build

# Start production server
pnpm start
```

For production, serve the `.next` output with a process manager (PM2, systemd) behind nginx.

Example nginx config:
```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:3000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
    }

    location /api/backend {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

---

## Option 3: Cloud Platform Deployment

### Render (Recommended for quick deployment)

1. **Backend**: Create a new "Web Service" on Render, connect your repo, set:
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Environment variables: `AUTH_SECRET`, `AUTH_ENFORCED=true`
   - Disk: Add persistent disk for `private_storage/` and `gig_guard.db`

2. **Frontend**: Create a new "Web Service", connect your repo, set:
   - Build command: `pnpm install && pnpm build`
   - Start command: `pnpm start`
   - Environment variables: `NEXT_PUBLIC_API_BASE_URL=https://your-backend.onrender.com/api/backend`

### Railway

1. Connect your GitHub repo
2. Add two services: backend (Python) and frontend (Node.js)
3. Set environment variables on each
4. Railway provides automatic SSL and custom domains

### Fly.io

1. `fly launch` in both `backend/` and `frontend/` directories
2. Configure `fly.toml` for each
3. `fly deploy` for both

---

## Environment Variables Summary

### Backend (`.env`)
| Variable | Description | Default |
|----------|-------------|---------|
| `AUTH_SECRET` | Secret for signing JWT tokens | `dev-only-secret-change-me` |
| `AUTH_ENFORCED` | Enable authentication enforcement (`true`/`false`) | `false` |

### Frontend (`.env.local`)
| Variable | Description | Default |
|----------|-------------|---------|
| `NEXT_PUBLIC_API_BASE_URL` | Backend API base URL | `/api/backend` |

---

## Database & File Storage

- **SQLite**: The database file `gig_guard.db` is created automatically in `backend/`. For production, back it up regularly and consider migrating to PostgreSQL.
- **Private storage**: Selfies and platform proofs are stored in `backend/private_storage/`. This directory must be persisted across restarts (use a Docker volume or persistent disk).
- **In-memory OTP store**: Phone and Aadhaar OTPs are stored in memory. They are lost on server restart — acceptable for prototype, use Redis for production.

---

## Security Checklist for Production

- [ ] Set `AUTH_SECRET` to a strong random value
- [ ] Set `AUTH_ENFORCED=true` to enable authentication
- [ ] Remove console logging of OTP codes from `backend/app/routers/profile.py`
- [ ] Use HTTPS (TLS) in production
- [ ] Set secure cookie flags if using sessions
- [ ] Regularly back up `gig_guard.db` and `private_storage/`
- [ ] Replace mock OTP (`123456`) with real SMS gateway integration
- [ ] Replace local Verhoeff-only Aadhaar check with a real identity verification provider
