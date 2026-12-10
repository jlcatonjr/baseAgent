/**
 * Collapsible table-of-contents sidebar (workingpapers/JSModules/sidebar.js standard).
 * Uses explicit class toggling (.is-expanded) with hover-intent and timer cancellation
 * so the menu rail never expands spuriously when the pointer is away from the rail.
 */
document.addEventListener('DOMContentLoaded', () => {
  const sidebarList = document.getElementById('sidebarList');
  if (sidebarList) {
    document.querySelectorAll('.section_div').forEach(section => {
      const h2 = section.querySelector('h2');
      if (!h2 || !section.id) return;
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = `#${section.id}`;
      a.textContent = h2.textContent;
      li.appendChild(a);
      sidebarList.appendChild(li);
    });
  }

  const sidebar = document.querySelector('.sidebar');
  if (!sidebar) return;

  let expandTimer = null;
  let collapseTimer = null;

  function clearTimers() {
    if (expandTimer !== null) {
      clearTimeout(expandTimer);
      expandTimer = null;
    }
    if (collapseTimer !== null) {
      clearTimeout(collapseTimer);
      collapseTimer = null;
    }
  }

  function expandSidebar() {
    clearTimers();
    sidebar.classList.add('is-expanded');
  }

  function collapseSidebar() {
    clearTimers();
    sidebar.classList.remove('is-expanded');
  }

  function scheduleExpand(event) {
    if (collapseTimer !== null) {
      clearTimeout(collapseTimer);
      collapseTimer = null;
    }
    const rect = sidebar.getBoundingClientRect();
    if (typeof event.clientX === 'number' && event.clientX > rect.right + 2) {
      return;
    }
    if (sidebar.classList.contains('is-expanded')) return;
    if (expandTimer !== null) return;
    expandTimer = setTimeout(() => {
      expandTimer = null;
      if (sidebar.matches(':hover')) {
        sidebar.classList.add('is-expanded');
      }
    }, 120);
  }

  function scheduleCollapse() {
    if (expandTimer !== null) {
      clearTimeout(expandTimer);
      expandTimer = null;
    }
    if (collapseTimer !== null) {
      clearTimeout(collapseTimer);
    }
    collapseTimer = setTimeout(() => {
      collapseTimer = null;
      if (!sidebar.matches(':hover')) {
        sidebar.classList.remove('is-expanded');
      }
    }, 250);
  }

  sidebar.addEventListener('pointerenter', scheduleExpand);
  sidebar.addEventListener('pointerleave', scheduleCollapse);
  sidebar.addEventListener('click', (event) => {
    if (!sidebar.classList.contains('is-expanded')) {
      event.preventDefault();
      expandSidebar();
    }
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && sidebar.classList.contains('is-expanded')) {
      collapseSidebar();
    }
  });
});
