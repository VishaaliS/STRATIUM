interface StatePanelProps {
  kind: "loading" | "empty" | "error";
  title: string;
  message: string;
  actionLabel?: string;
  onAction?: () => void;
}

export function StatePanel({
  kind,
  title,
  message,
  actionLabel,
  onAction,
}: StatePanelProps) {
  return (
    <section
      className={`panel state-panel state-${kind}`}
      role={kind === "error" ? "alert" : "status"}
      aria-live={kind === "error" ? "assertive" : "polite"}
    >
      <p className="state-eyebrow">{kind.toUpperCase()}</p>
      <h2>{title}</h2>
      <p className="state-message">{message}</p>
      {actionLabel && onAction ? (
        <button type="button" className="btn-primary" onClick={onAction}>
          {actionLabel}
        </button>
      ) : null}
    </section>
  );
}
