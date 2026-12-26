import React from "react";
import ReactDOM from "react-dom/client";
import { registerSW } from "virtual:pwa-register";
import App from "./App";
import "./index.css";

// Register service worker safely; gracefully skips on unsupported browsers
if (typeof window !== "undefined" && "serviceWorker" in navigator) {
  try {
    registerSW({
      immediate: true,
      onOfflineReady() {
        console.info("CareBridge AI is ready for quick loading.");
      },
      onRegisterError(error) {
        console.warn("Service worker registration skipped:", error);
      },
    });
  } catch (err) {
    console.warn("Service worker unavailable:", err);
  }
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
