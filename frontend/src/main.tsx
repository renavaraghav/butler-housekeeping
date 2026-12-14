import { createRoot } from "react-dom/client";
import "@fontsource-variable/dm-sans/wght.css";
import "./i18n";
import "./style.css";
import App from "./App";
import Guest from "./Guest";
import "./extras.css";

createRoot(document.getElementById("root")!).render(
  location.pathname.replace(/\/$/, "") === "/guest" ? <Guest /> : <App />,
);
