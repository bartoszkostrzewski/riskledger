import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";

import App from "./app/App";
import { completeSilentSignin, SILENT_PATH } from "./auth/oidc";
import { SessionProvider } from "./auth/session";
import "./index.css";

// Ukryta ramka cichego logowania przez Keycloak: przekazuje odpowiedź oknu głównemu i nie renderuje aplikacji.
if (window.location.pathname === SILENT_PATH) {
  void completeSilentSignin();
} else {
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <BrowserRouter>
        <SessionProvider>
          <App />
        </SessionProvider>
      </BrowserRouter>
    </StrictMode>,
  );
}
