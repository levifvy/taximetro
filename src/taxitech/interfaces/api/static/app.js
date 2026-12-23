/* TaxiTech Solutions (TTX-247) — Offline Web Cockpit & Fleet Controller */

(() => {
  "use strict";

  const SESSION_TOKEN_KEY = "taxitech_token";
  const SESSION_USER_KEY = "taxitech_user";
  const POLL_INTERVAL_MS = 1500;
  const TICK_INTERVAL_MS = 250;

  const state = {
    token: null,
    user: null,
    activeView: "cabina",
    fare: {
      stopped_rate: 0.02,
      moving_rate: 0.05,
      currency: "EUR",
      speed_threshold_kmh: 20.0,
    },
    currentRide: null, // Último snapshot del servidor
    lastSyncPerf: 0,   // performance.now() del último snapshot
    lastSyncLabel: "",
    pollTimer: null,
    tickTimer: null,
    clockTimer: null,
    busyAction: false,
    healthOnline: true,
    storage: "sql",
  };

  // Referencias DOM
  const el = {
    loginOverlay: document.getElementById("login-overlay"),
    loginForm: document.getElementById("login-form"),
    loginUsername: document.getElementById("login-username"),
    loginPassword: document.getElementById("login-password"),
    loginError: document.getElementById("login-error"),
    loginSubmit: document.getElementById("login-submit"),

    appShell: document.getElementById("app-shell"),
    storageLabel: document.getElementById("system-storage-label"),
    healthDot: document.getElementById("health-dot"),
    healthText: document.getElementById("health-text"),
    userNameLabel: document.getElementById("user-name-label"),
    userRoleLabel: document.getElementById("user-role-label"),
    openPasswordBtn: document.getElementById("open-password-btn"),
    logoutBtn: document.getElementById("logout-btn"),

    tabCabina: document.getElementById("tab-cabina"),
    tabFlota: document.getElementById("tab-flota"),
    viewCabina: document.getElementById("view-cabina"),
    viewFlota: document.getElementById("view-flota"),

    meterPanel: document.getElementById("meter-panel"),
    statusPill: document.getElementById("status-pill"),
    statusPillText: document.getElementById("status-pill-text"),
    clockDisplay: document.getElementById("clock-display"),
    rideIdDisplay: document.getElementById("ride-id-display"),
    fareDisplay: document.getElementById("fare-display"),
    costStopped: document.getElementById("cost-stopped"),
    costMoving: document.getElementById("cost-moving"),
    speedThresholdLabel: document.getElementById("speed-threshold-label"),
    timeStopped: document.getElementById("time-stopped"),
    timeMoving: document.getElementById("time-moving"),
    timeTotal: document.getElementById("time-total"),
    rateStoppedHint: document.getElementById("rate-stopped-hint"),
    rateMovingHint: document.getElementById("rate-moving-hint"),
    driverActiveLabel: document.getElementById("driver-active-label"),
    currentRateDisplay: document.getElementById("current-rate-display"),
    syncStatusLabel: document.getElementById("sync-status-label"),

    btnStart: document.getElementById("btn-start"),
    btnStopped: document.getElementById("btn-stopped"),
    btnMoving: document.getElementById("btn-moving"),
    btnFinish: document.getElementById("btn-finish"),

    receiptCard: document.getElementById("receipt-card"),
    cabinaSideInfo: document.getElementById("cabina-side-info"),
    receiptRideId: document.getElementById("receipt-ride-id"),
    receiptTotal: document.getElementById("receipt-total"),
    receiptDriver: document.getElementById("receipt-driver"),
    receiptStart: document.getElementById("receipt-start"),
    receiptEnd: document.getElementById("receipt-end"),
    receiptStopped: document.getElementById("receipt-stopped"),
    receiptMoving: document.getElementById("receipt-moving"),
    receiptDuration: document.getElementById("receipt-duration"),
    receiptFare: document.getElementById("receipt-fare"),
    btnNewRide: document.getElementById("btn-new-ride"),

    miniRevenue: document.getElementById("mini-revenue"),
    miniRides: document.getElementById("mini-rides"),
    miniAvg: document.getElementById("mini-avg"),
    snapStopped: document.getElementById("snap-stopped"),
    snapMoving: document.getElementById("snap-moving"),
    snapThreshold: document.getElementById("snap-threshold"),

    kpiRevenue: document.getElementById("kpi-revenue"),
    kpiDateCaption: document.getElementById("kpi-date-caption"),
    kpiRides: document.getElementById("kpi-rides"),
    kpiAvg: document.getElementById("kpi-avg"),
    kpiTotalTime: document.getElementById("kpi-total-time"),
    kpiSplitTime: document.getElementById("kpi-split-time"),

    historyDate: document.getElementById("history-date"),
    btnDateToday: document.getElementById("btn-date-today"),
    btnRefreshHistory: document.getElementById("btn-refresh-history"),
    btnExportCsv: document.getElementById("btn-export-csv"),
    historyTbody: document.getElementById("history-tbody"),

    fareForm: document.getElementById("fare-form"),
    cfgStoppedRate: document.getElementById("cfg-stopped-rate"),
    cfgMovingRate: document.getElementById("cfg-moving-rate"),
    cfgCurrency: document.getElementById("cfg-currency"),
    cfgThreshold: document.getElementById("cfg-threshold"),
    btnResetEmt: document.getElementById("btn-reset-emt"),

    passwordModal: document.getElementById("password-modal"),
    closePasswordBtn: document.getElementById("close-password-btn"),
    cancelPasswordBtn: document.getElementById("cancel-password-btn"),
    passwordForm: document.getElementById("password-form"),
    passwordError: document.getElementById("password-error"),
    pwCurrent: document.getElementById("pw-current"),
    pwNew: document.getElementById("pw-new"),
    pwConfirm: document.getElementById("pw-confirm"),

    toastContainer: document.getElementById("toast-container"),
  };

  /* -------------------- Utilidades -------------------- */

  function currencySymbol(code) {
    const c = (code || "EUR").toUpperCase();
    return c === "EUR" ? "€" : c;
  }

  function formatMoney(value, currency = state.fare.currency) {
    const num = Number(value) || 0;
    return `${num.toFixed(2)} ${currencySymbol(currency)}`;
  }

  function formatRate(rate, currency = state.fare.currency) {
    const num = Number(rate) || 0;
    return `${num.toFixed(num < 0.01 ? 3 : 2)} ${currencySymbol(currency)}/s`;
  }

  function formatDuration(totalSeconds) {
    const sec = Math.max(0, Math.floor(Number(totalSeconds) || 0));
    const hrs = Math.floor(sec / 3600);
    const mins = Math.floor((sec % 3600) / 60);
    const rem = sec % 60;
    const pad = (n) => String(n).padStart(2, "0");
    return hrs > 0 ? `${pad(hrs)}:${pad(mins)}:${pad(rem)}` : `${pad(mins)}:${pad(rem)}`;
  }

  function formatIsoTime(isoStr) {
    if (!isoStr) return "--:--:--";
    const dt = new Date(isoStr);
    if (Number.isNaN(dt.getTime())) return isoStr;
    return dt.toLocaleTimeString("es-ES", { hour12: false });
  }

  function formatShortId(id) {
    if (!id) return "--";
    return id.length > 10 ? `#${id.slice(0, 8)}` : `#${id}`;
  }

  function todayIsoDate() {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, "0");
    const d = String(now.getDate()).padStart(2, "0");
    return `${y}-${m}-${d}`;
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function showToast(message, type = "info") {
    const node = document.createElement("div");
    node.className = `toast toast--${type}`;
    node.textContent = message;
    el.toastContainer.appendChild(node);
    window.setTimeout(() => {
      node.style.opacity = "0";
      node.style.transition = "opacity 0.2s ease";
      window.setTimeout(() => node.remove(), 220);
    }, 3200);
  }

  /* -------------------- Sesión y API -------------------- */

  function saveSession(token, user) {
    state.token = token;
    state.user = user;
    sessionStorage.setItem(SESSION_TOKEN_KEY, token);
    sessionStorage.setItem(SESSION_USER_KEY, JSON.stringify(user));
  }

  function clearSession() {
    state.token = null;
    state.user = null;
    state.currentRide = null;
    sessionStorage.removeItem(SESSION_TOKEN_KEY);
    sessionStorage.removeItem(SESSION_USER_KEY);
    stopLoops();
  }

  function loadSession() {
    const token = sessionStorage.getItem(SESSION_TOKEN_KEY);
    const rawUser = sessionStorage.getItem(SESSION_USER_KEY);
    if (!token || !rawUser) return false;
    try {
      state.token = token;
      state.user = JSON.parse(rawUser);
      return true;
    } catch {
      clearSession();
      return false;
    }
  }

  function setHealth(online, storageText = null) {
    state.healthOnline = online;
    el.healthDot.classList.toggle("is-offline", !online);
    el.healthText.textContent = online ? "En línea" : "Sin conexión";
    if (storageText) {
      state.storage = storageText;
      el.storageLabel.textContent = `TTX-247 · ${storageText.toUpperCase()}`;
    }
  }

  async function apiFetch(path, options = {}) {
    const headers = Object.assign({}, options.headers || {});
    if (options.body && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    if (state.token && !options.skipAuth) {
      headers["Authorization"] = `Bearer ${state.token}`;
    }

    let response;
    try {
      response = await fetch(path, {
        ...options,
        headers,
      });
      setHealth(true);
    } catch (err) {
      setHealth(false);
      throw new Error("No se puede conectar con el servidor TaxiTech.");
    }

    if (response.status === 401 && !options.skipAuth) {
      clearSession();
      showLogin("Sesión expirada o bloqueada. Inicie sesión de nuevo.");
      throw new Error("Sesión no autorizada.");
    }

    if (!response.ok) {
      let detail = `Error HTTP ${response.status}`;
      try {
        const errData = await response.json();
        if (errData && typeof errData.detail === "string") {
          detail = errData.detail;
        }
      } catch {
        // Ignorar si no es JSON
      }
      throw new Error(detail);
    }

    return response;
  }

  async function checkHealth() {
    try {
      const res = await apiFetch("/api/v1/health", { skipAuth: true });
      const data = await res.json();
      setHealth(true, data.storage || "sql");
      if (data.fare) {
        state.fare = data.fare;
        renderFareLabels();
      }
    } catch {
      setHealth(false);
    }
  }

  /* -------------------- Vistas y Login -------------------- */

  function showLogin(errorMessage = "") {
    el.appShell.classList.add("hidden");
    el.passwordModal.classList.add("hidden");
    el.loginOverlay.classList.remove("hidden");
    if (errorMessage) {
      el.loginError.textContent = errorMessage;
      el.loginError.classList.remove("hidden");
    } else {
      el.loginError.classList.add("hidden");
    }
    el.loginPassword.value = "";
    el.loginUsername.focus();
  }

  function showApp() {
    el.loginOverlay.classList.add("hidden");
    el.appShell.classList.remove("hidden");
    el.userNameLabel.textContent = state.user?.username || "taxista";
    el.userRoleLabel.textContent = state.user?.role || "DRIVER";
    el.driverActiveLabel.textContent = `Conductor: ${state.user?.username || "taxista"}`;
    if (!el.historyDate.value) {
      el.historyDate.value = todayIsoDate();
    }
    startLoops();
    refreshAll();
  }

  function switchView(view) {
    state.activeView = view;
    const isCabina = view === "cabina";
    el.tabCabina.classList.toggle("is-active", isCabina);
    el.tabFlota.classList.toggle("is-active", !isCabina);
    el.viewCabina.classList.toggle("hidden", !isCabina);
    el.viewFlota.classList.toggle("hidden", isCabina);
    if (!isCabina) {
      loadHistoryAndSummary();
      loadFareConfig();
    }
  }

  /* -------------------- Renderizado Cabina -------------------- */

  function renderFareLabels() {
    const f = state.fare;
    el.rateStoppedHint.textContent = formatRate(f.stopped_rate, f.currency);
    el.rateMovingHint.textContent = formatRate(f.moving_rate, f.currency);
    el.speedThresholdLabel.textContent = `${Number(f.speed_threshold_kmh).toFixed(0)} km/h`;
    el.snapStopped.textContent = formatRate(f.stopped_rate, f.currency);
    el.snapMoving.textContent = formatRate(f.moving_rate, f.currency);
    el.snapThreshold.textContent = `${Number(f.speed_threshold_kmh).toFixed(0)} km/h`;
  }

  function populateFareForm(fare) {
    el.cfgStoppedRate.value = Number(fare.stopped_rate);
    el.cfgMovingRate.value = Number(fare.moving_rate);
    el.cfgCurrency.value = fare.currency || "EUR";
    el.cfgThreshold.value = Number(fare.speed_threshold_kmh ?? 20);
  }

  function renderMeterFrame() {
    const ride = state.currentRide;
    if (!ride) {
      const sym = currencySymbol(state.fare.currency);
      el.meterPanel.dataset.status = "IDLE";
      el.statusPill.className = "status-pill status-pill--idle";
      el.statusPillText.textContent = "LIBRE";
      el.rideIdDisplay.textContent = "Sin carrera activa";
      el.fareDisplay.innerHTML = `0.00 <span class="fare-currency">${escapeHtml(sym)}</span>`;
      el.costStopped.textContent = formatMoney(0);
      el.costMoving.textContent = formatMoney(0);
      el.timeStopped.textContent = "00:00";
      el.timeMoving.textContent = "00:00";
      el.timeTotal.textContent = "00:00";
      el.currentRateDisplay.textContent = formatRate(0);
      el.rateStoppedHint.textContent = formatRate(state.fare.stopped_rate, state.fare.currency);
      el.rateMovingHint.textContent = formatRate(state.fare.moving_rate, state.fare.currency);
      el.speedThresholdLabel.textContent = `${Number(state.fare.speed_threshold_kmh).toFixed(0)} km/h`;
      el.driverActiveLabel.textContent = `Conductor: ${state.user?.username || "taxista"}`;
      updateButtons(null);
      return;
    }

    const extraSeconds = Math.max(0, (performance.now() - state.lastSyncPerf) / 1000);
    const isMoving = ride.status === "MOVING";
    const stoppedSec = (Number(ride.stopped_seconds) || 0) + (isMoving ? 0 : extraSeconds);
    const movingSec = (Number(ride.moving_seconds) || 0) + (isMoving ? extraSeconds : 0);
    const totalSec = stoppedSec + movingSec;

    const rideFare = ride.fare || state.fare;
    const sym = currencySymbol(rideFare.currency);
    const stoppedCost = stoppedSec * Number(rideFare.stopped_rate || 0);
    const movingCost = movingSec * Number(rideFare.moving_rate || 0);
    const totalCost = stoppedCost + movingCost;
    const activeRate = isMoving ? Number(rideFare.moving_rate) : Number(rideFare.stopped_rate);

    el.meterPanel.dataset.status = ride.status;
    el.rideIdDisplay.textContent = `Carrera ${formatShortId(ride.ride_id)}`;
    el.fareDisplay.innerHTML = `${totalCost.toFixed(2)} <span class="fare-currency">${escapeHtml(sym)}</span>`;
    el.costStopped.textContent = formatMoney(stoppedCost, rideFare.currency);
    el.costMoving.textContent = formatMoney(movingCost, rideFare.currency);
    el.speedThresholdLabel.textContent = `${Number(rideFare.speed_threshold_kmh ?? 20).toFixed(0)} km/h`;

    el.timeStopped.textContent = formatDuration(stoppedSec);
    el.timeMoving.textContent = formatDuration(movingSec);
    el.timeTotal.textContent = formatDuration(totalSec);
    el.rateStoppedHint.textContent = formatRate(rideFare.stopped_rate, rideFare.currency);
    el.rateMovingHint.textContent = formatRate(rideFare.moving_rate, rideFare.currency);
    el.currentRateDisplay.textContent = formatRate(activeRate, rideFare.currency);
    el.driverActiveLabel.textContent = `Conductor: ${ride.driver_username || state.user?.username || "taxista"}`;

    if (isMoving) {
      el.statusPill.className = "status-pill status-pill--moving";
      el.statusPillText.textContent = `EN MOVIMIENTO · ${formatRate(activeRate, rideFare.currency)}`;
    } else {
      el.statusPill.className = "status-pill status-pill--stopped";
      el.statusPillText.textContent = `PARADO · ${formatRate(activeRate, rideFare.currency)}`;
    }

    updateButtons(ride.status);
  }

  function updateButtons(status) {
    const active = status === "STOPPED" || status === "MOVING";
    el.btnStart.disabled = state.busyAction || active;
    el.btnStopped.disabled = state.busyAction || !active;
    el.btnMoving.disabled = state.busyAction || !active;
    el.btnFinish.disabled = state.busyAction || !active;

    el.btnStopped.classList.toggle("is-active", status === "STOPPED");
    el.btnMoving.classList.toggle("is-active", status === "MOVING");
  }

  function hideReceipt() {
    el.receiptCard.classList.add("hidden");
    el.cabinaSideInfo.classList.remove("hidden");
  }

  function showReceipt(ride) {
    const fare = ride.fare || state.fare;
    const stoppedCost = Number(ride.stopped_seconds || 0) * Number(fare.stopped_rate || 0);
    const movingCost = Number(ride.moving_seconds || 0) * Number(fare.moving_rate || 0);
    el.receiptRideId.textContent = formatShortId(ride.ride_id);
    el.receiptTotal.textContent = formatMoney(ride.total_cost, fare.currency);
    el.receiptDriver.textContent = ride.driver_username || "taxista";
    el.receiptStart.textContent = formatIsoTime(ride.start_time);
    el.receiptEnd.textContent = formatIsoTime(ride.end_time);
    el.receiptStopped.textContent = `${formatDuration(ride.stopped_seconds)} (${formatMoney(stoppedCost, fare.currency)})`;
    el.receiptMoving.textContent = `${formatDuration(ride.moving_seconds)} (${formatMoney(movingCost, fare.currency)})`;
    el.receiptDuration.textContent = formatDuration(ride.total_duration_seconds);
    el.receiptFare.textContent = `${formatRate(fare.stopped_rate, fare.currency)} / ${formatRate(fare.moving_rate, fare.currency)}`;

    el.cabinaSideInfo.classList.add("hidden");
    el.receiptCard.classList.remove("hidden");
  }

  /* -------------------- Sincronización con API -------------------- */

  async function syncCurrentRide() {
    if (!state.token) return;
    try {
      const res = await apiFetch("/api/v1/rides/current");
      const data = await res.json();
      state.lastSyncPerf = performance.now();
      state.currentRide = data.active ? data.ride : null;
      state.lastSyncLabel = new Date().toLocaleTimeString("es-ES", { hour12: false });
      el.syncStatusLabel.textContent = `Sync ${state.lastSyncLabel}`;
      renderMeterFrame();
    } catch {
      el.syncStatusLabel.textContent = "Reintentando sync...";
    }
  }

  async function loadFareConfig() {
    if (!state.token) return;
    try {
      const res = await apiFetch("/api/v1/config/fares");
      const fare = await res.json();
      state.fare = fare;
      renderFareLabels();
      populateFareForm(fare);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadHistoryAndSummary() {
    if (!state.token) return;
    const selectedDate = el.historyDate.value || todayIsoDate();
    try {
      const res = await apiFetch(
        `/api/v1/rides/history?target_date=${encodeURIComponent(selectedDate)}&limit=200&offset=0`
      );
      const data = await res.json();
      renderSummary(data.summary, selectedDate);
      renderHistoryTable(data.items || []);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadQuickSummary() {
    if (!state.token) return;
    try {
      const res = await apiFetch(`/api/v1/rides/summary?target_date=${encodeURIComponent(todayIsoDate())}`);
      const summary = await res.json();
      el.miniRevenue.textContent = formatMoney(summary.total_revenue);
      el.miniRides.textContent = String(summary.total_rides ?? 0);
      el.miniAvg.textContent = formatMoney(summary.average_fare);
    } catch {
      // Silencioso en resumen rápido
    }
  }

  function renderSummary(summary, selectedDate) {
    if (!summary) return;
    el.kpiRevenue.textContent = formatMoney(summary.total_revenue);
    el.kpiDateCaption.textContent = `Fecha: ${selectedDate}`;
    el.kpiRides.textContent = String(summary.total_rides ?? 0);
    el.kpiAvg.textContent = formatMoney(summary.average_fare);
    el.kpiTotalTime.textContent = formatDuration(summary.total_duration_seconds);
    el.kpiSplitTime.textContent = `M: ${formatDuration(summary.total_moving_seconds)} · P: ${formatDuration(summary.total_stopped_seconds)}`;

    if (selectedDate === todayIsoDate()) {
      el.miniRevenue.textContent = formatMoney(summary.total_revenue);
      el.miniRides.textContent = String(summary.total_rides ?? 0);
      el.miniAvg.textContent = formatMoney(summary.average_fare);
    }
  }

  function renderHistoryTable(items) {
    if (!items.length) {
      el.historyTbody.innerHTML =
        '<tr><td colspan="7" class="empty-cell">No hay carreras registradas para la fecha seleccionada.</td></tr>';
      return;
    }

    el.historyTbody.innerHTML = items
      .map((ride) => {
        const cur = ride.fare?.currency || state.fare.currency;
        return `
          <tr>
            <td class="mono">${escapeHtml(formatShortId(ride.ride_id))}</td>
            <td class="mono">${escapeHtml(formatIsoTime(ride.start_time))}</td>
            <td>${escapeHtml(ride.driver_username || "taxista")}</td>
            <td class="mono">${escapeHtml(formatDuration(ride.stopped_seconds))}</td>
            <td class="mono">${escapeHtml(formatDuration(ride.moving_seconds))}</td>
            <td class="mono">${escapeHtml(formatDuration(ride.total_duration_seconds))}</td>
            <td class="mono align-right amount-cell">${escapeHtml(formatMoney(ride.total_cost, cur))}</td>
          </tr>
        `;
      })
      .join("");
  }

  async function refreshAll() {
    await Promise.all([syncCurrentRide(), loadFareConfig(), loadQuickSummary()]);
    if (state.activeView === "flota") {
      await loadHistoryAndSummary();
    }
  }

  /* -------------------- Acciones del Taxímetro -------------------- */

  async function runMeterAction(fn) {
    if (state.busyAction) return;
    state.busyAction = true;
    updateButtons(state.currentRide?.status || null);
    try {
      await fn();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      state.busyAction = false;
      renderMeterFrame();
    }
  }

  function handleStartRide() {
    return runMeterAction(async () => {
      hideReceipt();
      const res = await apiFetch("/api/v1/rides/start", { method: "POST" });
      const preview = await res.json();
      state.currentRide = preview;
      state.lastSyncPerf = performance.now();
      showToast(`Carrera ${formatShortId(preview.ride_id)} iniciada (Parado).`, "success");
    });
  }

  function handleChangeStatus(targetStatus) {
    if (!state.currentRide || state.currentRide.status === targetStatus) return;
    return runMeterAction(async () => {
      const res = await apiFetch("/api/v1/rides/status", {
        method: "PUT",
        body: JSON.stringify({ status: targetStatus }),
      });
      const preview = await res.json();
      state.currentRide = preview;
      state.lastSyncPerf = performance.now();
      const label = targetStatus === "MOVING" ? "En movimiento" : "Parado / semáforo";
      showToast(`Estado cambiado a: ${label}.`, "info");
    });
  }

  function handleFinishRide() {
    return runMeterAction(async () => {
      const res = await apiFetch("/api/v1/rides/stop", { method: "POST" });
      const finished = await res.json();
      state.currentRide = null;
      state.lastSyncPerf = performance.now();
      showReceipt(finished);
      showToast(`Carrera cobrada: ${formatMoney(finished.total_cost, finished.fare?.currency)}.`, "success");
      loadQuickSummary();
      if (state.activeView === "flota") {
        loadHistoryAndSummary();
      }
    });
  }

  async function handleExportCsv() {
    const selectedDate = el.historyDate.value || "";
    const qs = selectedDate ? `?target_date=${encodeURIComponent(selectedDate)}` : "";
    try {
      const res = await apiFetch(`/api/v1/rides/history/export.csv${qs}`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `taxitech_rides_${selectedDate || "all"}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast("Archivo CSV descargado correctamente.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  /* -------------------- Bucles en Tiempo Real -------------------- */

  function updateClock() {
    el.clockDisplay.textContent = new Date().toLocaleTimeString("es-ES", { hour12: false });
  }

  function startLoops() {
    stopLoops();
    state.pollTimer = window.setInterval(syncCurrentRide, POLL_INTERVAL_MS);
    state.tickTimer = window.setInterval(() => {
      if (state.currentRide) renderMeterFrame();
    }, TICK_INTERVAL_MS);
  }

  function stopLoops() {
    if (state.pollTimer) {
      window.clearInterval(state.pollTimer);
      state.pollTimer = null;
    }
    if (state.tickTimer) {
      window.clearInterval(state.tickTimer);
      state.tickTimer = null;
    }
  }

  /* -------------------- Eventos DOM -------------------- */

  el.loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    el.loginError.classList.add("hidden");
    el.loginSubmit.disabled = true;

    const username = el.loginUsername.value.trim();
    const password = el.loginPassword.value;

    try {
      const res = await apiFetch("/api/v1/auth/login", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({ username, password }),
      });
      const data = await res.json();
      saveSession(data.access_token, {
        username: data.username,
        role: data.role,
        full_name: data.full_name,
      });
      showToast(`Bienvenido, ${data.full_name || data.username}.`, "success");
      showApp();
    } catch (err) {
      el.loginError.textContent = err.message || "Credenciales inválidas.";
      el.loginError.classList.remove("hidden");
    } finally {
      el.loginSubmit.disabled = false;
    }
  });

  el.logoutBtn.addEventListener("click", () => {
    clearSession();
    showLogin();
    showToast("Terminal bloqueada.", "info");
  });

  el.tabCabina.addEventListener("click", () => switchView("cabina"));
  el.tabFlota.addEventListener("click", () => switchView("flota"));

  el.btnStart.addEventListener("click", handleStartRide);
  el.btnStopped.addEventListener("click", () => handleChangeStatus("STOPPED"));
  el.btnMoving.addEventListener("click", () => handleChangeStatus("MOVING"));
  el.btnFinish.addEventListener("click", handleFinishRide);
  el.btnNewRide.addEventListener("click", () => {
    hideReceipt();
    handleStartRide();
  });

  el.historyDate.addEventListener("change", loadHistoryAndSummary);
  el.btnDateToday.addEventListener("click", () => {
    el.historyDate.value = todayIsoDate();
    loadHistoryAndSummary();
  });
  el.btnRefreshHistory.addEventListener("click", loadHistoryAndSummary);
  el.btnExportCsv.addEventListener("click", handleExportCsv);

  el.fareForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = {
      stopped_rate: Number(el.cfgStoppedRate.value),
      moving_rate: Number(el.cfgMovingRate.value),
      currency: el.cfgCurrency.value.trim().toUpperCase() || "EUR",
      speed_threshold_kmh: Number(el.cfgThreshold.value),
    };
    try {
      const res = await apiFetch("/api/v1/config/fares", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      const updated = await res.json();
      state.fare = updated;
      renderFareLabels();
      populateFareForm(updated);
      renderMeterFrame();
      showToast("Tarifas actualizadas para próximas carreras.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  el.btnResetEmt.addEventListener("click", () => {
    el.cfgStoppedRate.value = "0.02";
    el.cfgMovingRate.value = "0.05";
    el.cfgCurrency.value = "EUR";
    el.cfgThreshold.value = "20";
    showToast("Valores EMT Madrid cargados. Pulse 'Guardar Tarifas' para aplicar.", "info");
  });

  // Modal cambio de contraseña
  function openPasswordModal() {
    el.passwordError.classList.add("hidden");
    el.passwordForm.reset();
    el.passwordModal.classList.remove("hidden");
    el.pwCurrent.focus();
  }

  function closePasswordModal() {
    el.passwordModal.classList.add("hidden");
  }

  el.openPasswordBtn.addEventListener("click", openPasswordModal);
  el.closePasswordBtn.addEventListener("click", closePasswordModal);
  el.cancelPasswordBtn.addEventListener("click", closePasswordModal);

  el.passwordForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    el.passwordError.classList.add("hidden");

    const currentPassword = el.pwCurrent.value;
    const newPassword = el.pwNew.value;
    const confirmPassword = el.pwConfirm.value;

    if (newPassword !== confirmPassword) {
      el.passwordError.textContent = "La nueva contraseña y su confirmación no coinciden.";
      el.passwordError.classList.remove("hidden");
      return;
    }

    try {
      const res = await apiFetch("/api/v1/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      const data = await res.json();
      closePasswordModal();
      showToast(data.message || "Contraseña actualizada correctamente.", "success");
    } catch (err) {
      el.passwordError.textContent = err.message;
      el.passwordError.classList.remove("hidden");
    }
  });

  // Atajos de teclado en vista Cabina
  document.addEventListener("keydown", (event) => {
    if (!state.token || state.activeView !== "cabina") return;
    if (!el.passwordModal.classList.contains("hidden")) {
      if (event.key === "Escape") closePasswordModal();
      return;
    }
    const tag = event.target?.tagName?.toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") return;
    if (event.ctrlKey || event.metaKey || event.altKey) return;

    const key = event.key.toLowerCase();
    if (key === "i" && !el.btnStart.disabled) handleStartRide();
    else if (key === "p" && !el.btnStopped.disabled) handleChangeStatus("STOPPED");
    else if (key === "m" && !el.btnMoving.disabled) handleChangeStatus("MOVING");
    else if (key === "f" && !el.btnFinish.disabled) handleFinishRide();
  });

  /* -------------------- Inicialización -------------------- */

  updateClock();
  state.clockTimer = window.setInterval(updateClock, 1000);
  checkHealth();

  if (loadSession()) {
    showApp();
  } else {
    showLogin();
  }
})();
