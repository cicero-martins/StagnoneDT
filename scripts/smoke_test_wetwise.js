/*
 * Headless smoke test for the WetWise portal page.
 *
 * `node --check` only parses; it cannot see a stale reference like
 * META.stops[...] after the payload key was renamed to META.cmaps, which is
 * exactly the class of bug that reaches the browser as
 * "Cannot read properties of undefined".  This stubs just enough of the DOM,
 * Leaflet, leaflet-velocity and Plotly to actually run loadAll() against the
 * real files on disk, then drives a few interactions.  The particle layer is
 * a canvas of the page itself, so its animation frames are run by hand here.
 *
 *   node scripts/smoke_test_wetwise.js
 */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.resolve(__dirname, '..');
const DIR = process.argv[2] ? path.resolve(process.argv[2])
  : path.join(ROOT, 'outputs', 'wetwise_tab', 'demo_hydrodynamics');
const HTML = path.join(DIR, 'index.html');

const errors = [];
const els = new Map();

function makeEl(id) {
  return {
    id, textContent: '', innerHTML: '', value: '0', disabled: false, data: null,
    style: {},          // real object: assertions read back what the page set
    classList: { toggle() {}, add() {}, remove() {}, contains: () => false },
    insertAdjacentHTML() {}, addEventListener() {}, appendChild() {},
    getContext: () => ({
      createImageData: (nx, ny) => ({ data: new Uint8ClampedArray(nx * ny * 4) }),
      putImageData() {}, clearRect() {}, setTransform() {}, fillRect() {},
      beginPath() {}, moveTo() { segments++; }, lineTo() {}, stroke() {},
    }),
    contains: () => false, dataset: {},
    toDataURL: () => 'data:image/png;base64,AA==',
    attrs: {},          // read back by the wind arrow assertions
    setAttribute(k, v) { this.attrs[k] = String(v); },
    querySelector(sel) { return getEl(id + ' ' + sel); },
  };
}
const getEl = id => { if (!els.has(id)) els.set(id, makeEl(id)); return els.get(id); };

const pt = (lat, lng) => ({ x: (lng + 180) * 3000, y: (90 - lat) * 3000 });
let zoom = 11;

const layerStub = () => ({
  addTo() { return this; }, remove() {}, removeFrom() {},
  setUrl() {}, setBounds() {}, setOpacity() {}, setStyle() {},
});

// Image overlays are tracked so the test can assert a hidden field layer really
// comes back on the map -- hiding used to detach the overlay while keeping the
// reference, which left the layer impossible to re-show.
const overlays = [];
const trackedOverlay = () => {
  const o = {
    attached: false, painted: 0,
    addTo() { this.attached = true; return this; },
    remove() { this.attached = false; },
    setUrl() { this.painted++; }, setBounds() {}, setOpacity(v) { this.opacity = v; },
  };
  overlays.push(o);
  return o;
};
const attachedCount = () => overlays.filter(o => o.attached).length;

// Segments drawn by the particle layer, and its pending animation frames,
// which the test runs by hand.
let segments = 0;
let rafQueue = [];
const runFrames = (n, dt = 40) => {
  for (let k = 0; k < n; k++) {
    const q = rafQueue; rafQueue = [];
    clock += dt;
    q.forEach(fn => fn(clock));
  }
};
let clock = 0;

// Web Mercator pixels of Leaflet, so that the layer's own conversion from
// layer pixels to lon/lat lands on the domain.
const merc = (lat, lng, z) => {
  const s = 256 * Math.pow(2, z), r = lat * Math.PI / 180;
  return { x: s * (lng + 180) / 360,
           y: s * (0.5 - Math.log(Math.tan(Math.PI / 4 + r / 2)) / (2 * Math.PI)) };
};

// `let map` inside the page is a lexical binding, so it never lands on the vm
// global -- capture the instance here instead to drive zoom/pan events.
let mapInstance = null;

