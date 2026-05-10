import { useState, useEffect, useMemo } from "react";
import { fetchCoins, type Coin } from "./api";
import "./App.css";

type SortKey = "market_cap" | "total_volume";
type SortDir = "desc" | "asc";

const fmt = (n: number | null, decimals = 0) =>
  n == null
    ? "—"
    : new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
        maximumFractionDigits: decimals,
        notation: n >= 1_000_000 ? "compact" : "standard",
      }).format(n);

const pct = (n: number | null) =>
  n == null ? "—" : `${n >= 0 ? "+" : ""}${n.toFixed(2)}%`;

export default function App() {
  const [coins, setCoins] = useState<Coin[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [maxFdv, setMaxFdv] = useState<string>("");
  const [sortKey, setSortKey] = useState<SortKey>("market_cap");
  const [sortDir, setSortDir] = useState<SortDir>("desc");

  useEffect(() => {
    fetchCoins()
      .then(setCoins)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const displayed = useMemo(() => {
    let list = [...coins];

    if (search.trim()) {
      const q = search.trim().toLowerCase();
      list = list.filter((c) => c.name.toLowerCase().includes(q));
    }

    const fdvCap = parseFloat(maxFdv);
    if (!isNaN(fdvCap) && fdvCap > 0) {
      list = list.filter(
        (c) => c.fully_diluted_valuation != null && c.fully_diluted_valuation <= fdvCap
      );
    }

    list.sort((a, b) => {
      const av = a[sortKey] ?? 0;
      const bv = b[sortKey] ?? 0;
      return sortDir === "desc" ? bv - av : av - bv;
    });

    return list;
  }, [coins, search, maxFdv, sortKey, sortDir]);

  function handleSort(key: SortKey) {
    if (key === sortKey) {
      setSortDir((d) => (d === "desc" ? "asc" : "desc"));
    } else {
      setSortKey(key);
      setSortDir("desc");
    }
  }

  const sortArrow = (key: SortKey) =>
    sortKey === key ? (sortDir === "desc" ? " ▼" : " ▲") : " ⇅";

  return (
    <div className="app">
      <header className="header">
        <h1>Crypto Filter</h1>
        <p className="subtitle">
          mcap &gt; 0 · preview listing · max supply = total supply ·
          FDV &lt; $100M · volume &gt; $50k · TVL &gt; $50k
        </p>
      </header>

      <div className="controls">
        <input
          type="text"
          placeholder="Search by name… (e.g. eth)"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="input"
        />
        <input
          type="number"
          placeholder="Max FDV (USD)…"
          value={maxFdv}
          onChange={(e) => setMaxFdv(e.target.value)}
          min={0}
          className="input"
        />
        <div className="sort-buttons">
          <span className="sort-label">Sort by:</span>
          <button
            onClick={() => handleSort("market_cap")}
            className={`btn ${sortKey === "market_cap" ? "btn-active" : ""}`}
          >
            Market Cap{sortArrow("market_cap")}
          </button>
          <button
            onClick={() => handleSort("total_volume")}
            className={`btn ${sortKey === "total_volume" ? "btn-active" : ""}`}
          >
            24h Volume{sortArrow("total_volume")}
          </button>
        </div>
      </div>

      {loading && (
        <div className="state-box">
          <div className="spinner" />
          <p>Fetching & filtering data from CoinGecko… this may take a moment.</p>
        </div>
      )}

      {error && (
        <div className="state-box error">
          <p>⚠️ {error}</p>
          <p className="hint">Make sure the backend is running on port 8000.</p>
        </div>
      )}

      {!loading && !error && (
        <>
          <p className="count">
            {displayed.length} coin{displayed.length !== 1 ? "s" : ""} match the filters
            {coins.length !== displayed.length ? ` (${coins.length} total from backend)` : ""}
          </p>

          {displayed.length === 0 ? (
            <div className="state-box">
              <p>No coins match the current filters.</p>
            </div>
          ) : (
            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Coin</th>
                    <th>Price</th>
                    <th onClick={() => handleSort("market_cap")} className="sortable">
                      Market Cap{sortArrow("market_cap")}
                    </th>
                    <th onClick={() => handleSort("total_volume")} className="sortable">
                      24h Volume{sortArrow("total_volume")}
                    </th>
                    <th>FDV</th>
                    <th>TVL</th>
                    <th>24h %</th>
                  </tr>
                </thead>
                <tbody>
                  {displayed.map((coin, i) => (
                    <tr key={coin.id}>
                      <td className="num">{i + 1}</td>
                      <td className="coin-cell">
                        {coin.image && (
                          <img src={coin.image} alt={coin.name} className="coin-img" />
                        )}
                        <div>
                          <span className="coin-name">{coin.name}</span>
                          <span className="coin-symbol">{coin.symbol}</span>
                        </div>
                      </td>
                      <td>{fmt(coin.current_price, 6)}</td>
                      <td>{fmt(coin.market_cap)}</td>
                      <td>{fmt(coin.total_volume)}</td>
                      <td>{fmt(coin.fully_diluted_valuation)}</td>
                      <td>{fmt(coin.total_value_locked)}</td>
                      <td className={(coin.price_change_percentage_24h ?? 0) >= 0 ? "positive" : "negative"}>
                        {pct(coin.price_change_percentage_24h)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
