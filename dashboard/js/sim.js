/* In-browser synthetic fallback used when the FastAPI backend is unreachable.
   All motion and sensor values are sample data. */
(function (global) {
  const HOME = { lat: 12.0, lon: 122.0, alt_m: 42.0 };
  const SCENARIOS = {
    "canopy-patrol": {
      scenario_id: "canopy-patrol",
      name: "Canopy patrol",
      vehicle_kind: "drone",
      start_battery_pct: 96,
      cruise_speed_mps: 8,
      rth_battery_pct: 25,
      inject_link_loss_tick: null,
      hotspots: [],
      waypoints: [
        { lat: 12.0, lon: 122.0, alt_m: 55, name: "Home pad" },
        { lat: 12.0012, lon: 122.0004, alt_m: 62, name: "North canopy" },
        { lat: 12.0011, lon: 122.0014, alt_m: 64, name: "East ridge" },
        { lat: 12.0001, lon: 122.0016, alt_m: 60, name: "South overlook" },
        { lat: 11.9992, lon: 122.0005, alt_m: 58, name: "West creek" },
        { lat: 12.0, lon: 122.0, alt_m: 50, name: "Return home" },
      ],
    },
    "thermal-hotspot": {
      scenario_id: "thermal-hotspot",
      name: "Thermal hotspot survey",
      vehicle_kind: "drone",
      start_battery_pct: 92,
      cruise_speed_mps: 7.5,
      rth_battery_pct: 25,
      hotspots: [{ kind: "thermal", lat: 12.00135, lon: 122.00155, radius_m: 90, label: "Synthetic canopy thermal ridge" }],
      waypoints: [
        { lat: 12.0, lon: 122.0, alt_m: 55, name: "Home pad" },
        { lat: 12.0007, lon: 122.0008, alt_m: 60, name: "Approach ridge" },
        { lat: 12.00135, lon: 122.00155, alt_m: 58, name: "Thermal ridge" },
        { lat: 12.0016, lon: 122.0009, alt_m: 62, name: "North hold" },
        { lat: 12.0, lon: 122.0, alt_m: 50, name: "Return home" },
      ],
    },
    "air-quality-plume": {
      scenario_id: "air-quality-plume",
      name: "Air quality plume",
      vehicle_kind: "rover",
      start_battery_pct: 88,
      cruise_speed_mps: 2.2,
      rth_battery_pct: 22,
      hotspots: [{ kind: "air", lat: 12.00085, lon: 121.99885, radius_m: 80, label: "Synthetic creek-side air plume" }],
      waypoints: [
        { lat: 12.0, lon: 122.0, alt_m: 42, name: "Home pad" },
        { lat: 12.0004, lon: 121.9994, alt_m: 42, name: "Creek trail" },
        { lat: 12.00085, lon: 121.99885, alt_m: 42, name: "Plume core" },
        { lat: 12.0002, lon: 121.9986, alt_m: 42, name: "Downstream" },
        { lat: 12.0, lon: 122.0, alt_m: 42, name: "Return home" },
      ],
    },
    "canopy-stress": {
      scenario_id: "canopy-stress",
      name: "Canopy stress pass",
      vehicle_kind: "drone",
      start_battery_pct: 90,
      cruise_speed_mps: 7,
      rth_battery_pct: 25,
      hotspots: [{ kind: "canopy", lat: 11.99915, lon: 122.0011, radius_m: 85, label: "Synthetic canopy gap / NDVI drop" }],
      waypoints: [
        { lat: 12.0, lon: 122.0, alt_m: 55, name: "Home pad" },
        { lat: 11.9996, lon: 122.0007, alt_m: 57, name: "South slope" },
        { lat: 11.99915, lon: 122.0011, alt_m: 54, name: "Canopy gap" },
        { lat: 11.9994, lon: 122.0017, alt_m: 56, name: "East recover" },
        { lat: 12.0, lon: 122.0, alt_m: 50, name: "Return home" },
      ],
    },
    "low-battery-rth": {
      scenario_id: "low-battery-rth",
      name: "Low battery return-to-home",
      vehicle_kind: "drone",
      start_battery_pct: 27.5,
      cruise_speed_mps: 8,
      rth_battery_pct: 25,
      hotspots: [],
      waypoints: [
        { lat: 12.0, lon: 122.0, alt_m: 55, name: "Home pad" },
        { lat: 12.0014, lon: 122.0002, alt_m: 62, name: "Far north" },
        { lat: 12.0018, lon: 122.0012, alt_m: 64, name: "Far northeast" },
        { lat: 12.0, lon: 122.0, alt_m: 50, name: "Return home" },
      ],
    },
    "link-loss-rth": {
      scenario_id: "link-loss-rth",
      name: "Link-loss return-to-home",
      vehicle_kind: "drone",
      start_battery_pct: 84,
      cruise_speed_mps: 8,
      rth_battery_pct: 25,
      inject_link_loss_tick: 8,
      hotspots: [],
      waypoints: [
        { lat: 12.0, lon: 122.0, alt_m: 55, name: "Home pad" },
        { lat: 12.0011, lon: 122.0009, alt_m: 60, name: "Mid loop" },
        { lat: 12.0004, lon: 122.0015, alt_m: 58, name: "East loop" },
        { lat: 12.0, lon: 122.0, alt_m: 50, name: "Return home" },
      ],
    },
  };

  function haversine(a, b, c, d) {
    const R = 6371000;
    const p1 = (a * Math.PI) / 180;
    const p2 = (c * Math.PI) / 180;
    const dp = ((c - a) * Math.PI) / 180;
    const dl = ((d - b) * Math.PI) / 180;
    const h = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
    return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
  }

  function bearing(lat1, lon1, lat2, lon2) {
    const p1 = (lat1 * Math.PI) / 180;
    const p2 = (lat2 * Math.PI) / 180;
    const dl = ((lon2 - lon1) * Math.PI) / 180;
    const y = Math.sin(dl) * Math.cos(p2);
    const x = Math.cos(p1) * Math.sin(p2) - Math.sin(p1) * Math.cos(p2) * Math.cos(dl);
    return ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360;
  }

  function dest(lat, lon, brg, dist) {
    const ang = dist / 6371000;
    const th = (brg * Math.PI) / 180;
    const p1 = (lat * Math.PI) / 180;
    const l1 = (lon * Math.PI) / 180;
    const p2 = Math.asin(Math.sin(p1) * Math.cos(ang) + Math.cos(p1) * Math.sin(ang) * Math.cos(th));
    const l2 = l1 + Math.atan2(Math.sin(th) * Math.sin(ang) * Math.cos(p1), Math.cos(ang) - Math.sin(p1) * Math.sin(p2));
    return { lat: (p2 * 180) / Math.PI, lon: ((((l2 * 180) / Math.PI) + 540) % 360) - 180 };
  }

  function influence(lat, lon, spot) {
    const d = haversine(lat, lon, spot.lat, spot.lon);
    if (d >= spot.radius_m) return 0;
    return 0.5 * (1 + Math.cos((Math.PI * d) / spot.radius_m));
  }

  function LocalSim() {
    this.timer = null;
    this.reset("canopy-patrol");
  }

  LocalSim.prototype.listScenarios = function () {
    return Object.keys(SCENARIOS).map((id) => ({
      scenario_id: id,
      name: SCENARIOS[id].name,
      vehicle_kind: SCENARIOS[id].vehicle_kind,
      waypoint_count: SCENARIOS[id].waypoints.length,
      synthetic: true,
    }));
  };

  LocalSim.prototype.getScenario = function (id) {
    const scenario = SCENARIOS[id] || SCENARIOS["canopy-patrol"];
    return JSON.parse(JSON.stringify(scenario));
  };

  LocalSim.prototype.reset = function (scenarioId, customWaypoints) {
    const scenario = this.getScenario(scenarioId);
    if (customWaypoints && customWaypoints.length) scenario.waypoints = customWaypoints;
    this.scenario = scenario;
    this.tick = 0;
    this.alerts = [];
    this.seen = {};
    const start = scenario.waypoints[0];
    this.vehicle = {
      vehicle_id: "AEGIS-LOCAL-01",
      kind: scenario.vehicle_kind,
      lat: start.lat,
      lon: start.lon,
      alt_m: scenario.vehicle_kind === "rover" ? HOME.alt_m : HOME.alt_m,
      heading_deg: 0,
      speed_mps: 0,
      battery_pct: scenario.start_battery_pct,
      mode: scenario.vehicle_kind === "drone" ? "takeoff" : "patrol",
      waypoint_index: scenario.waypoints.length > 1 ? 1 : 0,
      home_lat: HOME.lat,
      home_lon: HOME.lon,
      home_alt_m: HOME.alt_m,
      link_ok: true,
      failsafe_active: false,
      failsafe_reason: null,
      distance_to_home_m: 0,
      synthetic: true,
    };
    this.waypoints = scenario.waypoints;
  };

  LocalSim.prototype.requestRth = function (reason) {
    if (this.vehicle.mode === "landed") return;
    this.vehicle.mode = "rth";
    this.vehicle.failsafe_active = true;
    this.vehicle.failsafe_reason = reason || "operator_rth";
  };

  LocalSim.prototype.sampleSensors = function () {
    const v = this.vehicle;
    let pm25 = 11 + Math.random() * 0.6;
    let co2 = 418 + Math.random() * 2;
    let voc = 22 + Math.random();
    let canopyT = 27.4 + Math.random() * 0.2;
    let hotT = canopyT + 0.4;
    let ndvi = 0.74;
    let cover = 81;
    const anomalies = [];
    (this.scenario.hotspots || []).forEach((spot) => {
      const w = influence(v.lat, v.lon, spot);
      if (w <= 0.02) return;
      if (spot.kind === "air") {
        pm25 += 48 * w;
        co2 += 90 * w;
        voc += 40 * w;
      } else if (spot.kind === "thermal") {
        hotT += 18 * w;
        canopyT += 6 * w;
      } else if (spot.kind === "canopy") {
        ndvi -= 0.38 * w;
        cover -= 28 * w;
      }
      anomalies.push({
        kind: spot.kind,
        severity: w >= 0.65 ? "critical" : w >= 0.28 ? "warning" : "info",
        label: spot.label,
        lat: v.lat,
        lon: v.lon,
        synthetic: true,
      });
    });
    if (pm25 >= 35) anomalies.push({ kind: "air", severity: pm25 >= 55 ? "critical" : "warning", label: "Synthetic PM2.5 threshold exceeded", lat: v.lat, lon: v.lon, synthetic: true });
    if (hotT >= 38) anomalies.push({ kind: "thermal", severity: hotT >= 45 ? "critical" : "warning", label: "Synthetic thermal hotspot threshold exceeded", lat: v.lat, lon: v.lon, synthetic: true });
    if (ndvi <= 0.45) anomalies.push({ kind: "canopy", severity: ndvi <= 0.32 ? "critical" : "warning", label: "Synthetic canopy stress threshold exceeded", lat: v.lat, lon: v.lon, synthetic: true });
    return {
      air_pm25_ugm3: Number(pm25.toFixed(2)),
      air_co2_ppm: Number(co2.toFixed(1)),
      air_voc_index: Number(voc.toFixed(1)),
      thermal_canopy_c: Number(canopyT.toFixed(2)),
      thermal_hotspot_c: Number(hotT.toFixed(2)),
      canopy_ndvi: Number(Math.max(0.05, ndvi).toFixed(3)),
      canopy_cover_pct: Number(Math.max(5, cover).toFixed(1)),
      anomalies,
      synthetic: true,
      notice: "SYNTHETIC SAMPLE TELEMETRY — in-browser fallback",
    };
  };

  LocalSim.prototype.step = function () {
    const v = this.vehicle;
    const dt = 1;
    if (v.mode === "landed") return this.frame(this.sampleSensors());
    if (this.scenario.inject_link_loss_tick != null && this.tick === this.scenario.inject_link_loss_tick) {
      v.link_ok = false;
      this.requestRth("link_loss");
    }
    const drain = v.kind === "drone" ? (v.mode === "takeoff" ? 0.28 : 0.16) : 0.07;
    v.battery_pct = Math.max(0, v.battery_pct - drain);
    if (v.mode !== "rth" && v.mode !== "landing" && v.battery_pct <= this.scenario.rth_battery_pct) {
      this.requestRth("low_battery");
    }
    if (v.mode === "takeoff") {
      v.alt_m = Math.min(this.waypoints[0].alt_m, v.alt_m + 3);
      if (v.alt_m >= this.waypoints[0].alt_m - 0.05) v.mode = "patrol";
    } else if (v.mode === "landing") {
      v.alt_m = Math.max(v.home_alt_m, v.alt_m - 2.5);
      if (v.alt_m <= v.home_alt_m + 0.05) {
        v.mode = "landed";
        v.speed_mps = 0;
      }
    } else {
      const target = v.mode === "rth" ? { lat: v.home_lat, lon: v.home_lon, alt_m: v.kind === "drone" ? v.alt_m : v.home_alt_m } : this.waypoints[Math.min(v.waypoint_index, this.waypoints.length - 1)];
      const remaining = haversine(v.lat, v.lon, target.lat, target.lon);
      const speed = this.scenario.cruise_speed_mps * (v.mode === "rth" ? 0.85 : 1);
      const hdg = bearing(v.lat, v.lon, target.lat, target.lon);
      if (remaining <= speed * dt || remaining < 8) {
        v.lat = target.lat;
        v.lon = target.lon;
        if (v.mode === "rth") {
          v.mode = v.kind === "drone" ? "landing" : "landed";
        } else if (v.waypoint_index < this.waypoints.length - 1) {
          v.waypoint_index += 1;
        } else {
          v.mode = v.kind === "drone" ? "landing" : "landed";
        }
      } else {
        const next = dest(v.lat, v.lon, hdg, speed * dt);
        v.lat = next.lat;
        v.lon = next.lon;
      }
      v.heading_deg = hdg;
      v.speed_mps = speed;
      if (v.kind === "drone") v.alt_m += Math.max(-2, Math.min(2, target.alt_m - v.alt_m));
    }
    v.distance_to_home_m = Number(haversine(v.lat, v.lon, v.home_lat, v.home_lon).toFixed(2));
    v.battery_pct = Number(v.battery_pct.toFixed(2));
    const sensors = this.sampleSensors();
    sensors.anomalies.forEach((item) => {
      if (item.severity === "info") return;
      const key = item.kind + "|" + item.label;
      if (this.seen[key]) return;
      this.seen[key] = true;
      this.alerts.unshift({
        alert_id: "local-" + this.tick + "-" + item.kind,
        kind: item.kind,
        severity: item.severity,
        label: item.label,
        lat: item.lat,
        lon: item.lon,
        acknowledged: false,
        synthetic: true,
        created_at: new Date().toISOString(),
      });
    });
    if (v.failsafe_active) {
      const key = "failsafe|" + v.failsafe_reason;
      if (!this.seen[key]) {
        this.seen[key] = true;
        this.alerts.unshift({
          alert_id: "local-failsafe-" + this.tick,
          kind: "failsafe",
          severity: "critical",
          label: "Failsafe active: " + v.failsafe_reason,
          acknowledged: false,
          synthetic: true,
          created_at: new Date().toISOString(),
        });
      }
    }
    this.tick += 1;
    return this.frame(sensors);
  };

  LocalSim.prototype.frame = function (sensors) {
    return {
      frame_id: "local-" + this.tick,
      mission_id: "local-sim",
      tick: this.tick,
      timestamp_unix: Date.now() / 1000,
      vehicle: Object.assign({}, this.vehicle),
      sensors,
      failsafe: {
        active: this.vehicle.failsafe_active,
        reason: this.vehicle.failsafe_reason,
        link_ok: this.vehicle.link_ok,
        mode: this.vehicle.mode,
      },
      synthetic: true,
      notice: "SYNTHETIC SAMPLE TELEMETRY — in-browser fallback",
    };
  };

  LocalSim.prototype.start = function (onFrame) {
    this.stop();
    this.timer = setInterval(() => {
      const frame = this.step();
      onFrame(frame, this.alerts.slice());
      if (this.vehicle.mode === "landed") this.stop();
    }, 350);
  };

  LocalSim.prototype.stop = function () {
    if (this.timer) clearInterval(this.timer);
    this.timer = null;
  };

  LocalSim.prototype.offlineTriage = function () {
    const open = this.alerts.filter((a) => !a.acknowledged);
    const v = this.vehicle;
    let recommendation = "continue_patrol";
    let summary = "No open critical alerts. Continue the synthetic patrol.";
    if (v.failsafe_active) {
      recommendation = "hold_and_monitor_rth";
      summary = "Return-to-home is active (" + v.failsafe_reason + "). Monitor the recovery.";
    } else if (v.battery_pct <= 25) {
      recommendation = "return_to_home";
      summary = "Battery is at the failsafe threshold. Command return-to-home.";
    } else if (open.some((a) => a.severity === "critical" && a.kind === "thermal")) {
      recommendation = "dispatch_ground_team";
      summary = "Critical synthetic thermal alert. Dispatch a ground team.";
    } else if (open.length) {
      recommendation = "investigate_alert";
      summary = "Open warning: " + open[0].label;
    }
    return {
      source: "offline-fallback",
      recommendation,
      summary,
      actions: ["This report used the in-browser offline fallback."],
      synthetic: true,
      notice: "Deterministic offline triage over synthetic sample data.",
    };
  };

  global.AegisLocalSim = LocalSim;
})(window);
