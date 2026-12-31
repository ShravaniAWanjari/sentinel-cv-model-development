// Alerts: one table, newest first. New ones are highlighted until opened.
import { api } from './api.js';
import { esc, ago } from './ui.js';
import { openAlert } from './alert-viewer.js';

export async function renderAlerts(el, state) {
  const alerts = await api.alerts();
  el.innerHTML = `
    <div class="card">
      <div class="row"><h2 class="grow">Alerts (${alerts.length})</h2>
        <button id="a-seen" ${alerts.some(a => !a.seen) ? '' : 'disabled'}>Mark all seen</button>
        <button class="danger" id="a-clear" ${alerts.length ? '' : 'disabled'}>Clear</button></div>
      ${alerts.length ? `<p class="muted" style="margin:0 0 8px">Click an alert to play its box-annotated clip (reports open on their heat map).</p>
      <table><tr><th></th><th>When</th><th>Use case</th><th>Rule</th><th>Clip</th><th>At</th><th>Severity</th><th>What</th></tr>
        ${alerts.map(a => `<tr class="${a.seen ? '' : 'new'} click" data-open="${a.id}">
          <td><span class="thumbwrap"><img class="thumb" src="${api.snapshotUrl(a.snapshot)}">${a.video ? '<b class="play">▶</b>' : ''}</span></td>
          <td>${a.seen ? '' : '<span class="badge">NEW</span> '}${ago(a.created)}</td>
          <td class="nowrap">${esc(a.usecase)}</td><td>${esc(a.rule_name)}</td><td>${esc(a.clip_name)}</td>
          <td class="nowrap">${a.t != null ? `${a.t.toFixed(1)} s` : 'whole clip'}</td><td><span class="pill ${a.severity}">${a.severity}</span></td>
          <td>${esc(a.message)}${a.zone ? ` <span class="muted">(${esc(a.zone)})</span>` : ''}</td></tr>`).join('')}
      </table>` : '<p class="muted">No alerts yet. Run a rule on its clip from the Rules tab.</p>'}
    </div>`;
  el.querySelectorAll('[data-open]').forEach(row => (row.onclick = async () => {
    const a = alerts.find(a => a.id === row.dataset.open);
    openAlert(a);
    if (!a.seen) { await api.markSeen(a.id); state.refreshBadge(); renderAlerts(el, state); }
  }));
  el.querySelector('#a-seen').onclick = async () => { await Promise.all(alerts.filter(a => !a.seen).map(a => api.markSeen(a.id))); state.refreshBadge(); renderAlerts(el, state); };
  el.querySelector('#a-clear').onclick = async () => { if (confirm('Clear all alerts?')) { await api.clearAlerts(); state.refreshBadge(); renderAlerts(el, state); } };
}
