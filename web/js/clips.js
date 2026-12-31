// Clips: add (upload or a path on this machine), list, run, delete.
// Run = every rule set on the clip, each over the whole clip (every alert saved); a clip with no rule gets a detection-only run whose
// box-annotated clip can be viewed here. Detection only ever starts from a Run button.
import { api } from './api.js';
import { esc, toast } from './ui.js';
import { openAlert } from './alert-viewer.js';

const ACTIVE = ['queued', 'running'];

function runCell(runs) {
  if (!runs.length) return '<span class="muted">not run</span>';
  const active = runs.find(r => ACTIVE.includes(r.status));
  if (active) return `<span class="pill running">${active.status}</span> <progress value="${active.progress || 0}"></progress>`;
  const r = runs[0];
  const cls = r.status === 'alerted' ? 'alerted' : r.status === 'failed' ? 'failed' : r.status === 'report' ? 'report' : '';
  const n = r.alerts ?? (r.alert_id ? 1 : 0);
  const extra = r.status === 'failed' ? esc(r.error || '') : `${r.status === 'alerted' ? `${n} alert${n === 1 ? '' : 's'} · ` : ''}${r.frames} frames`;
  return `<span class="pill ${cls}">${r.status}</span><div class="muted">${extra}</div>`;
}

function groundCell(c) {
  const q = c.ground?.report?.quality;
  if (!q) return '<span class="muted">not set</span>';
  const e = c.ground.report.error_pct;
  return `<span class="pill q-${q}">${q}</span>${e != null ? `<div class="muted">±${e}%</div>` : ''}`;
}

export async function renderClips(el, state) {
  const [clips, rules, allRuns] = await Promise.all([api.clips(), api.rules(), api.runs()]);
  const ruleClip = Object.fromEntries(rules.map(r => [r.id, r.clip_id]));
  const runsOf = id => allRuns.filter(r => (r.clip_id || ruleClip[r.rule_id]) === id);   // newest first
  const rate = localStorage.getItem('clipFps') || '5';
  el.innerHTML = `
    <div class="card">
      <h2>Add a clip</h2>
      <div class="row">
        <input type="file" id="clip-file" accept="video/*">
        <span class="muted">or path</span>
        <input id="clip-path" class="grow" placeholder="/Users/.../clip.mp4">
        <input id="clip-name" placeholder="Name (optional)">
        <button class="primary" id="clip-add">Add</button>
      </div>
    </div>
    <div class="card">
      <h2>Clips (${clips.length})</h2>
      <p class="muted" style="margin:0 0 8px">Run uses every rule set on the clip. A clip with no rule gets detection only,
        so you can view the boxes. Rate
        <select id="clip-fps">${[3, 5, 8].map(f => `<option ${String(f) === rate ? 'selected' : ''}>${f}</option>`).join('')}</select>
        frames per second (detection only; rules keep their own rate).</p>
      ${clips.length ? `<table><tr><th></th><th>Name</th><th>Size</th><th>Length</th><th>Rules</th><th>Ground</th><th>Last run</th><th></th></tr>
        ${clips.map(c => { const runs = runsOf(c.id), last = runs.find(r => r.video && !ACTIVE.includes(r.status));
          const nRules = rules.filter(r => r.clip_id === c.id).length; return `<tr>
          <td><img class="thumb" src="${api.frameUrl(c.id, Math.min(1, c.seconds / 2))}"></td>
          <td>${esc(c.name)}<div class="muted path">${esc(c.path)}</div></td>
          <td>${c.width}×${c.height}</td><td>${c.seconds.toFixed(1)} s</td>
          <td>${nRules || '<span class="muted">none</span>'}</td>
          <td class="status">${groundCell(c)}</td>
          <td class="status">${runCell(runs)}</td>
          <td class="act"><div class="actions">
            <button class="primary" data-run="${c.id}" ${runs.some(r => ACTIVE.includes(r.status)) ? 'disabled' : ''}>Run</button>
            <button data-ground="${c.id}" title="Tell the system how big things are in this camera's picture">Ground</button>
            ${last ? `<button data-view="${last.id}">View clip</button>` : ''}
            <button class="danger" data-del="${c.id}">Delete</button></div></td></tr>`; }).join('')}
      </table>` : '<p class="muted">No clips yet.</p>'}
    </div>`;
  el.querySelector('#clip-add').onclick = async e => {
    const btn = e.currentTarget;
    const file = el.querySelector('#clip-file').files[0];
    const path = el.querySelector('#clip-path').value.trim();
    const name = el.querySelector('#clip-name').value.trim();
    if (!file && !path) return toast('Choose a file or type a path');
    btn.disabled = true; btn.textContent = 'Adding…';
    try {
      if (file) await api.uploadClip(file, name);
      else if (path) await api.clipFromPath(path, name);
      toast('Clip added'); renderClips(el, state);
    } catch (e) { toast(e.message); btn.disabled = false; btn.textContent = 'Add'; }
  };
  el.querySelector('#clip-fps').onchange = e => localStorage.setItem('clipFps', e.target.value);
  el.querySelectorAll('[data-run]').forEach(b => (b.onclick = async () => {
    b.disabled = true;
    try {
      const started = await api.runClip(b.dataset.run, el.querySelector('#clip-fps').value);
      toast(started[0].rule_id ? `Running ${started.length} rule${started.length > 1 ? 's' : ''} over the whole clip: every alert goes to Alerts`
                               : 'Running detection only (no rule on this clip)');
      state.watch(); renderClips(el, state);
    } catch (e) { toast(e.message); b.disabled = false; }
  }));
  el.querySelectorAll('[data-ground]').forEach(b => (b.onclick = () => (location.hash = `ground/${b.dataset.ground}`)));
  el.querySelectorAll('[data-view]').forEach(b => (b.onclick = async () => {
    const run = allRuns.find(r => r.id === b.dataset.view);
    const clip = clips.find(c => c.id === (run.clip_id || ruleClip[run.rule_id]));
    const rule = rules.find(r => r.id === run.rule_id);
    const alert = run.alert_id ? (await api.alerts()).find(a => a.id === run.alert_id) : null;
    openAlert(alert || { usecase: rule ? rule.usecase : 'Detection', message: rule ? 'no alert' : 'all detections',
      rule_name: rule ? rule.name : 'no rule', clip_name: clip ? clip.name : '', video: run.video,
      fps: run.fps || (rule && rule.fps) || 5, t: null });
  }));
  el.querySelectorAll('[data-del]').forEach(b => (b.onclick = async () => {
    if (!confirm('Delete this clip from the list?')) return;
    try { await api.deleteClip(b.dataset.del); renderClips(el, state); } catch (e) { toast(e.message); }
  }));
}
