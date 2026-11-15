const state = {
  me: null,
  resources: [],
  mine: [],
  adminReservations: [],
  stats: null,
  bookingResource: null,
  reviewTarget: null,
  reviewAction: null,
};

const STATUS_LABELS = {
  pending: "待审核",
  approved: "已通过",
  rejected: "已拒绝",
  cancelled: "已取消",
};

const RESOURCE_STATUS_LABELS = {
  available: "可预约",
  maintenance: "维护中",
  disabled: "已停用",
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[char]);
}

function show(element) {
  element.classList.remove("hidden");
}

function hide(element) {
  element.classList.add("hidden");
}

function statusBadge(status) {
  return `<span class="badge ${escapeHtml(status)}">${escapeHtml(STATUS_LABELS[status] || status)}</span>`;
}

function resourceStatusBadge(status) {
  return `<span class="badge ${escapeHtml(status)}">${escapeHtml(RESOURCE_STATUS_LABELS[status] || status)}</span>`;
}

function formatDateTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

function formatRange(start, end) {
  return `${formatDateTime(start)} – ${formatDateTime(end)}`;
}

function toLocalInput(date) {
  const pad = (num) => String(num).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function defaultSlot() {
  const start = new Date();
  start.setSeconds(0, 0);
  start.setMinutes(0);
  start.setHours(start.getHours() + 1);
  if (start.getHours() < 8) start.setHours(9);
  if (start.getHours() >= 21) {
    start.setDate(start.getDate() + 1);
    start.setHours(9);
  }
  const end = new Date(start.getTime() + 60 * 60 * 1000);
  return { start: toLocalInput(start), end: toLocalInput(end) };
}

let toastTimer = null;

function toast(message, isError = false) {
  const element = $("#toast");
  element.textContent = message;
  element.classList.toggle("error", isError);
  show(element);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => hide(element), 3000);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }
  if (!response.ok) {
    let message = data && data.detail ? data.detail : `请求失败（${response.status}）`;
    if (Array.isArray(message)) {
      message = message.map((item) => item.msg || "").filter(Boolean).join("；");
    }
    throw new Error(message);
  }
  return data;
}

/* ---------- 启动与认证 ---------- */

async function boot() {
  bindEvents();
  try {
    state.me = await api("/api/auth/me");
    await enterApp();
  } catch {
    showAuth();
  }
}

function showAuth() {
  hide($("#app-view"));
  show($("#auth-view"));
}

async function enterApp() {
  hide($("#auth-view"));
  show($("#app-view"));
  $("#user-name").textContent = state.me.name;
  $("#user-role").textContent = state.me.role === "admin" ? "管理员" : "学生";
  $("#user-avatar").textContent = (state.me.name || "U").slice(0, 1);
  $("#admin-tab").classList.toggle("hidden", state.me.role !== "admin");

  await Promise.all([loadResources(), loadMine()]);
  switchTab("resources");
  if (state.me.role === "admin") await loadAdmin();
}

function resetAuthForms() {
  $("#login-form").reset();
  $("#register-form").reset();
  $("#login-error").textContent = "";
  $("#register-error").textContent = "";
}

async function handleLogin(event) {
  event.preventDefault();
  $("#login-error").textContent = "";
  try {
    state.me = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({
        email: $("#login-email").value.trim(),
        password: $("#login-password").value,
      }),
    });
    resetAuthForms();
    toast(`欢迎回来，${state.me.name}`);
    await enterApp();
  } catch (error) {
    $("#login-error").textContent = error.message;
  }
}

async function handleRegister(event) {
  event.preventDefault();
  $("#register-error").textContent = "";
  try {
    state.me = await api("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({
        name: $("#register-name").value.trim(),
        email: $("#register-email").value.trim(),
        password: $("#register-password").value,
      }),
    });
    resetAuthForms();
    toast("注册成功，已自动登录");
    await enterApp();
  } catch (error) {
    $("#register-error").textContent = error.message;
  }
}

