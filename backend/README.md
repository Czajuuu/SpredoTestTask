# Crypto Filter — Backend

FastAPI service that fetches cryptocurrency projects from CoinGecko and applies a 6-criteria filter.

## Setup

### 1. Prerequisites
- Python 3.11+

### 2. Install dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 3. Configure environment
```bash
cp .env.example .env
# Edit .env and add your CoinGecko API key (optional — works without one on the free tier)
```

### 4. Run the server
```bash
uvicorn app.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`.
Interactive docs (Swagger UI): `http://localhost:8000/docs`

---

## Endpoint

### `GET /api/coins`

Returns a JSON array of cryptocurrency projects that pass all filters.

**Response fields per coin:**

| Field | Type | Description |
|---|---|---|
| `id` | string | CoinGecko coin ID |
| `name` | string | Full project name |
| `symbol` | string | Ticker symbol |
| `image` | string | Logo URL |
| `market_cap` | number | Market capitalisation (USD) |
| `fully_diluted_valuation` | number | FDV (USD) |
| `total_volume` | number | 24h trading volume (USD) |
| `total_supply` | number | Total token supply |
| `max_supply` | number | Max token supply |
| `total_value_locked` | number | TVL (USD) |
| `preview_listing` | boolean | CoinGecko preview listing flag |
| `current_price` | number | Current price (USD) |
| `price_change_percentage_24h` | number | 24h price change % |

---

## Filter Criteria

| Criterion | Rule |
|---|---|
| Market Cap | > $0 |
| preview_listing | must be `true` |
| Supply | `max_supply` == `total_supply` |
| FDV | < $100,000,000 |
| 24h Volume | > $50,000 |
| TVL | > $50,000 |

---

## Architecture & Assumptions

### 2-Stage Filtering

The task requires fields from two different CoinGecko endpoints:

- `/coins/markets` — provides `market_cap`, `fdv`, `volume_24h`, `max_supply`, `total_supply`
- `/coins/{id}` — provides `preview_listing` and `total_value_locked`

Calling `/coins/{id}` for every coin would mean thousands of requests and instant rate-limiting.
Instead, the service uses a **2-stage approach**:

1. **Stage 1** — paginate through `/coins/markets` (250 coins/page, fast) and apply all filters available there. This reduces the candidate set dramatically.
2. **Stage 2** — call `/coins/{id}` only for the Stage 1 survivors (typically a very small number) to check `preview_listing` and `tvl`.

Concurrent Stage 2 requests are throttled to **5 at a time** (`asyncio.Semaphore`) to stay within CoinGecko's rate limits.

### Assumptions

- **`preview_listing`** — This field is not available in `/coins/markets`. It exists only in `/coins/{id}` and is `false` for virtually all established coins (Bitcoin example shows `false`). Coins with `preview_listing: true` are typically newly submitted projects not yet fully verified. In practice, the filter combination (especially `max_supply == total_supply` + `fdv < 100M` + `tvl > 50k` + `preview_listing == true`) may return zero results in a live environment, since preview-listed coins rarely have TVL data. The implementation is correct per the spec — real results depend on the live state of the CoinGecko database.
- **`max_supply == total_supply`** — compared with a tolerance of ±1 to account for floating-point precision differences in the API response.
- **API key** — The service works without a key (public free tier) but will be rate-limited to ~30 req/min. A Demo or Pro key is recommended for production use.
