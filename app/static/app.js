/*
 * Support Ticket Triage System - Frontend JavaScript
 *
 * Security note: All dynamic/user-supplied text is rendered using DOM APIs
 * (document.createElement + textContent) instead of innerHTML so that HTML
 * or <script> tags submitted in tickets can never execute (prevents XSS).
 */

const CATEGORIES = ["Billing", "Technical", "Account", "Delivery", "Other"];
const PRIORITIES = ["High", "Medium", "Low"];
const NEXT_STATUS = {
  Open: "In Progress",
  "In Progress": "Resolved",
};
const TOKEN_STORAGE_KEY = "auth_token";
const THEME_STORAGE_KEY = "theme";

// DOM references
const themeToggleBtn = document.getElementById("theme-toggle-btn");
const feedbackBanner = document.getElementById("feedback-banner");

const userBar = document.getElementById("user-bar");
const currentUserEmailEl = document.getElementById("current-user-email");
const currentUserRoleEl = document.getElementById("current-user-role");
const logoutBtn = document.getElementById("logout-btn");

const authSection = document.getElementById("auth-section");
const authTabs = document.querySelector(".auth-tabs");
const tabLogin = document.getElementById("tab-login");
const tabRegister = document.getElementById("tab-register");
const authHeading = document.getElementById("auth-heading");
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

const appWorkspace = document.getElementById("app-workspace");
const statsSection = document.getElementById("stats-section");
const totalCountEl = document.getElementById("total-count");
const statsStatusEl = document.getElementById("stats-status");
const statsCategoryEl = document.getElementById("stats-category");
const statsPriorityEl = document.getElementById("stats-priority");

const createForm = document.getElementById("create-ticket-form");
const titleInput = document.getElementById("ticket-title");
const descriptionInput = document.getElementById("ticket-description");
const charCounter = document.getElementById("char-counter");
const submitBtn = document.getElementById("submit-btn");

const filterSearch = document.getElementById("filter-search");
const filterStatus = document.getElementById("filter-status");
const filterCategory = document.getElementById("filter-category");
const filterPriority = document.getElementById("filter-priority");
const clearFiltersBtn = document.getElementById("clear-filters-btn");

const ticketListEl = document.getElementById("ticket-list");
const resultsCountEl = document.getElementById("results-count");
const pageInfoEl = document.getElementById("page-info");
const pageSizeSelect = document.getElementById("page-size-select");
const prevPageBtn = document.getElementById("prev-page-btn");
const nextPageBtn = document.getElementById("next-page-btn");

// App state
let authMode = "login"; // "login" | "register"
let currentUser = null;
let currentPage = 1;
let totalPages = 0;
let bannerTimer = null;
let searchTimer = null;

// --- Theme handling (follows system preference on first visit, remembers toggle) ---
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const isDark = theme === "dark";
  themeToggleBtn.textContent = isDark ? "Light Mode" : "Dark Mode";
  themeToggleBtn.setAttribute("aria-pressed", String(isDark));
}

themeToggleBtn.addEventListener("click", () => {
  const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  try {
    localStorage.setItem(THEME_STORAGE_KEY, nextTheme);
  } catch {
    // Ignore storage errors (e.g., restricted browsing mode).
  }
  applyTheme(nextTheme);
});

// Sync initial button label with the theme chosen in <head>.
applyTheme(document.documentElement.dataset.theme || "light");

// --- Shared helpers ---
function showBanner(message, type = "success") {
  feedbackBanner.textContent = message;
  feedbackBanner.className = `banner ${type}`;

  if (bannerTimer) {
    clearTimeout(bannerTimer);
  }
  bannerTimer = setTimeout(() => {
    feedbackBanner.className = "banner hidden";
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
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      return data.detail.map((err) => err.msg).join(" | ");
    }
  } catch {
    // Ignore JSON parse errors.
  }
  return `Request failed (${response.status}).`;
}

/**
 * Wrapper around fetch() that attaches the JWT Bearer header and handles 401 expiry.
 */
async function apiFetch(url, options = {}) {
  const headers = Object.assign({}, options.headers || {});
  const token = getToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(url, { ...options, headers });
  if (response.status === 401 && !url.startsWith("/auth/login") && !url.startsWith("/auth/register")) {
    setToken(null);
    currentUser = null;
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
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return isoString;
  }
  return date.toLocaleString();
}

function isAdmin() {
  return currentUser && currentUser.role === "admin";
}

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
    authHeading.textContent = "Sign in to your account";
    authSubmitBtn.textContent = "Login";
    authPasswordInput.autocomplete = "current-password";
  } else if (isRegister) {
    authHeading.textContent = "Create a user account";
    authSubmitBtn.textContent = "Register";
    authPasswordInput.autocomplete = "new-password";
  } else if (isForgot) {
    authHeading.textContent = "Forgot password";
  } else if (isReset) {
    authHeading.textContent = "Enter reset code";
  }
}

