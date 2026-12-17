let currentState = null;
let activeCh = 1;
let capturePollTimer = null;

const $ = (id) => document.getElementById(id);

function showAlert(msg, type = "warn") {
  const el = $("alertBanner");
  if (!msg) { el.classList.add("hidden"); return; }
  el.textContent = msg;
  el.className = "alert-banner " + type;
}

async function apiGet(url) { return (await fetch(url)).json(); }
async function apiPost(url, body = {}) {
  return (await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  })).json();
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-content").forEach((c) => c.classList.remove("active"));
    btn.classList.add("active");
    $(btn.dataset.tab).classList.add("active");
    if (currentState) { drawCalChart(currentState); drawLiveChart(currentState); drawHareChart(currentState); }
  });
});

function selectCalChannel(ch) {
  activeCh = ch;
  $("btnSelCh1").classList.toggle("active", ch === 1);
  $("btnSelCh2").classList.toggle("active", ch === 2);
  $("calChTitle").textContent = `Tube ${ch}`;
  $("tblChLabel").textContent = `Tube ${ch}`;
  if (currentState) { loadChannelSettingsToForm(currentState); updateUI(currentState); }
}
$("btnSelCh1").addEventListener("click", () => selectCalChannel(1));
$("btnSelCh2").addEventListener("click", () => selectCalChannel(2));

function loadChannelSettingsToForm(state) {
  const prof = state.profile[`ch${activeCh}`];
  $("inputTubeLen").value = prof.tube_length_cm;
  $("inputRMohm").value = prof.r_charge_mohm;
  $("selectModel").value = prof.model_type;
  $("emaSlider").value = state.profile.ema_alpha;
  $("emaVal").textContent = Number(state.profile.ema_alpha).toFixed(2);
}

document.querySelectorAll("#quickHeights .pill").forEach((pill) => {
  pill.addEventListener("click", () => { $("inputCalCm").value = pill.dataset.cm; });
});

async function refreshPorts() {
  try {
    const data = await apiGet("/api/ports");
    const sel = $("portSelect");
    const prev = sel.value || (currentState && currentState.port) || "COM7";
    sel.innerHTML = "";
    if (!data.ports || data.ports.length === 0) {
      const opt = document.createElement("option");
      opt.value = "COM7"; opt.textContent = "No port detected"; sel.appendChild(opt);
    } else {
      data.ports.forEach((p) => {
        const opt = document.createElement("option");
        opt.value = p.device; opt.textContent = `${p.device} — ${p.description}`; sel.appendChild(opt);
      });
    }
    if ([...sel.options].some((o) => o.value === prev)) sel.value = prev;
  } catch (e) { console.error(e); }
}

$("btnRefreshPorts").addEventListener("click", refreshPorts);

$("btnConnect").addEventListener("click", async () => {
  if (currentState && currentState.connected) {
    await apiPost("/api/serial/disconnect");
    showAlert("Disconnected from serial port.", "warn");
  } else {
    const port = $("portSelect").value;
    const res = await apiPost("/api/serial/connect", { port });
    showAlert(res.ok ? res.message : `Could not open ${port}: ${res.message}`, res.ok ? "success" : "error");
  }
  pollState();
});

$("btnUploadFw").addEventListener("click", async () => {
  const port = $("portSelect").value;
  const btn = $("btnUploadFw");
  btn.disabled = true; btn.textContent = "Uploading...";
  showAlert(`Compiling & uploading dual-tube firmware to ${port}...`, "warn");
  try {
    const res = await apiPost("/api/firmware/upload", { port });
    showAlert(res.message, res.ok ? "success" : "error");
  } catch (e) { showAlert("Upload failed: " + e.message, "error"); }
  finally { btn.disabled = false; btn.textContent = "Upload Firmware"; pollState(); }
});

$("btnSaveSettings").addEventListener("click", async () => {
  const payload = {
    ch: activeCh,
    tube_length_cm: parseFloat($("inputTubeLen").value) || 80,
    r_charge_mohm: parseFloat($("inputRMohm").value) || 0.22,
    model_type: $("selectModel").value,
  };
  await apiPost("/api/settings", payload);
  showAlert(`Updated Tube ${activeCh} settings.`, "success");
  pollState();
});

