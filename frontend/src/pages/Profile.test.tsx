import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../components/Toast";
import { AuthProvider } from "../lib/auth";
import Profile from "./Profile";

const LEVELS = [{ id: "light", factor: 1.375, label: "exercise 1-3 days/week" }];

function mockApi(profile: object, eligibility: object) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const url = String(input);
    if (url.startsWith("/api/profile/estimate")) return new Response(JSON.stringify({ targets: null, eligibility }));
    if (url.startsWith("/api/profile")) return new Response(JSON.stringify({ profile, targets: null, eligibility, activity_levels: LEVELS }));
    if (url.startsWith("/api/corrections")) return new Response(JSON.stringify({ items: [], total: 0 }));
    return new Response("{}", { status: 404 });
  });
}

function setup() {
  return render(<MemoryRouter><AuthProvider><ToastProvider><Profile /></ToastProvider></AuthProvider></MemoryRouter>);
}

afterEach(() => vi.restoreAllMocks());

describe("Profile safety rules", () => {
  it("shows a kind note and no goals for under-18s", async () => {
    mockApi({ targets_enabled: true, age: 15, sex: "female", height_cm: 155, weight_kg: 45, activity: "light", goal: "maintain" },
      { allowed_goals: [], notices: ["under_18"], bmi: 18.7 });
    setup();
    expect(await screen.findByTestId("note-under-18")).toHaveTextContent(/parent or a doctor/);
    expect(screen.getByRole("button", { name: "Lose weight" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Maintain" })).toBeDisabled();
    expect(screen.getByTestId("save-profile")).toBeDisabled();
  });

  it("hides 'lose' for a low BMI but keeps maintain", async () => {
    mockApi({ targets_enabled: true, age: 30, sex: "male", height_cm: 175, weight_kg: 50, activity: "light", goal: "maintain" },
      { allowed_goals: ["maintain", "gain"], notices: ["low_bmi"], bmi: 16.3 });
    setup();
    expect(await screen.findByTestId("note-low-bmi")).toHaveTextContent("16.3");
    expect(screen.getByRole("button", { name: "Lose weight" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Maintain" })).toBeEnabled();
  });

  it("always shows the not-medical-advice line and the prefer-not-to-say option", async () => {
    mockApi({ targets_enabled: true, age: 30, sex: "unspecified", height_cm: 170, weight_kg: 70, activity: "light", goal: "maintain" },
      { allowed_goals: ["lose", "maintain", "gain"], notices: [], bmi: 24.2 });
    setup();
    expect(await screen.findByTestId("medical-disclaimer")).toHaveTextContent(/disordered eating/);
    expect(screen.getByRole("button", { name: "Prefer not to say" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText(/average of the two/)).toBeInTheDocument();
  });
});
