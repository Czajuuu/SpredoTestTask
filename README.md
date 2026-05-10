# Crypto Filter — Full-Stack Task

A full-stack application that fetches cryptocurrency project data from CoinGecko and displays it with filtering, search, and sorting.

---

## How to Run

### Prerequisites
- Python 3.11+
- Node.js 18+ (with npm)
- A free CoinGecko Demo API key — get one at [coingecko.com/en/api](https://www.coingecko.com/en/api)

### 1. Backend

```bash
cd backend
pip install -r requirements.txt
```

Create a `.env` file in the `backend/` folder:
```
COINGECKO_API_KEY=CG-your-key-here
```

Start the server:
```bash
uvicorn app.main:app --reload --port 8000
```

API available at `http://localhost:8000`  
Interactive docs at `http://localhost:8000/docs`

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

App available at `http://localhost:5173`

> Both backend and frontend must be running at the same time.

---

## What I Completed

### Backend (Python / FastAPI)
- `GET /api/coins` endpoint returning filtered cryptocurrency projects
- All 6 filter criteria implemented:
  - Market Cap > 0
  - `preview_listing == true`
  - `max_supply == total_supply`
  - FDV < $100,000,000
  - 24h Trading Volume > $50,000
  - Total Value Locked > $50,000
- CORS configured for local frontend development
- Clean project structure with separated service layer

### Frontend (React / TypeScript / Vite)
- Fetches data exclusively from the backend (never calls CoinGecko directly)
- Displays coins in a table with: name, symbol, price, market cap, 24h volume, FDV, TVL, 24h % change
- **Search by name** — partial, case-insensitive match (e.g. `eth` → Ethereum)
- **FDV filter** — user-defined upper bound, applied client-side
- **Sorting** — by Market Cap or 24h Volume, toggleable asc/desc via buttons and column headers

---

## Assumptions & Limitations

### Two-stage filtering architecture
CoinGecko splits the required data across two endpoints:
- `/coins/markets` — provides `market_cap`, `fdv`, `volume_24h`, `max_supply`, `total_supply`
- `/coins/{id}` — provides `preview_listing` and `total_value_locked`

Calling `/coins/{id}` for every coin would mean thousands of requests. Instead, the backend uses a **2-stage approach**: first paginate through `/coins/markets` and apply all available filters cheaply, then call `/coins/{id}` only for the coins that pass Stage 1. This dramatically reduces the number of individual requests.

### `preview_listing` behaviour
`preview_listing: true` is a CoinGecko flag for newly submitted coins that are not yet fully verified. For virtually all established coins (Bitcoin, Ethereum, etc.) this field is `false`. In practice, the combined filter set — especially `preview_listing == true` together with `tvl > $50k` and `fdv < $100M` — may return zero or very few results depending on the live state of the CoinGecko database. The implementation is correct per the specification; real results depend on current data.

### Rate limiting
The CoinGecko Demo plan allows 30 requests/minute. The backend adds a 2.5s delay between pagination pages and between Stage 2 detail requests to stay within this limit. As a result, the first request to `/api/coins` can take several minutes to complete.

**In a production environment this would be solved by:**
- A background job that refreshes the filtered list every 5–10 minutes
- An in-memory or Redis cache serving the pre-computed result instantly
- The `/api/coins` endpoint would return the cached list with near-zero latency

### `max_supply == total_supply` comparison
Compared with a tolerance of ±1 to account for floating-point precision differences in the API response.
