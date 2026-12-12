"use strict";

async function getJSON(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response.json();
}

function shortHash(hash) {
  if (!hash) return "-";
  return hash.replace("sha256:", "").slice(0, 12);
}

function clMax(record) {
  const stations = ((record.metrics || {}).stations) || {};
  for (const key of Object.keys(stations)) {
    const value = ((stations[key] || {}).summary || {}).cl_max;
    if (value !== null && value !== undefined) return value.toFixed(3);
  }
  return "-";
}

function changeText(record) {
  const changes = record.parameter_changes || {};
  const keys = Object.keys(changes);
  if (!keys.length) return "-";
  return keys.map((key) => `${key} → ${changes[key].to}`).join(", ");
}

function renderCampaigns(campaigns) {
  const target = document.getElementById("campaigns");
  if (!campaigns.length) {
    target.textContent = "No campaigns recorded yet.";
    return;
  }
  target.textContent = campaigns
    .map((c) => `${c.campaign_id} (${c.strategy}, ${(c.experiment_ids || []).length} planned)`)
    .join("  ·  ");
}

function fileURL(record, artifact) {
  return `/api/files/${encodeURIComponent(record.campaign_id)}/${encodeURIComponent(record.experiment_id)}/${artifact}`;
}

function hasArtifact(record, artifact) {
  return Boolean((record.artifacts || {})[artifact]);
}

function addLink(parent, label, href) {
  const link = document.createElement("a");
  link.href = href;
  link.textContent = label;
  parent.appendChild(link);
}

function renderExperiments(records) {
  const body = document.getElementById("experiments");
  body.innerHTML = "";
  if (!records.length) {
    const row = body.insertRow();
    const cell = row.insertCell();
    cell.colSpan = 9;
    cell.textContent = "No experiment records yet.";
    return;
  }
  for (const record of records) {
    const row = body.insertRow();
    row.insertCell().textContent = record.experiment_id;
    row.insertCell().textContent = record.status || "-";
    const decision = row.insertCell();
    decision.textContent = record.decision || "-";
    decision.className = record.decision || "";
    row.insertCell().textContent = (record.evaluator || {}).name || "-";
    row.insertCell().textContent = clMax(record);
    row.insertCell().textContent = shortHash(record.geometry_hash);
    row.insertCell().textContent = changeText(record);

    const preview = row.insertCell();
    if (hasArtifact(record, "preview_png")) {
      const link = document.createElement("a");
      link.href = fileURL(record, "preview_png");
      link.target = "_blank";
      const image = document.createElement("img");
      image.className = "thumb";
      image.alt = `CAD preview ${record.experiment_id}`;
      image.src = fileURL(record, "preview_png");
      image.onerror = () => { preview.textContent = "no preview"; };
      link.appendChild(image);
      preview.appendChild(link);
    } else {
      preview.textContent = "no preview";
    }

    const downloads = row.insertCell();
    downloads.className = "downloads";
    for (const [name, artifact] of [
      ["STEP", "step"], ["STL", "stl"], ["FCStd", "fcstd"],
      ["validation", "validation_json"],
    ]) {
      if (hasArtifact(record, artifact)) addLink(downloads, name, fileURL(record, artifact));
    }
    addLink(
      downloads, "record",
      `/api/experiments/${encodeURIComponent(record.campaign_id)}/${encodeURIComponent(record.experiment_id)}`
    );
  }
}

async function load() {
  try {
    const [campaigns, experiments] = await Promise.all([
      getJSON("/api/campaigns"),
      getJSON("/api/experiments"),
    ]);
    renderCampaigns(campaigns);
    renderExperiments(experiments);
  } catch (error) {
    document.getElementById("run-status").textContent = `Load failed: ${error.message}`;
  }
}

document.getElementById("run-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const campaignId = document.getElementById("campaign-id").value.trim() || "C1";
  const maxRaw = document.getElementById("max-experiments").value.trim();
  const payload = { force: document.getElementById("force").checked };
  if (maxRaw) payload.max_experiments = Number(maxRaw);
  const status = document.getElementById("run-status");
  status.textContent = `Starting campaign ${campaignId}…`;
  try {
    const response = await fetch(`/api/campaigns/${encodeURIComponent(campaignId)}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) throw new Error(`${response.status}`);
    status.textContent = `Campaign ${campaignId} started. Refreshing…`;
    setTimeout(load, 750);
  } catch (error) {
    status.textContent = `Run failed: ${error.message}`;
  }
});

document.getElementById("refresh").addEventListener("click", load);
load();
setInterval(load, 5000);
