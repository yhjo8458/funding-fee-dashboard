"use client";

import { RefreshCw, Search, Star, Wifi, WifiOff } from "lucide-react";
import { useMemo, useState } from "react";
import type {
  ExchangeConfig,
  ExchangeId,
  ExchangeStatus,
  FundingDashboardState,
  FundingRateSnapshot,
  TickerConfig
} from "@/domain/funding";
import { formatFundingRate, getFundingTone, getHeatmapAlpha } from "@/lib/format";
import { useFundingStream } from "@/ui/hooks/useFundingStream";
import { useTickerFavorites } from "@/ui/hooks/useTickerFavorites";

interface FundingGapCandidate {
  ticker: TickerConfig;
  spread: number;
  high: FundingRateSnapshot;
  low: FundingRateSnapshot;
}

const coinColors: Record<string, string> = {
  BTC: "#f7931a",
  ETH: "#9aa8ff",
  SOL: "#22c55e",
  XRP: "#94a3b8",
  DOGE: "#d4af37",
  BNB: "#f3ba2f",
  BCH: "#8bc34a"
};

function buildCellMap(state: FundingDashboardState | null) {
  const map = new Map<string, FundingRateSnapshot>();

  for (const cell of state?.cells ?? []) {
    map.set(`${cell.exchangeId}:${cell.ticker}`, cell);
  }

  return map;
}

function buildStatusMap(state: FundingDashboardState | null) {
  const map = new Map<ExchangeId, ExchangeStatus>();

  for (const status of state?.statuses ?? []) {
    map.set(status.exchangeId, status);
  }

  return map;
}

function formatTime(timestamp: number | null | undefined) {
  if (!timestamp) {
    return "-";
  }

  return new Intl.DateTimeFormat("ko-KR", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit"
  }).format(timestamp);
}

function formatMarketCap(value: number | null) {
  if (!value || !Number.isFinite(value)) {
    return "-";
  }

  if (value >= 1_000_000_000_000) {
    return `$${(value / 1_000_000_000_000).toFixed(2)}T`;
  }

  if (value >= 1_000_000_000) {
    return `$${(value / 1_000_000_000).toFixed(2)}B`;
  }

  if (value >= 1_000_000) {
    return `$${(value / 1_000_000).toFixed(2)}M`;
  }

  return `$${Math.round(value).toLocaleString("en-US")}`;
}

function getCellStyle(rate: number | null) {
  const tone = getFundingTone(rate);
  const alpha = getHeatmapAlpha(rate);

  if (tone === "positive") {
    return {
      backgroundColor: `rgba(0, 208, 132, ${alpha})`,
      color: "#00d084"
    };
  }

  if (tone === "negative") {
    return {
      backgroundColor: `rgba(248, 81, 73, ${alpha})`,
      color: "#ff5f6d"
    };
  }

  return {
    backgroundColor: "transparent",
    color: "#d7dde7"
  };
}

function CoinBadge({
  ticker,
  isFavorite,
  onToggleFavorite
}: {
  ticker: string;
  isFavorite: boolean;
  onToggleFavorite: () => void;
}) {
  const color = coinColors[ticker] ?? "#38bdf8";

  return (
    <span className="flex items-center gap-2">
      <button
        type="button"
        onClick={onToggleFavorite}
        className={[
          "grid h-8 w-8 place-items-center rounded border text-slate-500 transition hover:bg-[#1b2430] hover:text-amber-300",
          isFavorite ? "border-amber-400/40 bg-amber-400/10 text-amber-300" : "border-[#2a3440] bg-[#111820]"
        ].join(" ")}
        title={isFavorite ? `Remove ${ticker} from favorites` : `Add ${ticker} to favorites`}
        aria-label={isFavorite ? `Remove ${ticker} from favorites` : `Add ${ticker} to favorites`}
        aria-pressed={isFavorite}
      >
        <Star size={16} fill={isFavorite ? "currentColor" : "none"} />
      </button>
      <span
        className="grid h-5 w-5 place-items-center rounded-full text-[10px] font-black text-[#05070a]"
        style={{ backgroundColor: color }}
        aria-hidden="true"
      >
        {ticker.slice(0, 1)}
      </span>
      <span className="font-semibold text-slate-100">{ticker}</span>
    </span>
  );
}

