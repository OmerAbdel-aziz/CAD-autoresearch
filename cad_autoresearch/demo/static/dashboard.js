// Three.js r180 (vendored locally, no CDN).
// API patterns from the official source files:
// https://github.com/mrdoob/three.js/blob/dev/examples/jsm/loaders/STLLoader.js  (STLLoader.load(url, onLoad, onProgress, onError))
// https://github.com/mrdoob/three.js/blob/dev/examples/jsm/controls/OrbitControls.js (new OrbitControls(camera, domElement), update(), reset())
import * as THREE from 'three';
import { STLLoader } from '/static/vendor/STLLoader.js';
import { OrbitControls } from '/static/vendor/OrbitControls.js';

const $ = (id) => document.getElementById(id);
const wrap = $('canvas-wrap');

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0a0a0a);
const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 1000);
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
wrap.prepend(renderer.domElement);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
scene.add(new THREE.AmbientLight(0xffffff, 1.4));
const key = new THREE.DirectionalLight(0xffffff, 2.2);
key.position.set(2, 3, 4);
scene.add(key);

let mesh = null;
let homePosition = null;
let homeTarget = null;
let loadedStl = null;

function resize() {
  const w = wrap.clientWidth || 640;
  const h = wrap.clientHeight || 420;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(wrap);
resize();

function animate() {
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}
animate();

function loadSTL(path, experiment) {
  if (!path || path === loadedStl) return;
  loadedStl = path;
  $('viewer-loading').style.display = 'grid';
  $('viewer-loading').textContent = 'Loading STL…';
  const name = path.split('/').pop();
  const loader = new STLLoader();
  loader.load(
    `/api/demo/files/${encodeURIComponent(experiment)}/${encodeURIComponent(name)}`,
    (geometry) => {
      geometry.computeBoundingBox();
      const box = geometry.boundingBox;
      const center = box.getCenter(new THREE.Vector3());
      geometry.translate(-center.x, -center.y, -center.z);
      const size = box.getSize(new THREE.Vector3());
      const radius = Math.max(size.x, size.y, size.z) || 1;
      if (mesh) {
        scene.remove(mesh);
        mesh.geometry.dispose();
        mesh.material.dispose();
      }
      mesh = new THREE.Mesh(
        geometry,
        new THREE.MeshStandardMaterial({ color: 0x4f8bff, roughness: 0.55, metalness: 0.1 })
      );
      scene.add(mesh);
      camera.position.set(radius * 1.8, radius * 1.4, radius * 2.2);
      controls.target.set(0, 0, 0);
      homePosition = camera.position.clone();
      homeTarget = controls.target.clone();
      controls.update();
      $('viewer-loading').style.display = 'none';
      $('viewer-id').textContent = experiment;
    },
    undefined,
    () => {
      $('viewer-loading').textContent = 'STL unavailable for this record';
    }
  );
}

function setText(id, value) {
  $(id).textContent = value ?? '—';
}

function renderState(state) {
  const card = state.card || {};
  setText('evidence-id', card.experiment_id ? `[${card.experiment_id}]` : '—');
  const verdict = $('evidence-verdict');
  verdict.textContent = card.decision || '—';
  verdict.className = card.decision === 'invalid' ? 'verdict invalid' : 'verdict';
  setText('evidence-status', card.status);
  setText('evidence-hash', card.geometry_hash
    ? `${card.geometry_hash.slice(0, 20)}…` : '—');
  const evaluator = card.evaluator || {};
  setText('evidence-evaluator', evaluator.name ? `${evaluator.name} v${evaluator.version || ''}` : '—');
  const metric = card.metric || {};
  setText('evidence-metric', metric.value === null || metric.value === undefined
    ? '—' : `${Number(metric.value).toFixed(4)} ${metric.unit || ''}`);
  const changes = Object.entries(card.parameter_changes || {});
  setText('evidence-change', changes.length
    ? `${changes[0][0]} ${Number(changes[0][1].from).toFixed(2)} → ${Number(changes[0][1].to).toFixed(2)}`
    : '—');
  $('evidence-lineage').innerHTML = (state.lineage || [])
    .map((part, i) => `<span class="${i % 2 ? 'dim' : ''}">${part}</span>`)
    .join('<span class="dim">→</span>');

  const trail = $('trail-events');
  trail.innerHTML = '';
  const events = state.events || [];
  if (!events.length) {
    trail.innerHTML = '<div class="event"><span class="id">—</span><span class="tag">—</span><span class="desc">No records yet</span></div>';
  } else {
    events.forEach((e) => {
      const row = document.createElement('div');
      row.className = 'event';
      row.innerHTML = `<span class="id">${e.experiment_id}</span><span class="tag ${e.decision === 'valid' ? 'ok' : 'bad'}">${e.decision || '—'}</span><span class="desc">${e.hypothesis || ''}</span>`;
      trail.appendChild(row);
    });
  }

  const approval = state.approval || {};
  $('approval-status').textContent = `Approval · ${approval.decision || 'pending'}`;
  const links = $('artifact-links');
  links.innerHTML = '';
  ['stl', 'step', 'preview_png', 'validation_json'].forEach((name) => {
    const artifact = (card.artifacts || {})[name];
    if (!artifact) return;
    const file = artifact.split('/').pop();
    const a = document.createElement('a');
    a.href = `/api/demo/files/${encodeURIComponent(card.experiment_id)}/${encodeURIComponent(file)}`;
    a.textContent = name;
    links.appendChild(a);
  });

  $('campaign-pill').textContent = `Campaign ${state.card?.campaign_id || 'C1'}`;
  loadSTL(state.viewer?.stl, card.experiment_id);
}

$('reset-view').addEventListener('click', () => {
  if (!homePosition || !homeTarget) return;
  camera.position.copy(homePosition);
  controls.target.copy(homeTarget);
  controls.update();
});
$('toggle-wire').addEventListener('click', () => {
  if (mesh) mesh.material.wireframe = !mesh.material.wireframe;
});

async function refresh() {
  try {
    const response = await fetch('/api/demo/state');
    renderState(await response.json());
  } catch (error) {
    setText('run-status', `State load failed: ${error.message}`);
  }
}

$('run').addEventListener('click', async () => {
  const button = $('run');
  button.disabled = true;
  try {
    await fetch('/api/demo/run', { method: 'POST' });
    let done = false;
    while (!done) {
      const status = await (await fetch('/api/demo/status')).json();
      setText('run-status', status.state);
      if (status.state === 'recorded' || status.state === 'failed') { done = true; break; }
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
    await refresh();
    setText('run-status', 'Recorded — viewer reloaded from the new STL');
  } catch (error) {
    setText('run-status', `Run failed: ${error.message}`);
  } finally {
    button.disabled = false;
  }
});

refresh();
