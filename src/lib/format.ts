const FUNDING_HEATMAP = {
  maxIntensityRate: 0.0001,
  neutralBandRate: 0.0000005
};

export function formatFundingRate(rate: number | null): string {
  if (rate === null || !Number.isFinite(rate)) {
    return "-";
  }

  return `${(rate * 100).toFixed(4)}%`;
}

export function getFundingTone(rate: number | null): "positive" | "negative" | "neutral" {
  if (rate === null || Math.abs(rate) <= FUNDING_HEATMAP.neutralBandRate) {
    return "neutral";
  }

  return rate > 0 ? "positive" : "negative";
}

export function getHeatmapAlpha(rate: number | null): number {
  if (rate === null || Math.abs(rate) <= FUNDING_HEATMAP.neutralBandRate) {
    return 0;
  }

  const ratio = Math.min(Math.abs(rate) / FUNDING_HEATMAP.maxIntensityRate, 1);
  return 0.08 + ratio * 0.32;
}
