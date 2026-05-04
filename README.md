# Funding Fee Dashboard

Python FastAPI backend + Next.js frontend funding fee heatmap for USDT perpetual futures.

## Run

Start the backend:

```powershell
npm.cmd install
npm.cmd run backend
```

Start the frontend in another terminal:

```powershell
npm.cmd run dev
```

Open `http://localhost:3000`.

## Verify

```powershell
npm.cmd run typecheck
npm.cmd test
python -m pytest backend/tests
npm.cmd run build
```

## Scope

- Exchanges: Binance, OKX, Bybit, Bitget, Gate.
- Products: trading USDT perpetual crypto futures.
- Backend: Python FastAPI, browser WebSocket stream, REST snapshots, in-memory funding cache.
- Frontend: Next.js dashboard.
- Tickers: full union of listed trading USDT perpetual crypto tickers across supported exchanges.
- Sorting: market cap descending when market cap data is available; unknown market caps are placed last.
- Search: ticker/base asset search in the dashboard toolbar.
- Summary: top 5 live funding-rate gaps across exchanges.
- Storage: browser localStorage is used for ticker-row favorites only.
