const API = "";
const TOKEN_KEY = "origin_access_token";
const state = { token: localStorage.getItem(TOKEN_KEY), user: null, products: [] };
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

function authHeaders(extra = {}) {
  return { ...extra, ...(state.token ? { Authorization: `Bearer ${state.token}` } : {}) };
}

async function request(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: authHeaders(options.headers || {}),
  });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = body.detail || body.message || message;
    } catch { /* The response may not contain JSON. */ }
    if (response.status === 401 && state.token) signOut(false);
    throw new Error(message);
  }
  return response;
}

function toast(message, type = "success") {
  const item = document.createElement("div");
  item.className = `toast ${type}`;
  item.textContent = message;
  $("#toast-region").append(item);
  window.setTimeout(() => item.remove(), 4200);
}

function showAuthError(message) {
  const box = $("#auth-error");
  box.textContent = message;
  box.classList.remove("hidden");
}

function setAuthTab(tab) {
  const login = tab === "login";
  $("#login-tab").classList.toggle("active", login);
  $("#register-tab").classList.toggle("active", !login);
  $("#login-tab").setAttribute("aria-selected", String(login));
  $("#register-tab").setAttribute("aria-selected", String(!login));
  $("#login-form").classList.toggle("hidden", !login);
  $("#register-form").classList.toggle("hidden", login);
  $("#auth-error").classList.add("hidden");
}

function setTheme(theme) {
  const light = theme === "light";
  document.documentElement.dataset.theme = light ? "light" : "dark";
  const button = $("#theme-toggle");
  button.textContent = light ? "☾" : "☼";
  button.setAttribute("aria-label", `Switch to ${light ? "dark" : "light"} theme`);
  button.title = `Switch to ${light ? "dark" : "light"} theme`;
  localStorage.setItem("origin_theme", light ? "light" : "dark");
}

function setBusy(form, busy, label) {
  const button = $("button[type=submit]", form);
  if (!button) return;
  button.disabled = busy;
  button.dataset.originalText ||= button.textContent;
  button.textContent = busy ? label : button.dataset.originalText;
}

async function login(event) {
  event.preventDefault();
  const form = event.currentTarget;
  setBusy(form, true, "Signing in…");
  $("#auth-error").classList.add("hidden");
  try {
    const body = new URLSearchParams(new FormData(form));
    const response = await fetch(`${API}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to sign in.");
    state.token = result.access_token;
    localStorage.setItem(TOKEN_KEY, state.token);
    await loadUser();
  } catch (error) {
    showAuthError(error.message);
  } finally {
    setBusy(form, false);
  }
}

async function register(event) {
  event.preventDefault();
  const form = event.currentTarget;
  setBusy(form, true, "Creating account…");
  $("#auth-error").classList.add("hidden");
  try {
    const formData = new FormData(form);
    const response = await fetch(`${API}/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: formData.get("username"),
        password: formData.get("password"),
        role: formData.get("role"),
      }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to create your account.");
    $("#login-username").value = formData.get("username");
    $("#login-password").value = formData.get("password");
    setAuthTab("login");
    toast("Account created. Sign in to continue.");
  } catch (error) {
    showAuthError(error.message);
  } finally {
    setBusy(form, false);
  }
}

async function loadUser() {
  try {
    const response = await request("/auth/me");
    state.user = await response.json();
    $("#auth-view").classList.add("hidden");
    $("#workspace").classList.remove("hidden");
    $("#public-verify-link").classList.add("hidden");
    $("#user-chip").classList.remove("hidden");
    $("#user-label").textContent = state.user.username;
    $("#user-avatar").textContent = state.user.username.slice(0, 1).toUpperCase();
    $("#welcome-name").textContent = state.user.username;
    $("#create-product-card").classList.toggle("hidden", state.user.role !== "manufacturer");
    $("#manufacturer-note").classList.toggle("hidden", state.user.role === "manufacturer");
    await refreshProducts();
  } catch (error) {
    signOut(false);
    if (error.message !== "Could not validate credentials") toast(error.message, "error");
  }
}

function signOut(showMessage = true) {
  state.token = null;
  state.user = null;
  state.products = [];
  localStorage.removeItem(TOKEN_KEY);
  $("#workspace").classList.add("hidden");
  $("#auth-view").classList.remove("hidden");
  $("#public-verify-link").classList.remove("hidden");
  $("#user-chip").classList.add("hidden");
  if (showMessage) toast("You have been signed out.");
}

