import { render, screen, fireEvent } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { Folio } from "./Folio";
it("reconciles winners and losses and keeps filters on the flow page", () => {
  const go = vi.fn();
  const { rerender } = render(<Folio page="income" go={go} />);
  expect(screen.getByText("₹26,117.42")).toBeInTheDocument();
  expect(screen.getByText("-₹17,345.55")).toBeInTheDocument();
  expect(screen.getByText("₹8,771.87")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Income source"), {
    target: { value: "INFY" },
  });
  fireEvent.click(screen.getByText("2021"));
  rerender(<Folio page="incomeflow" go={go} />);
  expect(screen.getByLabelText("Income source")).toHaveValue("INFY");
  expect(screen.getByText("2021")).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByText(/net · 12 months/)).toBeInTheDocument();
});
it("shows a dated basket and handles liquidation", () => {
  render(<Folio page="composition" go={vi.fn()} />);
  expect(screen.getByText("5 holdings")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Portfolio close"), {
    target: { value: "745" },
  });
  expect(
    screen.getByText("No open positions at this close."),
  ).toBeInTheDocument();
});
