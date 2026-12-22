/*
 * TIKUVO — Intelligent Support, Made Simple.
 * Enterprise SaaS Frontend (XSS-safe DOM rendering)
 *
 * Security note: All dynamic/user-supplied text is rendered using DOM APIs
 * (document.createElement + textContent) instead of innerHTML so that HTML
 * or <script> tags submitted in tickets can never execute (prevents XSS).
 */

const CATEGORIES = ["Billing", "Technical", "Account", "Delivery", "Other"];
const PRIORITIES = ["Critical", "High", "Medium", "Low"];
const NEXT_STATUS = {
  Open: "In Progress",
  "In Progress": "Resolved",
};
const TOKEN_STORAGE_KEY = "auth_token";
const THEME_STORAGE_KEY = "theme";
const PAGE_SIZE_STORAGE_KEY = "tikuvo_page_size";
const SIDEBAR_STORAGE_KEY = "tikuvo_sidebar_collapsed";

const VIEW_META = {
  dashboard: {
    title: "Dashboard",
    subtitle: "TIKUVO workspace — intelligent support, sentiment insight, and faster resolution.",
  },
  tickets: {
    title: "Tickets",
    subtitle: "Search, filter, paginate, and inspect full ticket details in TIKUVO.",
  },
  create: {
    title: "New Ticket",
    subtitle: "Submit a complaint for instant TIKUVO AI summarization, sentiment, and priority triage.",
  },
  analytics: {
    title: "Analytics",
    subtitle: "TIKUVO insights — trends, category volume, priority breakdown, and customer sentiment.",
  },
  settings: {
    title: "Settings",
    subtitle: "Manage appearance, workspace defaults, and security preferences.",
  },
  profile: {
    title: "Your Profile",
    subtitle: "Account information and ticket activity summary in TIKUVO.",
  },
};

// --- DOM References ---
const feedbackBanner = document.getElementById("feedback-banner");
const themeToggleBtn = document.getElementById("theme-toggle-btn");
const authThemeToggleBtn = document.getElementById("auth-theme-toggle-btn");

// Auth
const authSection = document.getElementById("auth-section");
const authTabs = document.querySelector(".auth-tabs");
const tabLogin = document.getElementById("tab-login");
const tabRegister = document.getElementById("tab-register");
const authHeading = document.getElementById("auth-heading");
const authSubheading = document.getElementById("auth-subheading");
const authForm = document.getElementById("auth-form");
const authEmailInput = document.getElementById("auth-email");
const authPasswordInput = document.getElementById("auth-password");
const authSubmitBtn = document.getElementById("auth-submit-btn");
const authNote = document.getElementById("auth-note");

const forgotPasswordLink = document.getElementById("forgot-password-link");
const forgotForm = document.getElementById("forgot-form");
const forgotEmailInput = document.getElementById("forgot-email");
const forgotSubmitBtn = document.getElementById("forgot-submit-btn");
const haveCodeLink = document.getElementById("have-code-link");
const forgotBackLoginLink = document.getElementById("forgot-back-login-link");

const resetForm = document.getElementById("reset-form");
const resetEmailInput = document.getElementById("reset-email");
const resetOtpInput = document.getElementById("reset-otp");
const resetNewPasswordInput = document.getElementById("reset-new-password");
const resetSubmitBtn = document.getElementById("reset-submit-btn");
const resendCodeLink = document.getElementById("resend-code-link");
const resetBackLoginLink = document.getElementById("reset-back-login-link");

// Shell & navigation
const appWorkspace = document.getElementById("app-workspace");
const authBrandBtn = document.getElementById("auth-brand-btn");
const brandHomeBtn = document.getElementById("brand-home-btn");
const sidebar = document.getElementById("sidebar");
const sidebarBackdrop = document.getElementById("sidebar-backdrop");
const sidebarOpenBtn = document.getElementById("sidebar-open-btn");
const sidebarCollapseBtn = document.getElementById("sidebar-collapse-btn");
const sidebarCloseBtn = document.getElementById("sidebar-close-btn");
const navItems = Array.from(document.querySelectorAll(".nav-item[data-view]"));
const navGroupInsights = document.getElementById("nav-group-insights");
const navAnalytics = document.getElementById("nav-analytics");
const sidebarSignoutBtn = document.getElementById("sidebar-signout-btn");
const sidebarProfileBtn = document.getElementById("sidebar-profile-btn");
const viewTitleEl = document.getElementById("view-title");
const viewSubtitleEl = document.getElementById("view-subtitle");
const topbarNewTicketBtn = document.getElementById("topbar-new-ticket-btn");
const openAnalyticsLink = document.getElementById("open-analytics-link");
const viewAllTicketsBtn = document.getElementById("view-all-tickets-btn");

const userBar = document.getElementById("user-bar");
const userAvatarEl = document.getElementById("user-avatar");
const currentUserEmailEl = document.getElementById("current-user-email");
const currentUserRoleEl = document.getElementById("current-user-role");
const logoutBtn = document.getElementById("logout-btn");

// Settings & Profile view elements
const settingsPageSizeSelect = document.getElementById("settings-page-size");
const settingsResetPasswordBtn = document.getElementById("settings-reset-password-btn");
const themeChoiceButtons = Array.from(document.querySelectorAll(".segment-btn[data-theme-choice]"));

const profileAvatarLgEl = document.getElementById("profile-avatar-lg");
const profileUserEmailEl = document.getElementById("profile-user-email");
const profileRoleBadgeEl = document.getElementById("profile-role-badge");
const profileUserCreatedEl = document.getElementById("profile-user-created");
const profileOpenSettingsBtn = document.getElementById("profile-open-settings-btn");
const profileOpenTicketsBtn = document.getElementById("profile-open-tickets-btn");
const profileStatTotalEl = document.getElementById("profile-stat-total");
const profileStatOpenEl = document.getElementById("profile-stat-open");
const profileStatResolvedEl = document.getElementById("profile-stat-resolved");
const profileStatCriticalEl = document.getElementById("profile-stat-critical");

// Sign-out confirmation modal
const confirmModalBackdrop = document.getElementById("confirm-modal-backdrop");
const confirmModalTitleEl = document.getElementById("confirm-modal-title");
const confirmModalMessageEl = document.getElementById("confirm-modal-message");
const confirmCancelBtn = document.getElementById("confirm-cancel-btn");
const confirmAcceptBtn = document.getElementById("confirm-accept-btn");
let pendingConfirmAction = null;

// Dashboard top 4 stat cards
const cardTotalTicketsEl = document.getElementById("card-total-tickets");
const cardTotalSubEl = document.getElementById("card-total-sub");
const cardOpenTicketsEl = document.getElementById("card-open-tickets");
const cardResolvedTicketsEl = document.getElementById("card-resolved-tickets");
const cardCriticalTicketsEl = document.getElementById("card-critical-tickets");
const dashboardAdminStrip = document.getElementById("dashboard-admin-strip");
const dashAvgResEl = document.getElementById("dash-avg-res");
const recentTicketsTbody = document.getElementById("recent-tickets-tbody");

// Create ticket
const createForm = document.getElementById("create-ticket-form");
const titleInput = document.getElementById("ticket-title");
const descriptionInput = document.getElementById("ticket-description");
const charCounter = document.getElementById("char-counter");
const submitBtn = document.getElementById("submit-btn");
const aiPreviewStatusEl = document.getElementById("ai-preview-status");
const aiPreviewEmptyEl = document.getElementById("ai-preview-empty");
const aiPreviewLoadingEl = document.getElementById("ai-preview-loading");
const aiPreviewResultEl = document.getElementById("ai-preview-result");

