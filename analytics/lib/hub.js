// The hub page's only script (kept in a file so the page's CSP can forbid inline script).
import { initTheme } from "./ui.js";

initTheme(document.getElementById("theme"));
