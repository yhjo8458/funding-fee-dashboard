"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type {
  ExchangeStatus,
  FundingDashboardState,
  FundingRateSnapshot,
  FundingStreamMessage
} from "@/domain/funding";

type BrowserConnectionState = "connecting" | "connected" | "reconnecting" | "fallback";

const BACKEND_HTTP_URL = process.env.NEXT_PUBLIC_BACKEND_HTTP_URL ?? "http://localhost:8000";
const BACKEND_WS_URL = process.env.NEXT_PUBLIC_BACKEND_WS_URL ?? "ws://localhost:8000";

function mergeCell(state: FundingDashboardState, cell: FundingRateSnapshot): FundingDashboardState {
  const cells = state.cells.filter(
    (existing) => !(existing.exchangeId === cell.exchangeId && existing.ticker === cell.ticker)
  );

  return {
    ...state,
    updatedAt: Date.now(),
    cells: [...cells, cell]
  };
}

function mergeStatus(state: FundingDashboardState, status: ExchangeStatus): FundingDashboardState {
  const statuses = state.statuses.filter((existing) => existing.exchangeId !== status.exchangeId);

  return {
    ...state,
    updatedAt: Date.now(),
    statuses: [...statuses, status]
  };
}

async function fetchSnapshot(): Promise<FundingDashboardState> {
  const response = await fetch(`${BACKEND_HTTP_URL}/api/funding`, {
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error(`Snapshot request failed: ${response.status}`);
  }

  return (await response.json()) as FundingDashboardState;
}

export function useFundingStream() {
  const [state, setState] = useState<FundingDashboardState | null>(null);
  const [connectionState, setConnectionState] = useState<BrowserConnectionState>("connecting");
  const [lastError, setLastError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const mountedRef = useRef(false);

  const refresh = useCallback(async () => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "refresh" }));
      return;
    }

    try {
      const snapshot = await fetchSnapshot();
      setState(snapshot);
      setConnectionState("fallback");
      setLastError(null);
    } catch (error) {
      setLastError(error instanceof Error ? error.message : String(error));
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;

    const connect = () => {
      if (!mountedRef.current) {
        return;
      }

      const socket = new WebSocket(`${BACKEND_WS_URL}/ws/funding`);
      wsRef.current = socket;
      setConnectionState((current) => (current === "connecting" ? "connecting" : "reconnecting"));

      socket.addEventListener("open", () => {
        setConnectionState("connected");
        setLastError(null);
      });

      socket.addEventListener("message", (event) => {
        try {
          const message = JSON.parse(event.data as string) as FundingStreamMessage;

          if (message.type === "snapshot") {
            setState(message.payload);
            return;
          }

          if (message.type === "update") {
            setState((current) => (current ? mergeCell(current, message.payload) : current));
            return;
          }

          if (message.type === "status") {
            setState((current) => (current ? mergeStatus(current, message.payload) : current));
            return;
          }

          if (message.type === "error") {
            setLastError(message.payload.message);
          }
        } catch (error) {
          setLastError(error instanceof Error ? error.message : String(error));
        }
      });

      socket.addEventListener("close", () => {
        if (!mountedRef.current) {
          return;
        }

        setConnectionState("reconnecting");
        reconnectTimerRef.current = window.setTimeout(connect, 2_000);
      });

      socket.addEventListener("error", () => {
        setLastError("WebSocket connection failed");
      });
    };

    void fetchSnapshot()
      .then((snapshot) => {
        if (mountedRef.current) {
          setState(snapshot);
        }
      })
      .catch((error) => {
        if (mountedRef.current) {
          setLastError(error instanceof Error ? error.message : String(error));
        }
      });

    connect();

    return () => {
      mountedRef.current = false;
      if (reconnectTimerRef.current) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      wsRef.current?.close();
    };
  }, []);

  return {
    state,
    connectionState,
    lastError,
    refresh
  };
}