// Tickets view
const ticketsTbody = document.getElementById("tickets-tbody");
const resultsCountEl = document.getElementById("results-count");
const filterSearch = document.getElementById("filter-search");
const filterStatus = document.getElementById("filter-status");
const filterCategory = document.getElementById("filter-category");
const filterPriority = document.getElementById("filter-priority");
const filterSentiment = document.getElementById("filter-sentiment");
const clearFiltersBtn = document.getElementById("clear-filters-btn");
const pageInfoEl = document.getElementById("page-info");
const pageSizeSelect = document.getElementById("page-size-select");
const prevPageBtn = document.getElementById("prev-page-btn");
const nextPageBtn = document.getElementById("next-page-btn");

// Analytics KPIs & charts
const kpiPositiveEl = document.getElementById("kpi-positive");
const kpiNeutralEl = document.getElementById("kpi-neutral");
const kpiNegativeEl = document.getElementById("kpi-negative");
const kpiNegativePctEl = document.getElementById("kpi-negative-pct");
const kpiTopEmotionEl = document.getElementById("kpi-top-emotion");
const kpiAvgResolutionEl = document.getElementById("kpi-avg-resolution");
const chartEmotionsEl = document.getElementById("chart-emotions");

// Ticket details slide-over drawer
const drawerBackdrop = document.getElementById("drawer-backdrop");
const ticketDrawer = document.getElementById("ticket-drawer");
const drawerCloseBtn = document.getElementById("drawer-close-btn");
const drawerTicketIdEl = document.getElementById("drawer-ticket-id");
const drawerTitleEl = document.getElementById("drawer-title");
const drawerBodyEl = document.getElementById("drawer-body");

// --- App State ---
let authMode = "login";
let currentUser = null;
let currentView = "dashboard";
let currentPage = 1;
let totalPages = 0;
let activeDrawerTicketId = null;
let latestAdminStats = null;
let chartInstances = {};
let bannerTimer = null;
let searchTimer = null;

// --- Theme Handling ---
function getThemePreference() {
  try {
    return localStorage.getItem(THEME_STORAGE_KEY) || "system";
  } catch {
    return "system";
  }
}

function resolveTheme(preference) {
  if (preference === "light" || preference === "dark") return preference;
  const prefersDark =
    window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  return prefersDark ? "dark" : "light";
}

function syncThemeChoiceButtons(preference) {
  for (const btn of themeChoiceButtons) {
    const active = btn.dataset.themeChoice === preference;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", String(active));
  }
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const isDark = theme === "dark";
  const actionLabel = isDark ? "Switch to light mode" : "Switch to dark mode";
  themeToggleBtn.setAttribute("aria-label", actionLabel);
  themeToggleBtn.setAttribute("title", actionLabel);
  themeToggleBtn.setAttribute("aria-pressed", String(isDark));
  if (authThemeToggleBtn) {
    authThemeToggleBtn.setAttribute("aria-label", actionLabel);
    authThemeToggleBtn.setAttribute("title", actionLabel);
    authThemeToggleBtn.setAttribute("aria-pressed", String(isDark));
  }
  syncThemeChoiceButtons(getThemePreference());
  if (latestAdminStats && isAdmin()) {
    renderAllCharts(latestAdminStats);
  }
}

function setThemePreference(preference) {
  try {
    if (preference === "system") {
      localStorage.removeItem(THEME_STORAGE_KEY);
    } else {
      localStorage.setItem(THEME_STORAGE_KEY, preference);
    }
  } catch {
    // Ignore storage errors.
  }
  applyTheme(resolveTheme(preference));
}

function toggleTheme() {
  const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  setThemePreference(nextTheme);
}

for (const btn of themeChoiceButtons) {
  btn.addEventListener("click", () => setThemePreference(btn.dataset.themeChoice));
}

themeToggleBtn.addEventListener("click", toggleTheme);
if (authThemeToggleBtn) {
  authThemeToggleBtn.addEventListener("click", toggleTheme);
}
applyTheme(document.documentElement.dataset.theme || "light");

// --- Workspace Defaults (Page Size) ---
function loadSavedPageSize() {
  try {
    const saved = localStorage.getItem(PAGE_SIZE_STORAGE_KEY);
    if (saved && ["5", "10", "20", "50"].includes(saved)) {
      pageSizeSelect.value = saved;
      settingsPageSizeSelect.value = saved;
      return;
    }
  } catch {
    // Ignore storage errors.
  }
  settingsPageSizeSelect.value = pageSizeSelect.value;
}

settingsPageSizeSelect.addEventListener("change", () => {
  const size = settingsPageSizeSelect.value;
  try {
    localStorage.setItem(PAGE_SIZE_STORAGE_KEY, size);
  } catch {
    // Ignore storage errors.
  }
  pageSizeSelect.value = size;
  currentPage = 1;
  if (currentUser) {
    fetchTickets().catch(() => {});
  }
  showBanner(`Default page size set to ${size} tickets.`, "success");
});
loadSavedPageSize();

// --- Helpers ---
function showBanner(message, type = "success") {
  feedbackBanner.textContent = message;
  feedbackBanner.className = `toast ${type}`;
  if (bannerTimer) clearTimeout(bannerTimer);
  bannerTimer = setTimeout(() => {
    feedbackBanner.className = "toast hidden";
  }, 4500);
}

function getToken() {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

function setToken(token) {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors.
  }
}

async function extractErrorMessage(response) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      return data.detail.map((err) => err.msg).join(" | ");
    }
  } catch {
    // Ignore parse errors.
  }
  return `Request failed (${response.status}).`;
}

async function apiFetch(url, options = {}) {
  const headers = Object.assign({}, options.headers || {});
  const token = getToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(url, { ...options, headers });
  if (
    response.status === 401 &&
    !url.startsWith("/auth/login") &&
    !url.startsWith("/auth/register")
  ) {
    setToken(null);
    currentUser = null;
    latestAdminStats = null;
    closeDrawer();
    updateViewForAuth();
    showBanner("Session expired or invalid. Please log in again.", "error");
    throw new Error("Unauthorized");
  }
  return response;
}