function statusMarkup(status) {
  return `<span class="status-badge status-${escapeHTML(status)}">${escapeHTML(status)}</span>`;
}

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
}

function renderProduct(product, compact = false) {
  const initial = escapeHTML((product.name || "?").slice(0, 1).toUpperCase());
  const details = compact
    ? `<button class="mini-action" data-action="verify" data-id="${escapeHTML(product.id)}" title="Verify product">Verify</button>`
    : `<button class="mini-action" data-action="verify" data-id="${escapeHTML(product.id)}" title="Verify product" aria-label="Verify ${escapeHTML(product.name)}">✓</button>
       <button class="mini-action" data-action="integrity" data-id="${escapeHTML(product.id)}" title="Check record integrity" aria-label="Check integrity for ${escapeHTML(product.name)}">⌁</button>
       <button class="mini-action" data-action="qr" data-id="${escapeHTML(product.id)}" title="Download QR code" aria-label="Download QR for ${escapeHTML(product.name)}">▦</button>
       <button class="mini-action" data-action="history" data-id="${escapeHTML(product.id)}" title="View custody history" aria-label="View history for ${escapeHTML(product.name)}">↗</button>
       <button class="mini-action" data-action="transfer" data-id="${escapeHTML(product.id)}" title="Transfer product" aria-label="Transfer ${escapeHTML(product.name)}">⇄</button>`;
  return `<article class="product-row">
    <div class="product-monogram" aria-hidden="true">${initial}</div>
    <div class="product-main"><b>${escapeHTML(product.name)}</b><small>ID · ${escapeHTML(product.id)}</small></div>
    <span class="product-brand">${escapeHTML(product.brand)}</span>
    ${statusMarkup(product.tx_status)}
    <div class="row-actions">${details}</div>
  </article>`;
}

function drawProducts() {
  const query = ($("#product-search").value || "").trim().toLowerCase();
  const status = $("#status-filter").value;
  const filtered = state.products.filter(item => {
    const matchesText = !query || [item.name, item.brand, item.id].some(value => String(value).toLowerCase().includes(query));
    return matchesText && (status === "all" || item.tx_status === status);
  });
  $("#stat-products").textContent = state.products.length;
  $("#stat-verified").textContent = state.products.filter(item => item.tx_status === "confirmed").length;
  $("#stat-pending").textContent = state.products.filter(item => item.tx_status === "pending").length;
  const empty = `<div class="empty-state"><strong>${query || status !== "all" ? "No matching products" : "Your inventory is ready"}</strong><p>${query || status !== "all" ? "Try a different search or status filter." : "Create your first product to start its traceable journey."}</p></div>`;
  $("#recent-products").innerHTML = state.products.length
    ? state.products.slice(0, 4).map(product => renderProduct(product, true)).join("")
    : empty;
  $("#all-products").innerHTML = filtered.length ? filtered.map(product => renderProduct(product)).join("") : empty;
}

async function refreshProducts() {
  $("#all-products").innerHTML = '<div class="loading-line"><span class="spinner"></span> Loading your products…</div>';
  try {
    const response = await request("/products");
    state.products = await response.json();
    state.products.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
    drawProducts();
  } catch (error) {
    $("#all-products").innerHTML = `<div class="empty-state"><strong>Could not load products</strong><p>${escapeHTML(error.message)}</p></div>`;
    $("#recent-products").innerHTML = '<div class="empty-state"><strong>Inventory unavailable</strong><p>Try refreshing your products.</p></div>';
    toast(error.message, "error");
  }
}

function openView(name) {
  $$(".nav-item").forEach(button => button.classList.toggle("active", button.dataset.view === name));
  $$(".view-panel").forEach(panel => panel.classList.toggle("active", panel.id === `${name}-panel`));
  if (name === "verify") $("#verify-id").focus({ preventScroll: true });
}

async function createProduct(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const attributesInput = $("#product-attributes").value.trim();
  let attributes = {};
  try {
    if (attributesInput) {
      attributes = JSON.parse(attributesInput);
      if (!attributes || Array.isArray(attributes) || typeof attributes !== "object") {
        throw new Error("Product details must be a JSON object.");
      }
    }
  } catch (error) {
    toast(error instanceof SyntaxError ? "Product details must be valid JSON." : error.message, "error");
    $("#product-attributes").focus();
    return;
  }
  const button = $("button[type=submit]", form);
  button.disabled = true;
  button.dataset.originalText ||= button.textContent;
  button.textContent = "Creating…";
  try {
    const response = await request("/products", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: $("#product-name").value.trim(),
        brand: $("#product-brand").value.trim(),
        attributes,
      }),
    });
    const product = await response.json();
    form.reset();
    toast(`“${product.name}” added to your inventory.`);
    await refreshProducts();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    button.disabled = false;
    button.textContent = button.dataset.originalText;
  }
}

