// All calls to the server in one place (becomes an Angular service).
async function call(method, url, body, isForm) {
  const opts = { method, headers: {} };
  if (body !== undefined) {
    if (isForm) opts.body = body;
    else { opts.body = JSON.stringify(body); opts.headers['Content-Type'] = 'application/json'; }
  }
  const r = await fetch(url, opts);
  const data = r.headers.get('content-type')?.includes('json') ? await r.json() : null;
  if (!r.ok) {
    const d = data?.detail;
    // FastAPI validation errors are a list: show their messages, not the JSON
    throw new Error(!d ? r.statusText : typeof d === 'string' ? d : Array.isArray(d) ? d.map(e => `${(e.loc || []).slice(1).join(' ')}: ${e.msg}`).join('; ') : JSON.stringify(d));
  }
  return data;
}

export const api = {
  usecases: () => call('GET', '/api/usecases'),
  clips: () => call('GET', '/api/clips'),
  uploadClip: (file, name) => { const f = new FormData(); f.append('file', file); f.append('name', name || ''); return call('POST', '/api/clips', f, true); },
  clipFromPath: (path, name) => call('POST', '/api/clips/from-path', { path, name }),
  deleteClip: id => call('DELETE', `/api/clips/${id}`),
  frameUrl: (id, t = 0) => `/api/clips/${id}/frame?t=${t}`,
  rules: () => call('GET', '/api/rules'),
  saveRule: rule => rule.id ? call('PUT', `/api/rules/${rule.id}`, rule) : call('POST', '/api/rules', rule),
  deleteRule: id => call('DELETE', `/api/rules/${id}`),
  runRule: id => call('POST', `/api/rules/${id}/run`),
  runClip: (id, fps) => call('POST', `/api/clips/${id}/run?fps=${fps}`),
  runs: () => call('GET', '/api/runs'),
  alerts: () => call('GET', '/api/alerts'),
  markSeen: id => call('POST', `/api/alerts/${id}/seen`),
  clearAlerts: () => call('DELETE', '/api/alerts'),
  snapshotUrl: name => `/api/snapshots/${name}`,
  videoUrl: name => `/api/videos/${name}`,
  groundPresets: () => call('GET', '/api/ground/presets'),
  groundSolve: (id, setup) => call('POST', `/api/clips/${id}/ground/solve`, setup),
  groundSave: (id, setup) => call('PUT', `/api/clips/${id}/ground`, setup),
  groundDelete: id => call('DELETE', `/api/clips/${id}/ground`),
  groundPeople: id => call('POST', `/api/clips/${id}/ground/people`),
  groundDepth: (id, t) => call('POST', `/api/clips/${id}/ground/depth`, { t }),
};
