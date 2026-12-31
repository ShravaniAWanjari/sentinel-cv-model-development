// Rules: list with Run buttons, and a one-screen editor (use case, clip, zones, settings).
import { api } from './api.js';
import { esc, toast } from './ui.js';
import { settingsForm, readSettings } from './settings-form.js';
import { ZoneEditor } from './zone-editor.js';

let usecases = [];

export async function renderRules(el, state) {
  usecases = usecases.length ? usecases : await api.usecases();
  const [rules, clips, runs] = await Promise.all([api.rules(), api.clips(), api.runs()]);
  const ucName = id => usecases.find(u => u.id === id)?.name ?? id;
  const clipName = id => clips.find(c => c.id === id)?.name ?? '(deleted)';
  const lastRun = id => runs.find(r => r.rule_id === id);
  el.innerHTML = `
    <div class="card">
      <div class="row"><h2 class="grow">Rules (${rules.length})</h2>
        <button class="primary" id="rule-new" ${clips.length ? '' : 'disabled title="Add a clip first"'}>New rule</button></div>
      ${rules.length ? `<table><tr><th>Rule</th><th>Use case</th><th>Clip</th><th>Rate</th><th>Last run</th><th></th></tr>
        ${rules.map(r => { const run = lastRun(r.id); return `<tr>
          <td>${esc(r.name)}</td><td>${esc(r.usecase)} <span class="muted">${esc(ucName(r.usecase))}</span></td>
          <td>${esc(clipName(r.clip_id))}</td><td class="nowrap">${r.fps} fps</td>
          <td class="status">${run ? runStatus(run) : '<span class="muted">never</span>'}</td>
          <td class="act"><div class="actions">
            <button class="primary" data-run="${r.id}" ${run && ['queued', 'running'].includes(run.status) ? 'disabled' : ''}>Run</button>
            <button data-edit="${r.id}">Edit</button><button class="danger" data-del="${r.id}">Delete</button></div></td></tr>`; }).join('')}
      </table>` : '<p class="muted">No rules yet.</p>'}
    </div>
    <div id="rule-editor"></div>`;
  el.querySelector('#rule-new')?.addEventListener('click', () => openEditor(el, {}, clips, state));
  el.querySelectorAll('[data-edit]').forEach(b => (b.onclick = () => openEditor(el, rules.find(r => r.id === b.dataset.edit), clips, state)));
  el.querySelectorAll('[data-del]').forEach(b => (b.onclick = async () => {
    if (!confirm('Delete this rule?')) return;
    await api.deleteRule(b.dataset.del); renderRules(el, state);
  }));
  el.querySelectorAll('[data-run]').forEach(b => (b.onclick = async () => {
    b.disabled = true;
    try { await api.runRule(b.dataset.run); toast('Running over the whole clip: every alert goes to Alerts'); state.watch(); renderRules(el, state); }
    catch (e) { toast(e.message); b.disabled = false; }
  }));
}

function runStatus(run) {
  if (['queued', 'running'].includes(run.status))
    return `<span class="pill running">${run.status}</span> <progress value="${run.progress || 0}"></progress>`;
  const n = run.alerts ?? (run.alert_id ? 1 : 0);
  const extra = run.status === 'failed' ? ` <span class="muted">${esc(run.error || '')}</span>`
    : `<div class="muted">${run.status === 'alerted' ? `${n} alert${n === 1 ? '' : 's'} · ` : ''}${run.frames} frames</div>`;
  return `<span class="pill ${run.status === 'alerted' ? 'alerted' : run.status === 'failed' ? 'failed' : run.status === 'report' ? 'report' : ''}">${run.status}</span>${extra}`;
}