function showVerifyResult(result, container = $("#verify-result")) {
  const status = String(result.status || "UNKNOWN").toLowerCase();
  const title = status === "genuine" ? "Looks authentic" : status === "tampered" ? "Integrity warning" : status === "suspicious" ? "Needs a closer look" : "Unable to confirm";
  const intro = status === "genuine" ? "The product record passed the current authenticity checks." : status === "tampered" ? "The product data does not match its registered blockchain fingerprint." : status === "suspicious" ? "One or more signals need attention before trusting this item." : "A matching blockchain record could not be confirmed.";
  const product = result.product || {};
  const flags = Array.isArray(result.flags) ? result.flags : [];
  container.innerHTML = `<div class="result-head">
      <span class="result-mark ${escapeHTML(status)}">${status === "genuine" ? "✓" : status === "tampered" ? "!" : "?"}</span>
      <div><h3>${escapeHTML(title)}</h3><p>${escapeHTML(intro)}</p></div>
    </div>
    <div class="result-summary">
      <div><small>Product</small><b>${escapeHTML(product.name || "Unknown product")}</b></div>
      <div><small>Brand</small><b>${escapeHTML(product.brand || "—")}</b></div>
      <div><small>Chain record</small><b>${result.chain_verified ? "Verified" : "Not confirmed"}</b></div>
    </div>
    <div class="result-summary">
      <div><small>Scans this hour</small><b>${Number(result.scan_count_last_hour) || 0}</b></div>
      <div><small>Product ID</small><b>${escapeHTML(product.id || "—")}</b></div>
      <div><small>Warnings</small><b>${flags.length}</b></div>
    </div>
    ${flags.length ? `<div class="flag-list">${flags.map(flag => `<span class="flag">${escapeHTML(flag.replaceAll("_", " "))}</span>`).join("")}</div>` : '<span class="status-badge status-confirmed">No suspicious signals detected</span>'}`;
  container.classList.remove("hidden");
}

async function verifyProduct(event, productId, publicMode = false) {
  if (event) event.preventDefault();
  const input = publicMode ? $("#public-verify-id") : $("#verify-id");
  const container = publicMode ? $("#public-verify-result") : $("#verify-result");
  const id = (productId || input.value).trim();
  if (!id) return;
  input.value = id;
  container.classList.remove("hidden");
  container.innerHTML = '<div class="loading-line"><span class="spinner"></span> Checking product record and scan signals…</div>';
  try {
    const response = await request(`/verify/${encodeURIComponent(id)}`);
    showVerifyResult(await response.json(), container);
    if (!publicMode) openView("verify");
  } catch (error) {
    container.innerHTML = `<div class="empty-state"><strong>Verification could not be completed</strong><p>${escapeHTML(error.message)}</p></div>`;
  }
}

async function checkIntegrity(productId) {
  try {
    const response = await request(`/products/${encodeURIComponent(productId)}/integrity`);
    const result = await response.json();
    toast(result.matches ? "Integrity check passed. The product record is unchanged." : "Integrity mismatch: stored details differ from the original record.", result.matches ? "success" : "error");
  } catch (error) {
    toast(error.message, "error");
  }
}

async function downloadQR(productId) {
  try {
    const response = await request(`/products/${encodeURIComponent(productId)}/qr`);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `origin-${productId}.png`;
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    toast("QR code downloaded.");
  } catch (error) {
    toast(error.message, "error");
  }
}

async function showHistory(productId) {
  const product = state.products.find(item => item.id === productId);
  $("#history-title").textContent = product ? `${product.name} journey` : "Custody history";
  $("#history-content").innerHTML = '<div class="loading-line"><span class="spinner"></span> Loading custody history…</div>';
  $("#history-dialog").showModal();
  try {
    const response = await request(`/custody/${encodeURIComponent(productId)}/history`);
    const events = await response.json();
    $("#history-content").innerHTML = events.length ? events.map(item => `<div class="timeline-item">
      <b>${escapeHTML(item.action)}</b><p>${escapeHTML(item.location || "Location not provided")}${item.notes ? ` · ${escapeHTML(item.notes)}` : ""}</p>
      <small>${escapeHTML(new Date(item.created_at).toLocaleString())} · ${escapeHTML(item.actor_role)} · ${escapeHTML(item.tx_status)}</small>
    </div>`).join("") : '<div class="empty-state"><strong>No handoffs recorded yet</strong><p>Custody events will appear here as the product moves through the supply chain.</p></div>';
  } catch (error) {
    $("#history-content").innerHTML = `<div class="empty-state"><strong>Could not load history</strong><p>${escapeHTML(error.message)}</p></div>`;
  }
}

