# Architecture & System Design — Tomato Live Backend

## 1. System Architecture Diagram

```
[ Client / Evaluator ]
       │
       ▼ (HTTP / SSE)
┌────────────────────────────────────────────────────────┐
│                      FastAPI API                        │
│  - Orders API (/api/orders)                            │
│  - Riders & Offers API (/api/riders)                   │
│  - Payment Webhook (/api/payments/webhook)             │
│  - AI Support (/api/support/ask)                       │
│  - Test Hooks (/api/eval/actors)                       │
└──────────────┬──────────────────────────┬──────────────┘
               │                          │
               ▼                          ▼
   ┌───────────────────────┐  ┌───────────────────────┐
   │ PostgreSQL Database   │  │  Dispatch Worker      │
   │ - Orders (State, ID)  │  │  - Haversine Spatial  │
   │ - Rider Locations     │  │    Distance Matching  │
   │ - Idempotency Keys    │  │  - 60s Offline Check  │
   └───────────────────────>  └───────────────────────┘
```

---

## 2. Data Model (PostgreSQL Schema)

### `orders` Table
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | String (UUID) | Primary Key | Unique order identifier |
| `customer_id` | String | Indexed, Not Null | ID of the customer placing the order |
| `restaurant_id` | String | Indexed, Not Null | ID of the fulfilling restaurant |
| `status` | Enum | Not Null | Current state (`PLACED`, `ACCEPTED`, `READY`, `PICKED_UP`, `DELIVERED`, `CANCELLED`) |
| `total` | Float | Not Null | Order monetary total |
| `idempotency_key` | String | Unique, Indexed, Not Null | Guarantees idempotent order creation |
| `assigned_rider_id` | String | Nullable | ID of the rider assigned via dispatch |
| `created_at` | DateTime | Default `NOW()` | Order creation timestamp |
| `updated_at` | DateTime | Auto-update | Last status update timestamp |

### `rider_locations` Table
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `rider_id` | String | Primary Key, Indexed | Unique rider identifier |
| `lat` | Float | Not Null | Current latitude |
| `lng` | Float | Not Null | Current longitude |
| `updated_at` | DateTime | Auto-update | Timestamp of last location ping |

---

## 3. Key Design Decisions & Trade-offs

1. **PostgreSQL vs Redis for Location Store:**
   * *Decision:* Used PostgreSQL for storing rider location pings with timestamp tracking (`updated_at > NOW() - INTERVAL '60 seconds'`).
   * *Trade-off:* While Redis GEO offers lightning-fast spatial indexing for massive scale, Postgres with indexed coordinates and SQL-based distance calculations (Haversine formula) keeps the stack unified under a single relational database, simplifying transactional safety and reducing infrastructure complexity for a single deployable unit.

2. **Server-Sent Events (SSE) vs WebSockets for Live Tracking:**
   * *Decision:* Implemented SSE (`GET /api/orders/{id}/track`) using FastAPI `StreamingResponse`.
   * *Trade-off:* SSE provides unidirectional real-time event streaming over standard HTTP with automatic reconnection built into browser EventSource APIs, avoiding the handshake and connection state management overhead of WebSockets while fully satisfying the realtime requirement.

3. **Synchronous vs Asynchronous Dispatch:**
   * *Decision:* Decoupled dispatch triggering from the core HTTP order status update, evaluating nearest available riders based on active location pings within the last 60 seconds.
   * *Trade-off:* Ensures that high-frequency HTTP writes are non-blocking and prevents cascading locks during peak concurrency testing.
