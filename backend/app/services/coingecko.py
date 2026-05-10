"""
CoinGecko API service.

Strategy (2-stage filtering):
  Stage 1 — /coins/markets (bulk, 250 coins/page)
            Pre-filter: mcap > 0, fdv < 100M, volume_24h > 50k, max_supply == total_supply
  Stage 2 — /coins/{id} (per-coin, only survivors from Stage 1)
            Final filter: preview_listing == True, tvl > 50k

This minimises API calls: we only hit the expensive per-coin endpoint
for the small subset that passed the cheap bulk filter.
"""

import asyncio
import os
import logging
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# ── API config ────────────────────────────────────────────────────────────────

API_KEY = os.getenv("COINGECKO_API_KEY", "")

# Pro key → pro endpoint; no key / Demo key → public endpoint
if API_KEY and not API_KEY.startswith("CG-"):
    BASE_URL = "https://pro-api.coingecko.com/api/v3"
    AUTH_HEADER = {"x-cg-pro-api-key": API_KEY}
else:
    BASE_URL = "https://api.coingecko.com/api/v3"
    # Demo key goes as query param; if empty — free public (no auth)
    AUTH_HEADER = {"x-cg-demo-api-key": API_KEY} if API_KEY else {}

# ── Filter thresholds (business rules from the task) ──────────────────────────

MCAP_MIN = 0          # market cap > 0
FDV_MAX = 100_000_000 # fdv < $100M
VOLUME_MIN = 50_000   # 24h volume > $50k
TVL_MIN = 50_000      # tvl > $50k

# How many coins to fetch per /coins/markets page (max allowed: 250)
PAGE_SIZE = 250

# Max concurrent requests to /coins/{id} — keeps us within rate limits
DETAIL_CONCURRENCY = 1


# ── Stage 1: bulk market data ─────────────────────────────────────────────────

async def _fetch_markets_page(client: httpx.AsyncClient, page: int) -> list[dict]:
    """Fetch one page of /coins/markets."""
    resp = await client.get(
        f"{BASE_URL}/coins/markets",
        headers=AUTH_HEADER,
        params={
            "vs_currency": "usd",
            "order": "market_cap_desc",
            "per_page": PAGE_SIZE,
            "page": page,
            "sparkline": "false",
            "locale": "en",
        },
    )
    resp.raise_for_status()
    return resp.json()


def _passes_stage1(coin: dict) -> bool:
    """
    Apply all filters that are available from /coins/markets.
    Returns True if the coin is a candidate for Stage 2.
    """
    mcap: float | None = coin.get("market_cap")
    fdv: float | None = coin.get("fully_diluted_valuation")
    volume: float | None = coin.get("total_volume")
    max_supply: float | None = coin.get("max_supply")
    total_supply: float | None = coin.get("total_supply")

    if mcap is None or mcap <= MCAP_MIN:
        return False
    if fdv is None or fdv >= FDV_MAX:
        return False
    if volume is None or volume <= VOLUME_MIN:
        return False
    # max_supply == total_supply (both must be non-null and equal)
    if max_supply is None or total_supply is None:
        return False
    if abs(max_supply - total_supply) > 1:   # tolerance for float rounding
        return False

    return True


# ── Stage 2: per-coin detail ──────────────────────────────────────────────────

async def _fetch_coin_detail(client: httpx.AsyncClient, coin_id: str) -> dict | None:
    """Fetch /coins/{id} for preview_listing and total_value_locked."""
    try:
        resp = await client.get(
            f"{BASE_URL}/coins/{coin_id}",
            headers=AUTH_HEADER,
            params={
                "localization": "false",
                "tickers": "false",
                "market_data": "true",
                "community_data": "false",
                "developer_data": "false",
                "sparkline": "false",
            },
        )
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as exc:
        logger.warning("Failed to fetch detail for %s: %s", coin_id, exc)
        return None


def _passes_stage2(detail: dict) -> bool:
    """
    Apply filters that only exist in /coins/{id}:
      - preview_listing == True
      - total_value_locked (USD) > 50k
    """
    if not detail.get("preview_listing", False):
        return False

    tvl = detail.get("market_data", {}).get("total_value_locked")
    if tvl is None:
        return False
    tvl_usd = tvl.get("usd") if isinstance(tvl, dict) else None
    if tvl_usd is None or tvl_usd <= TVL_MIN:
        return False

    return True


def _build_result(stage1: dict, detail: dict) -> dict:
    """Merge stage-1 market data with stage-2 detail into a clean response object."""
    tvl_data = detail.get("market_data", {}).get("total_value_locked", {})
    tvl_usd = tvl_data.get("usd") if isinstance(tvl_data, dict) else None

    return {
        "id": stage1["id"],
        "name": stage1["name"],
        "symbol": stage1["symbol"].upper(),
        "image": stage1.get("image"),
        "market_cap": stage1.get("market_cap"),
        "fully_diluted_valuation": stage1.get("fully_diluted_valuation"),
        "total_volume": stage1.get("total_volume"),
        "total_supply": stage1.get("total_supply"),
        "max_supply": stage1.get("max_supply"),
        "total_value_locked": tvl_usd,
        "preview_listing": detail.get("preview_listing"),
        "current_price": stage1.get("current_price"),
        "price_change_percentage_24h": stage1.get("price_change_percentage_24h"),
    }


# ── Main public function ──────────────────────────────────────────────────────

async def get_filtered_coins() -> list[dict[str, Any]]:
    """
    Fetch and filter coins according to all 6 business-rule criteria.
    Returns a list of matching coin objects ready for the API response.
    """
    results: list[dict] = []

    async with httpx.AsyncClient(timeout=30.0) as client:

        # ── Stage 1: paginate through all coins, apply cheap filters ──────────
        page = 1
        stage1_candidates: list[dict] = []

        while True:
            logger.info("Fetching /coins/markets page %d", page)
            coins = await _fetch_markets_page(client, page)

            if not coins:
                break  # no more pages

            for coin in coins:
                if _passes_stage1(coin):
                    stage1_candidates.append(coin)

            # CoinGecko returns fewer items on the last page — stop paginating
            if len(coins) < PAGE_SIZE:
                break
            await asyncio.sleep(2.5)
            page += 1

        logger.info(
            "Stage 1 complete: %d candidates from %d pages",
            len(stage1_candidates), page,
        )

        # ── Stage 2: fetch detail for each candidate, throttled ───────────────
        semaphore = asyncio.Semaphore(DETAIL_CONCURRENCY)

        async def _fetch_and_filter(stage1_coin: dict) -> dict | None:
            async with semaphore:
                await asyncio.sleep(2.5)
                detail = await _fetch_coin_detail(client, stage1_coin["id"])
                if detail and _passes_stage2(detail):
                    return _build_result(stage1_coin, detail)
                return None

        tasks = [_fetch_and_filter(c) for c in stage1_candidates]
        outcomes = await asyncio.gather(*tasks)

        results = [r for r in outcomes if r is not None]

    logger.info("Final result: %d coins passed all filters", len(results))
    return results