function updateViewForAuth() {
  const loggedIn = Boolean(currentUser);
  authSection.classList.toggle("hidden", loggedIn);
  appWorkspace.classList.toggle("hidden", !loggedIn);
  userBar.classList.toggle("hidden", !loggedIn);

  if (loggedIn) {
    currentUserEmailEl.textContent = currentUser.email;
    currentUserRoleEl.textContent = currentUser.role;
    currentUserRoleEl.className = `badge badge-role-${currentUser.role}`;
    statsSection.classList.toggle("hidden", !isAdmin());
  } else {
    ticketListEl.replaceChildren();
    statsSection.classList.add("hidden");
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
    if (!response.ok) {
      throw new Error(await extractErrorMessage(response));
    }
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
    if (!response.ok) {
      throw new Error(await extractErrorMessage(response));
    }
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
    if (!response.ok) {
      throw new Error(await extractErrorMessage(response));
    }

    const data = await response.json();
    setToken(data.access_token);
    currentUser = data.user;
    currentPage = 1;
    authForm.reset();
    updateViewForAuth();
    showBanner(`Welcome, ${currentUser.email}!`, "success");
    await refreshAll();
  } catch (err) {
    showBanner(err.message || "Authentication failed.", "error");
  } finally {
    authSubmitBtn.disabled = false;
    authSubmitBtn.textContent = authMode === "login" ? "Login" : "Register";
  }
});

logoutBtn.addEventListener("click", async () => {
  try {
    await apiFetch("/auth/logout", { method: "POST" });
  } catch {
    // Still clear client-side session even if token was already expired.
  }
  setToken(null);
  currentUser = null;
  currentPage = 1;
  updateViewForAuth();
  showBanner("Logged out successfully.", "success");
});

// --- Dashboard stats (admin only) ---
function renderStatGroup(container, countsMap) {
  container.replaceChildren();
  for (const [label, count] of Object.entries(countsMap)) {
    const row = createElement("div", "stat-row");
    row.appendChild(createElement("span", "", label));
    row.appendChild(createElement("span", "stat-value", String(count)));
    container.appendChild(row);
  }
}

async function fetchStats() {
  if (!isAdmin()) return;
  const response = await apiFetch("/stats");
  if (!response.ok) {
    throw new Error(await extractErrorMessage(response));
  }
  const stats = await response.json();
  totalCountEl.textContent = `Total: ${stats.total}`;
  renderStatGroup(statsStatusEl, stats.by_status);
  renderStatGroup(statsCategoryEl, stats.by_category);
  renderStatGroup(statsPriorityEl, stats.by_priority);
}

// --- Tickets, history & pagination ---
function buildFilterQueryString() {
  const params = new URLSearchParams();
  params.set("page", String(currentPage));
  params.set("page_size", pageSizeSelect.value);
  if (filterStatus.value) params.set("status", filterStatus.value);
  if (filterCategory.value) params.set("category", filterCategory.value);
  if (filterPriority.value) params.set("priority", filterPriority.value);
  if (filterSearch.value.trim()) params.set("search", filterSearch.value.trim());
  return `?${params.toString()}`;
}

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
    return `Created (status: ${entry.new_value})`;
  }
  const oldVal = entry.old_value ?? "(none)";
  return `${entry.field_name}: ${oldVal} → ${entry.new_value}`;
}

function renderHistorySection(history) {
  const entries = Array.isArray(history) ? history : [];
  const details = createElement("details", "ticket-details");
  details.appendChild(createElement("summary", "", `History (${entries.length})`));

  if (entries.length === 0) {
    details.appendChild(createElement("p", "muted", "No history recorded yet."));
    return details;
  }

  const list = createElement("ul", "history-list");
  for (const entry of entries) {
    const item = createElement("li", "history-item");
    item.appendChild(createElement("span", "", formatHistoryEntry(entry)));
    const actor = entry.changed_by_email || "unknown";
    item.appendChild(
      createElement("span", "history-meta", `${actor} · ${formatDate(entry.changed_at)}`)
    );
    list.appendChild(item);
  }
  details.appendChild(list);
  return details;
}

