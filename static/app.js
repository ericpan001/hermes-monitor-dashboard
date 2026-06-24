const fmtNumber = (n) => new Intl.NumberFormat('zh-TW').format(n ?? 0);

function pctBar(percent) {
  const safe = Math.max(0, Math.min(100, Number(percent || 0)));
  return `
    <div class="bar">
      <div class="bar-fill" style="width:${safe}%"></div>
    </div>
    <div class="bar-label">${safe.toFixed(1)}%</div>
  `;
}

function card(title, value, sub, tone = '') {
  return `
    <article class="card ${tone}">
      <div class="card-title">${title}</div>
      <div class="card-value">${value}</div>
      <div class="card-sub">${sub}</div>
    </article>
  `;
}

function statusBadge(state) {
  const cls = state === 'running' || state === 'connected' ? 'good' : state === 'paused' ? 'warn' : 'bad';
  return `<span id="gatewayBadge" class="badge ${cls}">${state}</span>`;
}

async function loadStatus() {
  const res = await fetch('/api/status', { cache: 'no-store' });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function renderSummary(data) {
  const system = data.system;
  const hermes = data.hermes;
  const recent24 = hermes.sessions.token_totals['24h'] || {};
  document.getElementById('summaryCards').innerHTML = [
    card('CPU 使用率', `${system.cpu.busy_percent.toFixed(1)}%`, `Load Avg: ${(system.cpu.load_average || []).join(' / ') || 'n/a'}`),
    card('記憶體使用', system.memory.summary.used, `${system.memory.summary.total} · ${system.memory.used_percent}%`),
    card('硬碟已用', system.disk.summary.used, `${system.disk.summary.total} · ${system.disk.used_percent}%`),
    card('24h Tokens', fmtNumber(recent24.total_tokens || 0), `${fmtNumber(recent24.sessions || 0)} sessions`),
  ].join('');
}

function renderHermesMeta(data) {
  const h = data.hermes;
  const gw = h.gateway;
  document.getElementById('gatewayBadge').outerHTML = statusBadge(gw.gateway_state);
  document.getElementById('hermesMeta').innerHTML = [
    card('Hermes 版本', h.version.headline, `PID: ${gw.pid || 'n/a'}`),
    card('預設模型', h.config.default_model, `Provider: ${h.config.provider}`),
    card('Gateway / 平台', `${gw.active_agents} active agents`, Object.entries(gw.platform_counts || {}).map(([k,v]) => `${k}: ${v}`).join(' · ') || 'n/a'),
  ].join('');
}

function renderTokens(data) {
  const totals = data.hermes.sessions.token_totals;
  document.getElementById('tokenCards').innerHTML = ['24h', '7d', '30d'].map((key) => {
    const t = totals[key] || {};
    return card(
      key,
      fmtNumber(t.total_tokens || 0),
      `input ${fmtNumber(t.input_tokens || 0)} · output ${fmtNumber(t.output_tokens || 0)} · ${fmtNumber(t.sessions || 0)} sessions`
    );
  }).join('');
}

function renderModels(data) {
  const models = data.hermes.sessions.models || [];
  document.getElementById('modelCards').innerHTML = models.slice(0, 9).map((m) => card(
    m.model || 'unknown',
    fmtNumber(m.total_tokens || 0),
    `${fmtNumber(m.sessions || 0)} sessions · 最近 ${m.last_used_at_iso ? new Date(m.last_used_at_iso).toLocaleString('zh-TW') : 'n/a'}`
  )).join('');
}

function renderSystem(data) {
  const s = data.system;
  const url = data.dashboard?.public_base_url || 'https://dash.example.com';
  document.getElementById('hostInfo').textContent = `${s.hostname} · ${s.local_ips.join(' / ') || 'no LAN IP'} · ${url}`;
  document.getElementById('systemStats').innerHTML = `
    <div class="metric-block">
      <h3>CPU</h3>
      <p>${s.cpu.summary}</p>
      ${pctBar(s.cpu.busy_percent)}
    </div>
    <div class="metric-block">
      <h3>記憶體</h3>
      <p>已用 ${s.memory.summary.used} / ${s.memory.summary.total}</p>
      ${pctBar(s.memory.used_percent)}
      <p class="small">active ${s.memory.summary.active} · wired ${s.memory.summary.wired} · compressed ${s.memory.summary.compressed}</p>
    </div>
    <div class="metric-block">
      <h3>硬碟</h3>
      <p>已用 ${s.disk.summary.used} / ${s.disk.summary.total}</p>
      ${pctBar(s.disk.used_percent)}
      <pre class="mini-pre">${s.disk.df}</pre>
    </div>
  `;
}

function renderHermesProcesses(data) {
  const items = data.hermes.processes || [];
  document.getElementById('hermesProcesses').innerHTML = items.length ? items.map((p) => `
    <div class="metric-block compact">
      <div class="row-between">
        <strong>PID ${p.pid}</strong>
        <span>CPU ${p.cpu_percent}% · MEM ${p.mem_percent}%</span>
      </div>
      <div class="small mono">${p.command}</div>
    </div>
  `).join('') : '<p class="muted">目前沒有偵測到 Hermes 相關程序。</p>';
}

function renderSessionTable(data) {
  const rows = data.hermes.sessions.recent_sessions || [];
  document.getElementById('sessionTable').innerHTML = rows.map((r) => `
    <tr>
      <td>${r.source || ''}</td>
      <td>${r.model || ''}</td>
      <td>${r.title || '<span class="muted">未命名</span>'}</td>
      <td>${fmtNumber(r.total_tokens || 0)}</td>
      <td>${r.started_at_iso ? new Date(r.started_at_iso).toLocaleString('zh-TW') : ''}</td>
    </tr>
  `).join('');
}

function renderProcessTable(data) {
  const rows = data.system.top_processes || [];
  document.getElementById('processTable').innerHTML = rows.map((r) => `
    <tr>
      <td>${r.pid}</td>
      <td class="mono">${r.command}</td>
      <td>${r.cpu_percent.toFixed(1)}</td>
      <td>${r.mem_percent.toFixed(1)}</td>
      <td>${r.rss_human}</td>
    </tr>
  `).join('');
}

function renderRaw(data) {
  document.getElementById('rawStatus').textContent = data.hermes.status_command.raw || 'no output';
}

function renderLineChart(targetId, rows, labelKey, valueKey, color) {
  const target = document.getElementById(targetId);
  if (!rows?.length) {
    target.innerHTML = '<p class="muted">目前沒有可用歷史資料。</p>';
    return;
  }

  const values = rows.map(r => Number(r[valueKey] || 0));
  const max = Math.max(...values, 1);
  const width = 640;
  const height = 220;
  const pad = 24;
  const step = rows.length > 1 ? (width - pad * 2) / (rows.length - 1) : 0;

  const points = rows.map((row, i) => {
    const x = pad + step * i;
    const y = height - pad - ((Number(row[valueKey] || 0) / max) * (height - pad * 2));
    return `${x},${y}`;
  }).join(' ');

  const ticks = rows.filter((_, i) => i === 0 || i === rows.length - 1 || i === Math.floor(rows.length / 2)).map((row, i) => {
    const idx = i === 0 ? 0 : i === 1 && rows.length > 2 ? Math.floor(rows.length / 2) : rows.length - 1;
    const x = pad + step * idx;
    return `<text x="${x}" y="206" text-anchor="middle" class="chart-label">${rows[idx][labelKey]}</text>`;
  }).join('');

  target.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" class="chart-svg" role="img" aria-label="${targetId}">
      <line x1="${pad}" y1="${height-pad}" x2="${width-pad}" y2="${height-pad}" class="chart-axis" />
      <line x1="${pad}" y1="${pad}" x2="${pad}" y2="${height-pad}" class="chart-axis" />
      <polyline fill="none" stroke="${color}" stroke-width="4" points="${points}" />
      ${rows.map((row, i) => {
        const x = pad + step * i;
        const y = height - pad - ((Number(row[valueKey] || 0) / max) * (height - pad * 2));
        return `<circle cx="${x}" cy="${y}" r="4" fill="${color}"><title>${row[labelKey]} · ${fmtNumber(row[valueKey] || 0)}</title></circle>`;
      }).join('')}
      ${ticks}
      <text x="${width-pad}" y="20" text-anchor="end" class="chart-value">max ${fmtNumber(max)}</text>
    </svg>
  `;
}

function renderCharts(data) {
  const history = data.hermes.sessions.history || {};
  renderLineChart('dailyChart', history.daily || [], 'label', 'total_tokens', '#77ffd8');
  renderLineChart('hourlyChart', history.hourly || [], 'label', 'total_tokens', '#64b5ff');
}

async function refresh() {
  try {
    const data = await loadStatus();
    renderSummary(data);
    renderHermesMeta(data);
    renderTokens(data);
    renderCharts(data);
    renderModels(data);
    renderSystem(data);
    renderHermesProcesses(data);
    renderSessionTable(data);
    renderProcessTable(data);
    renderRaw(data);
    document.getElementById('lastUpdated').textContent = new Date(data.system.generated_at).toLocaleString('zh-TW');
  } catch (err) {
    console.error(err);
    document.getElementById('lastUpdated').textContent = `刷新失敗: ${err.message}`;
  }
}

document.getElementById('refreshBtn').addEventListener('click', refresh);
refresh();
setInterval(refresh, 15000);