function createElement(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

function formatDate(isoString) {
  if (!isoString) return "—";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("en-US", {
    year: "numeric",
    month: "numeric",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
    hour12: true,
  });
}

function formatShortDate(isoString) {
  if (!isoString) return "—";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function formatAvgResolution(hours) {
  if (hours === null || hours === undefined) return "—";
  if (hours < 1) {
    const mins = Math.max(1, Math.round(hours * 60));
    return `${mins} min`;
  }
  if (hours >= 48) {
    return `${(hours / 24).toFixed(1)} days`;
  }
  return `${hours.toFixed(1)} hrs`;
}

function isAdmin() {
  return currentUser && currentUser.role === "admin";
}

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

// --- Navigation & Mobile Sidebar ---
function closeMobileSidebar() {
  sidebar.classList.remove("open");
  sidebarBackdrop.classList.add("hidden");
}

function switchView(view) {
  if (view === "analytics" && !isAdmin()) {
    view = "dashboard";
  }
  currentView = view;

  for (const panel of document.querySelectorAll(".view-panel")) {
    panel.classList.toggle("hidden", panel.id !== `view-${view}`);
  }
  for (const item of navItems) {
    item.classList.toggle("active", item.dataset.view === view);
  }
  if (sidebarProfileBtn) {
    sidebarProfileBtn.classList.toggle("active", view === "profile");
  }

  const meta = VIEW_META[view] || VIEW_META.dashboard;
  viewTitleEl.textContent = meta.title;
  viewSubtitleEl.textContent = meta.subtitle;
  closeMobileSidebar();

  if (view === "analytics" && latestAdminStats && isAdmin()) {
    renderAllCharts(latestAdminStats);
  }
}

for (const item of navItems) {
  item.addEventListener("click", () => switchView(item.dataset.view));
}

// Clicking the TIKUVO logo navigates back to the starting page (Dashboard / Login).
if (brandHomeBtn) {
  brandHomeBtn.addEventListener("click", () => {
    switchView("dashboard");
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
}
if (authBrandBtn) {
  authBrandBtn.addEventListener("click", () => setAuthMode("login"));
}
if (sidebarProfileBtn) {
  sidebarProfileBtn.addEventListener("click", () => switchView("profile"));
}
if (profileOpenSettingsBtn) {
  profileOpenSettingsBtn.addEventListener("click", () => switchView("settings"));
}
if (profileOpenTicketsBtn) {
  profileOpenTicketsBtn.addEventListener("click", () => switchView("tickets"));
}

topbarNewTicketBtn.addEventListener("click", () => switchView("create"));
viewAllTicketsBtn.addEventListener("click", () => switchView("tickets"));
openAnalyticsLink.addEventListener("click", () => switchView("analytics"));

function isMobileViewport() {
  return window.matchMedia && window.matchMedia("(max-width: 900px)").matches;
}

function setDesktopSidebarCollapsed(collapsed) {
  appWorkspace.classList.toggle("sidebar-collapsed", collapsed);
  sidebarOpenBtn.setAttribute("aria-expanded", String(!collapsed));
  if (sidebarCollapseBtn) {
    sidebarCollapseBtn.setAttribute("aria-expanded", String(!collapsed));
  }
  try {
    localStorage.setItem(SIDEBAR_STORAGE_KEY, collapsed ? "1" : "0");
  } catch {
    // Ignore storage errors.
  }
}

function loadSidebarState() {
  try {
    const collapsed = localStorage.getItem(SIDEBAR_STORAGE_KEY) === "1";
    appWorkspace.classList.toggle("sidebar-collapsed", collapsed);
    sidebarOpenBtn.setAttribute("aria-expanded", String(!collapsed));
    if (sidebarCollapseBtn) {
      sidebarCollapseBtn.setAttribute("aria-expanded", String(!collapsed));
    }
  } catch {
    // Ignore storage errors.
  }
}

if (sidebarCollapseBtn) {
  sidebarCollapseBtn.addEventListener("click", () => setDesktopSidebarCollapsed(true));
}

sidebarOpenBtn.addEventListener("click", () => {
  if (isMobileViewport()) {
    const willOpen = !sidebar.classList.contains("open");
    sidebar.classList.toggle("open", willOpen);
    sidebarBackdrop.classList.toggle("hidden", !willOpen);
    sidebarOpenBtn.setAttribute("aria-expanded", String(willOpen));
  } else {
    setDesktopSidebarCollapsed(false);
  }
});
sidebarCloseBtn.addEventListener("click", closeMobileSidebar);
sidebarBackdrop.addEventListener("click", closeMobileSidebar);
loadSidebarState();

// --- Auth UI ---
function setAuthMode(mode) {
  authMode = mode;
  const isLogin = mode === "login";
  const isRegister = mode === "register";
  const isForgot = mode === "forgot";
  const isReset = mode === "reset";

  authTabs.classList.toggle("hidden", isForgot || isReset);
  authNote.classList.toggle("hidden", isForgot || isReset);
  authForm.classList.toggle("hidden", !(isLogin || isRegister));
  forgotForm.classList.toggle("hidden", !isForgot);
  resetForm.classList.toggle("hidden", !isReset);
  forgotPasswordLink.classList.toggle("hidden", !isLogin);

  tabLogin.classList.toggle("active", isLogin);
  tabRegister.classList.toggle("active", isRegister);
  tabLogin.setAttribute("aria-selected", String(isLogin));
  tabRegister.setAttribute("aria-selected", String(isRegister));

  if (isLogin) {
    authHeading.textContent = "Sign in to TIKUVO";
    authSubheading.textContent = "Enter your credentials to access your TIKUVO support workspace.";
    authSubmitBtn.textContent = "Login";
    authPasswordInput.autocomplete = "current-password";
  } else if (isRegister) {
    authHeading.textContent = "Create your TIKUVO account";
    authSubheading.textContent = "Intelligent Support, Made Simple — submit and track tickets with AI.";
    authSubmitBtn.textContent = "Register";
    authPasswordInput.autocomplete = "new-password";
  } else if (isForgot) {
    authHeading.textContent = "Forgot password";
    authSubheading.textContent = "We will send a 6-digit verification code if your account exists.";
  } else if (isReset) {
    authHeading.textContent = "Enter reset code";
    authSubheading.textContent = "Enter the 6-digit code from your email and choose a new password.";
  }
}

function updateViewForAuth() {
  const loggedIn = Boolean(currentUser);
  authSection.classList.toggle("hidden", loggedIn);
  appWorkspace.classList.toggle("hidden", !loggedIn);
  userBar.classList.toggle("hidden", !loggedIn);

  if (loggedIn) {
    const admin = isAdmin();
    currentUserEmailEl.textContent = currentUser.email;
    const initial = currentUser.email.charAt(0).toUpperCase();
    userAvatarEl.textContent = initial;
    profileAvatarLgEl.textContent = initial;
    currentUserRoleEl.textContent = currentUser.role;
    currentUserRoleEl.className = `badge badge-role-${currentUser.role}`;
    profileUserEmailEl.textContent = currentUser.email;
    profileUserCreatedEl.textContent = formatDate(currentUser.created_at);
    profileRoleBadgeEl.textContent = currentUser.role;
    profileRoleBadgeEl.className = `badge badge-role-${currentUser.role}`;
    navAnalytics.classList.toggle("hidden", !admin);
    navGroupInsights.classList.toggle("hidden", !admin);
    dashboardAdminStrip.classList.toggle("hidden", !admin);
    cardTotalSubEl.textContent = admin ? "All tickets across workspace" : "Your submitted tickets";
    syncThemeChoiceButtons(getThemePreference());
    switchView(currentView);
  } else {
    ticketsTbody.replaceChildren();
    recentTicketsTbody.replaceChildren();
    destroyAllCharts();
    resetAiPreview();
    navAnalytics.classList.add("hidden");
    navGroupInsights.classList.add("hidden");
    dashboardAdminStrip.classList.add("hidden");
  }
}

tabLogin.addEventListener("click", () => setAuthMode("login"));
tabRegister.addEventListener("click", () => setAuthMode("register"));

forgotPasswordLink.addEventListener("click", () => {
  forgotEmailInput.value = authEmailInput.value.trim();
  setAuthMode("forgot");
});
haveCodeLink.addEventListener("click", () => {
  resetEmailInput.value = forgotEmailInput.value.trim();
  setAuthMode("reset");
});
resendCodeLink.addEventListener("click", () => {
  forgotEmailInput.value = resetEmailInput.value.trim();
  setAuthMode("forgot");
});
forgotBackLoginLink.addEventListener("click", () => setAuthMode("login"));
resetBackLoginLink.addEventListener("click", () => setAuthMode("login"));

forgotForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const email = forgotEmailInput.value.trim();
  if (!email) {
    showBanner("Please enter your account email.", "error");
    return;
  }

  forgotSubmitBtn.disabled = true;
  forgotSubmitBtn.textContent = "Sending...";
  try {
    const response = await fetch("/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    });
    if (!response.ok) throw new Error(await extractErrorMessage(response));
    const data = await response.json();
    resetEmailInput.value = email;
    resetOtpInput.value = "";
    resetNewPasswordInput.value = "";
    setAuthMode("reset");
    showBanner(data.message, "success");
  } catch (err) {
    showBanner(err.message || "Could not send reset code.", "error");
  } finally {
    forgotSubmitBtn.disabled = false;
    forgotSubmitBtn.textContent = "Send Reset Code";
  }
});

resetForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const email = resetEmailInput.value.trim();
  const otp = resetOtpInput.value.trim();
  const newPassword = resetNewPasswordInput.value;

  if (!email || !/^\d{6}$/.test(otp)) {
    showBanner("Enter your email and the 6-digit reset code.", "error");
    return;
  }
  if (newPassword.length < 8 || !newPassword.trim()) {
    showBanner("New password must be at least 8 non-blank characters.", "error");
    return;
  }

  resetSubmitBtn.disabled = true;
  resetSubmitBtn.textContent = "Resetting...";
  try {
    const response = await fetch("/auth/reset-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, otp, new_password: newPassword }),
    });
    if (!response.ok) throw new Error(await extractErrorMessage(response));
    const data = await response.json();
    authEmailInput.value = email;
    authPasswordInput.value = "";
    resetForm.reset();
    setAuthMode("login");
    showBanner(data.message, "success");
  } catch (err) {
    showBanner(err.message || "Could not reset password.", "error");
  } finally {
    resetSubmitBtn.disabled = false;
    resetSubmitBtn.textContent = "Reset Password";
  }
});

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const email = authEmailInput.value.trim();
  const password = authPasswordInput.value;
  if (!email || !password) {
    showBanner("Please enter both email and password.", "error");
    return;
  }

  authSubmitBtn.disabled = true;
  authSubmitBtn.textContent = authMode === "login" ? "Signing in..." : "Creating account...";
  try {
    const endpoint = authMode === "login" ? "/auth/login" : "/auth/register";
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    if (!response.ok) throw new Error(await extractErrorMessage(response));

    const data = await response.json();
    setToken(data.access_token);
    currentUser = data.user;
    currentPage = 1;
    currentView = "dashboard";
    authForm.reset();
    updateViewForAuth();
    showBanner(`Welcome to TIKUVO, ${currentUser.email}!`, "success");
    await refreshAll();
  } catch (err) {
    showBanner(err.message || "Authentication failed.", "error");
  } finally {
    authSubmitBtn.disabled = false;
    authSubmitBtn.textContent = authMode === "login" ? "Login" : "Register";
  }
});