$("emaSlider").addEventListener("input", (e) => { $("emaVal").textContent = parseFloat(e.target.value).toFixed(2); });
$("emaSlider").addEventListener("change", async (e) => {
  await apiPost("/api/settings", { ch: activeCh, ema_alpha: parseFloat(e.target.value) });
});

$("btnTareBoth").addEventListener("click", async () => {
  const res = await apiPost("/api/cal/tare", { ch: "both", target_cm: 0.0 });
  showAlert(res.message, res.ok ? "success" : "error");
  pollState();
});

$("btnResetTare").addEventListener("click", async () => {
  await apiPost("/api/settings", { ch: 1, tare_offset_cm: 0.0 });
  await apiPost("/api/settings", { ch: 2, tare_offset_cm: 0.0 });
  showAlert("Tare offsets reset to 0.0 cm on both tubes.", "success");
  pollState();
});

$("btnToggleLog").addEventListener("click", async () => {
  if (currentState && currentState.recording) await apiPost("/api/log/stop");
  else await apiPost("/api/log/start");
  pollState();
});

$("btnCapturePoint").addEventListener("click", async () => {
  const cm = parseFloat($("inputCalCm").value);
  const n = parseInt($("inputCapCount").value, 10) || 15;
  const targetCh = activeCh;
  if (isNaN(cm)) { showAlert("Enter a valid height in cm.", "error"); return; }

  const start = await apiPost("/api/cal/capture/start", { ch: targetCh, n_samples: n });
  if (!start.ok) { showAlert(start.message, "error"); return; }

  $("btnCapturePoint").disabled = true;
  $("captureProgressWrap").classList.remove("hidden");
  $("captureProgressBar").style.width = "0%";
  $("captureProgressText").textContent = `Tube ${targetCh}: 0 / ${n} bursts...`;

  if (capturePollTimer) clearInterval(capturePollTimer);
  capturePollTimer = setInterval(async () => {
    const st = await apiGet("/api/cal/capture/status");
    const pct = Math.min(100, Math.round((st.count / st.target) * 100));
    $("captureProgressBar").style.width = pct + "%";
    $("captureProgressText").textContent = `Tube ${targetCh}: ${st.count} / ${st.target} bursts...`;

    if (st.done && st.summary) {
      clearInterval(capturePollTimer); capturePollTimer = null;
      await apiPost("/api/cal/point/add", {
        ch: targetCh, cm, ticks: st.summary.ticks, us: st.summary.us, pf: st.summary.pf, std_ticks: st.summary.std_ticks,
      });
      $("btnCapturePoint").disabled = false;
      $("captureProgressWrap").classList.add("hidden");
      showAlert(`Tube ${targetCh}: Captured ${cm.toFixed(1)} cm -> ${st.summary.ticks.toFixed(1)} ticks (${st.summary.us.toFixed(2)} us)`, "success");
      pollState();
    }
  }, 150);
});

$("btnAddManual").addEventListener("click", async () => {
  const cm = parseFloat($("manualCm").value), ticks = parseFloat($("manualTicks").value);
  if (isNaN(cm) || isNaN(ticks)) return;
  await apiPost("/api/cal/point/add", { ch: activeCh, cm, ticks });
  showAlert(`Tube ${activeCh}: Added ${cm} cm @ ${ticks} ticks`, "success");
  pollState();
});

$("btnClearCal").addEventListener("click", async () => {
  await apiPost("/api/cal/clear", { ch: activeCh });
  showAlert(`Cleared Tube ${activeCh} calibration points.`, "warn");
  pollState();
});

$("btnSyncArduino").addEventListener("click", async () => {
  const res = await apiPost("/api/cal/sync_arduino");
  showAlert(res.message, res.ok ? "success" : "error");
});

window.deleteCalPoint = async (idx) => { await apiPost("/api/cal/point/delete", { ch: activeCh, index: idx }); pollState(); };
window.sendSerialCmd = async (cmd) => {
  const res = await apiPost("/api/serial/command", { cmd });
  if (!res.ok) showAlert(res.message, "error");
  pollState();
};