function ExchangeHeader({
  exchange,
  status
}: {
  exchange: ExchangeConfig;
  status: ExchangeStatus | undefined;
}) {
  const connected = status?.state === "connected";
  const problem = status?.state === "error" || status?.state === "reconnecting" || status?.state === "disconnected";

  return (
    <th className="min-w-[132px] px-4 py-4 text-left align-middle">
      <div className="flex items-center gap-2">
        <span className="grid h-6 w-6 place-items-center rounded bg-[#151b23] text-[11px] font-black text-slate-100 ring-1 ring-[#2a3440]">
          {exchange.shortName.slice(0, 2).toUpperCase()}
        </span>
        <span className="text-sm font-semibold text-slate-100">{exchange.shortName}</span>
        <span
          className={[
            "h-2 w-2 rounded-full",
            connected ? "bg-emerald-400" : problem ? "bg-amber-400" : "bg-slate-500"
          ].join(" ")}
          title={status?.message ?? status?.state ?? "idle"}
        />
      </div>
    </th>
  );
}

function FundingCell({ cell }: { cell: FundingRateSnapshot | undefined }) {
  const style = getCellStyle(cell?.rate ?? null);
  const status = cell?.status ?? "loading";
  const isProblem = status === "error" || status === "unsupported";
  const isStale = status === "stale";

  return (
    <td className="min-w-[132px] border-t border-[#202832] px-4 py-4 align-middle">
      <div
        className={[
          "flex h-10 items-center justify-between rounded px-3 text-sm font-bold tabular-nums",
          isProblem ? "text-slate-500" : "",
          isStale ? "ring-1 ring-amber-400/40" : ""
        ].join(" ")}
        style={style}
        title={[
          cell?.exchangeSymbol,
          `status: ${status}`,
          cell?.nextFundingTime ? `next: ${new Date(cell.nextFundingTime).toLocaleString("ko-KR")}` : null,
          cell?.error ?? null
        ]
          .filter(Boolean)
          .join(" | ")}
      >
        <span>{isProblem ? "-" : formatFundingRate(cell?.rate ?? null)}</span>
        {isStale ? <span className="text-[10px] uppercase text-amber-300">stale</span> : null}
      </div>
    </td>
  );
}

