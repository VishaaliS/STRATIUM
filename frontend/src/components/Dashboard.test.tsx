import { render, screen, fireEvent } from "@testing-library/react";
import { it, expect, vi } from "vitest";
import { Dashboard, Study, run } from "./Dashboard";

const props = {
  frame: 0,
  trade: run.trades.length - 1,
  select: vi.fn(),
  navigate: vi.fn(),
  setFrame: vi.fn(),
};
it("limits replay to what was known at the first session", () => {
  render(<Dashboard {...props} view="history" />);
  expect(screen.getByText("No exits yet.")).toBeInTheDocument();
  expect(screen.getByLabelText("Inspect chart session")).toHaveAttribute(
    "max",
    "0",
  );
  expect(screen.getByText("Previous")).toBeDisabled();
});
it("checks a new threshold without rewriting the trade", () => {
  render(<Dashboard {...props} view="decisions" />);
  const receipt = screen.getByText(/Bought .* shares on/).textContent;
  fireEvent.click(screen.getByText("0.80"));
  expect(screen.getByText(/Blocked at 0.80/)).toBeInTheDocument();
  expect(screen.getByText(/Bought .* shares on/).textContent).toBe(receipt);
  fireEvent.click(screen.getByText(/Replay entry/));
  expect(props.setFrame).toHaveBeenCalledWith(
    run.equity_curve.findIndex(
      (p) => p.session_date === run.trades[props.trade].entry.execution_date,
    ),
  );
});
it("distinguishes portfolio reruns from signal checks", () => {
  render(<Study navigate={props.navigate} />);
  expect(
    screen.getByText(String(run.strict.realized_sales)),
  ).toBeInTheDocument();
  fireEvent.click(screen.getByText("Baseline · 0.60"));
  expect(screen.getByText(String(run.realized_sales))).toBeInTheDocument();
});

it("keeps the replay assistant on the selected session", async () => {
  const { AssistantDrawer } = await import("./AssistantDrawer");
  render(
    <AssistantDrawer
      activeTab="history"
      frame={0}
      trade={props.trade}
      onNavigate={vi.fn()}
    />,
  );
  fireEvent.click(screen.getByText("Ask Stratium"));
  expect(screen.getByText(/What was held on 2020-01-01/)).toBeInTheDocument();
  expect(screen.queryByText(/2022-12-22/)).not.toBeInTheDocument();
});

it("links the overview heatmap, year filter and profit bars", () => {
  render(<Dashboard {...props} view="overview" />);
  fireEvent.click(screen.getByLabelText(/^2020-02 /));
  expect(screen.getByLabelText("Profit year")).toHaveValue("0");
  expect(screen.getByLabelText(/^Feb profit/)).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  fireEvent.change(screen.getByLabelText("Profit year"), {
    target: { value: "1" },
  });
  expect(screen.getByLabelText(/^2021-02 /)).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  fireEvent.click(screen.getByLabelText(/^Mar profit/));
  expect(screen.getByLabelText(/^2021-03 /)).toHaveAttribute(
    "aria-pressed",
    "true",
  );
});
it("limits the balance cursor to its selected range", () => {
  render(<Dashboard {...props} view="overview" />);
  fireEvent.click(screen.getByText("1M"));
  const slider = screen.getByLabelText("Inspect portfolio date");
  expect(Number(slider.getAttribute("max"))).toBeLessThan(31);
  fireEvent.click(screen.getByText("All"));
  expect(slider).toHaveAttribute("max", String(run.equity_curve.length - 1));
});
