/*
 * app.js - TrackMapper web frontend
 *
 * renders the schweizmobil.ch tracks (GeoJSON) on a leaflet map and
 * drives the local TrackMapper service (server.py) via its REST API.
 *
 * the map behaviour mirrors the folium output of PrepareMap.py:
 * the same basemaps, random blue-violet track styling, name tooltips,
 * metadata popups, highlight on hover and zoom-on-click.
 */

'use strict';

const $ = (id) => document.getElementById(id);

// ------------------------------------------------------------------
// helpers
// ------------------------------------------------------------------

async function api(path, options) {
  const r = await fetch(path, options);
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`;
    try {
      const body = await r.json();
      if (body && body.detail) msg = body.detail;
    } catch (e) { /* not json */ }
    throw new Error(msg);
  }
  return r.json();
}

// the service stores dates as dd/mm/yyyy, <input type="date"> wants iso
function isoToDdMm(iso) {
  if (!iso) return '';
  const [y, m, d] = iso.split('-');
  return `${d}/${m}/${y}`;
}

function ddMmToIso(dmy) {
  if (!dmy) return '';
  const [d, m, y] = dmy.split('/');
  return `${y}-${m}-${d}`;
}

function setStatus(text) {
  $('status-line').textContent = text;
}

function showError(text) {
  const el = $('error-line');
  if (text) {
    el.textContent = text;
    el.hidden = false;
  } else {
    el.hidden = true;
  }
}

// ------------------------------------------------------------------
// map and base layers (same set as PrepareMap.py)
// ------------------------------------------------------------------

const swisstopoAttr =
  '&copy; <a href="https://www.swisstopo.admin.ch/">swisstopo</a>';

const baseLayers = {
  'Swisstopo Color': L.tileLayer(
    'https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.pixelkarte-farbe/default/current/3857/{z}/{x}/{y}.jpeg',
    { maxZoom: 19, maxNativeZoom: 18, attribution: swisstopoAttr }),

  'Swisstopo Gray': L.tileLayer(
    'https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.landeskarte-grau-10/default/current/3857/{z}/{x}/{y}.png',
    { maxZoom: 19, maxNativeZoom: 18, attribution: swisstopoAttr }),

  'Swisstopo Swissimage': L.tileLayer(
    'https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.swissimage/default/current/3857/{z}/{x}/{y}.jpeg',
    { maxZoom: 19, maxNativeZoom: 19, attribution: swisstopoAttr }),

  'OSM OpenTopo': L.tileLayer(
    'https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',
    { maxZoom: 19, maxNativeZoom: 17,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> '
                 + 'Contributors, &copy; <a href="http://viewfinderpanoramas.org">SRTM</a>, '
                 + '&copy; <a href="https://opentopomap.org">OpenTopoMap</a> '
                 + '(<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC-BY-SA</a>)' }),
};

const map = L.map('map', { zoomSnap: 0.5 });
baseLayers['Swisstopo Color'].addTo(map);
L.control.layers(baseLayers, {}, { collapsed: false }).addTo(map);
L.control.scale({ imperial: false }).addTo(map);

// initial view, same as folium's location/zoom_start in PrepareMap.py
map.setView([47.278106, 7.820381], 9);

// ------------------------------------------------------------------
// track layer (mirrors PrepareMap.py styling)
// ------------------------------------------------------------------

// random blue-violet color variations, like the folium style_function
function randomColor() {
  const hex = Math.floor(Math.random() * 256).toString(16).padStart(2, '0');
  return `#${hex}40ff`;
}

const trackStyle = () => ({
  weight: 5,
  color: randomColor(),
  opacity: 0.6,
});

const highlightStyle = () => ({
  weight: 8,
  color: '#ff0000',
  opacity: 1.0,
});

// popup field order, same as PrepareMap.py
const popupFields = ['Name', 'Track type', 'Duration', 'Length',
  'Total up', 'Total down', 'Min elevation', 'Max elevation',
  'User date', 'Track modified', 'URL'];

function popupHtml(props) {
  const rows = popupFields
    .filter((k) => props[k] !== undefined)
    .map((k) => {
      const v = props[k];
      const val = (k === 'URL')
        ? `<a href="${v}" target="_blank">open on schweizmobil.ch</a>`
        : v;
      return `<tr><th>${k}</th><td>${val}</td></tr>`;
    })
    .join('');
  return `<table class="track-popup">${rows}</table>`;
}

let trackLayer = null;

async function loadTracks(fitBounds = true) {
  const geojson = await api('/api/tracks.geojson');
  if (trackLayer) map.removeLayer(trackLayer);

  trackLayer = L.geoJSON(geojson, {
    style: trackStyle,
    onEachFeature: (feature, layer) => {
      layer.bindTooltip(feature.properties.Name || '');
      layer.bindPopup(popupHtml(feature.properties));
      layer.on('mouseover', () => layer.setStyle(highlightStyle()));
      layer.on('mouseout', () => layer.setStyle(trackStyle()));
    },
  });
  trackLayer.addTo(map);

  if (fitBounds && trackLayer.getBounds().isValid()) {
    map.fitBounds(trackLayer.getBounds());
  }
  setStatus(`loaded ${geojson.features.length} tracks`);
}

// ------------------------------------------------------------------
// filter form
// ------------------------------------------------------------------

const numericFields = ['MinDuration', 'MaxDuration', 'MinLength', 'MaxLength',
  'MinUp', 'MaxUp', 'MinLon', 'MaxLon', 'MinLat', 'MaxLat'];
const dateFields = ['MinMdate', 'MaxMdate', 'MinUdate', 'MaxUdate'];
const allFilterFields = ['hike', 'bike', ...numericFields,
  'Nincludes', 'Nexcludes', ...dateFields, 'id'];

