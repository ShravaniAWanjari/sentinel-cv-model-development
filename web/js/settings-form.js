// Draws a use case's settings form from its META.settings list, so new use cases need no page changes.
import { esc } from './ui.js';

export function settingsForm(fields, values = {}) {
  return fields.map(f => {
    const v = values[f.key] ?? f.default;
    const unit = f.unit ? ` <span class="muted">${esc(f.unit)}</span>` : '';
    let input;
    if (f.type === 'bool') input = `<input type="checkbox" data-key="${f.key}" ${v ? 'checked' : ''}>`;
    else if (f.type === 'select') input = `<select data-key="${f.key}">${f.options.map(o => `<option ${o === v ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select>`;
    else if (f.type === 'multiselect') input = f.options.map(o => `<label style="display:inline-block;margin-right:10px"><input type="checkbox" data-key="${f.key}" value="${esc(o)}" ${v.includes(o) ? 'checked' : ''}> ${esc(o)}</label>`).join('');
    else input = `<input type="number" data-key="${f.key}" value="${v}" min="${f.min ?? ''}" max="${f.max ?? ''}" step="${f.step ?? 'any'}">${unit}`;
    return `<div class="field"><label>${esc(f.label)}</label>${input}${f.help ? `<div class="help">${esc(f.help)}</div>` : ''}</div>`;
  }).join('');
}

export function readSettings(root, fields) {
  const out = {};
  for (const f of fields) {
    if (f.type === 'bool') out[f.key] = root.querySelector(`[data-key="${f.key}"]`).checked;
    else if (f.type === 'multiselect') out[f.key] = [...root.querySelectorAll(`[data-key="${f.key}"]:checked`)].map(i => i.value);
    else if (f.type === 'select') out[f.key] = root.querySelector(`[data-key="${f.key}"]`).value;
    else out[f.key] = parseFloat(root.querySelector(`[data-key="${f.key}"]`).value);
  }
  return out;
}
