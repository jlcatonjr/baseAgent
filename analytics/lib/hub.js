// The hub page's only script (kept in a file so the page's CSP can forbid inline script): the header, and whether the
// results server is answering, so the reader knows before clicking whether Results can list their folders (UX-013).
import { el, initHeader, missingFolderNodes, plural } from "./ui.js";

initHeader();
const node = document.getElementById("server");
fetch("api/roots", { cache: "no-store" })
  .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
  .then(({ roots }) => {
    const gone = roots.filter((r) => !r.available);
    node.replaceChildren(`The results server is running with ${plural(roots.length, "registered folder")}. `,
      // a missing folder is named here too (UX-219), so the hub doesn't promise what Results can't show, with where it
      // was and the command to forget it, in code style (UX-248)
      ...gone.flatMap((r) => [...missingFolderNodes(r), " "]),
      el("a", { href: "results/index.html", text: !roots.length ? "Add a folder (see Results)" : roots.length === 1 ? "Browse it in Results" : "Browse them in Results" }), ".");
    node.dataset.kind = gone.length ? "warn" : "info";
  })
  .catch(() => {
    node.replaceChildren("The results server is not answering, so Results, Compare families and Versions can't list your " +
      "folders. The examples and your own files still open. To browse your results, start it: ",
      el("code", { text: "python -m baseagent.analytics.results serve" }), ".");   // code style (UX-262)
    node.dataset.kind = "warn";
  });
