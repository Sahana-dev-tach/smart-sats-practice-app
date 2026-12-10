import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

// The Nunito font is bundled with the app (no request to an outside font service).
import "@fontsource-variable/nunito";
import "./styles/theme.css";
import "./styles/global.css";
import "./styles/components.css";
import "./styles/admin.css";

import App from "./App";
import { StudentProvider } from "./hooks/useStudent";
import registerServiceWorker from "./utils/registerServiceWorker";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      <StudentProvider>
        <App />
      </StudentProvider>
    </BrowserRouter>
  </StrictMode>
);

registerServiceWorker();
