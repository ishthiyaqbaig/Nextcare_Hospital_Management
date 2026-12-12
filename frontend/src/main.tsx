import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./app/App";
import "./styles/tokens.css";
import "./styles/fixes.css";
import "./styles/login-actions.css";
import "./styles/auth-login.css";

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