function renderTicketCard(ticket) {
  const card = createElement("article", "ticket-card");

  const top = createElement("div", "ticket-top");
  const headingBox = createElement("div");
  headingBox.appendChild(createElement("h3", "ticket-title", `#${ticket.id} — ${ticket.title}`));

  const ownerText = ticket.owner_email || "Legacy (no owner)";
  const metaParts = [
    `Created: ${formatDate(ticket.created_at)}`,
    `Updated: ${formatDate(ticket.updated_at)}`,
  ];
  if (isAdmin()) {
    metaParts.push(`Owner: ${ownerText}`);
  }
  headingBox.appendChild(createElement("div", "ticket-meta", metaParts.join(" · ")));

  const badges = createElement("div", "badges");
  const statusCls = `badge badge-status-${ticket.status.toLowerCase().replace(/\s+/g, "-")}`;
  badges.appendChild(createElement("span", statusCls, ticket.status));
  badges.appendChild(
    createElement("span", `badge badge-priority-${ticket.priority.toLowerCase()}`, ticket.priority)
  );
  badges.appendChild(createElement("span", "badge badge-category", ticket.category));
  badges.appendChild(
    createElement("span", `badge badge-source-${ticket.triage_source}`, ticket.triage_source)
  );

  top.appendChild(headingBox);
  top.appendChild(badges);
  card.appendChild(top);

  // 2-line summary
  card.appendChild(createElement("div", "ticket-summary", ticket.summary));

  // Full description
  const descDetails = createElement("details", "ticket-details");
  descDetails.appendChild(createElement("summary", "", "View full description"));
  descDetails.appendChild(createElement("p", "ticket-description-body", ticket.description));
  card.appendChild(descDetails);

  // Audit history timeline
  card.appendChild(renderHistorySection(ticket.history));

  // Admin-only management controls (also strictly enforced on the backend API)
  if (isAdmin()) {
    const controls = createElement("div", "ticket-controls");

    const overrideGroup = createElement("div", "override-controls");
    const categorySelect = buildSelect(CATEGORIES, ticket.category, `Category for ticket ${ticket.id}`);
    const prioritySelect = buildSelect(PRIORITIES, ticket.priority, `Priority for ticket ${ticket.id}`);
    const saveBtn = createElement("button", "btn btn-secondary", "Save Labels");
    saveBtn.type = "button";
    saveBtn.addEventListener("click", () => {
      updateTicket(ticket.id, {
        category: categorySelect.value,
        priority: prioritySelect.value,
      });
    });

    overrideGroup.appendChild(categorySelect);
    overrideGroup.appendChild(prioritySelect);
    overrideGroup.appendChild(saveBtn);

    const actionGroup = createElement("div", "action-controls");
    const nextStatus = NEXT_STATUS[ticket.status];
    const statusBtn = createElement(
      "button",
      "btn btn-primary",
      nextStatus ? `Mark ${nextStatus}` : "Resolved"
    );
    statusBtn.type = "button";
    if (!nextStatus) {
      statusBtn.disabled = true;
    } else {
      statusBtn.addEventListener("click", () => {
        updateTicket(ticket.id, { status: nextStatus });
      });
    }

    const deleteBtn = createElement("button", "btn btn-danger", "Delete");
    deleteBtn.type = "button";
    deleteBtn.addEventListener("click", () => deleteTicket(ticket.id));

    actionGroup.appendChild(statusBtn);
    actionGroup.appendChild(deleteBtn);

    controls.appendChild(overrideGroup);
    controls.appendChild(actionGroup);
    card.appendChild(controls);
  }

  return card;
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
  if (!response.ok) {
    throw new Error(await extractErrorMessage(response));
  }
  const data = await response.json();

  // If the current page became empty after a delete, step back cleanly.
  if (data.items.length === 0 && currentPage > 1 && data.total > 0) {
    currentPage = Math.max(1, data.total_pages);
    return fetchTickets();
  }

  updatePaginationControls(data);
  ticketListEl.replaceChildren();
  if (data.items.length === 0) {
    ticketListEl.appendChild(
      createElement("div", "empty-state", "No tickets match the current filters.")
    );
    return;
  }

  for (const ticket of data.items) {
    ticketListEl.appendChild(renderTicketCard(ticket));
  }
}

async function refreshAll() {
  if (!currentUser) return;
  try {
    const tasks = [fetchTickets()];
    if (isAdmin()) {
      tasks.push(fetchStats());
    }
    await Promise.all(tasks);
  } catch (err) {
    if (err.message !== "Unauthorized") {
      showBanner(err.message || "Failed to load tickets.", "error");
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
    if (!response.ok) {
      throw new Error(await extractErrorMessage(response));
    }
    showBanner(`Ticket #${ticketId} updated.`, "success");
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
    if (!response.ok) {
      throw new Error(await extractErrorMessage(response));
    }
    showBanner(`Ticket #${ticketId} deleted.`, "success");
    await refreshAll();
  } catch (err) {
    if (err.message !== "Unauthorized") {
      showBanner(err.message || "Could not delete ticket.", "error");
    }
  }
}

// --- Event listeners ---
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

  try {
    const response = await apiFetch("/tickets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, description }),
    });
    if (!response.ok) {
      throw new Error(await extractErrorMessage(response));
    }
    const created = await response.json();
    createForm.reset();
    charCounter.textContent = "0 / 2000";
    currentPage = 1;
    showBanner(
      `Ticket #${created.id} created (${created.category} / ${created.priority}, ${created.triage_source}).`,
      "success"
    );
    await refreshAll();
  } catch (err) {
    if (err.message !== "Unauthorized") {
      showBanner(err.message || "Could not create ticket.", "error");
    }
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Submit Ticket";
  }
});

function onFilterChange() {
  currentPage = 1;
  fetchTickets().catch((err) => {
    if (err.message !== "Unauthorized") showBanner(err.message, "error");
  });
}

filterStatus.addEventListener("change", onFilterChange);
filterCategory.addEventListener("change", onFilterChange);
filterPriority.addEventListener("change", onFilterChange);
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

// --- Startup: restore session if a valid token is stored ---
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
