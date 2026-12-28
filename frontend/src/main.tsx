import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";
import "./motion/motion.css";
import "./experience.css";

if (new URLSearchParams(window.location.search).get("still") === "1") {
  document.documentElement.classList.add("motion-still");
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
