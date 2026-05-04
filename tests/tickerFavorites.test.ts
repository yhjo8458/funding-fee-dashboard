import { describe, expect, it } from "vitest";
import {
  TICKER_FAVORITES_STORAGE_KEY,
  parseStoredFavorites,
  readStoredFavorites,
  serializeFavorites,
  toggleFavoriteTicker,
  writeStoredFavorites
} from "@/ui/hooks/useTickerFavorites";

function createMemoryStorage(initialValue: string | null = null) {
  const values = new Map<string, string>();

  if (initialValue !== null) {
    values.set(TICKER_FAVORITES_STORAGE_KEY, initialValue);
  }

  return {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => {
      values.set(key, value);
    }
  };
}

describe("ticker favorites storage", () => {
  it("starts with an empty favorite set when storage has no value", () => {
    expect(readStoredFavorites(createMemoryStorage())).toEqual(new Set());
  });

  it("restores valid stored ticker arrays", () => {
    expect(parseStoredFavorites(JSON.stringify(["btc", "ETH", "BTC", "", 7]))).toEqual(new Set(["BTC", "ETH"]));
  });

  it("recovers invalid stored values as an empty set", () => {
    expect(parseStoredFavorites("not-json")).toEqual(new Set());
    expect(parseStoredFavorites(JSON.stringify({ BTC: true }))).toEqual(new Set());
  });

  it("toggles ticker favorites without mutating the original set", () => {
    const original = new Set(["BTC"]);
    const added = toggleFavoriteTicker(original, "eth");
    const removed = toggleFavoriteTicker(added, "BTC");

    expect(original).toEqual(new Set(["BTC"]));
    expect(added).toEqual(new Set(["BTC", "ETH"]));
    expect(removed).toEqual(new Set(["ETH"]));
  });

  it("writes favorites as a sorted string array", () => {
    const storage = createMemoryStorage();

    writeStoredFavorites(storage, new Set(["SOL", "BTC"]));

    expect(storage.getItem(TICKER_FAVORITES_STORAGE_KEY)).toBe(JSON.stringify(["BTC", "SOL"]));
    expect(serializeFavorites(new Set(["eth", "BTC"]))).toBe(JSON.stringify(["BTC", "ETH"]));
  });
});
