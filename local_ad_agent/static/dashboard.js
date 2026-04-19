const setText = (id, value) => {
  const el = document.getElementById(id);
  if (el) el.textContent = value;
};

const toIsoInput = (date) => date.toISOString().slice(0, 19) + date.toISOString().slice(19);

const renderRows = (tableId, rows) => {
  const tbody = document.getElementById(tableId);
  if (!tbody) return;
  tbody.innerHTML = rows.join("");
};

async function getJson(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`${path} -> ${res.status}`);
  return await res.json();
}

async function postJson(path, payload) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await res.json();
  if (!res.ok) throw new Error(body.error || `HTTP ${res.status}`);
  return body;
}

function parseCsv(value) {
  return value
    .split(",")
    .map((v) => v.trim())
    .filter(Boolean);
}

async function refreshDashboard() {
  const [metrics, ads, devices] = await Promise.all([
    getJson("/metrics/summary"),
    getJson("/ads"),
    getJson("/devices"),
  ]);

  setText("devices-count", metrics.devices);
  setText("ads-count", metrics.ads);
  setText("impressions-count", metrics.impressions);

  renderRows(
    "devices-table",
    devices.devices.map(
      (d) => `<tr><td>${d.device_id}</td><td>${d.name}</td><td>${d.location}</td><td>${d.tags_csv || "-"}</td><td>${d.last_heartbeat_at || "-"}</td></tr>`
    )
  );

  renderRows(
    "ads-table",
    ads.ads.map(
      (a) => `<tr><td>${a.id}</td><td>${a.name}</td><td>${a.duration_sec}s</td><td>${a.target_tags_csv || "global"}</td><td>${a.start_at}<br/>${a.end_at}</td></tr>`
    )
  );

  renderRows(
    "impressions-table",
    metrics.impressions_by_ad.map(
      (r) => `<tr><td>${r.id}</td><td>${r.name}</td><td>${r.impressions}</td></tr>`
    )
  );
}

function attachForms() {
  const deviceForm = document.getElementById("device-form");
  const adForm = document.getElementById("ad-form");

  const now = new Date();
  const plus24 = new Date(now.getTime() + 24 * 60 * 60 * 1000);
  adForm.elements.start_at.value = now.toISOString();
  adForm.elements.end_at.value = plus24.toISOString();

  deviceForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const feedback = document.getElementById("device-feedback");
    try {
      const payload = {
        device_id: deviceForm.elements.device_id.value.trim(),
        name: deviceForm.elements.name.value.trim(),
        location: deviceForm.elements.location.value.trim(),
        tags: parseCsv(deviceForm.elements.tags.value),
      };
      await postJson("/devices/register", payload);
      feedback.textContent = "Device registered";
      await refreshDashboard();
    } catch (err) {
      feedback.textContent = `Error: ${err.message}`;
    }
  });

  adForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const feedback = document.getElementById("ad-feedback");
    try {
      const payload = {
        name: adForm.elements.name.value.trim(),
        media_url: adForm.elements.media_url.value.trim(),
        duration_sec: Number(adForm.elements.duration_sec.value),
        start_at: adForm.elements.start_at.value.trim(),
        end_at: adForm.elements.end_at.value.trim(),
        target_tags: parseCsv(adForm.elements.target_tags.value),
      };
      await postJson("/ads", payload);
      feedback.textContent = "Ad created";
      await refreshDashboard();
    } catch (err) {
      feedback.textContent = `Error: ${err.message}`;
    }
  });
}

(async function boot() {
  attachForms();
  await refreshDashboard();
  setInterval(refreshDashboard, 5000);
})();