async function handleSignOut(openForgotEmail = null) {
  try {
    await apiFetch("/auth/logout", { method: "POST" });
  } catch {
    // Still clear client-side session.
  }
  setToken(null);
  currentUser = null;
  latestAdminStats = null;
  currentPage = 1;
  currentView = "dashboard";
  closeDrawer();
  updateViewForAuth();
  if (openForgotEmail) {
    forgotEmailInput.value = openForgotEmail;
    setAuthMode("forgot");
    showBanner("Signed out. Request a reset code below.", "success");
  } else {
    showBanner("Signed out successfully.", "success");
  }
}

function openConfirmModal({ title, message, confirmLabel, onConfirm }) {
  confirmModalTitleEl.textContent = title;
  confirmModalMessageEl.textContent = message;
  confirmAcceptBtn.textContent = confirmLabel || "Confirm";
  pendingConfirmAction = onConfirm;
  confirmModalBackdrop.classList.remove("hidden");
  confirmCancelBtn.focus();
}

function closeConfirmModal() {
  pendingConfirmAction = null;
  confirmModalBackdrop.classList.add("hidden");
}

confirmCancelBtn.addEventListener("click", closeConfirmModal);
confirmModalBackdrop.addEventListener("click", (event) => {
  if (event.target === confirmModalBackdrop) closeConfirmModal();
});
confirmAcceptBtn.addEventListener("click", () => {
  const action = pendingConfirmAction;
  closeConfirmModal();
  if (typeof action === "function") action();
});

function confirmSignOut(openForgotEmail = null) {
  if (openForgotEmail) {
    openConfirmModal({
      title: "Sign out and reset password?",
      message:
        "You will be signed out of your current session and taken to the email OTP password reset screen.",
      confirmLabel: "Continue",
      onConfirm: () => handleSignOut(openForgotEmail),
    });
    return;
  }
  openConfirmModal({
    title: "Sign out of TIKUVO?",
    message:
      "Your current session token will be invalidated on the server. You will need to sign in again to access your tickets.",
    confirmLabel: "Sign out",
    onConfirm: () => handleSignOut(),
  });
}

logoutBtn.addEventListener("click", () => confirmSignOut());
if (sidebarSignoutBtn) {
  sidebarSignoutBtn.addEventListener("click", () => confirmSignOut());
}
if (settingsResetPasswordBtn) {
  settingsResetPasswordBtn.addEventListener("click", () => {
    const email = currentUser ? currentUser.email : "";
    confirmSignOut(email);
  });
}

// --- Charts (Chart.js with clean offline bar-chart fallback) ---
function destroyChart(key) {
  if (chartInstances[key]) {
    chartInstances[key].destroy();
    delete chartInstances[key];
  }
}

function destroyAllCharts() {
  for (const key of Object.keys(chartInstances)) {
    destroyChart(key);
  }
}

function barColorClass(label) {
  const key = label.toLowerCase();
  if (key === "positive" || key === "happy" || key === "satisfied") return "bar-fill bar-fill-positive";
  if (key === "negative" || key === "critical") return "bar-fill bar-fill-negative";
  if (key === "frustrated" || key === "angry" || key === "high") return "bar-fill bar-fill-orange";
  if (key === "worried" || key === "medium") return "bar-fill bar-fill-worried";
  if (key === "neutral" || key === "low") return "bar-fill bar-fill-neutral";
  return "bar-fill bar-fill-primary";
}

function renderFallbackBars(container, mapOrPairs, total) {
  container.replaceChildren();
  const entries = Array.isArray(mapOrPairs) ? mapOrPairs : Object.entries(mapOrPairs);
  if (entries.length === 0) {
    container.appendChild(createElement("p", "muted", "No data available yet."));
    return;
  }
  const denom = Math.max(total, 1);
  for (const [label, count] of entries) {
    const pct = total > 0 ? Math.round((count / denom) * 1000) / 10 : 0;
    const row = createElement("div", "bar-row");
    const labelRow = createElement("div", "bar-label-row");
    labelRow.appendChild(createElement("span", "", label));
    labelRow.appendChild(createElement("strong", "", `${count} (${pct}%)`));
    const track = createElement("div", "bar-track");
    const fill = createElement("div", barColorClass(label));
    fill.style.width = `${pct}%`;
    track.appendChild(fill);
    row.appendChild(labelRow);
    row.appendChild(track);
    container.appendChild(row);
  }
}