const L = {
  map: () => (mapInstance = {
    getBounds: () => ({
      getSouth: () => 37.80, getNorth: () => 37.95,
      getWest: () => 12.35, getEast: () => 12.55,
      _southWest: { lat: 37.80, lng: 12.35 }, _northEast: { lat: 37.95, lng: 12.55 },
    }),
    getCenter: () => ({ lat: 37.87, lng: 12.44 }),
    getSize: () => ({ x: 1100, y: 750 }),
    getZoom: () => zoom,
    latLngToContainerPoint: a => pt(a[0] !== undefined ? a[0] : a.lat,
                                   a[1] !== undefined ? a[1] : a.lng),
    createPane() {}, getPane: () => ({ style: {}, appendChild() {} }),
    containerPointToLayerPoint: () => ({ x: 0, y: 0 }),
    getPixelOrigin: () => merc(37.95, 12.35, zoom),
    on(ev, fn) { (this._h = this._h || {})[ev] = fn; },
    fire(ev) { if (this._h && this._h[ev]) this._h[ev](); },
    removeLayer(l) { if (l) l.removed = true; }, addLayer() {},
    setView() { return this; }, setMinZoom() { return this; }, getMinZoom: () => 10.5,
    setMaxBounds() { return this; }, getBoundsZoom: () => 10.5,
  }),
  latLngBounds: c => ({
    getCenter: () => ({ lat: (c[0][0] + c[1][0]) / 2, lng: (c[0][1] + c[1][1]) / 2 }),
    pad() { return this; },
  }),
  tileLayer: () => layerStub(),
  imageOverlay: () => trackedOverlay(),
  geoJSON: () => layerStub(),
  latLng: (a, b) => ({ lat: a, lng: b }),
  circleMarker: () => ({ ...layerStub(), bindTooltip() { return this; }, on() { return this; } }),
  DomUtil: { setPosition() {} },
};

const Plotly = { react() {}, relayout() {}, newPlot() {} };

// --url <base> runs the page against a published deployment instead of the
// local files, which is the only way to prove a visitor's browser can load it
// (object keys, public policy and content types all have to be right).
const REMOTE = (() => {
  const i = process.argv.indexOf('--url');
  return i > -1 ? process.argv[i + 1].replace(/\/(index\.html)?$/, '') : null;
})();

async function fakeFetch(url) {
  const rel = url.split('?')[0];
  if (REMOTE) {
    const r = await fetch(REMOTE + '/' + rel);
    if (!r.ok) return { ok: false, status: r.status };
    const buf = Buffer.from(await r.arrayBuffer());
    return {
      ok: true, status: r.status,
      json: async () => JSON.parse(buf.toString('utf8')),
      arrayBuffer: async () => buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength),
    };
  }
  const p = path.join(DIR, rel);
  if (!fs.existsSync(p)) return { ok: false, status: 404 };
  const buf = fs.readFileSync(p);
  return {
    ok: true, status: 200,
    json: async () => JSON.parse(buf.toString('utf8')),
    arrayBuffer: async () => buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength),
  };
}

const sandbox = {
  console, setTimeout, clearTimeout, setInterval, clearInterval,
  fetch: fakeFetch, L, Plotly, Math, JSON, Object, Array, Number, String,
  Uint16Array, Int16Array, Float32Array, Uint8ClampedArray, Promise, Error,
  isNaN, parseInt, parseFloat, Date,
  window: { devicePixelRatio: 1 },
  requestAnimationFrame: fn => { rafQueue.push(fn); return rafQueue.length; },
  cancelAnimationFrame: () => { rafQueue = []; },
  performance: { now: () => clock },
  isFinite,
  document: { getElementById: getEl, createElement: () => makeEl('canvas'),
              activeElement: null, body: makeEl('body'),
              querySelectorAll: () => [], addEventListener() {} },
};
sandbox.globalThis = sandbox;

async function loadHtml() {
  if (!REMOTE) return fs.readFileSync(HTML, 'utf8');
  const r = await fetch(REMOTE + '/index.html');
  if (!r.ok) throw new Error('index.html -> HTTP ' + r.status);
  return r.text();
}

