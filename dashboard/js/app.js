(function () {
  const state = {
    apiOnline: false,
    local: new window.AegisLocalSim(),
    missionId: null,
    waypoints: [],
    frames: [],
    alerts: [],
    socket: null,
    pollTimer: null,
    home: { lat: 12.0, lon: 122.0 },
  };

  const els = {
    scenario: document.getElementById("scenario-select"),
    missionName: document.getElementById("mission-name"),
    waypointList: document.getElementById("waypoint-list"),
    map: document.getElementById("map"),
    apiBase: document.getElementById("api-base"),
    alerts: document.getElementById("alert-feed"),
    triage: document.getElementById("triage-card"),
    prompt: document.getElementById("triage-prompt"),
  };

  function api(path) {
    return window.AEGIS.apiBase + path;
  }

  async function fetchJson(path, options) {
    const response = await fetch(api(path), options);
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(detail || response.statusText);
    }
    return response.json();
  }

  function setPill(id, text, kind) {
    const node = document.getElementById(id);
    node.textContent = text;
    node.className = "pill" + (kind ? " " + kind : "");
  }

  function setText(id, value) {
    document.getElementById(id).textContent = value;
  }

  function showError(message) {
    const banner = document.getElementById("error-banner");
    if (!message) {
      banner.classList.add("hidden");
      banner.textContent = "";
      return;
    }
    banner.textContent = message;
    banner.classList.remove("hidden");
  }

  function humanizeReason(reason) {
    const labels = {
      low_battery: "low battery",
      link_loss: "link loss",
      operator_rth: "operator return-to-home",
      operator_abort: "operator abort",
      critical_battery: "critical battery",
      mission_complete: "mission complete",
    };
    return labels[reason] || String(reason || "unknown").replaceAll("_", " ");
  }

  function humanizeAlertLabel(label) {
    return String(label || "").replace(
      /Failsafe active: ([a-z_]+)/,
      function (_, reason) {
        return "Failsafe active: " + humanizeReason(reason);
      }
    );
  }

  function renderWaypoints() {
    els.waypointList.innerHTML = "";
    state.waypoints.forEach((wp, index) => {
      const item = document.createElement("li");
      item.innerHTML = "<span>" + (index + 1) + ". " + (wp.name || "Waypoint") +
        " (" + wp.lat.toFixed(5) + ", " + wp.lon.toFixed(5) + ")</span>";
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "Remove";
      remove.addEventListener("click", function () {
        state.waypoints.splice(index, 1);
        renderWaypoints();
        drawMap();
      });
      item.appendChild(remove);
      els.waypointList.appendChild(item);
    });
  }

  function bounds() {
    const points = state.waypoints.concat([state.home]);
    const last = state.frames[state.frames.length - 1];
    if (last && last.vehicle) points.push(last.vehicle);
    let minLat = 11.9984, maxLat = 12.0022, minLon = 121.9980, maxLon = 122.0022;
    points.forEach((p) => {
      minLat = Math.min(minLat, p.lat);
      maxLat = Math.max(maxLat, p.lat);
      minLon = Math.min(minLon, p.lon);
      maxLon = Math.max(maxLon, p.lon);
    });
    const padLat = Math.max(0.00035, (maxLat - minLat) * 0.18);
    const padLon = Math.max(0.00035, (maxLon - minLon) * 0.18);
    return { minLat: minLat - padLat, maxLat: maxLat + padLat, minLon: minLon - padLon, maxLon: maxLon + padLon };
  }

  function project(lat, lon, box, width, height) {
    const x = ((lon - box.minLon) / (box.maxLon - box.minLon)) * width;
    const y = (1 - (lat - box.minLat) / (box.maxLat - box.minLat)) * height;
    return { x, y };
  }

  function unproject(x, y, box, width, height) {
    const lon = box.minLon + (x / width) * (box.maxLon - box.minLon);
    const lat = box.minLat + (1 - y / height) * (box.maxLat - box.minLat);
    return { lat, lon };
  }

  function drawMap() {
    const canvas = els.map;
    const ctx = canvas.getContext("2d");
    const width = canvas.width;
    const height = canvas.height;
    const box = bounds();
    ctx.clearRect(0, 0, width, height);
    ctx.fillStyle = "#10261b";
    ctx.fillRect(0, 0, width, height);

    ctx.strokeStyle = "rgba(125, 190, 106, 0.12)";
    ctx.lineWidth = 1;
    for (let i = 0; i < 12; i += 1) {
      ctx.beginPath();
      ctx.moveTo((width / 12) * i, 0);
      ctx.lineTo((width / 12) * i + 40, height);
      ctx.stroke();
    }
    ctx.fillStyle = "rgba(125, 190, 106, 0.08)";
    ctx.beginPath();
    ctx.ellipse(width * 0.52, height * 0.48, 250, 170, 0.3, 0, Math.PI * 2);
    ctx.fill();

    if (state.waypoints.length) {
      ctx.strokeStyle = "#e0b15a";
      ctx.lineWidth = 2;
      ctx.beginPath();
      state.waypoints.forEach((wp, index) => {
        const p = project(wp.lat, wp.lon, box, width, height);
        if (index === 0) ctx.moveTo(p.x, p.y);
        else ctx.lineTo(p.x, p.y);
      });
      ctx.stroke();
      state.waypoints.forEach((wp, index) => {
        const p = project(wp.lat, wp.lon, box, width, height);
        ctx.fillStyle = "#e0b15a";
        ctx.beginPath();
        ctx.arc(p.x, p.y, 6, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#f3efe2";
        ctx.font = "12px sans-serif";
        ctx.fillText(String(index + 1), p.x + 8, p.y - 8);
      });
    }

    const home = project(state.home.lat, state.home.lon, box, width, height);
    ctx.fillStyle = "#7dbe6a";
    ctx.fillRect(home.x - 7, home.y - 7, 14, 14);
    ctx.fillStyle = "#f3efe2";
    ctx.font = "12px sans-serif";
    ctx.fillText("HOME", home.x + 10, home.y + 4);

    if (state.frames.length > 1) {
      ctx.strokeStyle = "rgba(243, 239, 226, 0.55)";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      state.frames.forEach((frame, index) => {
        if (!frame.vehicle) return;
        const p = project(frame.vehicle.lat, frame.vehicle.lon, box, width, height);
        if (index === 0) ctx.moveTo(p.x, p.y);
        else ctx.lineTo(p.x, p.y);
      });
      ctx.stroke();
    }

    const last = state.frames[state.frames.length - 1];
    if (last && last.vehicle) {
      const p = project(last.vehicle.lat, last.vehicle.lon, box, width, height);
      ctx.fillStyle = last.failsafe && last.failsafe.active ? "#e07a5f" : "#f3efe2";
      ctx.beginPath();
      ctx.arc(p.x, p.y, 8, 0, Math.PI * 2);
      ctx.fill();
    }

    state.alerts.forEach((alert) => {
      if (alert.lat == null || alert.lon == null) return;
      const p = project(alert.lat, alert.lon, box, width, height);
      ctx.strokeStyle = alert.severity === "critical" ? "#e07a5f" : "#e0b15a";
      ctx.beginPath();
      ctx.arc(p.x, p.y, 12, 0, Math.PI * 2);
      ctx.stroke();
    });
  }

  function renderAlerts() {
    els.alerts.innerHTML = "";
    if (!state.alerts.length) {
      const empty = document.createElement("li");
      empty.textContent = "No alerts yet. Synthetic anomalies appear when a patrol crosses a labeled hotspot.";
      els.alerts.appendChild(empty);
      return;
    }
    state.alerts.forEach((alert) => {
      const item = document.createElement("li");
      item.className = "sev-" + (alert.severity || "warning");
      item.innerHTML = "<strong>" + (alert.severity || "info").toUpperCase() + "</strong> · " +
        humanizeAlertLabel(alert.label) + (alert.acknowledged ? " · acknowledged" : "");
      if (!alert.acknowledged && state.apiOnline && alert.alert_id && String(alert.alert_id).indexOf("local-") !== 0) {
        const ack = document.createElement("button");
        ack.type = "button";
        ack.textContent = "Ack";
        ack.style.marginLeft = "0.5rem";
        ack.addEventListener("click", async function () {
          await fetchJson("/api/alerts/" + alert.alert_id + "/ack", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ acknowledged: true }),
          });
          await refreshAlerts();
        });
        item.appendChild(ack);
      }
      els.alerts.appendChild(item);
    });
  }

  function applyFrame(frame) {
    state.frames.push(frame);
    if (state.frames.length > 400) state.frames.shift();
    const vehicle = frame.vehicle || {};
    const sensors = frame.sensors || {};
    const failsafe = frame.failsafe || {};
    setText("m-battery", vehicle.battery_pct != null ? vehicle.battery_pct.toFixed(1) + "%" : "—");
    const homeAlt = vehicle.home_alt_m != null ? vehicle.home_alt_m : 42;
    const agl = vehicle.alt_m != null ? Math.max(0, vehicle.alt_m - homeAlt) : null;
    setText("m-alt", agl != null ? agl.toFixed(1) + " m" : "—");
    setText("m-speed", vehicle.speed_mps != null ? vehicle.speed_mps.toFixed(1) + " m/s" : "—");
    setText("m-heading", vehicle.heading_deg != null ? vehicle.heading_deg.toFixed(0) + "°" : "—");
    setText("m-home", vehicle.distance_to_home_m != null ? vehicle.distance_to_home_m.toFixed(0) + " m" : "—");
    setText("m-link", vehicle.link_ok === false ? "Lost" : "OK");
    setText("m-pm25", sensors.air_pm25_ugm3 != null ? sensors.air_pm25_ugm3 + " µg/m³" : "—");
    setText("m-co2", sensors.air_co2_ppm != null ? sensors.air_co2_ppm + " ppm" : "—");
    setText("m-voc", sensors.air_voc_index != null ? String(sensors.air_voc_index) : "—");
    setText("m-temp", sensors.thermal_canopy_c != null ? sensors.thermal_canopy_c + " °C" : "—");
    setText("m-hot", sensors.thermal_hotspot_c != null ? sensors.thermal_hotspot_c + " °C" : "—");
    setText("m-ndvi", sensors.canopy_ndvi != null ? String(sensors.canopy_ndvi) : "—");
    document.getElementById("battery-bar").style.width = Math.max(0, Math.min(100, vehicle.battery_pct || 0)) + "%";
    setPill("mode-pill", (vehicle.mode || "idle").toUpperCase(), vehicle.mode === "rth" ? "warn" : "good");
    if (failsafe.active) {
      const reason = humanizeReason(failsafe.reason);
      setPill("failsafe-pill", "Failsafe: " + reason, "bad");
      if (vehicle.mode === "landed") {
        document.getElementById("failsafe-detail").textContent =
          "Craft landed after failsafe (" + reason + "). Link " +
          (failsafe.link_ok === false ? "lost" : "OK") + ".";
      } else {
        document.getElementById("failsafe-detail").textContent =
          "Return-to-home failsafe is active (" + reason + "). Link " +
          (failsafe.link_ok === false ? "lost" : "OK") + ".";
      }
    } else {
      setPill("failsafe-pill", "Failsafe clear", "good");
      document.getElementById("failsafe-detail").textContent = "No active failsafe.";
    }
    drawMap();
  }

  async function refreshAlerts() {
    if (!state.apiOnline) {
      renderAlerts();
      return;
    }
    if (!state.missionId) {
      state.alerts = [];
      renderAlerts();
      return;
    }
    const data = await fetchJson("/api/alerts?mission_id=" + encodeURIComponent(state.missionId));
    state.alerts = data.alerts || [];
    renderAlerts();
    drawMap();
  }

  function connectSocket() {
    if (state.socket) {
      state.socket.close();
      state.socket = null;
    }
    const wsUrl = window.AEGIS.apiBase.replace(/^http/, "ws") + "/ws/live";
    try {
      const socket = new WebSocket(wsUrl);
      state.socket = socket;
      socket.addEventListener("message", function (event) {
        const message = JSON.parse(event.data);
        if (message.type === "telemetry") {
          if (state.missionId && message.payload.mission_id === state.missionId) {
            applyFrame(message.payload);
          }
        }
        if (message.type === "alert") {
          if (state.missionId && message.payload.mission_id === state.missionId) {
            state.alerts.unshift(message.payload);
            renderAlerts();
            drawMap();
          }
        }
      });
      socket.addEventListener("close", function () {
        if (state.apiOnline) setPill("link-pill", "Socket closed", "warn");
      });
    } catch (err) {
      console.warn(err);
    }
  }

  async function probeApi() {
    try {
      await fetchJson("/api/health");
      state.apiOnline = true;
      setPill("link-pill", "API live", "good");
      connectSocket();
      const scenarioData = await fetchJson("/api/scenarios");
      fillScenarios(scenarioData.scenarios || []);
      await refreshAlerts();
    } catch (err) {
      state.apiOnline = false;
      setPill("link-pill", "Local synthetic fallback", "warn");
      fillScenarios(state.local.listScenarios());
    }
  }

  function fillScenarios(scenarios) {
    els.scenario.innerHTML = "";
    scenarios.forEach((item) => {
      const option = document.createElement("option");
      option.value = item.scenario_id;
      option.textContent = item.name;
      els.scenario.appendChild(option);
    });
  }

  async function loadScenario() {
    const scenarioId = els.scenario.value || "canopy-patrol";
    let scenario;
    if (state.apiOnline) {
      scenario = await fetchJson("/api/scenarios/" + scenarioId);
    } else {
      scenario = state.local.getScenario(scenarioId);
    }
    state.waypoints = (scenario.waypoints || []).map((wp) => Object.assign({}, wp));
    els.missionName.value = scenario.name || "Synthetic mission";
    renderWaypoints();
    drawMap();
  }

  async function startMission() {
    showError("");
    state.frames = [];
    state.alerts = [];
    renderAlerts();
    if (state.apiOnline) {
      if (state.missionId) {
        try {
          await fetchJson("/api/missions/" + state.missionId + "/abort", { method: "POST" });
        } catch (err) {
          /* Previous mission may already be complete. */
        }
      }
      setPill("mode-pill", "STARTING", "warn");
      const created = await fetchJson("/api/missions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: els.missionName.value || "Synthetic mission",
          scenario_id: els.scenario.value,
          vehicle_kind: "drone",
          waypoints: state.waypoints,
        }),
      });
      state.missionId = created.mission_id;
      state.alerts = [];
      renderAlerts();
      await fetchJson("/api/missions/" + state.missionId + "/start", { method: "POST" });
      await refreshAlerts();
    } else {
      state.missionId = "local-sim";
      state.local.reset(els.scenario.value, state.waypoints);
      state.alerts = [];
      state.local.start(function (frame, alerts) {
        applyFrame(frame);
        state.alerts = alerts;
        renderAlerts();
      });
    }
  }

  async function commandRth() {
    if (state.apiOnline && state.missionId) {
      await fetchJson("/api/missions/" + state.missionId + "/rth", { method: "POST" });
    } else {
      state.local.requestRth("operator_rth");
    }
  }

  async function abortMission() {
    if (state.apiOnline && state.missionId) {
      await fetchJson("/api/missions/" + state.missionId + "/abort", { method: "POST" });
    } else {
      state.local.requestRth("operator_abort");
      state.local.stop();
    }
  }

  async function runTriage() {
    let report;
    if (state.apiOnline) {
      report = await fetchJson("/api/triage", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mission_id: state.missionId, prompt: els.prompt.value || null }),
      });
    } else {
      report = state.local.offlineTriage();
    }
    els.triage.innerHTML =
      "<h3>" + String(report.recommendation || "").replaceAll("_", " ") + "</h3>" +
      "<p>" + report.summary + "</p>" +
      "<p class='hint'>Source: " + report.source + ". " + (report.notice || "") + "</p>";
  }

  els.map.addEventListener("click", function (event) {
    const rect = els.map.getBoundingClientRect();
    const scaleX = els.map.width / rect.width;
    const scaleY = els.map.height / rect.height;
    const x = (event.clientX - rect.left) * scaleX;
    const y = (event.clientY - rect.top) * scaleY;
    const point = unproject(x, y, bounds(), els.map.width, els.map.height);
    state.waypoints.push({
      lat: Number(point.lat.toFixed(6)),
      lon: Number(point.lon.toFixed(6)),
      alt_m: 58,
      name: "WP " + (state.waypoints.length + 1),
    });
    renderWaypoints();
    drawMap();
  });

  document.getElementById("btn-load").addEventListener("click", loadScenario);
  document.getElementById("btn-clear").addEventListener("click", function () {
    state.waypoints = [];
    renderWaypoints();
    drawMap();
  });
  document.getElementById("btn-start").addEventListener("click", function () {
    startMission().catch((err) => showError(err.message));
  });
  document.getElementById("btn-rth").addEventListener("click", function () {
    commandRth().catch((err) => showError(err.message));
  });
  document.getElementById("btn-abort").addEventListener("click", function () {
    abortMission().catch((err) => showError(err.message));
  });
  document.getElementById("btn-triage").addEventListener("click", function () {
    runTriage().catch((err) => showError(err.message));
  });
  document.getElementById("btn-refresh-alerts").addEventListener("click", function () {
    refreshAlerts().catch((err) => showError(err.message));
  });
  document.getElementById("btn-reconnect").addEventListener("click", function () {
    window.AEGIS.apiBase = els.apiBase.value.replace(/\/$/, "");
    window.localStorage.setItem("aegis.apiBase", window.AEGIS.apiBase);
    probeApi().then(loadScenario);
  });

  els.apiBase.value = window.AEGIS.apiBase;
  probeApi().then(loadScenario).then(drawMap);
})();
