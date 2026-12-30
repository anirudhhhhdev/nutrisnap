import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { tokenStore } from "../lib/api";
import { AuthProvider } from "../lib/auth";
import AccountPanel from "./AccountPanel";
import { ToastProvider } from "./Toast";

const calls: { path: string; init: RequestInit }[] = [];
const setup = async (email: string) => {
  tokenStore.set("old");
  vi.spyOn(globalThis, "fetch").mockImplementation(async (path, init) => {
    calls.push({ path: String(path), init: init ?? {} });
    if (String(path).endsWith("/me") && init?.method === "DELETE") return new Response(null, { status: 204 });
    if (String(path).endsWith("/change-password")) return new Response(JSON.stringify({ token: "new" }));
    return new Response(JSON.stringify({ id: "1", name: "A", email, has_profile: true }));
  });
  render(<MemoryRouter><AuthProvider><ToastProvider><AccountPanel /></ToastProvider></AuthProvider></MemoryRouter>);
  await waitFor(() => expect(calls.length).toBe(1));
};
beforeEach(() => { calls.length = 0; });
afterEach(() => { vi.restoreAllMocks(); tokenStore.set(null); });

it("only deletes after DELETE is typed", async () => {
  await setup("a@b.co");
  fireEvent.click(await screen.findByRole("button", { name: "Delete my account…" }));
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "secret123" } });
  const go = screen.getByRole("button", { name: "Delete everything" });
  fireEvent.change(screen.getByLabelText("Type DELETE to confirm"), { target: { value: "delete" } });
  expect(go).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Type DELETE to confirm"), { target: { value: "DELETE" } });
  fireEvent.click(go);
  await waitFor(() => expect(tokenStore.get()).toBeNull());
  expect(JSON.parse(String(calls[1].init.body))).toEqual({ password: "secret123", confirm: "DELETE" });
});

it("keeps this device signed in after a password change", async () => {
  await setup("a@b.co");
  fireEvent.change(await screen.findByLabelText("Current password"), { target: { value: "secret123" } });
  fireEvent.change(screen.getByLabelText("New password"), { target: { value: "newsecret1" } });
  fireEvent.click(screen.getByRole("button", { name: "Change password" }));
  await waitFor(() => expect(tokenStore.get()).toBe("new"));
});

it("hides password and delete for the shared demo account", async () => {
  await setup("demo@nutrisnap.app");
  expect(await screen.findByText(/shared demo account/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Delete my account…" })).toBeNull();
});
