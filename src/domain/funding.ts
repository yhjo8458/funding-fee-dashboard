export const EXCHANGE_IDS = ["binance", "okx", "bybit", "bitget", "gate"] as const;

export type ExchangeId = (typeof EXCHANGE_IDS)[number];

export type FundingSource = "websocket" | "rest";

export type FundingCellStatus = "loading" | "live" | "stale" | "error" | "unsupported";

export type ExchangeConnectionState =
  | "idle"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "disconnected"
  | "error";

export interface ExchangeConfig {
  id: ExchangeId;
  name: string;
  shortName: string;
}

export interface TickerConfig {
  baseAsset: string;
  label: string;
  enabled: boolean;
  marketCap: number | null;
  marketCapRank: number | null;
}

export interface FundingRateSnapshot {
  exchangeId: ExchangeId;
  ticker: string;
  exchangeSymbol: string;
  rate: number | null;
  nextFundingTime: number | null;
  receivedAt: number;
  source: FundingSource;
  status: FundingCellStatus;
  error?: string;
}

export interface ExchangeStatus {
  exchangeId: ExchangeId;
  state: ExchangeConnectionState;
  updatedAt: number;
  message?: string;
}

export interface FundingDashboardState {
  updatedAt: number;
  exchanges: ExchangeConfig[];
  tickers: TickerConfig[];
  cells: FundingRateSnapshot[];
  statuses: ExchangeStatus[];
}

export type FundingStreamMessage =
  | {
      type: "snapshot";
      payload: FundingDashboardState;
    }
  | {
      type: "update";
      payload: FundingRateSnapshot;
    }
  | {
      type: "status";
      payload: ExchangeStatus;
    }
  | {
      type: "error";
      payload: {
        message: string;
      };
    };