function renderChartOrFallback({ key, canvasId, fallbackId, config, fallbackPairs, total }) {
  const canvas = document.getElementById(canvasId);
  const fallback = document.getElementById(fallbackId);
  if (!canvas || !fallback) return;

  if (typeof window.Chart !== "function") {
    canvas.classList.add("hidden");
    fallback.classList.remove("hidden");
    renderFallbackBars(fallback, fallbackPairs, total);
    return;
  }

  canvas.classList.remove("hidden");
  fallback.classList.add("hidden");
  destroyChart(key);
  chartInstances[key] = new window.Chart(canvas.getContext("2d"), config);
}

function renderAllCharts(stats) {
  const textColor = cssVar("--text-secondary") || "#334155";
  const gridColor = cssVar("--border") || "#e2e8f0";
  const primaryColor = cssVar("--primary") || "#4f46e5";

  const trendLabels = (stats.monthly_trends || []).map((p) => p.month);
  const trendValues = (stats.monthly_trends || []).map((p) => p.count);
  const trendPairs = (stats.monthly_trends || []).map((p) => [p.month, p.count]);
  const trendMax = trendValues.reduce((acc, v) => Math.max(acc, v), 0);

  const lineConfig = {
    type: "line",
    data: {
      labels: trendLabels.length ? trendLabels : ["No data"],
      datasets: [
        {
          label: "Tickets Created",
          data: trendValues.length ? trendValues : [0],
          borderColor: primaryColor,
          backgroundColor: "rgba(99, 102, 241, 0.16)",
          borderWidth: 2.5,
          tension: 0.35,
          fill: true,
          pointRadius: 4,
          pointHoverRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: textColor }, grid: { color: gridColor } },
        y: { beginAtZero: true, ticks: { color: textColor, precision: 0 }, grid: { color: gridColor } },
      },
    },
  };

  const sentLabels = Object.keys(stats.by_sentiment);
  const sentValues = Object.values(stats.by_sentiment);
  const sentColors = [cssVar("--bar-pos"), cssVar("--bar-neu"), cssVar("--bar-neg")];

  const sentimentConfig = {
    type: "doughnut",
    data: {
      labels: sentLabels,
      datasets: [{ data: sentValues, backgroundColor: sentColors, borderWidth: 0 }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "62%",
      plugins: { legend: { position: "bottom", labels: { color: textColor } } },
    },
  };

  // Dashboard preview charts
  renderChartOrFallback({
    key: "dashTrends",
    canvasId: "canvas-dash-trends",
    fallbackId: "fallback-dash-trends",
    config: lineConfig,
    fallbackPairs: trendPairs,
    total: trendMax,
  });
  renderChartOrFallback({
    key: "dashSentiment",
    canvasId: "canvas-dash-sentiment",
    fallbackId: "fallback-dash-sentiment",
    config: sentimentConfig,
    fallbackPairs: stats.by_sentiment,
    total: stats.total,
  });

  // Full analytics charts
  renderChartOrFallback({
    key: "monthlyTrends",
    canvasId: "canvas-monthly-trends",
    fallbackId: "fallback-monthly-trends",
    config: lineConfig,
    fallbackPairs: trendPairs,
    total: trendMax,
  });
  renderChartOrFallback({
    key: "sentiment",
    canvasId: "canvas-sentiment",
    fallbackId: "chart-sentiment",
    config: sentimentConfig,
    fallbackPairs: stats.by_sentiment,
    total: stats.total,
  });

  const catLabels = Object.keys(stats.by_category);
  const catValues = Object.values(stats.by_category);
  renderChartOrFallback({
    key: "category",
    canvasId: "canvas-category",
    fallbackId: "fallback-category",
    config: {
      type: "doughnut",
      data: {
        labels: catLabels,
        datasets: [
          {
            data: catValues,
            backgroundColor: ["#6366f1", "#0ea5e9", "#8b5cf6", "#14b8a6", "#64748b"],
            borderWidth: 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "58%",
        plugins: { legend: { position: "bottom", labels: { color: textColor } } },
      },
    },
    fallbackPairs: stats.by_category,
    total: stats.total,
  });

  const prioLabels = ["Low", "Medium", "High", "Critical"];
  const prioValues = prioLabels.map((p) => stats.by_priority[p] ?? 0);
  renderChartOrFallback({
    key: "priority",
    canvasId: "canvas-priority",
    fallbackId: "fallback-priority",
    config: {
      type: "bar",
      data: {
        labels: prioLabels,
        datasets: [
          {
            label: "Tickets",
            data: prioValues,
            backgroundColor: [
              cssVar("--bar-neu"),
              cssVar("--bar-worried"),
              cssVar("--bar-orange"),
              cssVar("--bar-neg"),
            ],
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: textColor }, grid: { display: false } },
          y: { beginAtZero: true, ticks: { color: textColor, precision: 0 }, grid: { color: gridColor } },
        },
      },
    },
    fallbackPairs: prioLabels.map((p) => [p, stats.by_priority[p] ?? 0]),
    total: stats.total,
  });

  // Customer Emotions horizontal breakdown (always rendered)
  renderFallbackBars(chartEmotionsEl, stats.by_emotion, stats.total);
}

// --- Statistics Fetching ---
function updateTopCards(total, openCount, resolvedCount, criticalCount) {
  cardTotalTicketsEl.textContent = String(total);
  cardOpenTicketsEl.textContent = String(openCount);
  cardResolvedTicketsEl.textContent = String(resolvedCount);
  cardCriticalTicketsEl.textContent = String(criticalCount);
  profileStatTotalEl.textContent = String(total);
  profileStatOpenEl.textContent = String(openCount);
  profileStatResolvedEl.textContent = String(resolvedCount);
  profileStatCriticalEl.textContent = String(criticalCount);
}

async function fetchStats() {
  if (isAdmin()) {
    const response = await apiFetch("/stats");
    if (!response.ok) throw new Error(await extractErrorMessage(response));
    const stats = await response.json();
    latestAdminStats = stats;

    updateTopCards(
      stats.total,
      stats.by_status.Open ?? 0,
      stats.by_status.Resolved ?? 0,
      stats.by_priority.Critical ?? 0
    );

    const avgLabel = formatAvgResolution(stats.avg_resolution_hours);
    dashAvgResEl.textContent = `Avg Resolution: ${avgLabel}`;
    kpiAvgResolutionEl.textContent = avgLabel;
    kpiPositiveEl.textContent = String(stats.by_sentiment.Positive ?? 0);
    kpiNeutralEl.textContent = String(stats.by_sentiment.Neutral ?? 0);
    kpiNegativeEl.textContent = String(stats.by_sentiment.Negative ?? 0);
    kpiNegativePctEl.textContent = `${stats.negative_percentage ?? 0}%`;
    kpiTopEmotionEl.textContent = stats.most_common_emotion || "—";

    renderAllCharts(stats);
  } else {
    const response = await apiFetch("/tickets/summary");
    if (!response.ok) throw new Error(await extractErrorMessage(response));
    const summary = await response.json();
    updateTopCards(
      summary.total,
      summary.open_count,
      summary.resolved_count,
      summary.critical_count
    );
  }
}

// --- Ticket Table Rendering ---
function buildTicketRow(ticket) {
  const tr = createElement("tr");
  tr.addEventListener("click", () => openTicketDrawer(ticket));

  tr.appendChild(createElement("td", "muted", `#${ticket.id}`));

  // Title + triage source chip
  const titleTd = createElement("td");
  titleTd.appendChild(createElement("span", "cell-title-main", ticket.title));
  const sub = createElement("div", "cell-title-sub");
  sub.appendChild(
    createElement("span", `badge badge-source-${ticket.triage_source}`, ticket.triage_source)
  );
  if (isAdmin()) {
    sub.appendChild(createElement("span", "", ticket.owner_email || "Legacy"));
  }
  titleTd.appendChild(sub);
  tr.appendChild(titleTd);

  // Category
  const catTd = createElement("td");
  catTd.appendChild(createElement("span", "badge badge-category", ticket.category));
  tr.appendChild(catTd);

  // Priority + AI recommended indicator when overridden
  const prioTd = createElement("td");
  const prioStack = createElement("div", "cell-stack");
  prioStack.appendChild(
    createElement("span", `badge badge-priority-${ticket.priority.toLowerCase()}`, ticket.priority)
  );
  const recPrio = ticket.recommended_priority || ticket.priority;
  if (recPrio !== ticket.priority) {
    prioStack.appendChild(
      createElement("span", "badge badge-rec-priority-override", `AI Rec: ${recPrio}`)
    );
  }
  prioTd.appendChild(prioStack);
  tr.appendChild(prioTd);

  // Sentiment + Customer emotion
  const sentTd = createElement("td");
  const sentStack = createElement("div", "cell-stack");
  const sentVal = ticket.sentiment || "Neutral";
  sentStack.appendChild(
    createElement("span", `badge badge-sentiment-${sentVal.toLowerCase()}`, sentVal)
  );
  const emoVal = ticket.customer_emotion || "Neutral";
  sentStack.appendChild(
    createElement("span", `badge badge-emotion-${emoVal.toLowerCase()}`, emoVal)
  );
  sentTd.appendChild(sentStack);
  tr.appendChild(sentTd);

  // Status
  const statusTd = createElement("td");
  const statusCls = `badge badge-status-${ticket.status.toLowerCase().replace(/\s+/g, "-")}`;
  statusTd.appendChild(createElement("span", statusCls, ticket.status));
  tr.appendChild(statusTd);

  // Created date (converted from UTC marker to local date)
  tr.appendChild(createElement("td", "muted", formatShortDate(ticket.created_at)));

  // Action button
  const actionTd = createElement("td");
  const viewBtn = createElement("button", "btn btn-secondary btn-sm", "View Details");
  viewBtn.type = "button";
  viewBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    openTicketDrawer(ticket);
  });
  actionTd.appendChild(viewBtn);
  tr.appendChild(actionTd);

  return tr;
}