$("btnSendSerial").addEventListener("click", () => {
  const cmd = $("serialInput").value.trim();
  if (cmd) { window.sendSerialCmd(cmd); $("serialInput").value = ""; }
});
$("serialInput").addEventListener("keydown", (e) => { if (e.key === "Enter") $("btnSendSerial").click(); });

function renderTubeRuler(maxLenCm, pts1, pts2) {
  const ruler = $("rulerGroup");
  ruler.innerHTML = "";
  const topY = 34, botY = 480, span = botY - topY;
  const step = maxLenCm <= 30 ? 5 : 10;

  for (let h = 0; h <= maxLenCm + 0.001; h += step / 2) {
    const y = botY - (h / maxLenCm) * span;
    const isMajor = Math.abs(h % step) < 0.01;
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", isMajor ? 42 : 50); line.setAttribute("x2", 58);
    line.setAttribute("y1", y.toFixed(1)); line.setAttribute("y2", y.toFixed(1));
    line.setAttribute("stroke", isMajor ? "#cbd5e1" : "#475569");
    line.setAttribute("stroke-width", isMajor ? "1.5" : "1");
    ruler.appendChild(line);

    if (isMajor) {
      const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
      txt.setAttribute("x", "36"); txt.setAttribute("y", (y + 3.5).toFixed(1));
      txt.setAttribute("text-anchor", "end"); txt.setAttribute("fill", "#94a3b8");
      txt.setAttribute("font-size", "10"); txt.textContent = `${Math.round(h)}`;
      ruler.appendChild(txt);
    }
  }

  const drawMarkers = (groupId, pts, x1, x2) => {
    const g = $(groupId);
    g.innerHTML = "";
    (pts || []).forEach((p) => {
      const y = botY - Math.max(0, Math.min(1, p.cm / maxLenCm)) * span;
      const tick = document.createElementNS("http://www.w3.org/2000/svg", "line");
      tick.setAttribute("x1", x1); tick.setAttribute("x2", x2);
      tick.setAttribute("y1", y.toFixed(1)); tick.setAttribute("y2", y.toFixed(1));
      tick.setAttribute("stroke", "#fbbf24"); tick.setAttribute("stroke-width", "1.8");
      g.appendChild(tick);
    });
  };
  drawMarkers("calMarkers1", pts1, 104, 116);
  drawMarkers("calMarkers2", pts2, 240, 252);
}

function updateTubeFill(idx, levelCm, tubeLenCm) {
  const topY = 34, botY = 480, span = botY - topY;
  const clamped = Math.max(0, Math.min(tubeLenCm, levelCm));
  const hPx = (clamped / tubeLenCm) * span;
  const y = botY - hPx;

  $(`waterRect${idx}`).setAttribute("y", y.toFixed(1));
  $(`waterRect${idx}`).setAttribute("height", hPx.toFixed(1));
  $(`meniscus${idx}`).setAttribute("y1", y.toFixed(1));
  $(`meniscus${idx}`).setAttribute("y2", y.toFixed(1));
  const xBase = idx === 1 ? 118 : 254;
  $(`pointer${idx}`).setAttribute("transform", `translate(${xBase}, ${y.toFixed(1)})`);
  $(`ptrText${idx}`).textContent = `${levelCm.toFixed(1)}`;
}

