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
      // the button below opens Results; with no folder yet, the way on is the setup (path map: hub)
      ...(!roots.length ? [el("a", { href: "#setup", text: "Set up a results folder" }), "."] : []));
    node.dataset.kind = gone.length ? "warn" : "info";
    if (!roots.length) preferExample();
  })
  .catch(() => {
    node.replaceChildren("The results server is not answering, so Results, Compare families and Versions can't list your " +
      "folders. The examples and your own files still open. To browse your results, start it: ",
      el("code", { text: "python -m baseagent.analytics.results serve" }), ".");   // code style (UX-262)
    node.dataset.kind = "warn";
    preferExample();
  });
// With no results to open, the example is the one primary step and Results a secondary one (one primary per view).
function preferExample() {
  document.getElementById("cta-results")?.classList.replace("primary", "secondary");
  document.getElementById("cta-example")?.classList.replace("secondary", "primary");
}
