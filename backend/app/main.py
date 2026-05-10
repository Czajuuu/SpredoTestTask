"""
Main FastAPI application.

Single endpoint: GET /api/coins
Returns the filtered list of cryptocurrency projects.
"""

import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.services.coingecko import get_filtered_coins

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

app = FastAPI(
    title="Crypto Filter API",
    description="Returns cryptocurrency projects matching the 6-criteria filter from CoinGecko.",
    version="1.0.0",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
# Allows the React frontend (running on any localhost port) to call us.
# In production you'd restrict origins to your actual domain.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/api/coins", summary="Get filtered cryptocurrency projects")
async def get_coins() -> list[dict]:
    """
    Fetches all coins from CoinGecko and applies the following filters:

    - Market Cap > 0~~
    - preview_listing == true
    - max_supply == total_supply
    - Fully Diluted Valuation < $100M
    - 24h Trading Volume > $50k
    - Total Value Locked > $50k

    Uses a 2-stage approach to minimise API calls (see services/coingecko.py).
    """
    try:
        coins = await get_filtered_coins()
        return coins
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"CoinGecko API error: {exc}")


@app.get("/health", include_in_schema=False)
async def health() -> dict:
    return {"status": "ok"}