function drawCalChart(state) {
  const canvas = $("calCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const W = canvas.width, H = canvas.height;
  ctx.clearRect(0, 0, W, H);

  const chKey = `ch${activeCh}`;
  const prof = state.profile[chKey], fit = state.fits[chKey];
  const pts = (prof.points || []).slice().sort((a, b) => a.ticks - b.ticks);
  const pad = { l: 55, r: 20, t: 20, b: 36 };
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;

  ctx.strokeStyle = "#1e293b"; ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = pad.t + (ph * i) / 4;
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(pad.l + pw, y); ctx.stroke();
    const x = pad.l + (pw * i) / 4;
    ctx.beginPath(); ctx.moveTo(x, pad.t); ctx.lineTo(x, pad.t + ph); ctx.stroke();
  }

  if (pts.length === 0) {
    ctx.fillStyle = "#64748b"; ctx.font = "13px sans-serif"; ctx.textAlign = "center";
    ctx.fillText(`Capture points on Tube ${activeCh} to plot Height (cm) vs Ticks`, W / 2, H / 2);
    return;
  }

  const ticksArr = pts.map((p) => p.ticks);
  let minX = Math.min(...ticksArr), maxX = Math.max(...ticksArr);
  if (maxX - minX < 10) { minX -= 50; maxX += 50; }
  else { const m = (maxX - minX) * 0.08; minX -= m; maxX += m; }
  const maxY = Math.max(prof.tube_length_cm, ...pts.map((p) => p.cm)) * 1.05;

  const mapX = (x) => pad.l + ((x - minX) / (maxX - minX)) * pw;
  const mapY = (y) => pad.t + ph - (y / maxY) * ph;

  ctx.fillStyle = "#94a3b8"; ctx.font = "11px Consolas, monospace"; ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) ctx.fillText(((maxY * (4 - i)) / 4).toFixed(0) + "cm", pad.l - 6, pad.t + (ph * i) / 4 + 4);
  ctx.textAlign = "center";
  for (let i = 0; i <= 4; i++) ctx.fillText((minX + ((maxX - minX) * i) / 4).toFixed(0), pad.l + (pw * i) / 4, H - 10);

  if (fit && fit.valid) {
    ctx.strokeStyle = activeCh === 1 ? "#38bdf8" : "#34d399"; ctx.lineWidth = 2.2; ctx.beginPath();
    for (let i = 0; i <= 80; i++) {
      const tx = minX + ((maxX - minX) * i) / 80;
      let hy = 0;
      if (fit.model_type === "quadratic" && fit.coeffs.length === 3) {
        const [a, b, c] = fit.coeffs; hy = a * tx * tx + b * tx + c;
      } else if (fit.model_type === "piecewise") {
        if (tx <= pts[0].ticks) {
          const dx = pts[1].ticks - pts[0].ticks;
          hy = pts[0].cm + (dx ? ((tx - pts[0].ticks) * (pts[1].cm - pts[0].cm)) / dx : 0);
        } else if (tx >= pts[pts.length - 1].ticks) {
          const k = pts.length - 1, dx = pts[k].ticks - pts[k - 1].ticks;
          hy = pts[k].cm + (dx ? ((tx - pts[k].ticks) * (pts[k].cm - pts[k - 1].cm)) / dx : 0);
        } else {
          for (let j = 0; j < pts.length - 1; j++) {
            if (tx <= pts[j + 1].ticks) {
              const dx = pts[j + 1].ticks - pts[j].ticks;
              hy = pts[j].cm + (dx ? ((tx - pts[j].ticks) * (pts[j + 1].cm - pts[j].cm)) / dx : 0);
              break;
            }
          }
        }
      } else { hy = (tx - fit.zero_ticks) * fit.slope_cm_per_tick; }
      const px = mapX(tx), py = mapY(hy);
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }
    ctx.stroke();
  }

  pts.forEach((p) => {
    ctx.fillStyle = "#f59e0b";
    ctx.beginPath(); ctx.arc(mapX(p.ticks), mapY(p.cm), 5, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.5; ctx.stroke();
  });
}

