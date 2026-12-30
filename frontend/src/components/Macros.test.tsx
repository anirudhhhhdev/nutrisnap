import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ExtraNutrients, KcalRing, NutrientReadout } from "./Macros";

describe("KcalRing", () => {
  it("shows calories left under target", () => {
    render(<KcalRing value={1500} target={2000} />);
    expect(screen.getByText("500 left")).toBeInTheDocument();
  });
  it("shows the overage above target", () => {
    render(<KcalRing value={2350} target={2000} />);
    expect(screen.getByText("350 over")).toBeInTheDocument();
  });
  it("works without a target", () => {
    render(<KcalRing value={800} target={null} />);
    expect(screen.queryByText(/left|over/)).toBeNull();
  });
});

describe("NutrientReadout", () => {
  const n = { kcal: 256, protein: 12.8, carbs: 50, fat: 0.6, fibre: 11.6 };
  it("marks estimated values with an approximately sign", () => {
    render(<NutrientReadout n={n} estimated />);
    expect(screen.getByLabelText("approximately")).toBeInTheDocument();
    expect(screen.getByTestId("portion-kcal")).toHaveTextContent("256");
  });
  it("shows verified values plainly", () => {
    render(<NutrientReadout n={n} />);
    expect(screen.queryByLabelText("approximately")).toBeNull();
  });
});

describe("ExtraNutrients", () => {
  it("shows known values and a dash for unknown ones, never 0", () => {
    render(<ExtraNutrients n={{ sugar: 3.2, satfat: null }} />);
    expect(screen.getByTestId("extra-sugar")).toHaveTextContent("3.2 g");
    expect(screen.getByTestId("extra-satfat")).toHaveTextContent("–");
  });
  it("says when a day's total misses meals", () => {
    render(<ExtraNutrients n={{ sugar: 10, satfat: 4 }} notKnown={{ sugar: 2, satfat: 0 }} />);
    expect(screen.getByTestId("extra-sugar")).toHaveTextContent("without 2 meals");
    expect(screen.getByTestId("extra-satfat")).not.toHaveTextContent("without");
  });
});