async function handleLogout() {
  try {
    await api("/api/auth/logout", { method: "POST" });
  } catch {
    /* 忽略登出接口异常，前端仍然清理状态 */
  }
  state.me = null;
  state.resources = [];
  state.mine = [];
  state.adminReservations = [];
  showAuth();
  toast("已退出登录");
}

/* ---------- 标签页 ---------- */

function switchTab(tab) {
  if (tab === "admin" && state.me?.role !== "admin") tab = "resources";
  $$(".main-nav button").forEach((button) => {
    button.classList.toggle("active", button.dataset.tab === tab);
  });
  ["resources", "mine", "admin"].forEach((name) => {
    $(`#tab-${name}`).classList.toggle("hidden", name !== tab);
  });
  if (tab === "mine") loadMine();
  if (tab === "admin") loadAdmin();
}

/* ---------- 资源 ---------- */

async function loadResources() {
  try {
    state.resources = await api("/api/resources");
    renderCategoryFilter();
    renderResources();
    const available = state.resources.filter((item) => item.status === "available").length;
    $("#resource-summary").textContent = `共 ${state.resources.length} 个资源，${available} 个可预约`;
  } catch (error) {
    $("#resource-grid").innerHTML = `<div class="empty-state">${escapeHtml(error.message)}</div>`;
  }
}

function renderCategoryFilter() {
  const select = $("#category-filter");
  const current = select.value;
  const categories = [...new Set(state.resources.map((item) => item.category))];
  select.innerHTML = `<option value="">全部类别</option>` +
    categories.map((item) => `<option value="${escapeHtml(item)}">${escapeHtml(item)}</option>`).join("");
  if (categories.includes(current)) select.value = current;
}

function renderResources() {
  const keyword = $("#resource-search").value.trim().toLowerCase();
  const category = $("#category-filter").value;
  const list = state.resources.filter((item) => {
    const matchesKeyword = !keyword ||
      item.name.toLowerCase().includes(keyword) ||
      item.location.toLowerCase().includes(keyword);
    const matchesCategory = !category || item.category === category;
    return matchesKeyword && matchesCategory;
  });

  const grid = $("#resource-grid");
  if (!list.length) {
    grid.innerHTML = `<div class="empty-state">没有匹配的资源，换个关键词试试。</div>`;
    return;
  }

  grid.innerHTML = list.map((item) => {
    const bookable = item.status === "available";
    return `
      <article class="resource-card">
        <div class="card-top">
          <div>
            <span class="card-category">${escapeHtml(item.category)}</span>
            <h3>${escapeHtml(item.name)}</h3>
            <p class="location">${escapeHtml(item.location)}</p>
          </div>
          ${resourceStatusBadge(item.status)}
        </div>
        <p class="desc">${escapeHtml(item.description || "暂无描述")}</p>
        <div class="card-meta">
          <span>容纳 ${item.capacity} 人</span>
          <span>单次最长 4 小时</span>
        </div>
        <div class="card-actions">
          <button class="primary-btn" data-book="${item.id}" ${bookable ? "" : "disabled style=\"opacity:.45;cursor:not-allowed\""}>
            ${bookable ? "立即预约" : RESOURCE_STATUS_LABELS[item.status]}
          </button>
        </div>
      </article>`;
  }).join("");
}

function openBooking(resource) {
  state.bookingResource = resource;
  $("#booking-title").textContent = `预约 ${resource.name}`;
  $("#booking-resource-meta").textContent =
    `${resource.location} · 容纳 ${resource.capacity} 人 · 单次 30 分钟至 4 小时`;
  const slot = defaultSlot();
  $("#booking-start").value = slot.start;
  $("#booking-end").value = slot.end;
  $("#booking-start").min = toLocalInput(new Date());
  $("#booking-purpose").value = "";
  $("#booking-error").textContent = "";
  show($("#booking-modal"));
  refreshBookingAvailability();
}