function DashboardToolbar({
  connectionState,
  lastUpdatedAt,
  search,
  showFavoritesOnly,
  favoriteCount,
  lastError,
  onSearch,
  onToggleFavoritesOnly,
  onRefresh
}: {
  connectionState: string;
  lastUpdatedAt: number | null;
  search: string;
  showFavoritesOnly: boolean;
  favoriteCount: number;
  lastError: string | null;
  onSearch: (value: string) => void;
  onToggleFavoritesOnly: () => void;
  onRefresh: () => void;
}) {
  const connected = connectionState === "connected";

  return (
    <div className="flex flex-col gap-3 border-b border-[#202832] bg-[#080c11] px-4 py-3 lg:flex-row lg:items-center lg:justify-between">
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-2 rounded border border-[#2a3440] bg-[#10161d] px-3 py-2 text-sm">
          {connected ? <Wifi size={16} className="text-emerald-400" /> : <WifiOff size={16} className="text-amber-300" />}
          <span className="font-semibold text-slate-100">{connectionState}</span>
        </div>
        <div className="rounded border border-[#2a3440] bg-[#10161d] px-3 py-2 text-sm text-slate-300">
          {formatTime(lastUpdatedAt)}
        </div>
        {lastError ? (
          <div className="rounded border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-200">{lastError}</div>
        ) : null}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <label className="relative block">
          <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            value={search}
            onChange={(event) => onSearch(event.target.value)}
            className="h-10 w-44 rounded border border-[#2a3440] bg-[#10161d] pl-9 pr-3 text-sm text-slate-100 placeholder:text-slate-500"
            placeholder="Ticker"
          />
        </label>
        <button
          type="button"
          onClick={onToggleFavoritesOnly}
          className={[
            "inline-flex h-10 items-center gap-2 rounded border px-3 text-sm font-semibold hover:bg-[#1b2430]",
            showFavoritesOnly
              ? "border-amber-400/40 bg-amber-400/10 text-amber-200"
              : "border-[#2a3440] bg-[#151b23] text-slate-100"
          ].join(" ")}
          title="Favorites"
          aria-pressed={showFavoritesOnly}
        >
          <Star size={16} fill={showFavoritesOnly ? "currentColor" : "none"} />
          Favorites {favoriteCount}
        </button>
        <div className="inline-flex h-10 items-center rounded border border-[#2a3440] bg-[#151b23] px-3 text-sm font-semibold text-slate-100">
          Market Cap
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="inline-flex h-10 items-center gap-2 rounded border border-[#2a3440] bg-[#151b23] px-3 text-sm font-semibold text-slate-100 hover:bg-[#1b2430]"
          title="Refresh"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>
    </div>
  );
}

function sortTickers(
  tickers: TickerConfig[],
  search: string,
  favorites: Set<string>,
  showFavoritesOnly: boolean
) {
  const normalizedSearch = search.trim().toUpperCase();
  const filtered = tickers.filter((ticker) => {
    const matchesSearch =
      ticker.baseAsset.includes(normalizedSearch) || ticker.label.toUpperCase().includes(normalizedSearch);
    const matchesFavoriteFilter = !showFavoritesOnly || favorites.has(ticker.baseAsset);
    return matchesSearch && matchesFavoriteFilter;
  });

  return [...filtered].sort((a, b) => {
    const marketCapA = a.marketCap ?? -1;
    const marketCapB = b.marketCap ?? -1;
    return marketCapB - marketCapA || a.baseAsset.localeCompare(b.baseAsset);
  });
}

function getFundingGapTopFive(
  tickers: TickerConfig[],
  exchanges: ExchangeConfig[],
  cellMap: Map<string, FundingRateSnapshot>
): FundingGapCandidate[] {
  return tickers
    .map((ticker) => {
      const cells = exchanges
        .map((exchange) => cellMap.get(`${exchange.id}:${ticker.baseAsset}`))
        .filter((cell): cell is FundingRateSnapshot => Boolean(cell?.rate !== null && cell?.status === "live"));

      if (cells.length < 2) {
        return null;
      }

      const high = cells.reduce((current, next) => (next.rate! > current.rate! ? next : current));
      const low = cells.reduce((current, next) => (next.rate! < current.rate! ? next : current));
      return {
        ticker,
        spread: high.rate! - low.rate!,
        high,
        low
      };
    })
    .filter((candidate): candidate is FundingGapCandidate => Boolean(candidate && candidate.spread > 0))
    .sort((a, b) => b.spread - a.spread)
    .slice(0, 5);
}

function FundingGapSummary({ candidates }: { candidates: FundingGapCandidate[] }) {
  return (
    <section className="border-b border-[#202832] bg-[#06090d] px-4 py-3">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-slate-100">Funding Gap Top 5</h2>
        <span className="text-xs text-slate-500">live only</span>
      </div>
      <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-5">
        {candidates.map((candidate) => (
          <div key={candidate.ticker.baseAsset} className="rounded border border-[#202832] bg-[#0c1118] p-3">
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-bold text-slate-100">{candidate.ticker.baseAsset}</span>
              <span className="text-sm font-bold text-emerald-300">{formatFundingRate(candidate.spread)}</span>
            </div>
            <div className="mt-2 grid gap-1 text-xs text-slate-400">
              <div className="flex justify-between gap-2">
                <span>Short {candidate.high.exchangeId}</span>
                <span className="text-emerald-300">{formatFundingRate(candidate.high.rate)}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span>Long {candidate.low.exchangeId}</span>
                <span className="text-red-300">{formatFundingRate(candidate.low.rate)}</span>
              </div>
            </div>
          </div>
        ))}
        {candidates.length === 0 ? (
          <div className="rounded border border-[#202832] bg-[#0c1118] p-3 text-sm text-slate-400">
            No live funding gaps yet.
          </div>
        ) : null}
      </div>
    </section>
  );
}

export function FundingDashboard() {
  const { state, connectionState, lastError, refresh } = useFundingStream();
  const { favorites, favoriteCount, isFavorite, toggleFavorite } = useTickerFavorites();
  const [search, setSearch] = useState("");
  const [showFavoritesOnly, setShowFavoritesOnly] = useState(false);
  const cellMap = useMemo(() => buildCellMap(state), [state]);
  const statusMap = useMemo(() => buildStatusMap(state), [state]);

  const exchanges = state?.exchanges ?? [];
  const tickers = useMemo(
    () => sortTickers(state?.tickers ?? [], search, favorites, showFavoritesOnly),
    [favorites, search, showFavoritesOnly, state?.tickers]
  );
  const fundingGapTopFive = useMemo(
    () => getFundingGapTopFive(state?.tickers ?? [], exchanges, cellMap),
    [cellMap, exchanges, state?.tickers]
  );

  return (
    <main className="min-h-screen bg-[#05070a]">
      <section className="flex min-h-screen flex-col">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#202832] bg-[#06090d] px-4 py-3">
          <div>
            <h1 className="text-xl font-bold text-slate-100">Funding Fee Heatmap</h1>
            <p className="mt-1 text-sm text-slate-400">USDT perpetual futures</p>
          </div>
          <div className="rounded border border-[#2a3440] bg-[#10161d] px-3 py-2 text-sm font-semibold text-emerald-300">
            WebSocket first
          </div>
        </div>

        <DashboardToolbar
          connectionState={connectionState}
          lastUpdatedAt={state?.updatedAt ?? null}
          search={search}
          showFavoritesOnly={showFavoritesOnly}
          favoriteCount={favoriteCount}
          lastError={lastError}
          onSearch={setSearch}
          onToggleFavoritesOnly={() => setShowFavoritesOnly((current) => !current)}
          onRefresh={refresh}
        />

        <FundingGapSummary candidates={fundingGapTopFive} />

        <div className="min-h-0 flex-1 overflow-auto">
          <table className="w-full min-w-[960px] border-collapse">
            <thead className="sticky top-0 z-10 bg-[#0a0f15] shadow-[0_1px_0_#202832]">
              <tr>
                <th className="min-w-[140px] px-4 py-4 text-left text-sm font-semibold text-slate-400">Ticker</th>
                <th className="min-w-[132px] px-4 py-4 text-left text-sm font-semibold text-slate-400">Market Cap</th>
                {exchanges.map((exchange) => (
                  <ExchangeHeader key={exchange.id} exchange={exchange} status={statusMap.get(exchange.id)} />
                ))}
              </tr>
            </thead>
            <tbody>
              {tickers.map((ticker) => (
                <tr
                  key={ticker.baseAsset}
                  className={[
                    "hover:bg-white/[0.025]",
                    isFavorite(ticker.baseAsset) ? "bg-amber-400/[0.035]" : ""
                  ].join(" ")}
                >
                  <th className="border-t border-[#202832] px-4 py-4 text-left align-middle">
                    <CoinBadge
                      ticker={ticker.baseAsset}
                      isFavorite={isFavorite(ticker.baseAsset)}
                      onToggleFavorite={() => toggleFavorite(ticker.baseAsset)}
                    />
                  </th>
                  <td className="border-t border-[#202832] px-4 py-4 text-sm font-semibold text-slate-300 tabular-nums">
                    <div>{formatMarketCap(ticker.marketCap)}</div>
                    {ticker.marketCapRank ? <div className="mt-1 text-xs text-slate-500">#{ticker.marketCapRank}</div> : null}
                  </td>
                  {exchanges.map((exchange) => (
                    <FundingCell
                      key={`${exchange.id}:${ticker.baseAsset}`}
                      cell={cellMap.get(`${exchange.id}:${ticker.baseAsset}`)}
                    />
                  ))}
                </tr>
              ))}
              {tickers.length === 0 ? (
                <tr>
                  <td
                    colSpan={exchanges.length + 2}
                    className="border-t border-[#202832] px-4 py-12 text-center text-sm text-slate-400"
                  >
                    {showFavoritesOnly ? "No favorite tickers match the current filter." : "No tickers match the current filter."}
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
