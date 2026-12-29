import { it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { LabChart, TradePath, WorkspaceTabs } from "./Workspace";
import run from "../development.json";

it("keeps the selected scenario when switching axes", () => {
  render(<LabChart />);
  const row = screen.getByRole("button", { name: /Double fees/ });
  fireEvent.click(row);
  fireEvent.click(screen.getByRole("button", { name: "Fees" }));
  expect(row).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByText("Return vs. fees")).toBeInTheDocument();
  expect(screen.getByText(/6.13% drawdown/)).toBeInTheDocument();
});
it("uses the execution prices at both ends of a receipt", () => {
  const trade = run.trades[0];
  render(<TradePath trade={trade} />);
  const slider = screen.getByLabelText("Inspect trade price");
  expect(slider.getAttribute("aria-valuetext")).toContain(
    trade.exit.execution_date,
  );
  fireEvent.change(slider, { target: { value: "0" } });
  expect(slider.getAttribute("aria-valuetext")).toContain(
    trade.entry.execution_date,
  );
});
it("links Decisions and Replay using the same navigation handler", () => {
  const go = vi.fn();
  render(<WorkspaceTabs page="decisions" go={go} />);
  fireEvent.click(screen.getByRole("button", { name: "Go to Replay" }));
  expect(go).toHaveBeenCalledWith("history");
});