async function refreshBookingAvailability() {
  if (!state.bookingResource) return;
  const startValue = $("#booking-start").value;
  const day = startValue ? startValue.slice(0, 10) : toLocalInput(new Date()).slice(0, 10);
  const box = $("#booking-availability");
  box.textContent = "正在加载当日占用…";
  try {
    const slots = await api(
      `/api/resources/${state.bookingResource.id}/availability?date=${day}`
    );
    if (!slots.length) {
      box.textContent = "当日暂无已占用时段，可以放心预约。";
      return;
    }
    const parts = slots.map((slot) => {
      const start = formatDateTime(slot.start_time);
      const end = new Date(slot.end_time).toLocaleTimeString("zh-CN", {
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      });
      return `${start}–${end}（${STATUS_LABELS[slot.status] || slot.status}）`;
    });
    box.textContent = `当日已占用：${parts.join("；")}`;
  } catch {
    box.textContent = "";
  }
}

async function submitBooking(event) {
  event.preventDefault();
  if (!state.bookingResource) return;
  $("#booking-error").textContent = "";
  try {
    await api("/api/reservations", {
      method: "POST",
      body: JSON.stringify({
        resource_id: state.bookingResource.id,
        start_time: $("#booking-start").value,
        end_time: $("#booking-end").value,
        purpose: $("#booking-purpose").value.trim(),
      }),
    });
    hide($("#booking-modal"));
    toast("预约已提交，等待管理员审核");
    await loadMine();
    switchTab("mine");
  } catch (error) {
    $("#booking-error").textContent = error.message;
  }
}

/* ---------- 我的预约 ---------- */

async function loadMine() {
  try {
    state.mine = await api("/api/reservations/mine");
    renderMine();
  } catch (error) {
    $("#mine-list").innerHTML = `<div class="empty-state">${escapeHtml(error.message)}</div>`;
  }
}

function renderMine() {
  const container = $("#mine-list");
  if (!state.mine.length) {
    container.innerHTML = `<div class="empty-state">还没有预约记录，去「资源预约」选一个工位或设备吧。</div>`;
    return;
  }
  const now = Date.now();
  container.innerHTML = state.mine.map((item) => {
    const cancellable =
      ["pending", "approved"].includes(item.status) && new Date(item.start_time).getTime() > now;
    return `
      <article class="reservation-card">
        <div class="reservation-main">
          <div>${statusBadge(item.status)}</div>
          <h3>${escapeHtml(item.resource.name)}</h3>
          <p class="reservation-time">${escapeHtml(formatRange(item.start_time, item.end_time))}</p>
          <p class="reservation-purpose">${escapeHtml(item.resource.location)} · ${escapeHtml(item.purpose)}</p>
          ${item.review_note ? `<p class="reservation-note">审核意见：${escapeHtml(item.review_note)}</p>` : ""}
        </div>
        <div class="reservation-side">
          ${cancellable ? `<button class="ghost-btn" data-cancel="${item.id}">取消预约</button>` : ""}
        </div>
      </article>`;
  }).join("");
}

async function cancelReservation(id) {
  if (!window.confirm("确认取消该预约吗？取消后需要重新提交审核。")) return;
  try {
    await api(`/api/reservations/${id}/cancel`, { method: "POST" });
    toast("预约已取消");
    await loadMine();
    if (state.me?.role === "admin") await loadAdmin();
  } catch (error) {
    toast(error.message, true);
  }
}

/* ---------- 管理后台 ---------- */

async function loadAdmin() {
  try {
    const [stats, reservations, resources] = await Promise.all([
      api("/api/admin/stats"),
      api("/api/admin/reservations"),
      api("/api/resources"),
    ]);
    state.stats = stats;
    state.adminReservations = reservations;
    state.resources = resources;
    renderStats();
    renderPending();
    renderAdminTable();
    renderResourceAdmin();
    renderCategoryFilter();
    renderResources();
  } catch (error) {
    toast(error.message, true);
  }
}

