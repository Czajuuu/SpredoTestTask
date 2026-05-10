// api.ts — all backend communication lives here.
// The frontend NEVER calls CoinGecko directly.

export interface Coin {
  id: string;
  name: string;
  symbol: string;
  image: string | null;
  market_cap: number | null;
  fully_diluted_valuation: number | null;
  total_volume: number | null;
  total_supply: number | null;
  max_supply: number | null;
  total_value_locked: number | null;
  preview_listing: boolean;
  current_price: number | null;
  price_change_percentage_24h: number | null;
}

const BACKEND_URL = "http://localhost:8000";

export async function fetchCoins(): Promise<Coin[]> {
  const res = await fetch(`${BACKEND_URL}/api/coins`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail ?? `HTTP ${res.status}`);
  }
  return res.json();
}
