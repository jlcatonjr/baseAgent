// aria-dialog-name: the theme's search overlay has role="dialog" with no accessible name; give it one.
document.addEventListener("DOMContentLoaded", () => {
  for (const d of document.querySelectorAll('.md-search[role="dialog"]')) if (!d.hasAttribute("aria-label")) d.setAttribute("aria-label", "Search");
});