function openTransfer(productId) {
  const product = state.products.find(item => item.id === productId);
  $("#transfer-product-id").value = productId;
  $("#transfer-product-name").textContent = product ? `Record a custody handoff for ${product.name}.` : "Record a custody handoff.";
  $("#transfer-dialog").showModal();
}

async function transferProduct(event) {
  event.preventDefault();
  const button = $("button[type=submit]", event.currentTarget);
  button.disabled = true;
  button.textContent = "Recording…";
  try {
    const response = await request("/custody/transfer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        product_id: $("#transfer-product-id").value,
        action: $("#transfer-action").value,
        to_party_id: $("#transfer-party").value.trim(),
        location: $("#transfer-location").value.trim() || null,
        notes: $("#transfer-notes").value.trim() || null,
      }),
    });
    await response.json();
    $("#transfer-dialog").close();
    event.currentTarget.reset();
    toast("Custody handoff recorded.");
    await refreshProducts();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    button.disabled = false;
    button.innerHTML = 'Record handoff <span aria-hidden="true">→</span>';
  }
}

document.addEventListener("DOMContentLoaded", () => {
  setTheme(localStorage.getItem("origin_theme") || "dark");
  $("#theme-toggle").addEventListener("click", () => {
    setTheme(document.documentElement.dataset.theme === "light" ? "dark" : "light");
  });
  $("#login-tab").addEventListener("click", () => setAuthTab("login"));
  $("#register-tab").addEventListener("click", () => setAuthTab("register"));
  $("#login-form").addEventListener("submit", login);
  $("#register-form").addEventListener("submit", register);
  $("#user-chip").addEventListener("click", () => signOut());
  $$(".nav-item").forEach(button => button.addEventListener("click", () => openView(button.dataset.view)));
  $$("[data-go]").forEach(button => button.addEventListener("click", () => {
    openView(button.dataset.go);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }));
  $("#new-product-shortcut").addEventListener("click", () => {
    openView("products");
    $("#product-name").focus();
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
  $("#product-form").addEventListener("submit", createProduct);
  $("#product-search").addEventListener("input", drawProducts);
  $("#status-filter").addEventListener("change", drawProducts);
  $("#verify-form").addEventListener("submit", verifyProduct);
  $("#public-verify-form").addEventListener("submit", event => verifyProduct(event, null, true));
  $("#public-verify-button").addEventListener("click", () => {
    if (state.user) openView("verify");
    else {
      const productId = new URLSearchParams(location.search).get("product_id");
      $("#public-verify-id").value = productId || "";
      $("#public-verify-dialog").showModal();
      if (productId) verifyProduct(null, productId, true);
      else $("#public-verify-id").focus();
    }
  });
  $("#transfer-form").addEventListener("submit", transferProduct);
  $("#cancel-transfer").addEventListener("click", () => $("#transfer-dialog").close());
  $("#close-dialog").addEventListener("click", () => $("#transfer-dialog").close());
  $$("[data-close-history]").forEach(button => button.addEventListener("click", () => $("#history-dialog").close()));
  $$("[data-close-public-verify]").forEach(button => button.addEventListener("click", () => $("#public-verify-dialog").close()));
  document.addEventListener("click", event => {
    const action = event.target.closest("[data-action]");
    if (!action) return;
    const productId = action.dataset.id;
    if (action.dataset.action === "verify") verifyProduct(null, productId);
    if (action.dataset.action === "integrity") checkIntegrity(productId);
    if (action.dataset.action === "qr") downloadQR(productId);
    if (action.dataset.action === "history") showHistory(productId);
    if (action.dataset.action === "transfer") openTransfer(productId);
  });
  if (state.token && new URLSearchParams(location.search).has("product_id")) {
    $("#verify-id").value = new URLSearchParams(location.search).get("product_id");
    verifyProduct(null, $("#verify-id").value);
  } else if (new URLSearchParams(location.search).has("product_id")) {
    $("#public-verify-id").value = new URLSearchParams(location.search).get("product_id");
    $("#public-verify-dialog").showModal();
    verifyProduct(null, $("#public-verify-id").value, true);
  }
  if (state.token) loadUser();
});