function drawLiveChart(state) {
  const canvas = $("liveCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const W = canvas.width, H = canvas.height;
  ctx.clearRect(0, 0, W, H);

  const hist = state.history || [];
  const pad = { l: 52, r: 24, t: 20, b: 28 };
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;

  ctx.strokeStyle = "#1e293b"; ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = pad.t + (ph * i) / 4;
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(pad.l + pw, y); ctx.stroke();
  }

  if (hist.length < 2) {
    ctx.fillStyle = "#64748b"; ctx.font = "13px sans-serif"; ctx.textAlign = "center";
    ctx.fillText("Waiting for simultaneous dual-tube stream...", W / 2, H / 2);
    return;
  }

  const maxCm = Math.max(state.profile.ch1.tube_length_cm, state.profile.ch2.tube_length_cm, 80);

  const drawTrace = (key, color) => {
    ctx.strokeStyle = color; ctx.lineWidth = 2.2; ctx.beginPath();
    let started = false;
    hist.forEach((h, i) => {
      const ch = h[key];
      if (!ch || ch.status !== "OK") return;
      const x = pad.l + (i / (hist.length - 1)) * pw;
      const y = pad.t + ph - (Math.max(0, Math.min(maxCm, ch.smoothed_cm)) / maxCm) * ph;
      if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
    });
    ctx.stroke();
  };

  drawTrace("ch1", "#38bdf8");
  drawTrace("ch2", "#34d399");

  ctx.fillStyle = "#94a3b8"; ctx.font = "11px Consolas, monospace"; ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) ctx.fillText(((maxCm * (4 - i)) / 4).toFixed(0) + "cm", pad.l - 6, pad.t + (ph * i) / 4 + 4);
}

let initialFormSynced = false;

function updateUI(state) {
  currentState = state;
  if (!initialFormSynced) { loadChannelSettingsToForm(state); initialFormSynced = true; }

  const dot = $("statusDot"), badge = $("connBadge"), btnConn = $("btnConnect");
  if (state.connected) {
    dot.classList.add("online"); badge.classList.add("ok");
    badge.textContent = `Connected (${state.port})`; btnConn.textContent = "Disconnect";
  } else {
    dot.classList.remove("online"); badge.classList.remove("ok");
    badge.textContent = state.uploading ? "Uploading..." : "Disconnected"; btnConn.textContent = "Connect";
    if (state.last_error && !state.uploading) showAlert(`Serial (${state.port}): ${state.last_error}`, "error");
  }

  const latest = state.latest;
  const warnings = [];
  [1, 2].forEach((idx) => {
    const c = latest ? latest[`ch${idx}`] : null;
    const chip = $(`chip${idx}`);
    const tLen = state.profile[`ch${idx}`].tube_length_cm || 80;
    if (!c || c.status === "NO_DATA") {
      chip.className = "chip"; chip.textContent = `T${idx}: WAIT`;
    } else if (c.status !== "OK") {
      chip.className = "chip err"; chip.textContent = `T${idx}: ${c.status}`;
      $(`valCm${idx}`).textContent = "ERR";
      if (c.hint) warnings.push(`Tube ${idx}: ${c.hint}`);
    } else {
      chip.className = "chip ok"; chip.textContent = `T${idx}: OK (${c.n})`;
      $(`valCm${idx}`).textContent = c.smoothed_cm.toFixed(2);
      $(`valTicks${idx}`).textContent = c.ticks.toFixed(1);
      $(`valUs${idx}`).textContent = c.us.toFixed(2);
      $(`valPf${idx}`).textContent = c.pf.toFixed(1);
      updateTubeFill(idx, c.smoothed_cm, tLen);
    }
  });

  if (warnings.length > 0) showAlert(warnings.join(" | "), "error");
  else if (state.connected) showAlert("", "warn");

  if (latest && latest.diff_cm !== null && latest.diff_cm !== undefined) {
    $("valDiff").textContent = (latest.diff_cm >= 0 ? "+" : "") + latest.diff_cm.toFixed(2);
    $("valAbsDiff").textContent = Math.abs(latest.diff_cm).toFixed(2);
    $("valRatio").textContent = latest.ratio !== null ? latest.ratio.toFixed(4) : "--";
  } else {
    $("valDiff").textContent = "--"; $("valAbsDiff").textContent = "--"; $("valRatio").textContent = "--";
  }

  $("logCount").textContent = state.recorded_count || 0;
  $("btnToggleLog").textContent = state.recording ? "Stop CSV Log" : "Start CSV Log";

  const chKey = `ch${activeCh}`;
  const fit = state.fits[chKey], prof = state.profile[chKey];
  $("fitEq").textContent = fit.equation;
  $("fitR2").textContent = fit.r2 !== null ? fit.r2.toFixed(5) : "--";
  $("fitRmse").textContent = fit.rmse_cm !== null ? fit.rmse_cm.toFixed(3) : "--";
  $("fitSens").textContent = fit.sensitivity_ticks_per_cm !== null ? fit.sensitivity_ticks_per_cm.toFixed(2) : "--";
  $("fitPfCm").textContent = fit.sensitivity_pf_per_cm !== null ? fit.sensitivity_pf_per_cm.toFixed(3) : "--";

  const pts = fit.valid ? fit.points_eval : prof.points || [];
  const tbody = $("calTableBody");
  if (pts.length === 0) {
    tbody.innerHTML = `<tr><td colspan="8" class="empty-cell">No points captured yet for Tube ${activeCh}.</td></tr>`;
  } else {
    tbody.innerHTML = pts.map((p, i) => `<tr>
      <td>${i + 1}</td>
      <td>${Number(p.cm).toFixed(1)}</td>
      <td>${Number(p.ticks).toFixed(1)}</td>
      <td>${Number(p.us).toFixed(2)}</td>
      <td>${Number(p.pf).toFixed(2)}</td>
      <td>${p.pred_cm !== undefined ? p.pred_cm.toFixed(2) : "--"}</td>
      <td>${p.err_cm !== undefined ? (p.err_cm >= 0 ? "+" : "") + p.err_cm.toFixed(2) : "--"}</td>
      <td><button class="btn btn-danger btn-sm" onclick="deleteCalPoint(${i})">&times;</button></td>
    </tr>`).join("");
  }

  const maxLen = Math.max(state.profile.ch1.tube_length_cm, state.profile.ch2.tube_length_cm, 80);
  renderTubeRuler(maxLen, state.profile.ch1.points, state.profile.ch2.points);
  drawCalChart(state);
  drawLiveChart(state);
  updateHareUI(state);

  const consoleEl = $("serialConsole");
  const atBottom = consoleEl.scrollHeight - consoleEl.scrollTop <= consoleEl.clientHeight + 24;
  consoleEl.textContent = (state.serial_log || []).map((l) => l.text).join("\n");
  if (atBottom) consoleEl.scrollTop = consoleEl.scrollHeight;
}