function renderEmptyTable(tbody, message) {
  tbody.replaceChildren();
  const tr = createElement("tr");
  const td = createElement("td", "empty-cell", message);
  td.colSpan = 8;
  tr.appendChild(td);
  tbody.appendChild(tr);
}

// --- Ticket Details Slide-Over Drawer ---
function buildSelect(options, selectedValue, ariaLabel) {
  const select = createElement("select");
  select.setAttribute("aria-label", ariaLabel);
  for (const opt of options) {
    const optionEl = createElement("option", "", opt);
    optionEl.value = opt;
    if (opt === selectedValue) optionEl.selected = true;
    select.appendChild(optionEl);
  }
  return select;
}

function formatHistoryEntry(entry) {
  if (entry.field_name === "created") {
    return `Ticket created (status: ${entry.new_value})`;
  }
  const oldVal = entry.old_value ?? "(none)";
  return `${entry.field_name}: ${oldVal} → ${entry.new_value}`;
}

function openTicketDrawer(ticket) {
  activeDrawerTicketId = ticket.id;
  drawerTicketIdEl.textContent = `Ticket #${ticket.id} · ${ticket.owner_email || "Legacy (no owner)"}`;
  drawerTitleEl.textContent = ticket.title;
  drawerBodyEl.replaceChildren();

  // Top badges
  const badgeRow = createElement("div", "detail-badges");
  const statusCls = `badge badge-status-${ticket.status.toLowerCase().replace(/\s+/g, "-")}`;
  badgeRow.appendChild(createElement("span", statusCls, ticket.status));
  badgeRow.appendChild(
    createElement("span", `badge badge-priority-${ticket.priority.toLowerCase()}`, ticket.priority)
  );
  badgeRow.appendChild(createElement("span", "badge badge-category", ticket.category));
  badgeRow.appendChild(
    createElement("span", `badge badge-source-${ticket.triage_source}`, ticket.triage_source)
  );
  drawerBodyEl.appendChild(badgeRow);

  // AI Summary
  const sumSec = createElement("div", "detail-section");
  sumSec.appendChild(createElement("h3", "", "TIKUVO AI Summary"));
  sumSec.appendChild(createElement("div", "summary-callout", ticket.summary));
  drawerBodyEl.appendChild(sumSec);

  // Key metadata grid (Sentiment, Emotion, Recommended Priority, Timestamps)
  const metaSec = createElement("div", "detail-section");
  metaSec.appendChild(createElement("h3", "", "Sentiment & Priority Insights"));
  const grid = createElement("div", "detail-grid");

  const sentVal = ticket.sentiment || "Neutral";
  const sentCard = createElement("div", "detail-kv");
  sentCard.appendChild(createElement("span", "detail-kv-label", "Sentiment"));
  const scoreSuffix =
    ticket.sentiment_score !== null && ticket.sentiment_score !== undefined
      ? ` (${ticket.sentiment_score.toFixed(2)})`
      : "";
  sentCard.appendChild(
    createElement("span", `badge badge-sentiment-${sentVal.toLowerCase()}`, `${sentVal}${scoreSuffix}`)
  );
  grid.appendChild(sentCard);

  const emoVal = ticket.customer_emotion || "Neutral";
  const emoCard = createElement("div", "detail-kv");
  emoCard.appendChild(createElement("span", "detail-kv-label", "Customer Emotion"));
  emoCard.appendChild(
    createElement("span", `badge badge-emotion-${emoVal.toLowerCase()}`, emoVal)
  );
  grid.appendChild(emoCard);

  const recPrio = ticket.recommended_priority || ticket.priority;
  const recCard = createElement("div", "detail-kv");
  recCard.appendChild(createElement("span", "detail-kv-label", "AI Recommended Priority"));
  recCard.appendChild(
    createElement(
      "span",
      `badge badge-priority-${recPrio.toLowerCase()}`,
      recPrio
    )
  );
  grid.appendChild(recCard);

  const timeCard = createElement("div", "detail-kv");
  timeCard.appendChild(createElement("span", "detail-kv-label", "Created / Updated"));
  timeCard.appendChild(createElement("span", "muted", `${formatDate(ticket.created_at)}`));
  timeCard.appendChild(createElement("span", "muted", `Updated: ${formatDate(ticket.updated_at)}`));
  grid.appendChild(timeCard);

  metaSec.appendChild(grid);
  drawerBodyEl.appendChild(metaSec);

  // Full description
  const descSec = createElement("div", "detail-section");
  descSec.appendChild(createElement("h3", "", "Full Description"));
  descSec.appendChild(createElement("div", "description-box", ticket.description));
  drawerBodyEl.appendChild(descSec);

  // Admin management controls
  if (isAdmin()) {
    const adminSec = createElement("div", "detail-section");
    adminSec.appendChild(createElement("h3", "", "Admin Controls"));
    const panel = createElement("div", "drawer-admin-panel");

    const row = createElement("div", "drawer-admin-row");
    const catWrap = createElement("div");
    catWrap.appendChild(createElement("label", "", "Category"));
    const categorySelect = buildSelect(CATEGORIES, ticket.category, "Ticket category");
    catWrap.appendChild(categorySelect);

    const prioWrap = createElement("div");
    prioWrap.appendChild(createElement("label", "", "Priority"));
    const prioritySelect = buildSelect(PRIORITIES, ticket.priority, "Ticket priority");
    prioWrap.appendChild(prioritySelect);
    row.appendChild(catWrap);
    row.appendChild(prioWrap);
    panel.appendChild(row);

    const actions = createElement("div", "drawer-admin-actions");
    const saveBtn = createElement("button", "btn btn-secondary btn-sm", "Save Labels");
    saveBtn.type = "button";
    saveBtn.addEventListener("click", () => {
      updateTicket(ticket.id, {
        category: categorySelect.value,
        priority: prioritySelect.value,
      });
    });

    const nextStatus = NEXT_STATUS[ticket.status];
    const statusBtn = createElement(
      "button",
      "btn btn-primary btn-sm",
      nextStatus ? `Mark ${nextStatus}` : "Resolved"
    );
    statusBtn.type = "button";
    if (!nextStatus) {
      statusBtn.disabled = true;
    } else {
      statusBtn.addEventListener("click", () => updateTicket(ticket.id, { status: nextStatus }));
    }

    const deleteBtn = createElement("button", "btn btn-danger btn-sm", "Delete");
    deleteBtn.type = "button";
    deleteBtn.addEventListener("click", () => deleteTicket(ticket.id));

    actions.appendChild(saveBtn);
    actions.appendChild(statusBtn);
    actions.appendChild(deleteBtn);
    panel.appendChild(actions);
    adminSec.appendChild(panel);
    drawerBodyEl.appendChild(adminSec);
  }

  // History timeline
  const histSec = createElement("div", "detail-section");
  const history = Array.isArray(ticket.history) ? ticket.history : [];
  histSec.appendChild(createElement("h3", "", `Ticket History Timeline (${history.length})`));

  if (history.length === 0) {
    histSec.appendChild(createElement("p", "muted", "No history recorded yet."));
  } else {
    const timeline = createElement("ul", "timeline");
    for (const entry of history) {
      const item = createElement("li", "timeline-item");
      item.appendChild(createElement("div", "timeline-title", formatHistoryEntry(entry)));
      const actor = entry.changed_by_email || "unknown";
      item.appendChild(
        createElement("div", "timeline-meta", `${actor} · ${formatDate(entry.changed_at)}`)
      );
      timeline.appendChild(item);
    }
    histSec.appendChild(timeline);
  }
  drawerBodyEl.appendChild(histSec);

  drawerBackdrop.classList.remove("hidden");
  ticketDrawer.classList.remove("hidden");
}

