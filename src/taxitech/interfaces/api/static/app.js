/* TaxiTech Solutions (TTX-247) — XL Cockpit, Theme Toggle, 3 Role Views & TaxiTech Pay */

(() => {
  "use strict";

  const SESSION_TOKEN_KEY = "taxitech_token";
  const SESSION_USER_KEY = "taxitech_user";
  const THEME_STORAGE_KEY = "taxitech_theme";
  const POLL_INTERVAL_MS = 1500;
  const TICK_INTERVAL_MS = 250;

  const SUN_SVG =
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32l1.41-1.41"/></svg>';
  const MOON_SVG =
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>';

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
    theme: "dark",
    fare: {
      stopped_rate: 0.02,
      moving_rate: 0.05,
      currency: "EUR",
      speed_threshold_kmh: 20.0,
    },
    currentRide: null,
    lastFinishedRide: null,
    pendingPaymentRide: null,
    lastFinishedRideFromPoll: null,
    autoOpenedPaxRideIds: new Set(),
    lastFinishedSignature: "",
    passengerReceipts: [],
    historyItems: [],
    adminUsers: [],
    lastSyncPerf: 0,
    lastSyncLabel: "",
    pollTimer: null,
    tickTimer: null,
    clockTimer: null,
    busyAction: false,
    healthOnline: true,
    storage: "sql",

    // Estado modal TaxiTech Pay
    payRide: null,
    payMethod: "CARD",
    payTip: 0.0,
    payProcessing: false,
  };

  // Referencias DOM
  const el = {
    loginOverlay: document.getElementById("login-overlay"),
    loginThemeToggle: document.getElementById("login-theme-toggle"),
    loginForm: document.getElementById("login-form"),
    loginUsername: document.getElementById("login-username"),
    loginPassword: document.getElementById("login-password"),
    loginError: document.getElementById("login-error"),
    loginSubmit: document.getElementById("login-submit"),

    appShell: document.getElementById("app-shell"),
    storageLabel: document.getElementById("system-storage-label"),
    healthDot: document.getElementById("health-dot"),
    healthText: document.getElementById("health-text"),
    themeToggleBtn: document.getElementById("theme-toggle-btn"),
    userNameLabel: document.getElementById("user-name-label"),
    userRoleLabel: document.getElementById("user-role-label"),
    openPasswordBtn: document.getElementById("open-password-btn"),
    logoutBtn: document.getElementById("logout-btn"),

    mainTabNav: document.getElementById("main-tab-nav"),
    tabCabina: document.getElementById("tab-cabina"),
    tabCabinaLabel: document.getElementById("tab-cabina-label"),
    tabFlota: document.getElementById("tab-flota"),
    tabFlotaLabel: document.getElementById("tab-flota-label"),
    tabPasajero: document.getElementById("tab-pasajero"),

    viewCabina: document.getElementById("view-cabina"),
    viewPasajero: document.getElementById("view-pasajero"),
    viewFlota: document.getElementById("view-flota"),

    // Cabina XL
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
    btnStoppedSub: document.getElementById("btn-stopped-sub"),
    btnMoving: document.getElementById("btn-moving"),
    btnMovingSub: document.getElementById("btn-moving-sub"),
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

    // Vista Pasajero
    paxHeroCard: document.getElementById("pax-hero-card"),
    paxStatusPill: document.getElementById("pax-status-pill"),
    paxStatusText: document.getElementById("pax-status-text"),
    paxFareDisplay: document.getElementById("pax-fare-display"),
    paxDriverLine: document.getElementById("pax-driver-line"),
    paxTimeStopped: document.getElementById("pax-time-stopped"),
    paxTimeMoving: document.getElementById("pax-time-moving"),
    paxTimeTotal: document.getElementById("pax-time-total"),
    paxCurrentRate: document.getElementById("pax-current-rate"),
    paxHeroActions: document.getElementById("pax-hero-actions"),
    paxHeroPayBtn: document.getElementById("pax-hero-pay-btn"),
    paxHeroTicketBtn: document.getElementById("pax-hero-ticket-btn"),
    paxActionCard: document.getElementById("pax-action-card"),
    paxPayPrompt: document.getElementById("pax-pay-prompt"),
    paxDueRideId: document.getElementById("pax-due-ride-id"),
    paxDueAmount: document.getElementById("pax-due-amount"),
    paxPayNowBtn: document.getElementById("pax-pay-now-btn"),
    paxPaidBanner: document.getElementById("pax-paid-banner"),
    paxPaidRef: document.getElementById("pax-paid-ref"),
    paxPaidAmount: document.getElementById("pax-paid-amount"),
    paxViewTicketBtn: document.getElementById("pax-view-ticket-btn"),
    paxReceiptsList: document.getElementById("pax-receipts-list"),
    paxRefreshBtn: document.getElementById("pax-refresh-btn"),
    paxFareStopped: document.getElementById("pax-fare-stopped"),
    paxFareMoving: document.getElementById("pax-fare-moving"),
    paxFareThreshold: document.getElementById("pax-fare-threshold"),

    // Admin Monitor & Flota
    adminLiveMonitor: document.getElementById("admin-live-monitor"),
    monitorPill: document.getElementById("monitor-pill"),
    monitorStatusText: document.getElementById("monitor-status-text"),
    monitorMeta: document.getElementById("monitor-meta"),
    monitorLiveFare: document.getElementById("monitor-live-fare"),
    monitorOpenCabinaBtn: document.getElementById("monitor-open-cabina-btn"),

    kpiRevenue: document.getElementById("kpi-revenue"),
    kpiDateCaption: document.getElementById("kpi-date-caption"),
    kpiRides: document.getElementById("kpi-rides"),
    kpiAvg: document.getElementById("kpi-avg"),
    kpiTotalTime: document.getElementById("kpi-total-time"),
    kpiSplitTime: document.getElementById("kpi-split-time"),

    fleetGrid: document.getElementById("fleet-grid"),
    adminFareCard: document.getElementById("admin-fare-card"),
    adminUsersCard: document.getElementById("admin-users-card"),
    adminUsersTbody: document.getElementById("admin-users-tbody"),
    btnRefreshUsers: document.getElementById("btn-refresh-users"),
    createUserForm: document.getElementById("create-user-form"),
    createUserError: document.getElementById("create-user-error"),
    newUserUsername: document.getElementById("new-user-username"),
    newUserFullname: document.getElementById("new-user-fullname"),
    newUserRole: document.getElementById("new-user-role"),
    newUserPassword: document.getElementById("new-user-password"),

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

  /* -------------------- Tema Oscuro / Claro -------------------- */

  function applyTheme(theme) {
    const resolved = theme === "light" ? "light" : "dark";
    state.theme = resolved;
    document.documentElement.dataset.theme = resolved;
    try {
      localStorage.setItem(THEME_STORAGE_KEY, resolved);
    } catch {
      // Ignorar si almacenamiento bloqueado
    }
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute("content", resolved === "light" ? "#f1f5f9" : "#0b1220");
    }
    const iconHtml = resolved === "light" ? MOON_SVG : SUN_SVG;
    const labelText = resolved === "light" ? "Oscuro" : "Claro";
    [el.loginThemeToggle, el.themeToggleBtn].forEach((btn) => {
      if (!btn) return;
      const ic = btn.querySelector(".theme-btn__icon");
      const lb = btn.querySelector(".theme-btn__label");
      if (ic) ic.innerHTML = iconHtml;
      if (lb) lb.textContent = labelText;
    });
  }

  function toggleTheme() {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  }

  /* -------------------- Utilidades -------------------- */

  function getUserRole() {
    return (state.user?.role || "DRIVER").toUpperCase();
  }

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
    state.pendingPaymentRide = null;
    state.lastFinishedRideFromPoll = null;
    state.lastFinishedSignature = "";
    state.passengerReceipts = [];
    state.autoOpenedPaxRideIds.clear();
    state.historyItems = [];
    state.adminUsers = [];
    sessionStorage.removeItem(SESSION_TOKEN_KEY);
    sessionStorage.removeItem(SESSION_USER_KEY);
    stopLoops();
  }

  /* -------------------- Canal Cross-Tab (BroadcastChannel) -------------------- */

  const syncChannel = typeof BroadcastChannel !== "undefined" ? new BroadcastChannel("taxitech_sync") : null;

  function broadcastSync(reason = "update") {
    if (!syncChannel) return;
    try {
      syncChannel.postMessage({ reason, at: Date.now() });
    } catch {
      // Ignorar si el canal fue cerrado
    }
  }

  if (syncChannel) {
    syncChannel.addEventListener("message", () => {
      if (!state.token) return;
      syncCurrentRide();
      if (state.activeView === "pasajero") {
        loadPassengerReceipts();
      } else if (state.activeView === "flota") {
        loadHistoryAndSummary();
      }
    });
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

  /* -------------------- Configuración por Rol & Vistas -------------------- */

  function configureUIForRole(role) {
    const isAdmin = role === "ADMIN";
    const isPassenger = role === "PASSENGER";

    // Navegación superior según rol
    if (isPassenger) {
      el.mainTabNav.classList.add("hidden");
      el.tabCabina.classList.add("hidden");
      el.tabFlota.classList.add("hidden");
      el.tabPasajero.classList.remove("hidden");
    } else if (isAdmin) {
      el.mainTabNav.classList.remove("hidden");
      el.tabFlota.classList.remove("hidden");
      el.tabCabina.classList.remove("hidden");
      el.tabPasajero.classList.remove("hidden");
      el.tabFlotaLabel.textContent = "Admin & Flota";
      el.tabCabinaLabel.textContent = "Supervisión Cabina";
      el.mainTabNav.insertBefore(el.tabFlota, el.tabCabina);
    } else {
      // DRIVER
      el.mainTabNav.classList.remove("hidden");
      el.tabCabina.classList.remove("hidden");
      el.tabFlota.classList.remove("hidden");
      el.tabPasajero.classList.add("hidden");
      el.tabCabinaLabel.textContent = "Cabina";
      el.tabFlotaLabel.textContent = "Mi Turno";
      el.mainTabNav.insertBefore(el.tabCabina, el.tabFlota);
    }

    // Secciones exclusivas de ADMIN dentro de #view-flota
    el.adminLiveMonitor.classList.toggle("hidden", !isAdmin);
    el.adminFareCard.classList.toggle("hidden", !isAdmin);
    el.adminUsersCard.classList.toggle("hidden", !isAdmin);
    el.fleetGrid.classList.toggle("fleet-grid--single", !isAdmin);
  }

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
    el.loginUsername.focus();
  }

  function showApp() {
    const role = getUserRole();
    el.loginOverlay.classList.add("hidden");
    el.appShell.classList.remove("hidden");
    el.userNameLabel.textContent = state.user?.username || "taxista";
    el.userRoleLabel.textContent = role;
    el.driverActiveLabel.textContent = `Conductor: ${state.user?.username || "taxista"}`;
    if (!el.historyDate.value) {
      el.historyDate.value = todayIsoDate();
    }

    configureUIForRole(role);

    const landingView = role === "PASSENGER" ? "pasajero" : role === "ADMIN" ? "flota" : "cabina";
    switchView(landingView);
    startLoops();
    refreshAll();
  }

  function switchView(view) {
    const role = getUserRole();
    if (role === "PASSENGER" && view !== "pasajero") {
      view = "pasajero";
    }
    if (role === "DRIVER" && view === "pasajero") {
      view = "cabina";
    }

    state.activeView = view;
    el.tabCabina.classList.toggle("is-active", view === "cabina");
    el.tabFlota.classList.toggle("is-active", view === "flota");
    el.tabPasajero.classList.toggle("is-active", view === "pasajero");

    el.viewCabina.classList.toggle("hidden", view !== "cabina");
    el.viewFlota.classList.toggle("hidden", view !== "flota");
    el.viewPasajero.classList.toggle("hidden", view !== "pasajero");

    if (view === "flota") {
      loadHistoryAndSummary();
      if (role === "ADMIN") {
        loadFareConfig();
        loadAdminUsers();
      }
    } else if (view === "pasajero") {
      loadPassengerReceipts();
      renderPassengerHeroIdleState();
    }
  }

  /* -------------------- Renderizado de Tarifas -------------------- */

  function renderFareLabels() {
    const f = state.fare;
    const stopText = formatRate(f.stopped_rate, f.currency);
    const moveText = formatRate(f.moving_rate, f.currency);
    const thrText = `${Number(f.speed_threshold_kmh).toFixed(0)} km/h`;

    el.rateStoppedHint.textContent = stopText;
    el.rateMovingHint.textContent = moveText;
    el.speedThresholdLabel.textContent = thrText;
    el.snapStopped.textContent = stopText;
    el.snapMoving.textContent = moveText;
    el.snapThreshold.textContent = thrText;
    el.btnStoppedSub.textContent = `Tarifa reducida · ${stopText}`;
    el.btnMovingSub.textContent = `Tarifa en marcha · ${moveText}`;

    el.paxFareStopped.textContent = stopText;
    el.paxFareMoving.textContent = moveText;
    el.paxFareThreshold.textContent = thrText;
  }

  function populateFareForm(fare) {
    el.cfgStoppedRate.value = Number(fare.stopped_rate);
    el.cfgMovingRate.value = Number(fare.moving_rate);
    el.cfgCurrency.value = fare.currency || "EUR";
    el.cfgThreshold.value = Number(fare.speed_threshold_kmh ?? 20);
  }

  /* -------------------- Renderizado en Vivo (Cabina, Pasajero, Monitor) -------------------- */

  function computeLiveMetrics() {
    const ride = state.currentRide;
    if (!ride) return null;
    const extraSeconds = Math.max(0, (performance.now() - state.lastSyncPerf) / 1000);
    const isMoving = ride.status === "MOVING";
    const stoppedSec = (Number(ride.stopped_seconds) || 0) + (isMoving ? 0 : extraSeconds);
    const movingSec = (Number(ride.moving_seconds) || 0) + (isMoving ? extraSeconds : 0);
    const totalSec = stoppedSec + movingSec;
    const rideFare = ride.fare || state.fare;
    const stoppedCost = stoppedSec * Number(rideFare.stopped_rate || 0);
    const movingCost = movingSec * Number(rideFare.moving_rate || 0);
    const totalCost = stoppedCost + movingCost;
    const activeRate = isMoving ? Number(rideFare.moving_rate) : Number(rideFare.stopped_rate);
    return { ride, isMoving, stoppedSec, movingSec, totalSec, rideFare, stoppedCost, movingCost, totalCost, activeRate };
  }

  function renderPassengerHeroIdleState() {
    const pending = state.pendingPaymentRide;
    const lastFin = state.lastFinishedRideFromPoll;

    if (pending) {
      const cur = pending.fare?.currency || state.fare.currency;
      const isFailed = (pending.payment_status || "").toUpperCase() === "FAILED";
      el.paxHeroCard.dataset.status = "PAYMENT_DUE";
      el.paxStatusPill.className = isFailed ? "status-pill status-pill--stopped" : "status-pill status-pill--stopped";
      el.paxStatusText.textContent = isFailed
        ? "PAGO RECHAZADO · REINTENTAR"
        : "FIN DE TRAYECTO · PAGO PENDIENTE";
      el.paxFareDisplay.textContent = formatMoney(pending.total_cost, cur);
      el.paxDriverLine.innerHTML = `Conductor: <strong>${escapeHtml(pending.driver_username || "taxista")}</strong> · ${escapeHtml(formatShortId(pending.ride_id))}`;
      el.paxTimeStopped.textContent = formatDuration(pending.stopped_seconds);
      el.paxTimeMoving.textContent = formatDuration(pending.moving_seconds);
      el.paxTimeTotal.textContent = formatDuration(pending.total_duration_seconds);
      el.paxCurrentRate.textContent = formatRate(0, cur);

      el.paxHeroActions.classList.remove("hidden");
      el.paxHeroPayBtn.classList.remove("hidden");
      el.paxHeroPayBtn.dataset.payRideId = pending.ride_id;
      el.paxHeroTicketBtn.classList.add("hidden");

      el.paxActionCard.classList.remove("hidden");
      el.paxPaidBanner.classList.add("hidden");
      el.paxPayPrompt.classList.remove("hidden");
      el.paxDueRideId.textContent = formatShortId(pending.ride_id);
      el.paxDueAmount.textContent = formatMoney(pending.total_cost, cur);
      el.paxPayNowBtn.dataset.payRideId = pending.ride_id;
      return;
    }

    if (lastFin && (lastFin.payment_status || "").toUpperCase() === "PAID") {
      const cur = lastFin.fare?.currency || state.fare.currency;
      const totalWithTip = roundMoney(Number(lastFin.total_cost || 0) + Number(lastFin.tip_amount || 0));
      el.paxHeroCard.dataset.status = "PAID";
      el.paxStatusPill.className = "status-pill status-pill--moving";
      el.paxStatusText.textContent = "VIAJE PAGADO";
      el.paxFareDisplay.textContent = formatMoney(totalWithTip, cur);
      el.paxDriverLine.innerHTML = `Ref: <strong class="mono">${escapeHtml(lastFin.payment_reference || formatShortId(lastFin.ride_id))}</strong> · ${escapeHtml(lastFin.driver_username || "taxista")}`;
      el.paxTimeStopped.textContent = formatDuration(lastFin.stopped_seconds);
      el.paxTimeMoving.textContent = formatDuration(lastFin.moving_seconds);
      el.paxTimeTotal.textContent = formatDuration(lastFin.total_duration_seconds);
      el.paxCurrentRate.textContent = formatRate(0, cur);

      el.paxHeroActions.classList.remove("hidden");
      el.paxHeroPayBtn.classList.add("hidden");
      el.paxHeroTicketBtn.classList.remove("hidden");
      el.paxHeroTicketBtn.dataset.payRideId = lastFin.ride_id;

      el.paxActionCard.classList.remove("hidden");
      el.paxPayPrompt.classList.add("hidden");
      el.paxPaidBanner.classList.remove("hidden");
      el.paxPaidRef.textContent = lastFin.payment_reference || formatShortId(lastFin.ride_id);
      el.paxPaidAmount.textContent = formatMoney(totalWithTip, cur);
      el.paxViewTicketBtn.dataset.payRideId = lastFin.ride_id;
      return;
    }

    el.paxHeroCard.dataset.status = "IDLE";
    el.paxStatusPill.className = "status-pill status-pill--idle";
    el.paxStatusText.textContent = "Esperando viaje";
    el.paxFareDisplay.textContent = formatMoney(0);
    el.paxDriverLine.innerHTML = "Listo para iniciar servicio";
    el.paxTimeStopped.textContent = "00:00";
    el.paxTimeMoving.textContent = "00:00";
    el.paxTimeTotal.textContent = "00:00";
    el.paxCurrentRate.textContent = formatRate(0);
    el.paxHeroActions.classList.add("hidden");
    el.paxHeroPayBtn.classList.add("hidden");
    el.paxHeroTicketBtn.classList.add("hidden");
    el.paxActionCard.classList.add("hidden");
  }

  function renderMeterFrame() {
    const live = computeLiveMetrics();

    if (!live) {
      const sym = currencySymbol(state.fare.currency);
      // Cabina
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
      el.driverActiveLabel.textContent = `Conductor: ${state.user?.username || "taxista"}`;
      renderFareLabels();
      updateButtons(null);

      // Pasajero (muestra pago pendiente o justificante pagado inmediatamente)
      renderPassengerHeroIdleState();

      // Monitor Admin
      el.adminLiveMonitor.dataset.status = "IDLE";
      el.monitorPill.className = "status-pill status-pill--idle";
      el.monitorStatusText.textContent = "LIBRE";
      el.monitorMeta.textContent = "Sin carrera activa en este momento";
      el.monitorLiveFare.textContent = formatMoney(0);
      return;
    }

    const { ride, isMoving, stoppedSec, movingSec, totalSec, rideFare, stoppedCost, movingCost, totalCost, activeRate } = live;
    const sym = currencySymbol(rideFare.currency);

    // Cabina XL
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
    el.btnStoppedSub.textContent = `Tarifa reducida · ${formatRate(rideFare.stopped_rate, rideFare.currency)}`;
    el.btnMovingSub.textContent = `Tarifa en marcha · ${formatRate(rideFare.moving_rate, rideFare.currency)}`;
    el.currentRateDisplay.textContent = formatRate(activeRate, rideFare.currency);
    el.driverActiveLabel.textContent = `Conductor: ${ride.driver_username || "taxista"}`;

    if (isMoving) {
      el.statusPill.className = "status-pill status-pill--moving";
      el.statusPillText.textContent = `EN MOVIMIENTO · ${formatRate(activeRate, rideFare.currency)}`;
    } else {
      el.statusPill.className = "status-pill status-pill--stopped";
      el.statusPillText.textContent = `PARADO · ${formatRate(activeRate, rideFare.currency)}`;
    }
    updateButtons(ride.status);

    // Pasajero Móvil
    el.paxHeroCard.dataset.status = ride.status;
    el.paxStatusPill.className = isMoving ? "status-pill status-pill--moving" : "status-pill status-pill--stopped";
    el.paxStatusText.textContent = isMoving ? "En Movimiento" : "Parado";
    el.paxFareDisplay.textContent = formatMoney(totalCost, rideFare.currency);
    el.paxDriverLine.innerHTML = `Conductor: <strong>${escapeHtml(ride.driver_username || "taxista")}</strong> · ${escapeHtml(formatShortId(ride.ride_id))}`;
    el.paxTimeStopped.textContent = formatDuration(stoppedSec);
    el.paxTimeMoving.textContent = formatDuration(movingSec);
    el.paxTimeTotal.textContent = formatDuration(totalSec);
    el.paxCurrentRate.textContent = formatRate(activeRate, rideFare.currency);
    el.paxHeroActions.classList.add("hidden");
    el.paxActionCard.classList.add("hidden");

    // Monitor Admin
    el.adminLiveMonitor.dataset.status = ride.status;
    el.monitorPill.className = isMoving ? "status-pill status-pill--moving" : "status-pill status-pill--stopped";
    el.monitorStatusText.textContent = isMoving ? "EN MOVIMIENTO" : "PARADO";
    el.monitorMeta.textContent = `${formatShortId(ride.ride_id)} · ${ride.driver_username || "taxista"} · ${formatDuration(totalSec)}`;
    el.monitorLiveFare.textContent = formatMoney(totalCost, rideFare.currency);
  }

  function updateButtons(status) {
    const active = status === "STOPPED" || status === "MOVING";
    const canOperate = getUserRole() !== "PASSENGER";

    el.btnStart.disabled = !canOperate || state.busyAction || active;
    el.btnStopped.disabled = !canOperate || state.busyAction || !active;
    el.btnMoving.disabled = !canOperate || state.busyAction || !active;
    el.btnFinish.disabled = !canOperate || state.busyAction || !active;

    el.btnStart.classList.toggle("is-idle-pulse", canOperate && !active);
    el.btnStopped.classList.toggle("is-active", status === "STOPPED");
    el.btnMoving.classList.toggle("is-active", status === "MOVING");
  }

  function renderPassengerReceipts(items) {
    state.passengerReceipts = items || [];
    if (!state.currentRide) {
      renderPassengerHeroIdleState();
    }

    if (!items || !items.length) {
      el.paxReceiptsList.innerHTML = '<p class="muted small-copy">Aún no hay viajes finalizados hoy.</p>';
      return;
    }

    el.paxReceiptsList.innerHTML = items
      .slice(0, 6)
      .map((ride) => {
        const cur = ride.fare?.currency || state.fare.currency;
        const isPaid = (ride.payment_status || "").toUpperCase() === "PAID";
        return `
          <div class="pax-receipt-item">
            <div class="pax-receipt-item__info">
              <strong class="mono">${escapeHtml(formatShortId(ride.ride_id))} · ${escapeHtml(formatMoney(ride.total_cost, cur))}</strong>
              <span class="muted small-copy">${escapeHtml(formatIsoTime(ride.start_time))} · ${escapeHtml(formatDuration(ride.total_duration_seconds))}</span>
            </div>
            <div class="pax-receipt-item__right">
              ${paymentBadgeHtml(ride)}
              <button type="button" class="btn ${isPaid ? "btn--ghost" : "btn--pay"} btn--xs" data-pay-ride-id="${escapeHtml(ride.ride_id)}">
                ${isPaid ? "Ticket" : "Pagar"}
              </button>
            </div>
          </div>
        `;
      })
      .join("");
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
      const hadRide = state.currentRide !== null;

      state.lastSyncPerf = performance.now();
      state.currentRide = data.active ? data.ride : null;
      state.pendingPaymentRide = data.pending_payment_ride || null;
      state.lastFinishedRideFromPoll = data.last_finished_ride || null;
      state.lastSyncLabel = new Date().toLocaleTimeString("es-ES", { hour12: false });
      el.syncStatusLabel.textContent = `Sync ${state.lastSyncLabel}`;
      renderMeterFrame();

      const lastFin = state.lastFinishedRideFromPoll;
      const newSig = lastFin
        ? `${lastFin.ride_id}:${lastFin.payment_status}:${lastFin.tip_amount || 0}`
        : "";
      const sigChanged = newSig !== state.lastFinishedSignature;
      state.lastFinishedSignature = newSig;

      // Sincronización bidireccional del conductor cuando el pasajero paga en su móvil
      if (
        lastFin &&
        (lastFin.payment_status || "").toUpperCase() === "PAID" &&
        state.lastFinishedRide &&
        state.lastFinishedRide.ride_id === lastFin.ride_id &&
        (state.lastFinishedRide.payment_status || "").toUpperCase() !== "PAID"
      ) {
        showReceipt(lastFin);
        loadQuickSummary();
        loadHistoryAndSummary();
        showToast("¡Pago completado por el pasajero!", "success");

        const modalOpenOnSameRide =
          !el.paymentModal.classList.contains("hidden") &&
          state.payRide &&
          state.payRide.ride_id === lastFin.ride_id &&
          !el.payCheckoutView.classList.contains("hidden");
        if (modalOpenOnSameRide) {
          state.payRide = lastFin;
          renderVoucher(lastFin, null, []);
          apiFetch(`/api/v1/rides/${encodeURIComponent(lastFin.ride_id)}/payments`)
            .then((r) => r.json())
            .then((d) => {
              const txs = d.items || [];
              const approved = txs.find((t) => t.status === "PAID") || txs[0] || null;
              renderVoucher(lastFin, approved, txs);
            })
            .catch(() => {});
        }
      }

      if (sigChanged || (hadRide && !state.currentRide)) {
        if (state.activeView === "pasajero") {
          loadPassengerReceipts();
        } else if (state.activeView === "flota") {
          loadHistoryAndSummary();
        }
        loadQuickSummary();
      }

      // Auto-abrir pasarela al pasajero cuando finaliza una carrera pendiente de pago
      const pending = state.pendingPaymentRide;
      if (
        !state.currentRide &&
        pending &&
        state.activeView === "pasajero" &&
        !state.autoOpenedPaxRideIds.has(pending.ride_id) &&
        el.paymentModal.classList.contains("hidden")
      ) {
        state.autoOpenedPaxRideIds.add(pending.ride_id);
        loadPassengerReceipts();
        openPaymentModal(pending);
      }
    } catch {
      el.syncStatusLabel.textContent = "Reintentando sync...";
    }
  }

  async function loadPassengerReceipts() {
    if (!state.token) return;
    try {
      const res = await apiFetch("/api/v1/rides/history?limit=15&offset=0");
      const data = await res.json();
      renderPassengerReceipts(data.items || []);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadFareConfig() {
    if (!state.token) return;
    try {
      const res = await apiFetch("/api/v1/config/fares");
      const fare = await res.json();
      state.fare = fare;
      renderFareLabels();
      if (getUserRole() === "ADMIN") {
        populateFareForm(fare);
      }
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
      if (state.activeView !== "pasajero") {
        renderPassengerReceipts(state.historyItems);
      }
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

  async function loadAdminUsers() {
    if (!state.token || getUserRole() !== "ADMIN") return;
    try {
      const res = await apiFetch("/api/v1/admin/users");
      const data = await res.json();
      state.adminUsers = data.items || [];
      renderAdminUsersTable(state.adminUsers);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderAdminUsersTable(users) {
    if (!users.length) {
      el.adminUsersTbody.innerHTML =
        '<tr class="empty-row"><td colspan="4" class="empty-cell">No hay usuarios registrados.</td></tr>';
      return;
    }

    el.adminUsersTbody.innerHTML = users
      .map((u) => {
        const role = (u.role || "DRIVER").toUpperCase();
        const created = u.created_at ? formatIsoDateTime(u.created_at) : "--";
        return `
          <tr>
            <td data-label="Usuario" class="mono"><strong>${escapeHtml(u.username)}</strong></td>
            <td data-label="Nombre">${escapeHtml(u.full_name || "--")}</td>
            <td data-label="Rol"><span class="role-badge role-badge--${escapeHtml(role)}">${escapeHtml(role)}</span></td>
            <td data-label="Alta" class="mono muted">${escapeHtml(created)}</td>
          </tr>
        `;
      })
      .join("");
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
    const tasks = [syncCurrentRide(), loadFareConfig(), loadQuickSummary()];
    if (getUserRole() === "PASSENGER") {
      tasks.push(loadPassengerReceipts());
    } else {
      tasks.push(loadHistoryAndSummary());
    }
    if (getUserRole() === "ADMIN") {
      tasks.push(loadAdminUsers());
    }
    await Promise.all(tasks);
  }

  /* -------------------- Acciones del Taxímetro -------------------- */

  async function runMeterAction(fn) {
    if (state.busyAction || getUserRole() === "PASSENGER") return;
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
      broadcastSync("start");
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
      broadcastSync("status");
      const label = targetStatus === "MOVING" ? "En movimiento" : "Parado / semáforo";
      showToast(`Estado cambiado a: ${label}.`, "info");
    });
  }

  function handleFinishRide() {
    return runMeterAction(async () => {
      const res = await apiFetch("/api/v1/rides/stop", { method: "POST" });
      const finished = await res.json();
      state.currentRide = null;
      state.pendingPaymentRide = finished;
      state.lastFinishedRideFromPoll = finished;
      state.lastSyncPerf = performance.now();
      showReceipt(finished);
      broadcastSync("stop");
      showToast(`Carrera finalizada: ${formatMoney(finished.total_cost, finished.fare?.currency)}.`, "success");
      loadQuickSummary();
      loadHistoryAndSummary();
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
    el.vcardNumber.textContent = digits ? formatCardNumberDisplay(digits) : "•••• •••• •••• ••••";
    const holder = el.cardHolder.value.trim();
    el.vcardHolder.textContent = holder ? holder.toUpperCase() : "TITULAR TAXITECH";
    el.vcardExpiry.textContent = el.cardExpiry.value.trim() || "MM/AA";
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

    el.voucherSubtitle.textContent = "Operación confirmada en pasarela TPV sandbox.";

    if (allTxs.length > 1) {
      el.voucherHistoryWrap.classList.remove("hidden");
      el.voucherHistoryList.innerHTML = allTxs
        .map((item) => {
          const ok = item.status === "PAID";
          const statusTag = ok ? "✓ PAID" : `✕ ${escapeHtml(item.failure_code || "FAILED")}`;
          const cls = ok ? "color: var(--emerald);" : "color: var(--red);";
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
      if (state.pendingPaymentRide && state.pendingPaymentRide.ride_id === updatedRide.ride_id) {
        state.pendingPaymentRide = null;
      }
      state.lastFinishedRideFromPoll = updatedRide;
      state.lastFinishedSignature = `${updatedRide.ride_id}:${updatedRide.payment_status}:${updatedRide.tip_amount || 0}`;
      if (state.lastFinishedRide && state.lastFinishedRide.ride_id === updatedRide.ride_id) {
        showReceipt(updatedRide);
      }
      renderPassengerHeroIdleState();
      renderVoucher(updatedRide, tx, [tx]);
      broadcastSync("pay");
      showToast(`Cobro aprobado: ${formatMoney(tx.total_charged, tx.currency)} (${tx.method}).`, "success");
      loadQuickSummary();
      if (state.activeView === "pasajero") {
        loadPassengerReceipts();
      } else {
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
        loadHistoryAndSummary();
      } else {
        showPayError(err.message || "Error al procesar el pago.");
      }
    } finally {
      setPayBusy(false);
    }
  }

  function openPaymentById(rideId) {
    if (!rideId) return;
    const candidates = [
      state.pendingPaymentRide,
      state.lastFinishedRideFromPoll,
      state.lastFinishedRide,
      ...state.passengerReceipts,
      ...state.historyItems,
    ];
    const ride = candidates.find((item) => item && item.ride_id === rideId);
    if (ride) openPaymentModal(ride);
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

  el.loginThemeToggle.addEventListener("click", toggleTheme);
  el.themeToggleBtn.addEventListener("click", toggleTheme);

  document.querySelectorAll(".profile-card").forEach((card) => {
    card.addEventListener("click", () => {
      document.querySelectorAll(".profile-card").forEach((c) => c.classList.remove("is-selected"));
      card.classList.add("is-selected");
      el.loginUsername.value = card.dataset.user || "";
      el.loginPassword.value = card.dataset.pass || "";
      el.loginError.classList.add("hidden");
    });
  });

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
  el.tabPasajero.addEventListener("click", () => switchView("pasajero"));
  el.monitorOpenCabinaBtn.addEventListener("click", () => switchView("cabina"));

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
  el.paxRefreshBtn.addEventListener("click", () => {
    syncCurrentRide();
    loadPassengerReceipts();
  });

  // Reactivación inmediata al volver a la pestaña/ventana
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && state.token) {
      syncCurrentRide();
      if (state.activeView === "pasajero") {
        loadPassengerReceipts();
      }
    }
  });
  window.addEventListener("focus", () => {
    if (state.token) {
      syncCurrentRide();
    }
  });

  // Delegación para botones Cobrar / Ver Ticket en Flota y Pasajero
  document.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-pay-ride-id]");
    if (!btn) return;
    openPaymentById(btn.dataset.payRideId);
  });

  // Tarifas (ADMIN)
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

  // Gestión de usuarios (ADMIN)
  el.btnRefreshUsers.addEventListener("click", loadAdminUsers);
  el.createUserForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    el.createUserError.classList.add("hidden");

    const payload = {
      username: el.newUserUsername.value.trim(),
      full_name: el.newUserFullname.value.trim(),
      role: el.newUserRole.value,
      password: el.newUserPassword.value,
    };

    try {
      const res = await apiFetch("/api/v1/admin/users", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      const created = await res.json();
      el.createUserForm.reset();
      showToast(`Usuario '${created.username}' (${created.role}) creado correctamente.`, "success");
      loadAdminUsers();
    } catch (err) {
      el.createUserError.textContent = err.message || "No se pudo crear el usuario.";
      el.createUserError.classList.remove("hidden");
    }
  });

  // Modal TaxiTech Pay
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

  document.querySelectorAll("[data-preset-bizum]").forEach((btn) => {
    btn.addEventListener("click", () => {
      el.bizumPhone.value = btn.dataset.presetBizum;
      el.payErrorBanner.classList.add("hidden");
    });
  });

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

  // Atajos de teclado en vista Cabina (solo DRIVER/ADMIN) y Escape para modales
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
    if (!state.token || state.activeView !== "cabina" || getUserRole() === "PASSENGER") return;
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

  const savedTheme = (() => {
    try {
      return localStorage.getItem(THEME_STORAGE_KEY) === "light" ? "light" : "dark";
    } catch {
      return "dark";
    }
  })();
  applyTheme(savedTheme);

  updateClock();
  state.clockTimer = window.setInterval(updateClock, 1000);
  checkHealth();

  if (loadSession()) {
    showApp();
  } else {
    showLogin();
  }
})();
