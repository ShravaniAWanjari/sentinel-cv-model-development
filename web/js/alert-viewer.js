// Alert viewer: the box-annotated clip of the run (what the model saw, frame by frame), with speed and frame steps.
import { api } from './api.js';
import { esc } from './ui.js';
import { openReport } from './report-view.js';

const LEGEND = [
  ['#ffc800', 'person'], ['#00aaff', 'vehicle'], ['#ff78c8', 'other'],
  ['#969696', 'below the rule’s confidence (ignored)'], ['#ff0000', 'object in the alert'], ['#e62828', 'zone'],
];

export function openAlert(a) {
  if (a.report && a.data?.zones) return openReport(a);    // workforce activity report (FE-OP-20); older reports play their clip
  const fps = a.fps || 5;
  const d = document.createElement('div');
  d.className = 'big viewer';
  d.innerHTML = `
    <div class="panel" role="dialog" aria-label="Alert clip">
      <div class="row">
        <strong class="grow">${a.report ? `${esc(a.rule_name)} <span class="muted">· ${esc(a.usecase)} · ${esc(a.clip_name)} · whole clip</span>`
          : `${esc(a.usecase)} · ${esc(a.message)} <span class="muted">${a.t != null ? `at ${a.t.toFixed(1)} s · ` : ''}${esc(a.rule_name)} · ${esc(a.clip_name)}</span>`}</strong>
        <button data-x>Close</button>
      </div>
      ${a.video
        ? `<video src="${api.videoUrl(a.video)}" controls autoplay muted playsinline></video>
           <div class="row">
             <button data-step="-1" title="Left arrow">◀ Frame</button>
             <button data-step="1" title="Right arrow">Frame ▶</button>
             <span class="muted">Speed</span>
             ${[0.25, 0.5, 1].map(r => `<button data-rate="${r}" ${r === 1 ? 'class="on"' : ''}>${r}×</button>`).join('')}
             ${a.t != null ? '<button data-alert>Go to alert</button>' : ''}
             <span class="grow"></span>
             <span class="muted" data-time></span>
           </div>`
        : `<img src="${api.snapshotUrl(a.snapshot)}"><p class="muted">No clip for this alert (it was raised before clips were recorded). Run the rule again to get one.</p>`}
      <div class="legend" data-legend>${LEGEND.map(([c, t]) => `<span><i style="border-color:${c}"></i>${t}</span>`).join('')}
        <span class="muted">· one video frame per analysed frame (${fps} per second); the whole clip, each alert stays red for 1.5 s</span></div>
      <div class="row run-alerts" data-others hidden></div>
    </div>`;
  document.body.appendChild(d);
  const v = d.querySelector('video');
  const close = () => { document.removeEventListener('keydown', keys); d.remove(); };
  const step = n => { v.pause(); v.currentTime = Math.max(0, Math.min(v.duration || 0, v.currentTime + n / fps)); };
  const keys = e => {
    if (e.key === 'Escape') close();
    if (!v) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); step(1); }
    if (e.key === 'ArrowLeft') { e.preventDefault(); step(-1); }
    if (e.key === ' ') { e.preventDefault(); v.paused ? v.play() : v.pause(); }
  };
  document.addEventListener('keydown', keys);
  d.addEventListener('click', e => { if (e.target === d) close(); });
  d.querySelector('[data-x]').onclick = close;
  if (!v) return;
  d.querySelectorAll('[data-step]').forEach(b => (b.onclick = () => step(+b.dataset.step)));
  d.querySelectorAll('[data-rate]').forEach(b => (b.onclick = () => {
    v.playbackRate = +b.dataset.rate;
    d.querySelectorAll('[data-rate]').forEach(x => x.classList.toggle('on', x === b));
  }));
  // one video frame per analysed frame, sampled from 0 s: video time = clip time (older runs held the alert frame
  // at the end, so their alert time is also where the hold starts)
  const seek = t => { v.pause(); v.currentTime = Math.min(v.duration || t, t + 0.5 / fps); };
  if (a.t != null) d.querySelector('[data-alert]').onclick = () => seek(a.t);
  const shown = d.querySelector('[data-time]');
  const tick = () => { if (v.duration) shown.textContent = `frame ${Math.floor(v.currentTime * fps) + 1} · clip time ${v.currentTime.toFixed(2)} s`; };
  // the other alerts of the same run share this clip: one button each to jump to it
  if (a.run_id) api.alerts().then(all => {
    const same = all.filter(x => x.run_id === a.run_id && x.t != null).sort((x, y) => x.t - y.t);
    if (same.length < 2) return;
    const box = d.querySelector('[data-others]');
    box.hidden = false;
    box.innerHTML = `<span class="muted">${same.length} alerts in this run:</span>` + same.map(x =>
      `<button data-t="${x.t}" class="${x.id === a.id ? 'on' : ''}" title="${esc(x.message)}">${x.t.toFixed(1)} s · ${esc(x.message)}</button>`).join('');
    box.querySelectorAll('[data-t]').forEach(b => (b.onclick = () => {
      seek(+b.dataset.t);
      box.querySelectorAll('[data-t]').forEach(x => x.classList.toggle('on', x === b));
    }));
  });
  v.addEventListener('timeupdate', tick); v.addEventListener('seeked', tick); v.addEventListener('loadedmetadata', tick);
}