function openEditor(root, rule, clips, state) {
  const el = root.querySelector('#rule-editor');
  const r = { name: '', usecase: usecases[0].id, clip_id: clips[0].id, zones: [], settings: {}, fps: 5, ...rule };
  el.innerHTML = `
    <div class="card">
      <h2>${r.id ? 'Edit rule' : 'New rule'}</h2>
      <div class="editor">
        <div>
          <div class="row" style="margin-bottom:8px">
            <div><label>Clip</label><select id="r-clip">${clips.map(c => `<option value="${c.id}" ${c.id === r.clip_id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select></div>
            <div class="grow"><label>Frame for drawing (seconds)</label><input type="range" id="r-t" min="0" step="0.5" value="0" style="width:100%"></div>
          </div>
          <div class="stage-wrap"><div class="stage" id="r-stage"><img id="r-img"></div></div>
          <div class="zone-help" id="r-zone-help"></div>
          <div class="row">
            <input id="r-zone-name" class="grow" placeholder="Zone name">
            <button id="r-undo">Undo point</button><button id="r-close">Close zone</button>
          </div>
          <ul class="zones" id="r-zones"></ul>
        </div>
        <div>
          <div class="field"><label>Use case</label><select id="r-uc" style="width:100%">${usecases.map(u => `<option value="${u.id}" ${u.id === r.usecase ? 'selected' : ''}>${u.id} ${esc(u.name)}</option>`).join('')}</select></div>
          <div class="field"><label>Rule name</label><input id="r-name" style="width:100%" value="${esc(r.name)}"></div>
          <div class="field"><label>Analysis rate</label><select id="r-fps">${[3, 5, 8].map(f => `<option ${f === r.fps ? 'selected' : ''}>${f}</option>`).join('')}</select> <span class="muted">frames/s</span></div>
          <div id="r-ground"></div>
          <div id="r-settings"></div>
          <div class="row"><button class="primary" id="r-save">Save</button><button id="r-save-run">Save and run</button><button id="r-cancel">Cancel</button></div>
        </div>
      </div>
    </div>`;
  const $ = s => el.querySelector(s);
  const img = $('#r-img');
  const editor = new ZoneEditor($('#r-stage'), img, r.zones, listZones);
  const uc = () => usecases.find(u => u.id === $('#r-uc').value);
  const setClip = () => {
    const c = clips.find(c => c.id === $('#r-clip').value);
    $('#r-t').max = Math.max(0, c.seconds - 0.5);
    img.src = api.frameUrl(c.id, +$('#r-t').value);
    showGround();
  };
  // rules that measure in metres need the camera's ground setup; say so before the user draws zones
  const showGround = () => {
    const u = uc(), c = clips.find(c => c.id === $('#r-clip').value);
    const q = c?.ground?.report?.quality;
    const need = u?.ground;
    $('#r-ground').innerHTML = !need ? '' : q
      ? `<div class="note">Ground: <span class="pill q-${q}">${q}</span> ${c.ground.report.error_pct != null ? `±${c.ground.report.error_pct}%` : ''} <a href="#ground/${c.id}">change</a></div>`
      : `<div class="note ${need === 'required' ? 'warn' : ''}">${need === 'required'
          ? 'This use case measures in metres. Set up the ground for this camera first.'
          : 'Distances are estimated from people\'s height. A ground setup makes them more accurate.'}
          <a href="#ground/${c.id}">Set up ground</a></div>`;
  };
  const setUc = () => {
    const u = uc();
    $('#r-settings').innerHTML = settingsForm(u.settings, u.id === r.usecase ? r.settings : {});
    editor.corners = u.zones.corners || 0;
    if (editor.corners && editor.points.length > editor.corners) editor.points.length = editor.corners;
    const how = editor.corners === 2 ? 'click 2 points on the picture (it closes itself)' : editor.corners ? `click ${editor.corners} corners on the picture (it closes itself)` : 'click points on the picture, then Close zone';
    $('#r-zone-help').textContent = `${u.zones.label}${u.zones.required ? ' (required)' : ' (optional)'}: ${how}. ${u.zones.help || ''}`;
    $('#r-close').hidden = !!editor.corners;
    editor.draw();
    if (!$('#r-name').value || $('#r-name').dataset.auto) { $('#r-name').value = u.name; $('#r-name').dataset.auto = '1'; }
    showGround();
  };
  function listZones(zones) {
    $('#r-zones').innerHTML = zones.map((z, i) => `<li><span>${esc(z.name)} <span class="muted">${z.polygon.length} points</span></span><button class="danger" data-z="${i}">Remove</button></li>`).join('');
    $('#r-zones').querySelectorAll('[data-z]').forEach(b => (b.onclick = () => editor.remove(+b.dataset.z)));
  }
  listZones(editor.zones);
  $('#r-name').oninput = () => delete $('#r-name').dataset.auto;
  $('#r-clip').onchange = setClip; $('#r-t').oninput = setClip; $('#r-uc').onchange = setUc;
  $('#r-undo').onclick = () => editor.undo();
  editor.nextName = () => { const n = $('#r-zone-name').value.trim(); $('#r-zone-name').value = ''; return n; };
  $('#r-close').onclick = () => { if (!editor.close($('#r-zone-name').value.trim())) toast('A zone needs at least 3 points'); $('#r-zone-name').value = ''; };
  $('#r-cancel').onclick = () => (el.innerHTML = '');
  const save = async run => {
    if (editor.points.length >= 3) editor.close($('#r-zone-name').value.trim());
    const body = { id: r.id, name: $('#r-name').value.trim() || uc().name, usecase: uc().id, clip_id: $('#r-clip').value,
      fps: +$('#r-fps').value, zones: editor.zones, settings: readSettings($('#r-settings'), uc().settings) };
    try {
      const saved = await api.saveRule(body);
      if (run) { await api.runRule(saved.id); state.watch(); toast('Saved. Running over the whole clip: every alert goes to Alerts'); }
      else toast('Saved');
      renderRules(root, state);
    } catch (e) { toast(e.message, 4000); }
  };
  $('#r-save').onclick = () => save(false);
  $('#r-save-run').onclick = () => save(true);
  setClip(); setUc();
  el.scrollIntoView({ behavior: 'smooth' });
}
