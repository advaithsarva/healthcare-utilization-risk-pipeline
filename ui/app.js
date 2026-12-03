(function () {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  var THEME_KEY = 'zero-theme';
  var state = { overview: null, showAllFeatures: false };

  function syncTheme() {
    var cur = document.documentElement.getAttribute('data-theme') || 'light';
    var btn = document.getElementById('themeToggle');
    if (btn) btn.textContent = cur === 'dark' ? 'LIGHT' : 'DARK';
  }
  document.getElementById('themeToggle').addEventListener('click', function () {
    var cur = document.documentElement.getAttribute('data-theme') || 'light';
    var next = cur === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem(THEME_KEY, next); } catch (e) {}
    syncTheme();
  });
  syncTheme();

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }
  function svgEl(parent, tag, attrs, text) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, String(attrs[k]));
    if (text !== undefined) e.textContent = String(text);
    parent.appendChild(e);
    return e;
  }
  function showError(msg) {
    var b = document.getElementById('errBox');
    b.textContent = 'Error: ' + msg;
    b.style.display = 'block';
  }

  function drawPrevalence(rows) {
    var svg = document.getElementById('prevSvg');
    svg.replaceChildren();
    var W = 540, H = 280, L = 48, R = 16, T = 20, B = 38;
    var maxY = 100;
    for (var g = 0; g <= 4; g++) {
      var v = g * 25;
      var y = T + (H - T - B) * (1 - v / maxY);
      svgEl(svg, 'line', { x1: L, x2: W - R, y1: y, y2: y, stroke: 'var(--line)', 'stroke-width': 1 });
      svgEl(svg, 'text', { x: L - 8, y: y + 4, 'text-anchor': 'end', fill: 'var(--mute)', 'font-family': 'var(--mono)', 'font-size': 10 }, v + '%');
    }
    var plotW = W - L - R;
    var step = plotW / Math.max(1, rows.length);
    var barW = Math.max(20, step * 0.56);
    rows.forEach(function (r, i) {
      var bx = L + i * step + (step - barW) / 2;
      var bh = (H - T - B) * (r.pct_elevated_risk / maxY);
      var by = H - B - bh;
      svgEl(svg, 'rect', { x: bx, y: by, width: barW, height: bh, fill: 'var(--acc)' });
      svgEl(svg, 'text', { x: bx + barW / 2, y: by - 6, 'text-anchor': 'middle', fill: 'var(--ink)', 'font-family': 'var(--mono)', 'font-size': 10 }, r.pct_elevated_risk.toFixed(1) + '%');
      svgEl(svg, 'text', { x: bx + barW / 2, y: H - 14, 'text-anchor': 'middle', fill: 'var(--mute)', 'font-family': 'var(--mono)', 'font-size': 10 }, r.age_decade + 's (n=' + r.n_patients + ')');
    });
  }

  function drawCurve(svgId, pts, xKey, yKey, color, xLabel, yLabel, diagonal) {
    var svg = document.getElementById(svgId);
    svg.replaceChildren();
    var W = 520, H = 300, L = 48, R = 18, T = 16, B = 40;
    var sx = function (v) { return L + v * (W - L - R); };
    var sy = function (v) { return T + (1 - v) * (H - T - B); };
    for (var g = 0; g <= 4; g++) {
      var val = g * 0.25;
      svgEl(svg, 'line', { x1: L, x2: W - R, y1: sy(val), y2: sy(val), stroke: 'var(--line)' });
      svgEl(svg, 'line', { x1: sx(val), x2: sx(val), y1: T, y2: H - B, stroke: 'var(--line)' });
      svgEl(svg, 'text', { x: L - 8, y: sy(val) + 4, 'text-anchor': 'end', fill: 'var(--mute)', 'font-family': 'var(--mono)', 'font-size': 10 }, val.toFixed(2));
      svgEl(svg, 'text', { x: sx(val), y: H - 18, 'text-anchor': 'middle', fill: 'var(--mute)', 'font-family': 'var(--mono)', 'font-size': 10 }, val.toFixed(2));
    }
    if (diagonal) {
      svgEl(svg, 'line', { x1: sx(0), y1: sy(0), x2: sx(1), y2: sy(1), stroke: 'var(--mute)', 'stroke-dasharray': '4 4' });
    }
    var poly = pts.map(function (p) { return sx(p[xKey]).toFixed(1) + ',' + sy(p[yKey]).toFixed(1); }).join(' ');
    svgEl(svg, 'polyline', { points: poly, fill: 'none', stroke: color, 'stroke-width': 2.2 });
    svgEl(svg, 'text', { x: (L + W - R) / 2, y: H - 3, 'text-anchor': 'middle', fill: 'var(--mute)', 'font-family': 'var(--mono)', 'font-size': 10 }, xLabel);
    svgEl(svg, 'text', { x: 14, y: (T + H - B) / 2, 'text-anchor': 'middle', fill: 'var(--mute)', 'font-family': 'var(--mono)', 'font-size': 10, transform: 'rotate(-90 14 ' + ((T + H - B) / 2) + ')' }, yLabel);
  }

  function drawImportance(rows) {
    var list = state.showAllFeatures ? rows : rows.slice(0, 10);
    var svg = document.getElementById('impSvg');
    svg.replaceChildren();
    var rowH = 26, T = 10, B = 20, L = 110, R = 56, W = 540;
    var H = Math.max(240, T + B + list.length * rowH);
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    var maxV = Math.max.apply(null, list.map(function (r) { return r.importance; }).concat([0.01]));
    list.forEach(function (r, i) {
      var y = T + i * rowH;
      var bw = ((W - L - R) * r.importance) / maxV;
      svgEl(svg, 'text', { x: L - 8, y: y + 15, 'text-anchor': 'end', fill: 'var(--ink)', 'font-family': 'var(--mono)', 'font-size': 11 }, r.feature);
      svgEl(svg, 'rect', { x: L, y: y + 4, width: Math.max(2, bw), height: 15, fill: 'var(--vio)' });
      svgEl(svg, 'text', { x: L + bw + 6, y: y + 15, fill: 'var(--mute)', 'font-family': 'var(--mono)', 'font-size': 10 }, r.importance.toFixed(4));
    });
  }

  function drawPca(rows) {
    var svg = document.getElementById('pcaSvg');
    svg.replaceChildren();
    var W = 520, H = 320, L = 44, R = 16, T = 16, B = 32;
    var xs = rows.map(function (r) { return r.pc1; });
    var ys = rows.map(function (r) { return r.pc2; });
    var minX = Math.min.apply(null, xs), maxX = Math.max.apply(null, xs);
    var minY = Math.min.apply(null, ys), maxY = Math.max.apply(null, ys);
    var sx = function (v) { return L + ((v - minX) / (maxX - minX || 1)) * (W - L - R); };
    var sy = function (v) { return T + (1 - (v - minY) / (maxY - minY || 1)) * (H - T - B); };
    svgEl(svg, 'rect', { x: L, y: T, width: W - L - R, height: H - T - B, fill: 'none', stroke: 'var(--line)' });
    svgEl(svg, 'line', { x1: L, x2: W - R, y1: sy(0), y2: sy(0), stroke: 'var(--line)', 'stroke-dasharray': '3 3' });
    svgEl(svg, 'line', { x1: sx(0), x2: sx(0), y1: T, y2: H - B, stroke: 'var(--line)', 'stroke-dasharray': '3 3' });
    rows.forEach(function (r) {
      svgEl(svg, 'circle', {
        cx: sx(r.pc1).toFixed(1),
        cy: sy(r.pc2).toFixed(1),
        r: 3.4,
        fill: r.target === 1 ? 'var(--bad)' : 'var(--ok)',
        opacity: '0.82',
      });
    });
    svgEl(svg, 'text', { x: (L + W - R) / 2, y: H - 8, 'text-anchor': 'middle', fill: 'var(--mute)', 'font-family': 'var(--mono)', 'font-size': 10 }, 'PC1');
    svgEl(svg, 'text', { x: 14, y: (T + H - B) / 2, 'text-anchor': 'middle', fill: 'var(--mute)', 'font-family': 'var(--mono)', 'font-size': 10, transform: 'rotate(-90 14 ' + ((T + H - B) / 2) + ')' }, 'PC2');
  }

  function renderConfusionMatrix(cm) {
    var grid = document.getElementById('cmGrid');
    grid.replaceChildren();
    [
      ['True Negative (Low -> Low)', cm.tn, 'ok'],
      ['False Positive (Low -> Elevated)', cm.fp, 'acc'],
      ['False Negative (Elevated -> Low)', cm.fn, 'bad'],
      ['True Positive (Elevated -> Elevated)', cm.tp, 'ok'],
    ].forEach(function (item) {
      var cell = el('div', 'cm-cell');
      cell.appendChild(el('span', 'mono mute', item[0]));
      var b = el('b', '', String(item[1]));
      cell.appendChild(b);
      grid.appendChild(cell);
    });
  }

  function renderPatients(list) {
    var tbody = document.getElementById('patientsBody');
    tbody.replaceChildren();
    list.forEach(function (r) {
      var tr = el('tr');
      tr.appendChild(el('td', 'mono mute', '#' + r.index));
      tr.appendChild(el('td', 'num', Number(r.age).toFixed(2)));
      tr.appendChild(el('td', 'num', Number(r.chol).toFixed(2)));
      tr.appendChild(el('td', 'num', Number(r.thalach).toFixed(2)));
      tr.appendChild(el('td', 'num', (r.probability * 100).toFixed(1) + '%'));
      var tdTag = el('td');
      tdTag.appendChild(el('span', 'tag ' + (r.predicted ? 'bad' : 'ok'), (r.predicted ? 'ELEVATED' : 'LOW') + ' / ' + (r.actual ? 'ELEVATED' : 'LOW')));
      tr.appendChild(tdTag);
      tbody.appendChild(tr);
    });
  }

  async function evaluateThreshold(th) {
    try {
      var res = await fetch('/api/threshold', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ threshold: th }),
      });
      var data = await res.json();
      if (!res.ok) throw new Error(data.error || res.status);
      renderConfusionMatrix(data.confusion_matrix);
      renderPatients(data.top_patients || []);
      document.getElementById('thMetrics').textContent =
        'Threshold ' + data.threshold.toFixed(2) + ' · Flagged ' + data.flagged_count + '/' + data.n_test +
        ' · Accuracy ' + (data.accuracy * 100).toFixed(1) + '% · Precision ' + (data.precision * 100).toFixed(1) +
        '% · Recall ' + (data.recall * 100).toFixed(1) + '% · F1 ' + (data.f1 * 100).toFixed(1) + '%';
    } catch (err) {
      showError(err.message);
    }
  }

  async function init() {
    try {
      var res = await fetch('/api/overview');
      var data = await res.json();
      if (!res.ok) throw new Error(data.error || res.status);
      state.overview = data;
      var m = data.metrics;
      document.getElementById('kTest').textContent = String(m.n_test);
      document.getElementById('kTrain').textContent = 'Trained on ' + m.n_train + ' patients';
      document.getElementById('kRoc').textContent = Number(m.roc_auc).toFixed(4);
      document.getElementById('kPr').textContent = Number(m.pr_auc).toFixed(4);
      document.getElementById('kRec').textContent = (Number(m.recall) * 100).toFixed(1) + '%';
      document.getElementById('kAcc').textContent = 'Precision ' + (Number(m.precision) * 100).toFixed(1) + '% · Acc ' + (Number(m.accuracy) * 100).toFixed(1) + '%';
      document.getElementById('navStatus').textContent = 'ONLINE · ' + m.n_test + ' TEST';

      drawPrevalence(data.summary);
      var tbody = document.getElementById('summaryBody');
      tbody.replaceChildren();
      data.summary.forEach(function (r) {
        var tr = el('tr');
        tr.appendChild(el('td', 'mono', r.age_decade + 's'));
        tr.appendChild(el('td', 'num', r.n_patients));
        tr.appendChild(el('td', 'num', r.pct_elevated_risk.toFixed(1) + '%'));
        tr.appendChild(el('td', 'num', r.avg_cholesterol.toFixed(1)));
        tr.appendChild(el('td', 'num', r.avg_resting_bp.toFixed(1)));
        tbody.appendChild(tr);
      });

      drawCurve('rocSvg', data.roc, 'fpr', 'tpr', 'var(--acc)', 'False Positive Rate', 'True Positive Rate', true);
      drawCurve('prSvg', data.pr, 'recall', 'precision', 'var(--ok)', 'Recall', 'Precision', false);
      drawImportance(data.importance);
      var ev = m.pca_explained_variance_ratio || [0, 0];
      document.getElementById('pcaMeta').textContent =
        'Exploratory 2D PCA · PC1 ' + (ev[0] * 100).toFixed(1) + '%, PC2 ' + (ev[1] * 100).toFixed(1) + '% (not model input)';
      drawPca(data.pca);
      renderConfusionMatrix(m.confusion_matrix);

      if (data.model_available) {
        await evaluateThreshold(0.5);
      }
    } catch (err) {
      showError(err.message);
      document.getElementById('navStatus').textContent = 'ERROR';
    }
  }

  document.getElementById('toggleAllFeat').addEventListener('click', function () {
    state.showAllFeatures = !state.showAllFeatures;
    this.textContent = state.showAllFeatures ? 'SHOW TOP 10' : 'SHOW ALL FEATURES';
    if (state.overview) drawImportance(state.overview.importance);
  });
  document.getElementById('thSlider').addEventListener('input', function () {
    document.getElementById('thVal').textContent = Number(this.value).toFixed(2);
  });
  document.getElementById('thApply').addEventListener('click', function () {
    evaluateThreshold(Number(document.getElementById('thSlider').value));
  });

  init();
})();
