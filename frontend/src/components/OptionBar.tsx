import { useLayoutEffect, useRef, type ReactNode } from "react";
import "./option-bar.css";

type Props = {
  children: ReactNode;
  className?: string;
  layout?: "pills" | "cards" | "rows";
  "aria-label"?: string;
};

/** A single selection, identified by the pressed button. The track stays mounted
 * when the selection changes so the browser can interpolate between positions. */
export function OptionBar({
  children,
  className = "",
  layout = "pills",
  "aria-label": label,
}: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const previous = useRef<HTMLElement | null>(null);
  useLayoutEffect(() => {
    const bar = ref.current!;
    const active = bar.querySelector<HTMLElement>(
      ':scope > button[aria-pressed="true"]',
    );
    const last = previous.current;
    previous.current = active;
    if (!active) {
      bar.style.removeProperty("--pill-width");
      bar.style.removeProperty("--pill-height");
      return;
    }
    const place = () => {
      const {
        offsetLeft: x,
        offsetTop: y,
        offsetWidth: width,
        offsetHeight: height,
      } = active;
      bar.style.setProperty("--pill-position", `translate(${x}px, ${y}px)`);
      bar.style.setProperty("--pill-width", width + "px");
      bar.style.setProperty("--pill-height", height + "px");
    };
    place();
    const changed = last !== null && last !== active;
    const reduced = window.matchMedia?.(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    if (changed && !reduced) {
      bar.animate?.([{ opacity: 1 }, { opacity: 0.55 }, { opacity: 1 }], {
        duration: 280,
        pseudoElement: "::before",
      });
    }
    // Scroll only the control on narrow screens, never the surrounding page.
    if (last !== active && bar.scrollWidth > bar.clientWidth) {
      const left = active.offsetLeft - 3;
      const right =
        active.offsetLeft + active.offsetWidth + 3 - bar.clientWidth;
      if (left < bar.scrollLeft || right > bar.scrollLeft) {
        bar.scrollTo?.({
          left: left < bar.scrollLeft ? left : right,
          behavior: changed && !reduced ? "smooth" : "instant",
        });
      }
    }
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(place);
    observer.observe(bar);
    // A font change can move the active button without resizing it.
    for (const button of bar.children) observer.observe(button);
    return () => observer.disconnect();
  }, [children]);
  return (
    <div
      ref={ref}
      className={`selection-track ${layout === "pills" ? "option-bar" : "option-" + layout} ${className}`.trim()}
      role="group"
      aria-label={label}
    >
      {children}
    </div>
  );
}
