import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import emblem from "./emblem.svg?inline";
import { App } from "./App";

const icon = document.createElement("link");
icon.rel = "icon";
icon.href = emblem;
document.head.append(icon);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
