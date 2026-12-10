/**
 * Interactive Plotly Empirical & Market Schedule Explorer.
 * Renders externalized figure and explorer JSON assets with interactive views
 * (and provides a clean SVG fallback when offline without the Plotly CDN).
 */
(function () {
  const PALETTE = {
    'Gemma': '#1b7837',
    'Gemini': '#2166ac',
    'Jev': '#762a83',
    'Luna': '#d6604d',
    'GPT-4o-mini': '#b2182b',
    'Zero-intelligence': '#4d4d4d',
    'Greedy order-taker': '#878787',
    'Gjerstad–Dickhaut': '#111111'
  };

  function hasPlotly() {
    return typeof window.Plotly !== 'undefined' && typeof window.Plotly.newPlot === 'function';
  }

  function renderFallbackSummary(canvas, title, lines) {
    canvas.innerHTML = `<div style="padding:18px;font-size:15px;line-height:1.5;color:#223;">
      <strong>${title}</strong>
      <ul style="margin-top:8px;">${lines.map(l => `<li>${l}</li>`).join('')}</ul>
    </div>`;
  }

  function drawSchedules(canvas, data, marketKey) {
    const m = data.markets[marketKey] || data.markets.symmetric;
    const units = m.buyers_wtp.map((_, i) => i + 1);
    if (!hasPlotly()) {
      renderFallbackSummary(canvas, `${m.label} Market Schedule`, [
        `Efficient trades: ${m.efficient_trades} | Competitive price: ${m.ce_range[0]}–${m.ce_range[1]} | Max gains: ${m.max_gains}`,
        `Buyers' WTP: ${m.buyers_wtp.join(', ')}`,
        `Sellers' WTA: ${m.sellers_wta.join(', ')}`
      ]);
      return;
    }
    const traces = [
      {
        x: units,
        y: m.buyers_wtp,
        mode: 'lines+markers',
        line: { shape: 'hv', color: '#1f5aa6', width: 3 },
        marker: { size: 7 },
        name: "Buyers' values (WTP)"
      },
      {
        x: units,
        y: m.sellers_wta,
        mode: 'lines+markers',
        line: { shape: 'hv', color: '#c0392b', width: 3 },
        marker: { size: 7 },
        name: "Sellers' costs (WTA)"
      }
    ];
    const layout = {
      title: { text: `${m.label} Market: Supply & Demand (${m.efficient_trades} efficient trades, CE = ${m.ce_range[0]}–${m.ce_range[1]}, max gains = ${m.max_gains})`, font: { size: 15 } },
      xaxis: { title: 'Trader rank (unit)', dtick: 1 },
      yaxis: { title: 'Price / reservation value (units)', range: [0, 118] },
      shapes: [
        {
          type: 'rect',
          xref: 'paper',
          x0: 0,
          x1: 1,
          yref: 'y',
          y0: m.ce_range[0],
          y1: m.ce_range[1],
          fillcolor: 'rgba(46, 204, 113, 0.20)',
          line: { width: 1, dash: 'dot', color: '#27ae60' }
        },
        {
          type: 'line',
          xref: 'x',
          x0: m.efficient_trades + 0.5,
          x1: m.efficient_trades + 0.5,
          yref: 'y',
          y0: 0,
          y1: 115,
          line: { width: 1.5, dash: 'dash', color: '#7f8c8d' }
        }
      ],
      margin: { t: 48, r: 24, b: 48, l: 56 },
      legend: { orientation: 'h', y: -0.18 }
    };
    window.Plotly.newPlot(canvas, traces, layout, { responsive: true, displayModeBar: false });
  }

  function drawEfficiencyBySetting(canvas, data) {
    const s = data.efficiency_by_setting;
    const xLabels = s.settings.map(item => item.label);
    if (!hasPlotly()) {
      renderFallbackSummary(
        canvas,
        'Allocative Efficiency Across Settings (%)',
        s.traders.map(t => `${t.name}: ${t.values.map((v, i) => `${s.settings[i].id}=${v.toFixed(1)}%`).join(', ')}`)
      );
      return;
    }
    const traces = s.traders.map(t => ({
      x: xLabels,
      y: t.values,
      type: 'scatter',
      mode: 'lines+markers',
      name: t.name,
      line: {
        color: PALETTE[t.name] || '#333',
        width: t.kind === 'benchmark' ? 3 : 2.5,
        dash: t.kind === 'benchmark' ? 'dash' : 'solid'
      },
      marker: { size: 8 }
    }));
    const layout = {
      title: { text: 'Institutional Compression: Mean Allocative Efficiency Across the Five Settings', font: { size: 15 } },
      yaxis: { title: 'Mean allocative efficiency (%)', range: [0, 103] },
      xaxis: { tickangle: -12 },
      margin: { t: 48, r: 24, b: 72, l: 56 },
      legend: { orientation: 'h', y: -0.28 }
    };
    window.Plotly.newPlot(canvas, traces, layout, { responsive: true, displayModeBar: false });
  }

  function drawVolumeAllocation(canvas, data) {
    const rows = data.symmetric_behavior;
    if (!hasPlotly()) {
      renderFallbackSummary(
        canvas,
        'Symmetric Market Volume vs. Extramarginal Trades',
        rows.map(r => `${r.name}: eff=${r.eff}%, trades/period=${r.trades}, extramarginal=${r.extramarginal}%`)
      );
      return;
    }
    const traces = rows.map(r => ({
      x: [r.extramarginal],
      y: [r.eff],
      mode: 'markers+text',
      text: [r.name],
      textposition: 'top center',
      name: `${r.name} (${r.trades} trades/pd)`,
      marker: {
        size: Math.max(12, r.trades * 2.1),
        color: PALETTE[r.name] || '#444',
        symbol: r.kind === 'benchmark' ? 'diamond' : 'circle',
        line: { width: 1, color: '#fff' }
      }
    }));
    const layout = {
      title: { text: 'Symmetric Market (Standard Prompt + No-Loss Rule): Extramarginal Share vs. Efficiency', font: { size: 15 } },
      xaxis: { title: 'Extramarginal trades (%)', range: [6, 36] },
      yaxis: { title: 'Allocative efficiency (%)', range: [86, 100] },
      margin: { t: 48, r: 24, b: 56, l: 56 },
      showlegend: false
    };
    window.Plotly.newPlot(canvas, traces, layout, { responsive: true, displayModeBar: false });
  }

  function drawLopsidedError(canvas, data) {
    const rows = data.lopsided_price_error;
    if (!hasPlotly()) {
      renderFallbackSummary(
        canvas,
        'Lopsided Market Mean Price Error (distance from 32.5)',
        rows.map(r => `${r.name}: ${r.error} price units (${r.verdict})`)
      );
      return;
    }
    const trace = {
      y: rows.map(r => r.name).reverse(),
      x: rows.map(r => r.error).reverse(),
      type: 'bar',
      orientation: 'h',
      text: rows.map(r => `${r.error.toFixed(1)} (${r.verdict})`).reverse(),
      textposition: 'outside',
      marker: {
        color: rows.map(r => (r.kind === 'benchmark' ? '#7f8c8d' : (PALETTE[r.name] || '#1f5aa6'))).reverse()
      }
    };
    const layout = {
      title: { text: 'Lopsided Market Price Discovery: Distance of Mean Trade Price from Competitive Midpoint (32.5)', font: { size: 15 } },
      xaxis: { title: 'Price error (price units; lower is closer to competitive price)', range: [0, 16.5] },
      shapes: [
        {
          type: 'line',
          xref: 'x',
          x0: 6.8,
          x1: 6.8,
          yref: 'paper',
          y0: 0,
          y1: 1,
          line: { color: '#27ae60', width: 2, dash: 'dash' }
        }
      ],
      margin: { t: 48, r: 40, b: 52, l: 145 }
    };
    window.Plotly.newPlot(canvas, [trace], layout, { responsive: true, displayModeBar: false });
  }

  function renderExplorerWidget(container, data) {
    container.innerHTML = '';
    const wrap = document.createElement('div');
    wrap.className = 'explorer-panel no-print';

    const header = document.createElement('div');
    header.className = 'explorer-header';

    const title = document.createElement('p');
    title.className = 'explorer-title no-number';
    title.textContent = data.title || 'Interactive Experiment Explorer';
    header.appendChild(title);

    const controls = document.createElement('div');
    controls.className = 'explorer-controls';

    const views = [
      { id: 'compression', label: '1. Rules & Efficiency' },
      { id: 'schedules', label: '2. Supply & Demand' },
      { id: 'allocation', label: '3. Volume vs. Extramarginal' },
      { id: 'lopsided', label: '4. Lopsided Price Error' }
    ];

    const marketSelect = document.createElement('select');
    marketSelect.style.cssText = 'padding:4px 8px;border-radius:4px;border:1px solid #bbc8d8;font-size:13px;display:none;';
    ['symmetric', 'steep', 'lopsided'].forEach(k => {
      const opt = document.createElement('option');
      opt.value = k;
      opt.textContent = `Market: ${data.markets[k].label}`;
      marketSelect.appendChild(opt);
    });

    const canvas = document.createElement('div');
    canvas.className = 'plotly-canvas';

    let currentView = 'compression';
    function refresh() {
      marketSelect.style.display = currentView === 'schedules' ? 'inline-block' : 'none';
      if (currentView === 'compression') drawEfficiencyBySetting(canvas, data);
      else if (currentView === 'schedules') drawSchedules(canvas, data, marketSelect.value);
      else if (currentView === 'allocation') drawVolumeAllocation(canvas, data);
      else if (currentView === 'lopsided') drawLopsidedError(canvas, data);
    }

    views.forEach((v, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'explorer-tab-btn' + (idx === 0 ? ' active' : '');
      btn.textContent = v.label;
      btn.addEventListener('click', () => {
        controls.querySelectorAll('.explorer-tab-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        currentView = v.id;
        refresh();
      });
      controls.appendChild(btn);
    });

    marketSelect.addEventListener('change', refresh);
    controls.appendChild(marketSelect);
    header.appendChild(controls);
    wrap.appendChild(header);
    wrap.appendChild(canvas);
    container.appendChild(wrap);

    refresh();
  }

  window.renderManuscriptInteractiveAsset = function (container, kind, id, payload) {
    if (kind === 'widget') {
      renderExplorerWidget(container, payload);
      return;
    }
    // Standalone imported figure asset
    const wrap = document.createElement('div');
    wrap.className = 'imported-figure-block';
    const canvas = document.createElement('div');
    canvas.className = 'plotly-canvas';
    wrap.appendChild(canvas);
    if (payload.caption) {
      const cap = document.createElement('p');
      cap.className = 'figure-caption no-number';
      cap.textContent = payload.caption;
      wrap.appendChild(cap);
    }
    if (payload.note) {
      const note = document.createElement('p');
      note.className = 'figure-note no-number';
      note.textContent = payload.note;
      wrap.appendChild(note);
    }
    container.innerHTML = '';
    container.appendChild(wrap);
    if (payload.explorer_data) {
      if (payload.kind === 'schedules') drawSchedules(canvas, payload.explorer_data, 'symmetric');
      else if (payload.kind === 'institutional_compression') drawEfficiencyBySetting(canvas, payload.explorer_data);
      else if (payload.kind === 'lopsided_price_error') drawLopsidedError(canvas, payload.explorer_data);
    }
  };
})();