function drawHareChart(state) {
  const canvas = $("hareCanvas");
  if (!canvas || !state.hare) return;
  const ctx = canvas.getContext("2d");
  const W = canvas.width, H = canvas.height;
  ctx.clearRect(0, 0, W, H);

  const trials = state.hare.trials || [];
  const pad = { l: 55, r: 20, t: 20, b: 36 };
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;

  ctx.strokeStyle = "#1e293b"; ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = pad.t + (ph * i) / 4;
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(pad.l + pw, y); ctx.stroke();
    const x = pad.l + (pw * i) / 4;
    ctx.beginPath(); ctx.moveTo(x, pad.t); ctx.lineTo(x, pad.t + ph); ctx.stroke();
  }

  if (trials.length === 0) {
    ctx.fillStyle = "#64748b"; ctx.font = "13px sans-serif"; ctx.textAlign = "center";
    ctx.fillText("Capture syringe steps or click Load Practical Demo to plot H_w vs H_l", W / 2, H / 2);
    return;
  }

  const maxX = Math.max(10, ...trials.map((t) => t.Hl)) * 1.08;
  const maxY = Math.max(10, ...trials.map((t) => t.Hw)) * 1.08;
  const mapX = (x) => pad.l + (x / maxX) * pw;
  const mapY = (y) => pad.t + ph - (y / maxY) * ph;

  ctx.fillStyle = "#94a3b8"; ctx.font = "11px Consolas, monospace"; ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) ctx.fillText(((maxY * (4 - i)) / 4).toFixed(0) + "cm", pad.l - 6, pad.t + (ph * i) / 4 + 4);
  ctx.textAlign = "center";
  for (let i = 0; i <= 4; i++) ctx.fillText(((maxX * i) / 4).toFixed(0) + "cm", pad.l + (pw * i) / 4, H - 10);

  const fit = state.hare.fit;
  if (fit && fit.valid) {
    ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 2.2; ctx.beginPath();
    ctx.moveTo(mapX(0), mapY(fit.intercept));
    ctx.lineTo(mapX(maxX), mapY(fit.slope * maxX + fit.intercept));
    ctx.stroke();
  }

  trials.forEach((t) => {
    ctx.fillStyle = "#f59e0b";
    ctx.beginPath(); ctx.arc(mapX(t.Hl), mapY(t.Hw), 4.5, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.2; ctx.stroke();
  });
}

