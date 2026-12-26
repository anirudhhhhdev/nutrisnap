import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { food } from "../test/fixtures";
import PortionControl from "./PortionControl";

const p = (qty: number, size: "small" | "medium" | "large" = "medium") => ({ serving: "1 idli", qty, size });

describe("PortionControl", () => {
  it("steps servings by half and never goes below half a serving", () => {
    const onChange = vi.fn();
    const { rerender } = render(<PortionControl food={food()} portion={p(1)} onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "More" }));
    expect(onChange).toHaveBeenLastCalledWith(p(1.5));
    rerender(<PortionControl food={food()} portion={p(0.5)} onChange={onChange} />);
    expect(screen.getByRole("button", { name: "Less" })).toBeDisabled();
  });

  it("uses 10 g steps and resets quantity when switching to grams", () => {
    const onChange = vi.fn();
    render(<PortionControl food={food()} portion={p(2)} onChange={onChange} />);
    fireEvent.change(screen.getByLabelText("Serving"), { target: { value: "gram" } });
    expect(onChange).toHaveBeenLastCalledWith({ serving: "gram", qty: 100, size: "medium" });
  });

  it("ignores invalid typed quantities", () => {
    const onChange = vi.fn();
    render(<PortionControl food={food()} portion={p(2)} onChange={onChange} />);
    const input = screen.getByTestId("qty");
    fireEvent.change(input, { target: { value: "-3" } });
    fireEvent.change(input, { target: { value: "abc" } });
    fireEvent.change(input, { target: { value: "5000" } });
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.change(input, { target: { value: "3" } });
    expect(onChange).toHaveBeenCalledWith(p(3));
  });

  it("offers sizes and the user's usual portion", () => {
    const onChange = vi.fn();
    render(<PortionControl food={food()} portion={p(1)} onChange={onChange} usual={{ serving_label: "1 idli", quantity: 3, size: "large", times: 4 }} />);
    fireEvent.click(screen.getByRole("button", { name: "Small" }));
    expect(onChange).toHaveBeenLastCalledWith(p(1, "small"));
    fireEvent.click(screen.getByRole("button", { name: /Your usual/ }));
    expect(onChange).toHaveBeenLastCalledWith(p(3, "large"));
  });
});
