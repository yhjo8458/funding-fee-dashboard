"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

export const TICKER_FAVORITES_STORAGE_KEY = "funding-dashboard:favorites:v1";

type FavoriteStorage = Pick<Storage, "getItem" | "setItem">;

export function normalizeFavoriteTicker(ticker: string) {
  return ticker.trim().toUpperCase();
}

export function parseStoredFavorites(raw: string | null): Set<string> {
  if (!raw) {
    return new Set();
  }

  try {
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) {
      return new Set();
    }

    return new Set(
      parsed
        .filter((value): value is string => typeof value === "string")
        .map(normalizeFavoriteTicker)
        .filter(Boolean)
    );
  } catch {
    return new Set();
  }
}

export function serializeFavorites(favorites: Set<string>) {
  return JSON.stringify(Array.from(favorites).map(normalizeFavoriteTicker).filter(Boolean).sort());
}

export function toggleFavoriteTicker(favorites: Set<string>, ticker: string): Set<string> {
  const normalizedTicker = normalizeFavoriteTicker(ticker);
  const next = new Set(favorites);

  if (!normalizedTicker) {
    return next;
  }

  if (next.has(normalizedTicker)) {
    next.delete(normalizedTicker);
    return next;
  }

  next.add(normalizedTicker);
  return next;
}

export function readStoredFavorites(storage: FavoriteStorage): Set<string> {
  return parseStoredFavorites(storage.getItem(TICKER_FAVORITES_STORAGE_KEY));
}

export function writeStoredFavorites(storage: FavoriteStorage, favorites: Set<string>) {
  storage.setItem(TICKER_FAVORITES_STORAGE_KEY, serializeFavorites(favorites));
}

function getBrowserStorage(): Storage | null {
  if (typeof window === "undefined") {
    return null;
  }

  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function useTickerFavorites() {
  const [favorites, setFavorites] = useState<Set<string>>(() => new Set());
  const [storageLoaded, setStorageLoaded] = useState(false);
  const favoriteCount = favorites.size;

  useEffect(() => {
    const storage = getBrowserStorage();

    if (!storage) {
      setStorageLoaded(true);
      return;
    }

    try {
      setFavorites(readStoredFavorites(storage));
    } finally {
      setStorageLoaded(true);
    }
  }, []);

  useEffect(() => {
    if (!storageLoaded) {
      return;
    }

    const storage = getBrowserStorage();
    if (!storage) {
      return;
    }

    try {
      writeStoredFavorites(storage, favorites);
    } catch {
      // Browsers can disable or quota-limit localStorage. Keep in-memory favorites usable.
    }
  }, [favorites, storageLoaded]);

  const isFavorite = useCallback(
    (ticker: string) => favorites.has(normalizeFavoriteTicker(ticker)),
    [favorites]
  );

  const toggleFavorite = useCallback((ticker: string) => {
    setFavorites((current) => toggleFavoriteTicker(current, ticker));
  }, []);

  return useMemo(
    () => ({
      favorites,
      favoriteCount: favorites.size,
      isFavorite,
      toggleFavorite
    }),
    [favoriteCount, favorites, isFavorite, toggleFavorite]
  );
}