function closeDrawer() {
  activeDrawerTicketId = null;
  drawerBackdrop.classList.add("hidden");
  ticketDrawer.classList.add("hidden");
}

drawerCloseBtn.addEventListener("click", closeDrawer);
drawerBackdrop.addEventListener("click", closeDrawer);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    closeConfirmModal();
    closeDrawer();
    closeMobileSidebar();
  }
});

// --- Data Fetching ---
function buildFilterQueryString() {
  const params = new URLSearchParams();
  params.set("page", String(currentPage));
  params.set("page_size", pageSizeSelect.value);
  if (filterStatus.value) params.set("status", filterStatus.value);
  if (filterCategory.value) params.set("category", filterCategory.value);
  if (filterPriority.value) params.set("priority", filterPriority.value);
  if (filterSentiment.value) params.set("sentiment", filterSentiment.value);
  if (filterSearch.value.trim()) params.set("search", filterSearch.value.trim());
  return `?${params.toString()}`;
}

function updatePaginationControls(data) {
  totalPages = data.total_pages;
  resultsCountEl.textContent = `${data.total} total`;
  if (data.total === 0) {
    pageInfoEl.textContent = "No results";
    prevPageBtn.disabled = true;
    nextPageBtn.disabled = true;
    return;
  }
  pageInfoEl.textContent = `Page ${data.page} of ${data.total_pages}`;
  prevPageBtn.disabled = data.page <= 1;
  nextPageBtn.disabled = data.page >= data.total_pages;
}

async function fetchTickets() {
  const response = await apiFetch(`/tickets${buildFilterQueryString()}`);
  if (!response.ok) throw new Error(await extractErrorMessage(response));
  const data = await response.json();

  if (data.items.length === 0 && currentPage > 1 && data.total > 0) {
    currentPage = Math.max(1, data.total_pages);
    return fetchTickets();
  }

  updatePaginationControls(data);
  ticketsTbody.replaceChildren();
  if (data.items.length === 0) {
    renderEmptyTable(ticketsTbody, "No tickets match the current filters.");
    return;
  }
  for (const ticket of data.items) {
    ticketsTbody.appendChild(buildTicketRow(ticket));
  }
}

async function fetchRecentTickets() {
  const response = await apiFetch("/tickets?page=1&page_size=5");
  if (!response.ok) throw new Error(await extractErrorMessage(response));
  const data = await response.json();
  recentTicketsTbody.replaceChildren();
  if (data.items.length === 0) {
    renderEmptyTable(recentTicketsTbody, "No tickets yet. Submit your first ticket to get started!");
    return;
  }
  for (const ticket of data.items) {
    recentTicketsTbody.appendChild(buildTicketRow(ticket));
  }
}

async function refreshAll() {
  if (!currentUser) return;
  try {
    await Promise.all([fetchStats(), fetchTickets(), fetchRecentTickets()]);
  } catch (err) {
    if (err.message !== "Unauthorized") {
      showBanner(err.message || "Failed to load dashboard data.", "error");
    }
  }
}

