# IronTrack — Strength Training & Progressive Overload SaaS

IronTrack is a mobile-first, cloud-ready web application for logging strength workouts, automating double-progression overload recommendations, detecting training stagnation, and tracking smoothed 7-day bodyweight trends.

## Architecture Overview

IronTrack is organized as a clean monorepo following **Clean Architecture** on the backend (`routers -> services -> domain / repositories -> models`) with strict static typing across Python (`mypy --strict`) and TypeScript (`strict: true`).

- **Backend (`/backend`):** Python 3.12, FastAPI, SQLAlchemy 2.0 (Async + `asyncpg`), Alembic, Pydantic v2, Argon2id (`pwdlib`), PyJWT.
- **Frontend (`/frontend`):** React, TypeScript, Vite, Tailwind CSS, Recharts (dark-mode, mobile-first).
- **Database:** Normalized PostgreSQL 16 (3NF) with composite and partial unique indexes.
- **Infrastructure:** Multi-stage Dockerfiles, `docker-compose.yml` for one-command local boot, and GitHub Actions CI.

## Authentication Architecture & Cloud Free-Tier Trade-off

IronTrack implements stateless short-lived **JWT Access Tokens** (15 min) paired with persisted, **SHA-256 hashed Refresh Tokens** (7 days) featuring:

1. **Strict Refresh Token Rotation:** Every call to `POST /api/v1/auth/refresh` revokes the presented refresh token and issues a brand-new pair.
2. **Reuse Detection (Token Theft Mitigation):** If a previously rotated or revoked refresh token is presented again, IronTrack immediately revokes **all active refresh tokens** for that user, forcing re-authentication across all compromised sessions.
3. **Password Hashing:** Argon2id via `pwdlib[argon2]`.

### Trade-off: JSON Token Transport vs. `HttpOnly` Cookies in Cross-Domain Free Tier

When deploying on separate Cloud Free Tier origins (for example, frontend on `*.vercel.app` or `*.pages.dev` and backend on `*.onrender.com` or `*.fly.dev`), the frontend and API live on **different registrable root domains (cross-site)**. Modern mobile browsers — especially Safari iOS with Intelligent Tracking Prevention (ITP) and strict cross-site cookie partitioning — routinely block third-party `SameSite=None; Secure` cookies, breaking silent refresh flows right in the gym.

- **Chosen Strategy (JSON + Rotation + Reuse Detection):** Returning access and refresh tokens in JSON payloads avoids cross-site cookie blocking on Free Tier domains and keeps the API naturally mobile-client ready. To mitigate XSS token theft risks, access tokens are short-lived (kept in memory on the client), refresh tokens are rotated on every use, and reuse detection instantly invalidates the entire session family if a stolen token is replayed.
- **Custom Domain Upgrade Path:** When deploying both services under a shared apex domain (e.g., `app.irontrack.io` and `api.irontrack.io`), the transport can be upgraded to first-party `HttpOnly; Secure; SameSite=Lax` cookies with minimal router-level changes because `AuthService` is transport-agnostic.

## Local Quickstart (Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

- **Backend API & Swagger Docs:** `http://localhost:8000/docs`
- **Health Check (Live PostgreSQL):** `http://localhost:8000/health`
- **Frontend App:** `http://localhost:5173`

## Running Migrations & Tests

```bash
# Verify full Alembic migration cycle (upgrade -> downgrade -> upgrade)
docker compose exec backend alembic upgrade head
docker compose exec backend alembic downgrade base
docker compose exec backend alembic upgrade head

# Run backend test suite and static checks
docker compose exec backend pytest -v
docker compose exec backend ruff check app tests
docker compose exec backend mypy app
```
