// Mutations for the path calls to action's suite-wide checks (e2e.mjs common(); path map §4): each must be caught.
export function register({ edit }) {
  return [
    { name: "a second primary step on a screen", only: "ensemble", expect: "at most one primary step",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace('...secondary.filter(Boolean).slice(0, 3).map((s) => make(s, "secondary"))', '...secondary.filter(Boolean).slice(0, 3).map((s) => make(s, "primary"))')) },
    { name: "a tab styled as a call to action", only: "run", expect: "tabs, crumbs and nav carry no call-to-action styling",
      apply: (r) => edit(r, "lib/context.js", (s) => s.replace('key === view && current ? el("a", { href, "aria-current": "page", text }) : el("a", { href, text })', 'key === view && current ? el("a", { href, "aria-current": "page", text, class: "cta primary" }) : el("a", { href, text })')) },
    { name: "a path link drawn as a plain link", only: "results", expect: "every path link looks like a step",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace('export const rowAction = (text, href, label = null) => el("a", { class: "row-action", href, text, "aria-label": label });', 'export const rowAction = (text, href, label = null) => el("a", { href, text, "aria-label": label });')) },
    { name: "the current tab filled like a primary", only: "run", expect: "tabs, crumbs and nav carry no call-to-action styling",
      apply: (r) => edit(r, "lib/theme.css", (s) => s.replace('.exp-nav a[aria-current="page"] { color: var(--text-primary); font-weight: 600; border-bottom-color: var(--text-primary); }',
        '.exp-nav a[aria-current="page"] { color: var(--surface-1); font-weight: 600; background: var(--accent); }')) },
    { name: "the current tab left off-screen in a narrow strip", only: "cta-narrow-tabs", expect: "the current tab is in view in the strip",
      apply: (r) => edit(r, "lib/context.js", (s) => s.replace("    if (r > ul.scrollLeft + ul.clientWidth || l < ul.scrollLeft) ul.scrollLeft", "    if (false) ul.scrollLeft")) },
    { name: "a narrow strip gives no sign that it scrolls", only: "cta-narrow-tabs", expect: "a narrow tab strip fades where more tabs lie",
      apply: (r) => edit(r, "lib/context.js", (s) => s.replace('    ul.classList.toggle("more-right", ul.scrollLeft + ul.clientWidth < ul.scrollWidth - 1);', "")) },
  ];
}
