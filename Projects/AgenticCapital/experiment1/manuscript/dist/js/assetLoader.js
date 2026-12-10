/**
 * Dynamic external asset loader for tables, bibliography, figures, and widgets.
 * Fetches external HTML/JSON fragments over HTTP and gracefully falls back to
 * external ./assets/assets_bundle.js when opened over file://.
 */
(function () {
  const AGENTS = ['GPT-4o-mini', 'Gemma', 'Gemini', 'Jev', 'Luna'];

  async function fetchAssetText(relPath) {
    if (window.location.protocol !== 'file:') {
      try {
        const resp = await fetch(relPath);
        if (resp.ok) {
          return await resp.text();
        }
      } catch (_err) {
        // Fallback to external precompiled bundle if fetch fails
      }
    }
    if (window.__MANUSCRIPT_ASSETS__ && Object.prototype.hasOwnProperty.call(window.__MANUSCRIPT_ASSETS__, relPath)) {
      const val = window.__MANUSCRIPT_ASSETS__[relPath];
      return typeof val === 'string' ? val : JSON.stringify(val);
    }
    throw new Error(`Could not load imported asset: ${relPath}`);
  }

  function bindTable9Filter(container) {
    const table = container.querySelector('table.results-table');
    if (!table) return;
    const bar = document.createElement('div');
    bar.className = 'table-filter-bar no-print';
    const label = document.createElement('span');
    label.innerHTML = '<strong>Filter verdicts:</strong>';
    bar.appendChild(label);

    const filters = [
      { id: 'all', label: 'All (40)' },
      { id: 'materially', label: 'Materially different/better' },
      { id: 'equivalent', label: 'Equivalent' },
      { id: 'unresolved', label: 'Unresolved' },
      { id: 'disciplined', label: 'Disciplined / Partly' }
    ];

    filters.forEach((f, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'verdict-filter-btn' + (idx === 0 ? ' active' : '');
      btn.textContent = f.label;
      btn.addEventListener('click', () => {
        bar.querySelectorAll('.verdict-filter-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        table.querySelectorAll('tbody tr').forEach(tr => {
          const cells = Array.from(tr.querySelectorAll('td')).slice(1);
          cells.forEach(td => td.classList.remove('verdict-match'));
          tr.classList.remove('verdict-dimmed');
          if (f.id === 'all') return;
          let rowMatches = false;
          cells.forEach(td => {
            const txt = td.textContent.toLowerCase();
            if (txt.includes(f.id)) {
              td.classList.add('verdict-match');
              rowMatches = true;
            }
          });
          if (!rowMatches) tr.classList.add('verdict-dimmed');
        });
      });
      bar.appendChild(btn);
    });

    table.parentNode.insertBefore(bar, table);
  }

  function highlightAgentAcrossTables(agentName) {
    document.querySelectorAll('.agent-chip').forEach(chip => {
      chip.classList.toggle('active', chip.dataset.agent === (agentName || ''));
    });

    document.querySelectorAll('table.results-table').forEach(table => {
      table.querySelectorAll('tr').forEach(tr => tr.classList.remove('agent-highlighted'));
      table.querySelectorAll('th, td').forEach(cell => cell.classList.remove('agent-col-highlighted'));
      if (!agentName) return;

      // Highlight matching rows (Tables 2, 3, 5, 6, 7)
      table.querySelectorAll('tbody tr').forEach(tr => {
        const first = tr.querySelector('td');
        if (first && first.textContent.trim() === agentName) {
          tr.classList.add('agent-highlighted');
        }
      });

      // Highlight matching columns (Table 9)
      const headerCells = Array.from(table.querySelectorAll('thead tr:last-child th'));
      headerCells.forEach((th, colIdx) => {
        if (th.textContent.trim() === agentName) {
          th.classList.add('agent-col-highlighted');
          table.querySelectorAll('tbody tr').forEach(tr => {
            const cells = tr.querySelectorAll('td');
            if (cells[colIdx]) cells[colIdx].classList.add('agent-col-highlighted');
          });
        }
      });
    });
  }

  function bindToolbar() {
    let activeAgent = null;
    document.querySelectorAll('.agent-chip').forEach(chip => {
      chip.addEventListener('click', () => {
        const target = chip.dataset.agent;
        if (!target || activeAgent === target) {
          activeAgent = null;
        } else {
          activeAgent = target;
        }
        highlightAgentAcrossTables(activeAgent);
      });
    });

    // Also allow clicking an agent row in any table to toggle cross-table highlight
    document.querySelectorAll('table.results-table tbody tr').forEach(tr => {
      const first = tr.querySelector('td');
      if (!first) return;
      const name = first.textContent.trim();
      if (AGENTS.includes(name)) {
        tr.style.cursor = 'pointer';
        tr.title = `Click to highlight ${name} across all manuscript tables`;
        tr.addEventListener('click', () => {
          activeAgent = activeAgent === name ? null : name;
          highlightAgentAcrossTables(activeAgent);
        });
      }
    });
  }

  function bindPinnedToolbarRange() {
    const toolbar = document.querySelector('.interactive-toolbar[data-pin-scope="impacted-assets"]');
    if (!toolbar) return;

    function getImpactedElements() {
      const impacted = [];
      document.querySelectorAll('.imported-asset').forEach(el => {
        const kind = el.dataset.assetType;
        if (kind === 'widget' || kind === 'figure') {
          impacted.push(el);
          return;
        }
        if (kind === 'table') {
          const text = el.textContent || '';
          if (AGENTS.some(a => text.includes(a))) {
            impacted.push(el);
          }
        }
      });
      return impacted;
    }

    function computeRange() {
      const targets = getImpactedElements();
      if (!targets.length) return null;
      let minTop = Infinity;
      let maxBottom = -Infinity;
      targets.forEach(el => {
        const rect = el.getBoundingClientRect();
        const top = rect.top + window.scrollY;
        const bottom = rect.bottom + window.scrollY;
        if (top < minTop) minTop = top;
        if (bottom > maxBottom) maxBottom = bottom;
      });
      const range = {
        top: Math.max(0, minTop - 90),
        bottom: maxBottom,
        targetIds: targets.map(t => t.dataset.assetId || t.id)
      };
      const jumpLink = document.getElementById('jump-interactive-link');
      if (jumpLink && targets[0] && targets[0].id) {
        jumpLink.setAttribute('href', `#${targets[0].id}`);
      }
      window.__TOOLBAR_RANGE__ = range;
      return range;
    }

    function updatePinState() {
      const range = computeRange();
      if (!range) {
        toolbar.classList.remove('is-pinned');
        toolbar.setAttribute('aria-hidden', 'true');
        return;
      }
      const viewTop = window.scrollY;
      const viewBottom = window.scrollY + window.innerHeight;
      const inRange = viewBottom > range.top + 80 && viewTop < range.bottom - 40 && viewTop >= range.top - 220;
      toolbar.classList.toggle('is-pinned', inRange);
      toolbar.setAttribute('aria-hidden', inRange ? 'false' : 'true');
    }

    window.addEventListener('scroll', updatePinState, { passive: true });
    window.addEventListener('resize', updatePinState, { passive: true });
    window.__updateToolbarPin = updatePinState;
    updatePinState();
  }

  async function loadAllImportedAssets() {
    const containers = Array.from(document.querySelectorAll('.imported-asset'));
    for (const el of containers) {
      const kind = el.dataset.assetType;
      const src = el.dataset.src;
      const id = el.dataset.assetId || '';
      if (!src) continue;

      if (kind === 'table' || kind === 'bibliography') {
        const htmlFragment = await fetchAssetText(src);
        el.innerHTML = htmlFragment;
        if (id === 'table9') {
          bindTable9Filter(el);
        }
      } else if (kind === 'widget' || kind === 'figure') {
        const jsonText = await fetchAssetText(src);
        const payload = JSON.parse(jsonText);
        if (typeof window.renderManuscriptInteractiveAsset === 'function') {
          window.renderManuscriptInteractiveAsset(el, kind, id, payload);
        }
      }
    }

    bindToolbar();
    bindPinnedToolbarRange();

    if (window.MathJax && typeof window.MathJax.typesetPromise === 'function') {
      try {
        await window.MathJax.typesetPromise();
      } catch (e) {
        console.warn('MathJax typeset warning:', e);
      }
    }
    window.__ASSETS_LOADED__ = true;
  }

  window.fetchManuscriptAssetText = fetchAssetText;
  window.highlightAgentAcrossTables = highlightAgentAcrossTables;

  document.addEventListener('DOMContentLoaded', () => {
    loadAllImportedAssets().catch(err => {
      console.error('Asset loading error:', err);
      window.__ASSETS_ERROR__ = String(err);
    });
  });
})();