(async () => {
const html = await loadHtml();
const code = html.match(/<script>([\s\S]*?)<\/script>/g).pop()
                 .replace(/^<script>/, '').replace(/<\/script>$/, '');

vm.createContext(sandbox);
try {
  vm.runInContext(code, sandbox, { filename: 'portal.js' });
} catch (e) {
  errors.push('eval: ' + e.message);
}

setTimeout(() => {
  const status = getEl('ld-status').textContent;
  if (/^Failed/.test(status)) errors.push('loadAll: ' + status);

  const drive = (label, fn) => { try { fn(); } catch (e) { errors.push(label + ': ' + e.message + (process.env.SMOKE_STACK ? '\n' + e.stack : '')); } };
  // frame indices written for the 433 frames of the hindcast, folded into shorter runs
  const fr = k => k % vm.runInContext('TIMES.length', sandbox);

  drive('seek', () => sandbox.seek(fr(200)));
  drive('toggleLayer hwav', () => sandbox.toggleLayer('hwav'));
  drive('onCmap wl->balance', () => sandbox.onCmap('wl', 'balance'));
  drive('onCmap hwav->viridis', () => sandbox.onCmap('hwav', 'viridis'));
  drive('onMode wl->frame', () => sandbox.onMode('wl', 'frame'));
  drive('onMode wl->anom', () => sandbox.onMode('wl', 'anom'));
  drive('onMode wl->view', () => sandbox.onMode('wl', 'view'));
  drive('onScale vel', () => sandbox.onScale('vel', 300));
  drive('resetScale vel', () => sandbox.resetScale('vel'));
  drive('zoom to fine', () => { zoom = 14; mapInstance.fire('zoomend'); });
  drive('seek at fine', () => sandbox.seek(fr(210)));
  // The particles read the fine grid over the lagoon and the coarse grid
  // offshore at lagoon zoom, and are drawn from frame to frame.
  drive('currents over the lagoon and offshore', () => {
    if (!sandbox.velAtT(12.460, 37.870, fr(210), 0)) throw new Error('no current over the lagoon');
    if (!sandbox.velAtT(12.05, 37.95, fr(210), 0)) throw new Error('no current offshore');
  });
  drive('particles drawn', () => {
    segments = 0;
    mapInstance.fire('moveend');
    runFrames(10);
    if (segments === 0) throw new Error('no particle segment drawn in 10 frames');
  });
  // While playing, the current at a fraction of the step lies between the two outputs.
  drive('current interpolated in time', () => {
    const a = sandbox.velAtT(12.05, 37.95, fr(210), 0).slice();
    const b = sandbox.velAtT(12.05, 37.95, fr(211), 0).slice();
    const m = sandbox.velAtT(12.05, 37.95, fr(210), 0.5).slice();
    for (const k of [0, 1]) {
      if (Math.abs(m[k] - (a[k] + b[k]) / 2) > 1e-9) throw new Error('not midway: ' + [a, b, m]);
    }
  });
  drive('play and pause', () => { sandbox.togglePlay(); runFrames(5); sandbox.togglePlay(); });
  // sub-frames blended between two outputs, including the last frame (no next one)
  drive('scalar sub-frames', () => {
    vm.runInContext(`for (const k in LAYERS) if (LAYERS[k] instanceof FieldLayer && LAYERS[k].on) {
      LAYERS[k].render(10, 0.5); LAYERS[k].render(TIMES.length - 1, 0.5); }`, sandbox);
  });
  drive('moveend', () => mapInstance.fire('moveend'));
  drive('station tab', () => sandbox.selectSta('BocaSud'));
  drive('hide stations', () => sandbox.toggleSta());
  drive('show stations', () => sandbox.toggleSta());
  drive('openSta BocaNord', () => sandbox.openSta('BocaNord'));
  drive('sections menu', () => sandbox.toggleSecMenu({ stopPropagation() {} }));
  drive('seek with modal open', () => sandbox.seek(fr(215)));
  drive('closeSta', () => sandbox.closeSta());
  drive('basemap -> light', () => sandbox.toggleBasemap());
  drive('seek on light', () => sandbox.seek(fr(218)));
  drive('basemap -> dark', () => sandbox.toggleBasemap());
  drive('zoom back to coarse', () => { zoom = 10; mapInstance.fire('zoomend'); });
  // Regression: the readout used to read the coarse layer's own grid, which is
  // punched out under the fine layer, so it said "No data" over the lagoon --
  // the one place the user most wants a number.
  drive('readout over the lagoon', () => {
    zoom = 14; mapInstance.fire('zoomend');
    sandbox.updateReadout({ latlng: { lat: 37.870, lng: 12.460 } });
    const el = getEl('vel-readout');
    if (el.style.display === 'none') throw new Error('hidden over the lagoon');
    if (!/m\/s/.test(el.innerHTML)) throw new Error('empty: ' + el.innerHTML);
    if (!/45 m/.test(el.innerHTML)) throw new Error('not sampling the fine grid: ' + el.innerHTML);
  });
  drive('readout offshore', () => {
    sandbox.updateReadout({ latlng: { lat: 37.95, lng: 12.05 } });
    const el = getEl('vel-readout');
    if (el.style.display === 'none') throw new Error('hidden offshore');
    if (!/270 m/.test(el.innerHTML)) throw new Error('not sampling the coarse grid: ' + el.innerHTML);
  });
  drive('wind arrow', () => {
    sandbox.seek(fr(5));
    if (getEl('wind-box').style.display !== 'flex') throw new Error('wind box hidden');
    if (!/^\d+\.\d m\/s$/.test(getEl('wind-v').textContent)) throw new Error('speed: ' + getEl('wind-v').textContent);
    if (!/^from [NESW]{1,3} \(\d+°\)$/.test(getEl('wind-d').textContent)) throw new Error('direction: ' + getEl('wind-d').textContent);
    if (!/^rotate\(-?[\d.]+\)$/.test(getEl('wind-arr').attrs.transform || '')) throw new Error('arrow not rotated');
  });
  drive('readout off-domain', () => {
    sandbox.updateReadout({ latlng: { lat: 40.0, lng: 10.0 } });
    if (getEl('vel-readout').style.display !== 'none') throw new Error('should be hidden outside the domain');
  });

  // The automatic range of the currents follows the zoom above the opening view.
  drive('current range by zoom', () => {
    const got = [];
    for (const z of [10.5, 11, 11.5, 12, 13]) {
      zoom = z; mapInstance.fire('zoomend');
      got.push(vm.runInContext('LAYERS.vel.vmax', sandbox));
    }
    const want = [vm.runInContext('META.grids.coarse.range.vel', sandbox), 0.7, 0.7, 0.15, 0.15];
    if (got.some((v, i) => Math.abs(v - want[i]) > 1e-9)) throw new Error('ranges ' + got + ' vs ' + want);
  });
  drive('particles after zoom out', () => {
    zoom = 10; mapInstance.fire('zoomend'); mapInstance.fire('moveend');
    sandbox.seek(fr(212));
    segments = 0; runFrames(10);
    if (segments === 0) throw new Error('no particle segment drawn at the coarse view');
  });
  drive('toggleLayer vel off', () => sandbox.toggleLayer('vel'));
  drive('toggleLayer vel on', () => sandbox.toggleLayer('vel'));

  // Regression: hiding a field layer and showing it again must put pixels back.
  for (const key of ['wl', 'hwav']) {
    drive('hide/show ' + key, () => {
      sandbox.toggleLayer(key);                       // off
      if (attachedCount() === 0 && key === 'wl') { /* fine, wl may be alone */ }
      const before = attachedCount();
      sandbox.toggleLayer(key);                       // back on
      const after = attachedCount();
      if (after <= before) {
        throw new Error(key + ' did not re-attach (attached ' + before + ' -> ' + after + ')');
      }
      const paintedBefore = overlays.reduce((s, o) => s + o.painted, 0);
      sandbox.seek(fr(220));
      const paintedAfter = overlays.reduce((s, o) => s + o.painted, 0);
      if (paintedAfter <= paintedBefore) throw new Error(key + ' re-shown but never repainted');
    });
  }

  if (errors.length) {
    console.error('\nFAIL (' + errors.length + ')');
    errors.forEach(e => console.error('  - ' + e));
    process.exit(1);
  }
  const meta = JSON.parse(fs.readFileSync(path.join(DIR, 'data', 'meta.json'), 'utf8'));
  console.log('\nPASS (' + (REMOTE || 'local files') + ')'
    + '  status=' + JSON.stringify(status)
    + '  source=' + meta.source
    + '  grids=' + Object.entries(meta.grids)
        .map(([k, v]) => k + ' ' + v.nx + 'x' + v.ny).join(', ')
    + '  cmaps=' + Object.keys(meta.cmaps).length);
}, REMOTE ? 40000 : 2500);
})().catch(e => { console.error('FAIL: ' + e.message); process.exit(1); });
