import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi, afterEach } from "vitest";
import App from "../App";
import { run } from "./Dashboard";
import { HistoricalTools } from "./HistoricalTools";

afterEach(() => vi.unstubAllGlobals());

const props = {
  select: vi.fn(),
  navigate: vi.fn(),
  frame: 0,
  trade: 0,
  setFrame: vi.fn(),
};

it("shares historical dates between the scanner and replay with no fixture fetch", () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "All tools" }));
  fireEvent.click(screen.getByRole("button", { name: "Research menu" }));
  fireEvent.click(screen.getByRole("button", { name: "Scanner" }));
  fireEvent.change(screen.getByLabelText("Jump to trading date"), {
    target: { value: "23" },
  });
  fireEvent.click(screen.getByText("Replay this session"));
  expect(screen.getByLabelText("Replay session")).toHaveValue("23");
  expect(
    screen.getByText("Closing signals · " + run.equity_curve[23].session_date),
  ).toBeInTheDocument();
  expect(fetch).not.toHaveBeenCalled();
});

it("keeps the release record distinct from the pending rehearsal", () => {
  render(<HistoricalTools {...props} tab="release" />);
  expect(
    screen.getByText(/Saved single-run decision · APPROVED/),
  ).toBeInTheDocument();
  expect(screen.getByText(/Final evaluation · blocked/)).toBeInTheDocument();
  expect(screen.getByText(/INDEX.json/)).toBeInTheDocument();
  expect(screen.queryByText(/PENDING/)).not.toBeInTheDocument();
});

it("shows no future exits or allocation study at the first close", () => {
  const { rerender } = render(<HistoricalTools {...props} tab="risk" />);
  expect(screen.getByText(/No completed trades/)).toBeInTheDocument();
  rerender(<HistoricalTools {...props} tab="allocation" />);
  expect(screen.queryByText(/Allocation methods ·/)).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Target percent per stock"), {
    target: { value: "15" },
  });
  expect(screen.getByText("25.00%")).toBeInTheDocument();
});

it("distinguishes previously explored validation from development", () => {
  render(<HistoricalTools {...props} tab="validation" />);
  expect(screen.getAllByText("-7.53%")).toHaveLength(2);
  expect(screen.getAllByText("29.93%")).toHaveLength(2);
  fireEvent.click(screen.getByRole("button", { name: "Drawdown" }));
  expect(screen.getAllByText("-7.53%")).toHaveLength(1);
  expect(screen.getByText("7.90%")).toBeInTheDocument();
  expect(screen.getByText(/491 shared sessions/)).toBeInTheDocument();
  expect(screen.getByText(/746 sessions/)).toBeInTheDocument();
});

it("restricts the factor heatmap to known sessions", () => {
  render(<HistoricalTools {...props} tab="lab" frame={2} />);
  expect(screen.getByText("Last 3 sessions")).toBeInTheDocument();
  expect(
    screen.getAllByRole("button", { name: /Direction 2020/ }),
  ).toHaveLength(3);
  expect(
    screen.queryByText(new RegExp(run.equity_curve[3].session_date), {
      selector: "b",
    }),
  ).toBeNull();
});
it("uses the filtered bar to open the corresponding receipt", () => {
  const select = vi.fn(),
    navigate = vi.fn();
  render(
    <HistoricalTools
      {...props}
      select={select}
      navigate={navigate}
      tab="timeline"
      frame={run.equity_curve.length - 1}
    />,
  );
  fireEvent.change(screen.getByLabelText("Filter symbol"), {
    target: { value: "INFY" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Fees" }));
  const bars = screen.getAllByRole("button", { name: /Open receipt/ });
  expect(bars).toHaveLength(
    run.trades.filter((t) => t.entry.symbol === "INFY").length,
  );
  fireEvent.click(bars[0]);
  expect(select).toHaveBeenCalledWith(
    run.trades.findIndex((t) => t.entry.symbol === "INFY"),
  );
  expect(navigate).toHaveBeenCalledWith("decisions");
});
