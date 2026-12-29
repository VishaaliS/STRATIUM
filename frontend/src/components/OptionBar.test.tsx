import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { OptionBar } from "./OptionBar";
import { LabChart } from "./Workspace";

afterEach(() => vi.unstubAllGlobals());

it("moves the same indicator when an embedded chart changes axes", () => {
  render(<LabChart />);
  const fees = screen.getByRole("button", { name: "Fees" });
  const track = fees.closest<HTMLElement>(".option-bar")!;
  const animate = vi.fn();
  track.animate = animate;
  Object.defineProperties(fees, {
    offsetLeft: { value: 112 },
    offsetTop: { value: 3 },
    offsetWidth: { value: 65 },
  });
  fireEvent.click(fees);
  expect(fees.closest(".option-bar")).toBe(track);
  expect(track.style.getPropertyValue("--pill-position")).toBe(
    "translate(112px, 3px)",
  );
  expect(track.style.getPropertyValue("--pill-width")).toBe("65px");
  expect(animate).toHaveBeenCalledOnce();
  fireEvent.click(fees);
  expect(animate).toHaveBeenCalledOnce();
});

it("handles custom ranges without a selected preset and respects reduced motion", () => {
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  const presets = (index: number) => (
    <OptionBar aria-label="Range">
      <button aria-pressed={index === 0}>1D</button>
      <button aria-pressed={index === 1}>1M</button>
    </OptionBar>
  );
  const { rerender } = render(presets(1));
  const track = screen.getByRole("group", { name: "Range" });
  track.animate = vi.fn();
  rerender(presets(0));
  expect(track.animate).not.toHaveBeenCalled();
  rerender(presets(-1));
  expect(track.style.getPropertyValue("--pill-width")).toBe("");
});
