/* TaxiTech Solutions (TTX-247) — Offline Web Cockpit, Fleet & TaxiTech Pay Controller */

(() => {
  "use strict";

  const SESSION_TOKEN_KEY = "taxitech_token";
  const SESSION_USER_KEY = "taxitech_user";
  const POLL_INTERVAL_MS = 1500;
  const TICK_INTERVAL_MS = 250;

  const CARD_PRESETS = {
    visa: { number: "4242 4242 4242 4242", holder: "ANA GARCIA LOPEZ", expiry: "12/28", cvc: "424" },
    mastercard: { number: "5555 5555 5555 4444", holder: "CARLOS RUIZ", expiry: "10/29", cvc: "555" },
    funds: { number: "4000 0000 0000 9995", holder: "PRUEBA SIN FONDOS", expiry: "11/28", cvc: "995" },
    declined: { number: "4000 0000 0000 0002", holder: "PRUEBA DENEGADA", expiry: "09/28", cvc: "002" },
  };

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
    currentRide: null,
    lastFinishedRide: null,
    historyItems: [],
    lastSyncPerf: 0,
    lastSyncLabel: "",
    pollTimer: null,
    tickTimer: null,
    clockTimer: null,
    busyAction: false,
    healthOnline: true,
    storage: "sql",

    // Estado del modal TaxiTech Pay
    payRide: null,
    payMethod: "CARD",
    payTip: 0.0,
    payProcessing: false,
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
    receiptPaymentBadge: document.getElementById("receipt-payment-badge"),
    receiptRideId: document.getElementById("receipt-ride-id"),
    receiptRefLabel: document.getElementById("receipt-ref-label"),
    receiptTotal: document.getElementById("receipt-total"),
    receiptDriver: document.getElementById("receipt-driver"),
    receiptStart: document.getElementById("receipt-start"),
    receiptEnd: document.getElementById("receipt-end"),
    receiptStopped: document.getElementById("receipt-stopped"),
    receiptMoving: document.getElementById("receipt-moving"),
    receiptDuration: document.getElementById("receipt-duration"),
    receiptFare: document.getElementById("receipt-fare"),
    receiptTipRow: document.getElementById("receipt-tip-row"),
    receiptTip: document.getElementById("receipt-tip"),
    btnOpenPayFromReceipt: document.getElementById("btn-open-pay-from-receipt"),
    btnOpenPayLabel: document.getElementById("btn-open-pay-label"),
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

    // Modal TaxiTech Pay
    paymentModal: document.getElementById("payment-modal"),
    closePaymentBtn: document.getElementById("close-payment-btn"),
    payRideId: document.getElementById("pay-ride-id"),
    payCheckoutView: document.getElementById("pay-checkout-view"),
    payVoucherView: document.getElementById("pay-voucher-view"),
    payBaseAmount: document.getElementById("pay-base-amount"),
    payTipSummary: document.getElementById("pay-tip-summary"),
    payTotalAmount: document.getElementById("pay-total-amount"),
    payTipCustom: document.getElementById("pay-tip-custom"),
    payErrorBanner: document.getElementById("pay-error-banner"),

    payFormCard: document.getElementById("pay-form-card"),
    virtualCard: document.getElementById("virtual-card"),
    vcardBrand: document.getElementById("vcard-brand"),
    vcardNumber: document.getElementById("vcard-number"),
    vcardHolder: document.getElementById("vcard-holder"),
    vcardExpiry: document.getElementById("vcard-expiry"),
    cardNumber: document.getElementById("card-number"),
    cardHolder: document.getElementById("card-holder"),
    cardExpiry: document.getElementById("card-expiry"),
    cardCvc: document.getElementById("card-cvc"),
    paySubmitCard: document.getElementById("pay-submit-card"),
    paySubmitCardLabel: document.getElementById("pay-submit-card-label"),

    payFormBizum: document.getElementById("pay-form-bizum"),
    bizumPhone: document.getElementById("bizum-phone"),
    paySubmitBizum: document.getElementById("pay-submit-bizum"),
    paySubmitBizumLabel: document.getElementById("pay-submit-bizum-label"),

    payFormCash: document.getElementById("pay-form-cash"),
    cashTendered: document.getElementById("cash-tendered"),
    cashChangeBox: document.getElementById("cash-change-box"),
    cashChangeValue: document.getElementById("cash-change-value"),
    paySubmitCash: document.getElementById("pay-submit-cash"),
    paySubmitCashLabel: document.getElementById("pay-submit-cash-label"),

    voucherSubtitle: document.getElementById("voucher-subtitle"),
    voucherTotal: document.getElementById("voucher-total"),
    voucherTxId: document.getElementById("voucher-tx-id"),
    voucherAuthCode: document.getElementById("voucher-auth-code"),
    voucherMethod: document.getElementById("voucher-method"),
    voucherBase: document.getElementById("voucher-base"),
    voucherTip: document.getElementById("voucher-tip"),
    voucherCashRow: document.getElementById("voucher-cash-row"),
    voucherCashDetail: document.getElementById("voucher-cash-detail"),
    voucherDate: document.getElementById("voucher-date"),
    voucherHistoryWrap: document.getElementById("voucher-history-wrap"),
    voucherHistoryList: document.getElementById("voucher-history-list"),
    voucherDoneBtn: document.getElementById("voucher-done-btn"),

    // Modal Cambio de Contraseña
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

  function roundMoney(value) {
    return Math.round((Number(value) || 0) * 100) / 100;
  }

  function formatMoney(value, currency = state.fare.currency) {
    return `${roundMoney(value).toFixed(2)} ${currencySymbol(currency)}`;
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

  function formatIsoDateTime(isoStr) {
    if (!isoStr) return "--";
    const dt = new Date(isoStr);
    if (Number.isNaN(dt.getTime())) return isoStr;
    return dt.toLocaleString("es-ES", { hour12: false });
  }

  function formatShortId(id) {
    if (!id) return "--";
    return id.length > 12 ? `#${id.slice(0, 10)}` : `#${id}`;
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

  function paymentBadgeHtml(ride) {
    const status = (ride.payment_status || "PENDING").toUpperCase();
    const method = (ride.payment_method || "").toUpperCase();
    if (status === "PAID") {
      const label = method === "CASH"
        ? "PAGADO · EFECTIVO"
        : method === "BIZUM"
          ? "PAGADO · BIZUM"
          : method === "CARD"
            ? "PAGADO · TARJETA"
            : "PAGADO";
      return `<span class="pay-badge pay-badge--paid">✓ ${escapeHtml(label)}</span>`;
    }
    if (status === "FAILED") {
      return '<span class="pay-badge pay-badge--failed">✕ RECHAZADO</span>';
    }
    return '<span class="pay-badge pay-badge--pending">• PENDIENTE</span>';
  }

  function detectCardBrand(digits) {
    if (digits.startsWith("4")) return "VISA";
    if (/^(5[1-5]|222[1-9]|22[3-9]\d|2[3-6]\d{2}|27[01]\d|2720)/.test(digits)) return "MASTERCARD";
    if (/^3[47]/.test(digits)) return "AMEX";
    if (/^(6011|65)/.test(digits)) return "DISCOVER";
    return digits.length > 0 ? "CARD" : "VISA";
  }

  function formatCardNumberDisplay(raw) {
    const digits = String(raw || "").replace(/\D/g, "").slice(0, 19);
    return digits.replace(/(.{4})/g, "$1 ").trim();
  }

  function formatExpiryInput(raw) {
    const digits = String(raw || "").replace(/\D/g, "").slice(0, 6);
    if (digits.length <= 2) return digits;
    return `${digits.slice(0, 2)}/${digits.slice(2, 6)}`;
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
      response = await fetch(path, { ...options, headers });
      setHealth(true);
    } catch {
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
      let payload = null;
      try {
        payload = await response.json();
        if (payload && typeof payload.detail === "string") {
          detail = payload.detail;
        }
      } catch {
        // Ignorar si no es JSON
      }
      const err = new Error(detail);
      err.status = response.status;
      err.payload = payload;
      throw err;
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
    el.paymentModal.classList.add("hidden");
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
    state.lastFinishedRide = ride;
    const fare = ride.fare || state.fare;
    const stoppedCost = Number(ride.stopped_seconds || 0) * Number(fare.stopped_rate || 0);
    const movingCost = Number(ride.moving_seconds || 0) * Number(fare.moving_rate || 0);
    const isPaid = (ride.payment_status || "").toUpperCase() === "PAID";
    const isFailed = (ride.payment_status || "").toUpperCase() === "FAILED";

    el.receiptRideId.textContent = formatShortId(ride.ride_id);
    el.receiptRefLabel.textContent = ride.payment_reference || "";
    el.receiptTotal.textContent = formatMoney(ride.total_cost, fare.currency);
    el.receiptDriver.textContent = ride.driver_username || "taxista";
    el.receiptStart.textContent = formatIsoTime(ride.start_time);
    el.receiptEnd.textContent = formatIsoTime(ride.end_time);
    el.receiptStopped.textContent = `${formatDuration(ride.stopped_seconds)} (${formatMoney(stoppedCost, fare.currency)})`;
    el.receiptMoving.textContent = `${formatDuration(ride.moving_seconds)} (${formatMoney(movingCost, fare.currency)})`;
    el.receiptDuration.textContent = formatDuration(ride.total_duration_seconds);
    el.receiptFare.textContent = `${formatRate(fare.stopped_rate, fare.currency)} / ${formatRate(fare.moving_rate, fare.currency)}`;

    if (Number(ride.tip_amount || 0) > 0) {
      el.receiptTipRow.classList.remove("hidden");
      el.receiptTip.textContent = formatMoney(ride.tip_amount, fare.currency);
    } else {
      el.receiptTipRow.classList.add("hidden");
    }

    if (isPaid) {
      const m = (ride.payment_method || "").toUpperCase();
      el.receiptPaymentBadge.className = "pay-badge pay-badge--paid";
      el.receiptPaymentBadge.textContent = `✓ PAGADO${m ? " · " + m : ""}`;
      el.btnOpenPayLabel.textContent = "Ver Ticket de Pago";
    } else if (isFailed) {
      el.receiptPaymentBadge.className = "pay-badge pay-badge--failed";
      el.receiptPaymentBadge.textContent = "✕ RECHAZADO";
      el.btnOpenPayLabel.textContent = "Reintentar Cobro TaxiTech Pay";
    } else {
      el.receiptPaymentBadge.className = "pay-badge pay-badge--pending";
      el.receiptPaymentBadge.textContent = "• PENDIENTE";
      el.btnOpenPayLabel.textContent = "Cobrar con Pasarela TaxiTech Pay";
    }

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
      state.historyItems = data.items || [];
      renderSummary(data.summary, selectedDate);
      renderHistoryTable(state.historyItems);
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
        '<tr class="empty-row"><td colspan="7" class="empty-cell">No hay carreras registradas para la fecha seleccionada.</td></tr>';
      return;
    }

    el.historyTbody.innerHTML = items
      .map((ride) => {
        const cur = ride.fare?.currency || state.fare.currency;
        const isPaid = (ride.payment_status || "").toUpperCase() === "PAID";
        const btnClass = isPaid ? "btn--ghost" : "btn--pay";
        const btnText = isPaid ? "Ver Ticket" : "Cobrar";
        const duration = `${formatDuration(ride.total_duration_seconds)} (P:${formatDuration(ride.stopped_seconds)} M:${formatDuration(ride.moving_seconds)})`;
        return `
          <tr>
            <td data-label="ID" class="mono">${escapeHtml(formatShortId(ride.ride_id))}</td>
            <td data-label="Inicio" class="mono">${escapeHtml(formatIsoTime(ride.start_time))}</td>
            <td data-label="Conductor">${escapeHtml(ride.driver_username || "taxista")}</td>
            <td data-label="Duración" class="mono cell-span">${escapeHtml(duration)}</td>
            <td data-label="Importe" class="mono align-right amount-cell">${escapeHtml(formatMoney(ride.total_cost, cur))}</td>
            <td data-label="Pago">${paymentBadgeHtml(ride)}</td>
            <td data-label="Acción" class="align-right cell-action">
              <button type="button" class="btn ${btnClass} btn--xs" data-pay-ride-id="${escapeHtml(ride.ride_id)}">
                ${btnText}
              </button>
            </td>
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
      showToast(`Carrera finalizada: ${formatMoney(finished.total_cost, finished.fare?.currency)}.`, "success");
      loadQuickSummary();
      if (state.activeView === "flota") {
        loadHistoryAndSummary();
      }
      // Ofrecer automáticamente la pasarela TaxiTech Pay al terminar la carrera
      openPaymentModal(finished);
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

  /* -------------------- Pasarela TaxiTech Pay (Sandbox TPV) -------------------- */

  function getPayCurrency() {
    return state.payRide?.fare?.currency || state.fare.currency || "EUR";
  }

  function getPayBaseAmount() {
    return roundMoney(state.payRide?.total_cost || 0);
  }

  function getPayTotalAmount() {
    return roundMoney(getPayBaseAmount() + (Number(state.payTip) || 0));
  }

  function updatePayTotalsUI() {
    const cur = getPayCurrency();
    const base = getPayBaseAmount();
    const tip = roundMoney(state.payTip);
    const total = roundMoney(base + tip);

    el.payBaseAmount.textContent = formatMoney(base, cur);
    el.payTipSummary.textContent = formatMoney(tip, cur);
    el.payTotalAmount.textContent = formatMoney(total, cur);
    el.paySubmitCardLabel.textContent = `Pagar ${formatMoney(total, cur)}`;
    el.paySubmitBizumLabel.textContent = `Solicitar Bizum · ${formatMoney(total, cur)}`;
    el.paySubmitCashLabel.textContent = `Confirmar Efectivo · ${formatMoney(total, cur)}`;
    updateCashChangeUI();
  }

  function updateCashChangeUI() {
    const cur = getPayCurrency();
    const total = getPayTotalAmount();
    const raw = el.cashTendered.value;
    if (raw === "") {
      el.cashChangeBox.classList.remove("is-short");
      el.cashChangeValue.textContent = formatMoney(0, cur);
      return;
    }
    const tendered = roundMoney(raw);
    const diff = roundMoney(tendered - total);
    if (diff < 0) {
      el.cashChangeBox.classList.add("is-short");
      el.cashChangeValue.textContent = `Falta ${formatMoney(Math.abs(diff), cur)}`;
    } else {
      el.cashChangeBox.classList.remove("is-short");
      el.cashChangeValue.textContent = formatMoney(diff, cur);
    }
  }

  function updateVirtualCardUI() {
    const digits = el.cardNumber.value.replace(/\D/g, "");
    const brand = detectCardBrand(digits);
    el.virtualCard.dataset.brand = brand;
    el.vcardBrand.textContent = brand;

    if (!digits) {
      el.vcardNumber.textContent = "•••• •••• •••• ••••";
    } else {
      el.vcardNumber.textContent = formatCardNumberDisplay(digits);
    }

    const holder = el.cardHolder.value.trim();
    el.vcardHolder.textContent = holder ? holder.toUpperCase() : "TITULAR TAXITECH";

    const expiry = el.cardExpiry.value.trim();
    el.vcardExpiry.textContent = expiry || "MM/AA";
  }

  function setPayMethod(method) {
    state.payMethod = method;
    document.querySelectorAll(".pay-method-tab").forEach((tab) => {
      const active = tab.dataset.method === method;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    el.payFormCard.classList.toggle("hidden", method !== "CARD");
    el.payFormBizum.classList.toggle("hidden", method !== "BIZUM");
    el.payFormCash.classList.toggle("hidden", method !== "CASH");
    el.payErrorBanner.classList.add("hidden");

    if (method === "CASH" && el.cashTendered.value === "") {
      el.cashTendered.value = getPayTotalAmount().toFixed(2);
      updateCashChangeUI();
    }
  }

  function setPayBusy(busy) {
    state.payProcessing = busy;
    [el.paySubmitCard, el.paySubmitBizum, el.paySubmitCash].forEach((btn) => {
      btn.disabled = busy;
      const spinner = btn.querySelector(".btn-spinner");
      if (spinner) spinner.classList.toggle("hidden", !busy);
    });
  }

  function showPayError(message) {
    el.payErrorBanner.textContent = message;
    el.payErrorBanner.classList.remove("hidden");
  }

  function renderVoucher(ride, tx, allTxs = []) {
    const cur = tx?.currency || ride?.fare?.currency || state.fare.currency;
    el.payCheckoutView.classList.add("hidden");
    el.payVoucherView.classList.remove("hidden");

    el.voucherTotal.textContent = formatMoney(tx ? tx.total_charged : ride.total_cost, cur);
    el.voucherTxId.textContent = tx?.transaction_id || ride.payment_reference || "--";
    el.voucherAuthCode.textContent = tx?.authorization_code || "SANDBOX-OK";
    el.voucherBase.textContent = formatMoney(tx ? tx.ride_amount : ride.total_cost, cur);
    el.voucherTip.textContent = formatMoney(tx ? tx.tip_amount : ride.tip_amount || 0, cur);
    el.voucherDate.textContent = formatIsoDateTime(tx?.processed_at || ride.paid_at);

    let methodText = tx?.method || ride.payment_method || "CARD";
    if (methodText === "CARD") {
      const brand = tx?.card_brand || "TARJETA";
      const last4 = tx?.card_last4 ? ` •••• ${tx.card_last4}` : "";
      methodText = `${brand}${last4}`;
    } else if (methodText === "BIZUM") {
      methodText = tx?.bizum_phone_masked ? `BIZUM ${tx.bizum_phone_masked}` : "BIZUM";
    } else if (methodText === "CASH") {
      methodText = "EFECTIVO";
    }
    el.voucherMethod.textContent = methodText;

    if (tx?.method === "CASH" && tx.amount_tendered !== null && tx.amount_tendered !== undefined) {
      el.voucherCashRow.classList.remove("hidden");
      el.voucherCashDetail.textContent = `${formatMoney(tx.amount_tendered, cur)} / Cambio ${formatMoney(tx.change_due || 0, cur)}`;
    } else {
      el.voucherCashRow.classList.add("hidden");
    }

    el.voucherSubtitle.textContent = tx?.is_sandbox === false
      ? "Pago confirmado."
      : "Operación confirmada en pasarela TPV sandbox.";

    if (allTxs.length > 1) {
      el.voucherHistoryWrap.classList.remove("hidden");
      el.voucherHistoryList.innerHTML = allTxs
        .map((item) => {
          const ok = item.status === "PAID";
          const statusTag = ok ? "✓ PAID" : `✕ ${escapeHtml(item.failure_code || "FAILED")}`;
          const cls = ok ? "color: #6ee7b7;" : "color: #fca5a5;";
          return `
            <li>
              <span class="mono">${escapeHtml(item.transaction_id)} · ${escapeHtml(item.method)}</span>
              <span class="mono" style="${cls}">${statusTag}</span>
            </li>
          `;
        })
        .join("");
    } else {
      el.voucherHistoryWrap.classList.add("hidden");
    }
  }

  async function openPaymentModal(ride) {
    state.payRide = ride;
    state.payTip = 0;
    el.payRideId.textContent = formatShortId(ride.ride_id);
    el.payErrorBanner.classList.add("hidden");
    el.payTipCustom.value = "";
    document.querySelectorAll(".tip-chips .chip-btn").forEach((b) => {
      b.classList.toggle("is-active", b.dataset.tip === "0");
    });

    // Valores por defecto cómodos para probar
    if (!el.cardNumber.value) {
      el.cardNumber.value = CARD_PRESETS.visa.number;
      el.cardHolder.value = CARD_PRESETS.visa.holder;
      el.cardExpiry.value = CARD_PRESETS.visa.expiry;
      el.cardCvc.value = CARD_PRESETS.visa.cvc;
    }
    if (!el.bizumPhone.value) {
      el.bizumPhone.value = "612345678";
    }
    el.cashTendered.value = "";
    updateVirtualCardUI();
    updatePayTotalsUI();
    setPayMethod("CARD");

    const isPaid = (ride.payment_status || "").toUpperCase() === "PAID";
    el.paymentModal.classList.remove("hidden");

    if (isPaid) {
      el.payCheckoutView.classList.add("hidden");
      el.payVoucherView.classList.remove("hidden");
      renderVoucher(ride, null, []);
      try {
        const res = await apiFetch(`/api/v1/rides/${encodeURIComponent(ride.ride_id)}/payments`);
        const data = await res.json();
        const items = data.items || [];
        const approved = items.find((item) => item.status === "PAID") || items[0] || null;
        renderVoucher(ride, approved, items);
      } catch (err) {
        showToast(err.message, "error");
      }
    } else {
      el.payVoucherView.classList.add("hidden");
      el.payCheckoutView.classList.remove("hidden");
    }
  }

  function closePaymentModal() {
    el.paymentModal.classList.add("hidden");
  }

  async function submitPayment(payload) {
    if (!state.payRide || state.payProcessing) return;
    el.payErrorBanner.classList.add("hidden");
    setPayBusy(true);

    try {
      const res = await apiFetch(`/api/v1/rides/${encodeURIComponent(state.payRide.ride_id)}/pay`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      const updatedRide = data.ride;
      const tx = data.transaction;

      state.payRide = updatedRide;
      if (state.lastFinishedRide && state.lastFinishedRide.ride_id === updatedRide.ride_id) {
        showReceipt(updatedRide);
      }
      renderVoucher(updatedRide, tx, [tx]);
      showToast(`Cobro aprobado: ${formatMoney(tx.total_charged, tx.currency)} (${tx.method}).`, "success");
      loadQuickSummary();
      if (state.activeView === "flota" || state.historyItems.length > 0) {
        loadHistoryAndSummary();
      }
    } catch (err) {
      if (err.status === 402) {
        const code = err.payload?.code ? ` [${err.payload.code}]` : "";
        showPayError(`Pago rechazado${code}: ${err.message}`);
        if (state.lastFinishedRide && state.lastFinishedRide.ride_id === state.payRide.ride_id) {
          state.lastFinishedRide.payment_status = "FAILED";
          showReceipt(state.lastFinishedRide);
        }
        if (state.activeView === "flota") {
          loadHistoryAndSummary();
        }
      } else {
        showPayError(err.message || "Error al procesar el pago.");
      }
    } finally {
      setPayBusy(false);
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
  el.btnOpenPayFromReceipt.addEventListener("click", () => {
    if (state.lastFinishedRide) openPaymentModal(state.lastFinishedRide);
  });

  el.historyDate.addEventListener("change", loadHistoryAndSummary);
  el.btnDateToday.addEventListener("click", () => {
    el.historyDate.value = todayIsoDate();
    loadHistoryAndSummary();
  });
  el.btnRefreshHistory.addEventListener("click", loadHistoryAndSummary);
  el.btnExportCsv.addEventListener("click", handleExportCsv);

  // Delegación para botón Cobrar / Ver Ticket en historial de Flota
  el.historyTbody.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-pay-ride-id]");
    if (!btn) return;
    const rideId = btn.dataset.payRideId;
    const ride = state.historyItems.find((item) => item.ride_id === rideId);
    if (ride) openPaymentModal(ride);
  });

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

  // Eventos modal TaxiTech Pay
  el.closePaymentBtn.addEventListener("click", closePaymentModal);
  el.voucherDoneBtn.addEventListener("click", closePaymentModal);

  document.querySelectorAll(".pay-method-tab").forEach((tab) => {
    tab.addEventListener("click", () => setPayMethod(tab.dataset.method));
  });

  document.querySelectorAll(".tip-chips .chip-btn").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(".tip-chips .chip-btn").forEach((b) => b.classList.remove("is-active"));
      chip.classList.add("is-active");
      el.payTipCustom.value = "";
      state.payTip = Number(chip.dataset.tip) || 0;
      updatePayTotalsUI();
    });
  });

  el.payTipCustom.addEventListener("input", () => {
    document.querySelectorAll(".tip-chips .chip-btn").forEach((b) => b.classList.remove("is-active"));
    const val = Number(el.payTipCustom.value);
    state.payTip = Number.isFinite(val) && val >= 0 ? val : 0;
    updatePayTotalsUI();
  });

  // Chips tarjetas de prueba
  document.querySelectorAll("[data-preset-card]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = CARD_PRESETS[btn.dataset.presetCard];
      if (!preset) return;
      el.cardNumber.value = preset.number;
      el.cardHolder.value = preset.holder;
      el.cardExpiry.value = preset.expiry;
      el.cardCvc.value = preset.cvc;
      el.payErrorBanner.classList.add("hidden");
      updateVirtualCardUI();
    });
  });

  el.cardNumber.addEventListener("input", () => {
    el.cardNumber.value = formatCardNumberDisplay(el.cardNumber.value);
    updateVirtualCardUI();
  });
  el.cardHolder.addEventListener("input", updateVirtualCardUI);
  el.cardExpiry.addEventListener("input", () => {
    el.cardExpiry.value = formatExpiryInput(el.cardExpiry.value);
    updateVirtualCardUI();
  });

  // Chips Bizum
  document.querySelectorAll("[data-preset-bizum]").forEach((btn) => {
    btn.addEventListener("click", () => {
      el.bizumPhone.value = btn.dataset.presetBizum;
      el.payErrorBanner.classList.add("hidden");
    });
  });

  // Chips Efectivo
  document.querySelectorAll("[data-cash-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = btn.dataset.cashPreset;
      el.cashTendered.value = preset === "exact"
        ? getPayTotalAmount().toFixed(2)
        : Number(preset).toFixed(2);
      el.payErrorBanner.classList.add("hidden");
      updateCashChangeUI();
    });
  });
  el.cashTendered.addEventListener("input", updateCashChangeUI);

  el.payFormCard.addEventListener("submit", (event) => {
    event.preventDefault();
    submitPayment({
      method: "CARD",
      tip_amount: roundMoney(state.payTip),
      card_number: el.cardNumber.value.replace(/\s+/g, ""),
      card_holder: el.cardHolder.value.trim(),
      card_expiry: el.cardExpiry.value.trim(),
      card_cvc: el.cardCvc.value.trim(),
    });
  });

  el.payFormBizum.addEventListener("submit", (event) => {
    event.preventDefault();
    submitPayment({
      method: "BIZUM",
      tip_amount: roundMoney(state.payTip),
      bizum_phone: el.bizumPhone.value.trim(),
    });
  });

  el.payFormCash.addEventListener("submit", (event) => {
    event.preventDefault();
    const raw = el.cashTendered.value;
    submitPayment({
      method: "CASH",
      tip_amount: roundMoney(state.payTip),
      amount_tendered: raw === "" ? null : Number(raw),
    });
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

  // Atajos de teclado en vista Cabina y cierre de modales con Escape
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (!el.paymentModal.classList.contains("hidden")) {
        closePaymentModal();
        return;
      }
      if (!el.passwordModal.classList.contains("hidden")) {
        closePasswordModal();
        return;
      }
    }
    if (!state.token || state.activeView !== "cabina") return;
    if (!el.paymentModal.classList.contains("hidden")) return;
    if (!el.passwordModal.classList.contains("hidden")) return;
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
