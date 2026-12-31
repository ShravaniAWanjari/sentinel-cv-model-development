// Tabs, and a light status poll only while a run you started is going (progress + new-alert badge).
// It never starts detection: runs start only from a Run button.
import { api } from './api.js';
import { toast } from './ui.js';
import { renderClips } from './clips.js';
import { renderRules } from './rules.js';
import { renderAlerts } from './alerts.js';
import { renderGround } from './ground.js';

// #ground/<clip id> opens the ground setup of one camera (not a tab; reached from the Clips list)
const views = { clips: renderClips, rules: renderRules, alerts: renderAlerts, ground: (el, st, arg) => renderGround(el, st, arg) };
const parse = h => { const [tab, arg] = (h || '').replace(/^#/, '').split('/'); return [views[tab] ? tab : 'clips', arg]; };
let [current] = parse(location.hash);
let timer = null;

const state = {
  async refreshBadge() {
    const n = (await api.alerts()).filter(a => !a.seen).length;
    const b = document.getElementById('new-count');
    b.textContent = n; b.hidden = !n;
    return n;
  },
  watch() {                       // poll until no run is queued or running
    if (timer) return;
    let before = null;
    timer = setInterval(async () => {
      const runs = await api.runs();
      const active = runs.some(r => ['queued', 'running'].includes(r.status));
      const n = await state.refreshBadge();
      if (before !== null && n > before) toast('New alert');
      before = n;
      if (current === 'rules' && !document.querySelector('#rule-editor .card')) renderRules(document.getElementById('rules'), state);
      if (current === 'clips') renderClips(document.getElementById('clips'), state);
      if (current === 'alerts') renderAlerts(document.getElementById('alerts'), state);
      if (!active) { clearInterval(timer); timer = null; }
    }, 1500);
  },
};

function show(tab, arg) {
  current = tab;
  const hash = arg ? `${tab}/${arg}` : tab;
  if (location.hash.slice(1) !== hash) history.replaceState(null, '', `#${hash}`);
  for (const k of Object.keys(views)) document.getElementById(k).hidden = k !== tab;
  document.querySelectorAll('nav button').forEach(b => b.classList.toggle('on', b.dataset.tab === tab));
  views[tab](document.getElementById(tab), state, arg).catch(e => toast(e.message));
}

document.querySelectorAll('nav button').forEach(b => (b.onclick = () => {
  if (current === 'ground' && document.querySelector('#g-badge .muted') && !confirm('Leave without saving the ground setup?')) return;
  show(b.dataset.tab);
}));
window.addEventListener('hashchange', () => show(...parse(location.hash)));
show(...parse(location.hash));
state.refreshBadge();
state.watch();
