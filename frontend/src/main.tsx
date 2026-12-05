import { createRoot } from "react-dom/client";
import "leaflet/dist/leaflet.css";
import "./index.css";
import App from "./App";
import ErrorBoundary from "./components/ErrorBoundary";
import { I18nProvider } from "./i18n";
createRoot(document.getElementById("root")!).render(<ErrorBoundary><I18nProvider><App /></I18nProvider></ErrorBoundary>);