function fillFilterForm(f) {
  for (const name of allFilterFields) {
    const el = $(name);
    if (!el) continue;
    if (el.type === 'checkbox') el.checked = !!f[name];
    else if (dateFields.includes(name)) el.value = ddMmToIso(f[name]);
    else el.value = f[name];
  }
}

function readFilterForm() {
  const f = {};
  for (const name of allFilterFields) {
    const el = $(name);
    if (el.type === 'checkbox') f[name] = el.checked;
    else if (dateFields.includes(name)) f[name] = isoToDdMm(el.value);
    else f[name] = el.value;
  }
  for (const name of numericFields) f[name] = parseFloat(f[name]) || 0;
  return f;
}

async function initFilterForm() {
  fillFilterForm(await api('/api/filter'));

  // submitting the form (e.g. by pressing Enter in a field) fetches
  // the tracks with the current filter values - the filter is sent
  // to the service as part of the fetch flow, no separate "apply"
  $('filter-form').addEventListener('submit', (ev) => {
    ev.preventDefault();
    applyFilterAndFetch();
  });

  // restore the default filter values in the form only -
  // the saved filter changes when the next fetch runs
  $('btn-reset').addEventListener('click', () => {
    fillFilterForm(DEFAULT_FILTER);
    setStatus('filter form reset (defaults used at next fetch)');
  });
}

const DEFAULT_FILTER = {
  hike: true, bike: true,
  MinDuration: 0, MaxDuration: 1000,
  MinLength: 0, MaxLength: 500,
  MinUp: 0, MaxUp: 5000,
  Nincludes: '', Nexcludes: '',
  MinLon: 5.7, MaxLon: 10.8,
  MinLat: 45.7, MaxLat: 48.0,
  MinMdate: '01/01/1970', MaxMdate: '01/01/2050',
  MinUdate: '01/01/1970', MaxUdate: '01/01/2050',
  id: '',
};

// ------------------------------------------------------------------
// fetch job: start, poll status, refresh map when done
// ------------------------------------------------------------------

let knownMtime = null;
let prevStage = null;

async function refreshLog() {
  try {
    const r = await api('/api/log');
    $('log').textContent = r.lines.join('\n');
    $('log').scrollTop = $('log').scrollHeight;
  } catch (e) { /* ignore */ }
}

function setButtonsDisabled(disabled) {
  $('btn-fetch').disabled = disabled;
}

async function pollStatus() {
  let st;
  try {
    st = await api('/api/status');
  } catch (e) {
    setStatus(`service unreachable: ${e.message}`);
    return;
  }

  if (st.running) {
    setStatus(`fetching (${st.stage}): ${st.message}`);
    $('progress-wrap').hidden = false;
    $('progress-bar').style.width = `${st.progress}%`;
    setButtonsDisabled(true);
    await refreshLog();
    prevStage = st.stage;
    return;
  }

  // job not running
  $('progress-wrap').hidden = true;
  setButtonsDisabled(false);

  // react to stage transitions only once
  if (st.stage !== prevStage) {
    if (st.stage === 'error' || st.last_error) {
      setStatus('fetch failed');
      showError(st.last_error || 'unknown error');
    } else if (st.stage === 'done') {
      showError('');
      setStatus('ready');
    } else if (st.stage === 'idle') {
      showError('');
    }
    prevStage = st.stage;
  }

  // reload the track layer when a new GeoJSON became available
  if (st.geojson_available && st.geojson_mtime !== knownMtime) {
    knownMtime = st.geojson_mtime;
    try {
      await loadTracks();
    } catch (e) {
      /* tracks not ready yet */
    }
  }
}

async function applyFilterAndFetch() {
  showError('');
  const opo = parseInt(document.querySelector('input[name="opo"]:checked').value, 10);
  try {
    // the current form values are sent with the fetch request,
    // so what you see in the form is exactly what gets applied
    await api('/api/filter', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(readFilterForm()),
    });
    await api('/api/fetch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ opo }),
    });
    setStatus('fetch started');
    pollStatus();
  } catch (e) {
    showError(`fetch error: ${e.message}`);
  }
}

$('btn-fetch').addEventListener('click', applyFilterAndFetch);

$('btn-log').addEventListener('click', () => {
  const el = $('log');
  el.hidden = !el.hidden;
  if (!el.hidden) refreshLog();
});

// ------------------------------------------------------------------
// settings panel
// ------------------------------------------------------------------

$('btn-settings').addEventListener('click', async () => {
  const panel = $('settings-panel');
  panel.hidden = !panel.hidden;
  if (!panel.hidden) {
    try {
      const s = await api('/api/settings');
      $('sm_username').value = s.sm_username || '';
      $('sm_password').value = '';    // password is write-only
      $('data_path').value = s.data_path || '';
      if (!s.has_credentials) {
        setStatus('no credentials configured - please set them below');
      }
    } catch (e) {
      showError(`settings error: ${e.message}`);
    }
  }
});

$('settings-form').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  showError('');
  try {
    await api('/api/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        sm_username: $('sm_username').value,
        sm_password: $('sm_password').value,   // empty = keep existing
        data_path: $('data_path').value,
      }),
    });
    setStatus('settings saved');
  } catch (e) {
    showError(`settings error: ${e.message}`);
  }
});

// ------------------------------------------------------------------
// startup
// ------------------------------------------------------------------

(async function init() {
  try {
    await initFilterForm();
    await pollStatus();
    setInterval(pollStatus, 2000);
  } catch (e) {
    setStatus('startup problem');
    showError(e.message);
  }
})();