let hareSynced = false;
function updateHareUI(state) {
  if (!state.hare) return;
  if (!hareSynced) {
    $("hareY0").value = state.hare.y0_cm;
    $("hareHb0").value = state.hare.hb0_cm;
    $("hareRhoW").value = state.hare.rho_w;
    hareSynced = true;
  }

  const fit = state.hare.fit || {};
  $("hareSlope").textContent = fit.valid ? fit.slope.toFixed(4) : "--";
  $("hareR2").textContent = fit.valid ? fit.r2.toFixed(5) : "--";
  $("hareRhoL").textContent = fit.valid ? fit.rho_l.toFixed(4) : "--";
  $("hareEq").textContent = fit.valid
    ? `H_w = ${fit.slope.toFixed(4)} * H_l + (${fit.intercept.toFixed(2)} cm)`
    : "Capture >= 2 syringe steps";

  const tbody = $("hareTableBody");
  const trials = state.hare.trials || [];
  if (trials.length === 0) {
    tbody.innerHTML = '<tr><td colspan="9" class="empty-cell">No trials recorded yet. Click Capture Syringe Step or Load Practical Demo.</td></tr>';
  } else {
    tbody.innerHTML = trials.map((t, i) => `<tr>
      <td>${t.trial}</td>
      <td>${Number(t.hw_t).toFixed(2)}</td>
      <td>${Number(t.hl_t).toFixed(2)}</td>
      <td>${Number(t.hw_b).toFixed(2)}</td>
      <td>${Number(t.hl_b).toFixed(2)}</td>
      <td>${Number(t.Hw).toFixed(2)}</td>
      <td>${Number(t.Hl).toFixed(2)}</td>
      <td>${t.rho_l !== null && t.rho_l !== undefined ? Number(t.rho_l).toFixed(4) : "--"}</td>
      <td><button class="btn btn-danger btn-sm" onclick="deleteHareTrial(${i})">&times;</button></td>
    </tr>`).join("");
  }
  drawHareChart(state);
}

window.deleteHareTrial = async (idx) => { await apiPost("/api/hare/delete", { index: idx }); pollState(); };

$("btnHareConfig").addEventListener("click", async () => {
  await apiPost("/api/hare/config", {
    y0_cm: parseFloat($("hareY0").value) || 8.0,
    hb0_cm: parseFloat($("hareHb0").value) || 6.5,
    rho_w: parseFloat($("hareRhoW").value) || 0.998,
  });
  showAlert("Updated Hare apparatus geometry & reference density.", "success");
  pollState();
});

$("btnHareRecord").addEventListener("click", async () => {
  const res = await apiPost("/api/hare/record", {
    hw_b: parseFloat($("hareHwb").value) || 6.5,
    hl_b: parseFloat($("hareHlb").value) || 6.5,
    note: $("hareNote").value.trim(),
  });
  $("hareNote").value = "";
  showAlert(res.message, res.ok ? "success" : "error");
  pollState();
});

$("btnHareDemo").addEventListener("click", async () => {
  const res = await apiPost("/api/hare/load_demo");
  hareSynced = false;
  showAlert(res.message, "success");
  pollState();
});

$("btnHareClear").addEventListener("click", async () => {
  await apiPost("/api/hare/clear");
  showAlert("Cleared Hare apparatus trials.", "warn");
  pollState();
});

async function pollState() { try { updateUI(await apiGet("/api/state")); } catch (e) { console.error(e); } }
refreshPorts();
pollState();
setInterval(pollState, 300);
