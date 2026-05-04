import { describe, expect, it } from "vitest";
import { formatFundingRate, getFundingTone, getHeatmapAlpha } from "@/lib/format";

describe("funding formatting", () => {
  it("formats funding rates as percentages with four decimals", () => {
    expect(formatFundingRate(0.000004)).toBe("0.0004%");
    expect(formatFundingRate(-0.000056)).toBe("-0.0056%");
    expect(formatFundingRate(null)).toBe("-");
  });

  it("classifies funding rate tone", () => {
    expect(getFundingTone(0.00001)).toBe("positive");
    expect(getFundingTone(-0.00001)).toBe("negative");
    expect(getFundingTone(0)).toBe("neutral");
    expect(getFundingTone(null)).toBe("neutral");
  });

  it("caps heatmap alpha for large absolute values", () => {
    expect(getHeatmapAlpha(0)).toBe(0);
    expect(getHeatmapAlpha(0.00001)).toBeGreaterThan(0);
    expect(getHeatmapAlpha(0.001)).toBeLessThanOrEqual(0.4);
  });
});