function renderStats() {
  const stats = state.stats;
  if (!stats) return;
  const top = stats.top_resources && stats.top_resources[0];
  const cards = [
    { label: "待审核预约", value: stats.pending_count, hint: "需要管理员处理" },
    { label: "今日预约", value: stats.today_reservations, hint: "含待审核与已通过" },
    { label: "可用资源", value: `${stats.active_resources}/${stats.total_resources}`, hint: "可预约 / 全部" },
    { label: "审核通过率", value: `${stats.approval_rate}%`, hint: "已通过 / 已审核" },
    { label: "累计预约", value: stats.total_reservations, hint: "全部提交记录" },
    {
      label: "热门资源",
      value: top ? top.name : "暂无",
      hint: top ? `${top.count} 次已通过预约` : "暂无已通过预约",
      compact: true,
    },
  ];
  $("#stats-grid").innerHTML = cards.map((card) => `
    <div class="stat-card">
      <span>${escapeHtml(card.label)}</span>
      <strong${card.compact ? ' style="font-size:16px;line-height:1.45"' : ""}>${escapeHtml(card.value)}</strong>
      <small>${escapeHtml(card.hint)}</small>
    </div>`).join("");
}

function renderPending() {
  const pending = state.adminReservations.filter((item) => item.status === "pending");
  $("#pending-count-badge").textContent = pending.length;
  const container = $("#pending-list");
  if (!pending.length) {
    container.innerHTML = `<div class="empty-state">当前没有待审核的预约。</div>`;
    return;
  }
  container.innerHTML = pending.map((item) => `
    <article class="reservation-card">
      <div class="reservation-main">
        <div>${statusBadge(item.status)}</div>
        <h3>${escapeHtml(item.resource.name)}</h3>
        <p class="reservation-time">${escapeHtml(formatRange(item.start_time, item.end_time))}</p>
        <p class="reservation-purpose">${escapeHtml(item.user.name)} · ${escapeHtml(item.purpose)}</p>
      </div>
      <div class="reservation-side">
        <button class="primary-btn" data-review="${item.id}" data-action="approve">通过</button>
        <button class="ghost-btn" data-review="${item.id}" data-action="reject">拒绝</button>
      </div>
    </article>`).join("");
}

function renderAdminTable() {
  const filter = $("#admin-status-filter").value;
  const list = state.adminReservations.filter((item) => !filter || item.status === filter);
  const container = $("#admin-reservations");
  if (!list.length) {
    container.innerHTML = `<div class="empty-state">没有符合条件的预约记录。</div>`;
    return;
  }
  container.innerHTML = `
    <table>
      <thead>
        <tr><th>申请人</th><th>资源</th><th>时间</th><th>用途</th><th>状态</th><th>审核意见</th></tr>
      </thead>
      <tbody>
        ${list.map((item) => `
          <tr>
            <td>${escapeHtml(item.user.name)}</td>
            <td>${escapeHtml(item.resource.name)}</td>
            <td>${escapeHtml(formatRange(item.start_time, item.end_time))}</td>
            <td><div class="purpose-cell">${escapeHtml(item.purpose)}</div></td>
            <td>${statusBadge(item.status)}</td>
            <td><div class="purpose-cell">${escapeHtml(item.review_note || "—")}</div></td>
          </tr>`).join("")}
      </tbody>
    </table>`;
}

function renderResourceAdmin() {
  const container = $("#resource-admin-list");
  container.innerHTML = state.resources.map((item) => `
    <div class="mini-row">
      <div class="mini-row-info">
        <strong>${escapeHtml(item.name)}</strong>
        <span>${escapeHtml(item.category)} · ${escapeHtml(item.location)}</span>
      </div>
      <select data-resource-status="${item.id}">
        ${Object.entries(RESOURCE_STATUS_LABELS).map(([value, label]) =>
          `<option value="${value}" ${value === item.status ? "selected" : ""}>${label}</option>`
        ).join("")}
      </select>
    </div>`).join("");
}

