// The hub page's only script (kept in a file so the page's CSP can forbid inline script): the header, and whether the
// results server is answering, so the reader knows before clicking whether Results can list their folders (UX-013).
import { el, initHeader, plural, status } from "./ui.js";

initHeader();
const node = document.getElementById("server");
fetch("api/roots", { cache: "no-store" })
  .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
  .then(({ roots }) => {
    node.replaceChildren(`The results server is running with ${plural(roots.length, "registered folder")}. `,
      el("a", { href: "results/index.html", text: roots.length ? "Browse them in Results" : "Add a folder (see Results)" }), ".");
    node.dataset.kind = "info";
  })
  .catch(() => status(node, "The results server is not answering, so Results, Compare families and Versions can't list your " +
    "folders. The examples and your own files still open. To browse your results, start it: python -m baseagent.analytics.results serve", "warn"));