async function updateTicket(ticketId, payload) {
  try {
    const response = await apiFetch(`/tickets/${ticketId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) throw new Error(await extractErrorMessage(response));
    const updated = await response.json();
    showBanner(`Ticket #${ticketId} updated.`, "success");
    if (activeDrawerTicketId === ticketId) {
      openTicketDrawer(updated);
    }
    await refreshAll();
  } catch (err) {
    if (err.message !== "Unauthorized") {
      showBanner(err.message || "Could not update ticket.", "error");
    }
  }
}

async function deleteTicket(ticketId) {
  const confirmed = window.confirm(`Delete ticket #${ticketId}? This cannot be undone.`);
  if (!confirmed) return;

  try {
    const response = await apiFetch(`/tickets/${ticketId}`, { method: "DELETE" });
    if (!response.ok) throw new Error(await extractErrorMessage(response));
    closeDrawer();
    showBanner(`Ticket #${ticketId} deleted.`, "success");
    await refreshAll();
  } catch (err) {
    if (err.message !== "Unauthorized") {
      showBanner(err.message || "Could not delete ticket.", "error");
    }
  }
}

// --- AI Analysis Preview Panel (New Ticket Page) ---
function resetAiPreview() {
  aiPreviewStatusEl.textContent = "Waiting";
  aiPreviewStatusEl.className = "badge badge-preview-idle";
  aiPreviewEmptyEl.classList.remove("hidden");
  aiPreviewLoadingEl.classList.add("hidden");
  aiPreviewResultEl.classList.add("hidden");
  aiPreviewResultEl.replaceChildren();
}

function setAiPreviewLoading() {
  aiPreviewStatusEl.textContent = "Analyzing...";
  aiPreviewStatusEl.className = "badge badge-preview-busy";
  aiPreviewEmptyEl.classList.add("hidden");
  aiPreviewLoadingEl.classList.remove("hidden");
  aiPreviewResultEl.classList.add("hidden");
  aiPreviewResultEl.replaceChildren();
}

function renderAiPreviewResult(ticket) {
  aiPreviewStatusEl.textContent = ticket.triage_source === "ai" ? "AI Analyzed" : "rule-based";
  aiPreviewStatusEl.className = `badge badge-source-${ticket.triage_source}`;

  aiPreviewEmptyEl.classList.add("hidden");
  aiPreviewLoadingEl.classList.add("hidden");
  aiPreviewResultEl.replaceChildren();

  // Ticket header row
  const metaRow = createElement("div", "ai-result-meta");
  metaRow.appendChild(createElement("span", "muted", `Ticket #${ticket.id} created`));
  metaRow.appendChild(
    createElement("span", `badge badge-status-${ticket.status.toLowerCase().replace(/\s+/g, "-")}`, ticket.status)
  );
  aiPreviewResultEl.appendChild(metaRow);
  aiPreviewResultEl.appendChild(createElement("h3", "ai-result-title", ticket.title));

  // AI-generated summary
  const summarySec = createElement("div", "detail-section");
  summarySec.appendChild(createElement("h3", "", "TIKUVO AI Summary"));
  summarySec.appendChild(createElement("div", "summary-callout", ticket.summary));
  aiPreviewResultEl.appendChild(summarySec);

  // 2x2 grid: Sentiment, Customer Emotion, Recommended Priority, Category
  const grid = createElement("div", "ai-result-grid");

  const sentCard = createElement("div", "detail-kv");
  sentCard.appendChild(createElement("span", "detail-kv-label", "Sentiment"));
  const sentVal = ticket.sentiment || "Neutral";
  const scoreText =
    ticket.sentiment_score !== null && ticket.sentiment_score !== undefined
      ? ` (${ticket.sentiment_score.toFixed(2)})`
      : "";
  sentCard.appendChild(
    createElement("span", `badge badge-sentiment-${sentVal.toLowerCase()}`, `${sentVal}${scoreText}`)
  );
  grid.appendChild(sentCard);

  const emoCard = createElement("div", "detail-kv");
  emoCard.appendChild(createElement("span", "detail-kv-label", "Customer Emotion"));
  const emoVal = ticket.customer_emotion || "Neutral";
  emoCard.appendChild(createElement("span", `badge badge-emotion-${emoVal.toLowerCase()}`, emoVal));
  grid.appendChild(emoCard);

  const prioCard = createElement("div", "detail-kv");
  prioCard.appendChild(createElement("span", "detail-kv-label", "Recommended Priority"));
  const recPrio = ticket.recommended_priority || ticket.priority;
  prioCard.appendChild(createElement("span", `badge badge-priority-${recPrio.toLowerCase()}`, recPrio));
  grid.appendChild(prioCard);

  const catCard = createElement("div", "detail-kv");
  catCard.appendChild(createElement("span", "detail-kv-label", "Ticket Category"));
  catCard.appendChild(createElement("span", "badge badge-category", ticket.category));
  grid.appendChild(catCard);

  aiPreviewResultEl.appendChild(grid);

  // Action buttons
  const actions = createElement("div", "ai-result-actions");
  const detailsBtn = createElement("button", "btn btn-primary btn-sm", "View Full Details");
  detailsBtn.type = "button";
  detailsBtn.addEventListener("click", () => openTicketDrawer(ticket));

  const listBtn = createElement("button", "btn btn-secondary btn-sm", "Go to Tickets");
  listBtn.type = "button";
  listBtn.addEventListener("click", () => switchView("tickets"));

  actions.appendChild(detailsBtn);
  actions.appendChild(listBtn);
  aiPreviewResultEl.appendChild(actions);

  // Re-trigger subtle reveal animation cleanly
  aiPreviewResultEl.classList.remove("hidden");
}

// --- Create Ticket Form ---
descriptionInput.addEventListener("input", () => {
  charCounter.textContent = `${descriptionInput.value.length} / 2000`;
});

createForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const title = titleInput.value.trim();
  const description = descriptionInput.value.trim();
  if (!title || !description) {
    showBanner("Title and description cannot be blank.", "error");
    return;
  }

  submitBtn.disabled = true;
  submitBtn.textContent = "Triaging...";
  setAiPreviewLoading();
  try {
    const response = await apiFetch("/tickets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, description }),
    });
    if (!response.ok) throw new Error(await extractErrorMessage(response));
    const created = await response.json();
    createForm.reset();
    charCounter.textContent = "0 / 2000";
    currentPage = 1;
    // Display the actual backend AI analysis directly in the right-hand preview panel.
    renderAiPreviewResult(created);
    showBanner(
      `Ticket #${created.id} created (${created.category} / ${created.priority} / ${created.sentiment}).`,
      "success"
    );
    await refreshAll();
  } catch (err) {
    resetAiPreview();
    if (err.message !== "Unauthorized") {
      showBanner(err.message || "Could not create ticket.", "error");
    }
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Submit Ticket";
  }
});

// --- Filter & Pagination Listeners ---
function onFilterChange() {
  currentPage = 1;
  fetchTickets().catch((err) => {
    if (err.message !== "Unauthorized") showBanner(err.message, "error");
  });
}

filterStatus.addEventListener("change", onFilterChange);
filterCategory.addEventListener("change", onFilterChange);
filterPriority.addEventListener("change", onFilterChange);
filterSentiment.addEventListener("change", onFilterChange);
pageSizeSelect.addEventListener("change", onFilterChange);

filterSearch.addEventListener("input", () => {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(onFilterChange, 250);
});

clearFiltersBtn.addEventListener("click", () => {
  filterSearch.value = "";
  filterStatus.value = "";
  filterCategory.value = "";
  filterPriority.value = "";
  filterSentiment.value = "";
  currentPage = 1;
  fetchTickets().catch((err) => {
    if (err.message !== "Unauthorized") showBanner(err.message, "error");
  });
});

prevPageBtn.addEventListener("click", () => {
  if (currentPage > 1) {
    currentPage -= 1;
    fetchTickets().catch((err) => {
      if (err.message !== "Unauthorized") showBanner(err.message, "error");
    });
  }
});

nextPageBtn.addEventListener("click", () => {
  if (currentPage < totalPages) {
    currentPage += 1;
    fetchTickets().catch((err) => {
      if (err.message !== "Unauthorized") showBanner(err.message, "error");
    });
  }
});

// --- Startup ---
async function initApp() {
  setAuthMode("login");
  const token = getToken();
  if (!token) {
    updateViewForAuth();
    return;
  }

  try {
    const response = await apiFetch("/auth/me");
    if (!response.ok) {
      setToken(null);
      currentUser = null;
      updateViewForAuth();
      return;
    }
    currentUser = await response.json();
    updateViewForAuth();
    await refreshAll();
  } catch {
    updateViewForAuth();
  }
}

initApp();