async function changeResourceStatus(id, status) {
  try {
    await api(`/api/admin/resources/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    toast("资源状态已更新");
    await Promise.all([loadResources(), loadAdmin()]);
  } catch (error) {
    toast(error.message, true);
  }
}

async function createResource(event) {
  event.preventDefault();
  $("#resource-error").textContent = "";
  try {
    await api("/api/admin/resources", {
      method: "POST",
      body: JSON.stringify({
        name: $("#res-name").value.trim(),
        category: $("#res-category").value.trim(),
        location: $("#res-location").value.trim(),
        capacity: Number($("#res-capacity").value),
        description: $("#res-description").value.trim(),
      }),
    });
    $("#resource-form").reset();
    $("#res-capacity").value = "1";
    toast("资源已创建");
    await Promise.all([loadResources(), loadAdmin()]);
  } catch (error) {
    $("#resource-error").textContent = error.message;
  }
}

function openReview(id, action) {
  const reservation = state.adminReservations.find((item) => item.id === Number(id));
  if (!reservation) return;
  state.reviewTarget = reservation.id;
  state.reviewAction = action;
  $("#review-title").textContent = action === "approve" ? "通过预约" : "拒绝预约";
  $("#review-summary").textContent =
    `${reservation.user.name} 申请 ${reservation.resource.name}，${formatRange(reservation.start_time, reservation.end_time)}`;
  $("#review-note").value = "";
  $("#review-error").textContent = "";
  $("#review-confirm-btn").textContent = action === "approve" ? "确认通过" : "确认拒绝";
  show($("#review-modal"));
}

async function submitReview(event) {
  event.preventDefault();
  if (!state.reviewTarget || !state.reviewAction) return;
  try {
    await api(`/api/admin/reservations/${state.reviewTarget}/${state.reviewAction}`, {
      method: "POST",
      body: JSON.stringify({ note: $("#review-note").value.trim() }),
    });
    hide($("#review-modal"));
    toast(state.reviewAction === "approve" ? "预约已通过" : "预约已拒绝");
    await loadAdmin();
  } catch (error) {
    $("#review-error").textContent = error.message;
  }
}

/* ---------- 事件绑定 ---------- */

function bindEvents() {
  $("#login-form").addEventListener("submit", handleLogin);
  $("#register-form").addEventListener("submit", handleRegister);
  $("#logout-btn").addEventListener("click", handleLogout);

  $$("[data-auth-tab]").forEach((button) => {
    button.addEventListener("click", () => {
      const target = button.dataset.authTab;
      $$("[data-auth-tab]").forEach((item) => item.classList.toggle("active", item === button));
      $("#login-form").classList.toggle("hidden", target !== "login");
      $("#register-form").classList.toggle("hidden", target !== "register");
      $("#login-error").textContent = "";
      $("#register-error").textContent = "";
    });
  });

  $$(".main-nav button").forEach((button) => {
    button.addEventListener("click", () => switchTab(button.dataset.tab));
  });

  $("#resource-search").addEventListener("input", renderResources);
  $("#category-filter").addEventListener("change", renderResources);

  $("#resource-grid").addEventListener("click", (event) => {
    const button = event.target.closest("[data-book]");
    if (!button || button.disabled) return;
    const resource = state.resources.find((item) => item.id === Number(button.dataset.book));
    if (resource) openBooking(resource);
  });

  $("#booking-form").addEventListener("submit", submitBooking);
  $("#booking-cancel-btn").addEventListener("click", () => hide($("#booking-modal")));
  $("#booking-start").addEventListener("change", refreshBookingAvailability);

  $("#mine-list").addEventListener("click", (event) => {
    const button = event.target.closest("[data-cancel]");
    if (button) cancelReservation(Number(button.dataset.cancel));
  });
  $("#refresh-mine").addEventListener("click", loadMine);

  $("#pending-list").addEventListener("click", (event) => {
    const button = event.target.closest("[data-review]");
    if (button) openReview(button.dataset.review, button.dataset.action);
  });

  $("#review-form").addEventListener("submit", submitReview);
  $("#review-cancel-btn").addEventListener("click", () => hide($("#review-modal")));

  $("#resource-form").addEventListener("submit", createResource);
  $("#resource-admin-list").addEventListener("change", (event) => {
    const select = event.target.closest("[data-resource-status]");
    if (select) changeResourceStatus(Number(select.dataset.resourceStatus), select.value);
  });

  $("#admin-status-filter").addEventListener("change", renderAdminTable);

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      hide($("#booking-modal"));
      hide($("#review-modal"));
    }
  });
}

document.addEventListener("DOMContentLoaded", boot);
