# Tomato Live Backend

A high-performance order dispatch and live tracking backend built with FastAPI and PostgreSQL.

## Features & Contract Implementation
- **M1 Auth & Validation**: Pydantic input validation and structured error handling.
- **M2 State Machine & Idempotency**: Strict enforcement of order status flow (`PLACED` → `ACCEPTED` → `READY` → `PICKED_UP` → `DELIVERED`) and idempotent order creation via `Idempotency-Key`.
- **M3 Rider Locations**: Efficient location ingestion and offline detection for riders silent for >60 seconds.
- **M4 Dispatch Worker**: Automated spatial nearest-rider assignment.
- **M5 Live Tracking**: Real-time tracking via Server-Sent Events (SSE) at `GET /api/orders/{id}/track`.
- **M6 Payments Webhook**: Secure HMAC-SHA256 signature verification (`X-Signature`) using secret `whsec_aiopen_r2_test`.
- **M7 AI Support**: Grounded support answers via `POST /api/support/ask`.
- **Test Hooks**: Fully implemented evaluation hooks (`POST /api/eval/actors`, `GET /api/riders/{id}/offers`, `POST /api/riders/{id}/offers/{offerId}/accept`).
- **Bonus Features**: Order batching (up to 2 orders per rider route) and in-memory rate limiting.

## Setup & Running

### Using Docker Compose
```bash
docker-compose up --build
```

### Environment Variables
Create a `.env` file or set the following variables:
- `DATABASE_URL=postgresql://user:password@localhost:5432/tomato_db`
- `REDIS_URL=redis://localhost:6379`
- `ENABLE_EVAL_ACTORS=true`
- `WEBHOOK_SECRET=whsec_aiopen_r2_test`

## API Documentation
Interactive OpenAPI docs are available at:
- `http://localhost:8000/docs`
