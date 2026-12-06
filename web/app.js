const tg = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;

const state = {
  config: null,
  me: null,
  route: { name: "home" },
  adminTab: "files",
  mode: "local",
  db: null,
  auth: null,
};

const TYPE_LABELS = {
  photo: "Изображение",
  video: "Видео",
  animation: "GIF",
  audio: "Аудио",
  document: "Документ",
};

const CATEGORIES = [
  {
    key: "widgets",
    title: "Виджеты",
    emoji: "🧩",
    tagline: "Стильные и полезные виджеты для твоего телефона",
    description:
      "Авторские виджеты, которые превращают рабочий стол в продуманное пространство. Выбирай настроение, цвет и сценарий — остальное уже готово.",
  },
  {
    key: "themes",
    title: "Темы",
    emoji: "🎨",
    tagline: "Стильные темы для твоего телефона",
    description:
      "Готовые визуальные истории для твоего экрана. От строгого минимализма до атмосферных фактур — найди тему, в которой тебе будет комфортно.",
  },
  {
    key: "fonts",
    title: "Шрифты",
    emoji: "🔤",
    tagline: "Стильные шрифты для твоего телефона",
    description:
      "Аккуратная типографика меняет впечатление от экрана сильнее, чем кажется. Подбери шрифт под свой ритм и характер.",
  },
  {
    key: "apps",
    title: "Приложения",
    emoji: "📦",
    tagline: "Стильные иконки и пакеты приложений для твоего телефона",
    description:
      "Единый стиль для иконок и приложений. Собери рабочий стол, который выглядит цельно — вплоть до последней детали.",
  },
];

/* ------------------------------------------------------------- helpers --- */

function escapeHtml(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, (char) => {
    switch (char) {
      case "&":
        return "&amp;";
      case "<":
        return "&lt;";
      case ">":
        return "&gt;";
      case '"':
        return "&quot;";
      case "'":
        return "&#39;";
      default:
        return char;
    }
  });
}

const e = escapeHtml;

function humanSize(bytes) {
  const value = Number(bytes) || 0;
  if (value <= 0) return "—";
  const units = ["Б", "КБ", "МБ", "ГБ"];
  let size = value;
  let index = 0;
  while (size >= 1024 && index < units.length - 1) {
    size /= 1024;
    index += 1;
  }
  return `${index === 0 ? Math.round(size) : size.toFixed(1)} ${units[index]}`;
}

function formatDate(raw) {
  if (!raw) return "—";
  const date = new Date(raw);
  if (Number.isNaN(date.getTime())) return "—";
  try {
    return new Intl.DateTimeFormat("ru-RU", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    }).format(date);
  } catch (error) {
    return "—";
  }
}

function plural(count, one, few, many) {
  const abs = Math.abs(count) % 100;
  const tail = abs % 10;
  if (abs > 10 && abs < 20) return many;
  if (tail > 1 && tail < 5) return few;
  if (tail === 1) return one;
  return many;
}

function categoryOf(key) {
  const list = (state.config && state.config.categories) || CATEGORIES;
  return (
    list.find((item) => item.key === key) || {
      key,
      title: "Материалы",
      emoji: "",
      tagline: "",
      description: "",
      count: 0,
    }
  );
}

function supportUrl() {
  const username = state.config && state.config.support_username;
  return username ? `https://t.me/${username}` : "#/";
}

function supportLabel() {
  const username = state.config && state.config.support_username;
  return username ? `@${username}` : "Поддержка";
}

function fileLabel(file) {
  const name = String(file.file_name || "");
  if (name.includes(".")) {
    const ext = name.split(".").pop();
    if (ext && ext.length <= 5) return ext.toUpperCase();
  }
  return TYPE_LABELS[file.file_type] || "Файл";
}

function guessFileType(name, contentType) {
  const type = String(contentType || "").toLowerCase();
  const ext = "." + String(name || "").split(".").pop().toLowerCase();
  if (type === "image/gif" || ext === ".gif") return "animation";
  if (type.startsWith("video/") || [".mp4", ".mov", ".mkv", ".webm"].includes(ext)) {
    return "video";
  }
  if (type.startsWith("audio/") || [".mp3", ".m4a", ".ogg", ".wav", ".flac"].includes(ext)) {
    return "audio";
  }
  if (type.startsWith("image/") || [".jpg", ".jpeg", ".png", ".webp"].includes(ext)) {
    return "photo";
  }
  return "document";
}

function toast(message) {
  const node = document.getElementById("toast");
  if (!node) return;
  node.textContent = message;
  node.classList.add("show");
  window.clearTimeout(toast.timer);
  toast.timer = window.setTimeout(() => node.classList.remove("show"), 2600);
}

function emptyView(title, text) {
  return `<div class="empty"><strong>${e(title)}</strong><br>${e(text || "")}</div>`;
}

function errorView(message) {
  return `<div class="error">${e(message || "Что-то пошло не так. Попробуй ещё раз.")}</div>`;
}

/* ----------------------------------------------------------------- api --- */

async function api(path, options) {
  const config = Object.assign({}, options || {});
  const headers = new Headers(config.headers || {});
  if (tg && tg.initData) {
    headers.set("X-Telegram-Init-Data", tg.initData);
  }
  let body = config.body;
  if (body && !(body instanceof FormData) && typeof body === "object") {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(body);
  }
  const response = await fetch(path, Object.assign({}, config, { headers, body }));
  const contentType = response.headers.get("content-type") || "";
  let data = null;
  if (contentType.includes("application/json")) {
    data = await response.json().catch(() => null);
  } else {
    data = await response.text();
  }
  if (!response.ok) {
    const detail =
      data && typeof data === "object" ? data.detail : data || `Ошибка ${response.status}`;
    throw new Error(detail);
  }
  return data;
}

/* ------------------------------------------------------------- firebase --- */

const FB_SDK = "https://www.gstatic.com/firebasejs/10.14.1/";

function firebaseConfigured() {
  const config = window.HONORTECH_FIREBASE;
  return Boolean(config && config.apiKey && config.projectId && config.appId);
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    if (document.querySelector(`script[src="${src}"]`)) {
      resolve();
      return;
    }
    const script = document.createElement("script");
    script.src = src;
    script.async = false;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Не удалось загрузить Firebase SDK"));
    document.head.appendChild(script);
  });
}

/* Firestore через прямой REST: не зависит от WebChannel/LongPolling. */

function fsEncodeValue(value) {
  if (value === null || value === undefined) return { nullValue: null };
  if (typeof value === "number") {
    return Number.isInteger(value)
      ? { integerValue: String(value) }
      : { doubleValue: value };
  }
  if (typeof value === "boolean") return { booleanValue: value };
  return { stringValue: String(value) };
}

function fsEncodeFields(data) {
  const fields = {};
  Object.entries(data).forEach(([key, value]) => {
    if (value !== undefined) fields[key] = fsEncodeValue(value);
  });
  return fields;
}

function fsDecodeValue(value) {
  if (!value || typeof value !== "object") return null;
  if ("stringValue" in value) return value.stringValue;
  if ("integerValue" in value) return Number(value.integerValue);
  if ("doubleValue" in value) return Number(value.doubleValue);
  if ("booleanValue" in value) return Boolean(value.booleanValue);
  if ("nullValue" in value) return null;
  if ("timestampValue" in value) return value.timestampValue;
  if ("arrayValue" in value) return (value.arrayValue.values || []).map(fsDecodeValue);
  if ("mapValue" in value) {
    const result = {};
    Object.entries(value.mapValue.fields || {}).forEach(([key, item]) => {
      result[key] = fsDecodeValue(item);
    });
    return result;
  }
  return null;
}

function fsDecodeDoc(doc) {
  const result = { id: String(doc.name || "").split("/").pop() };
  Object.entries(doc.fields || {}).forEach(([key, value]) => {
    result[key] = fsDecodeValue(value);
  });
  return result;
}

async function fsRequest(path, options) {
  const config = window.HONORTECH_FIREBASE;
  const url = new URL(
    `https://firestore.googleapis.com/v1/projects/${config.projectId}/databases/default/documents/${path}`
  );
  url.searchParams.set("key", config.apiKey);
  const headers = new Headers((options && options.headers) || {});
  headers.set("Content-Type", "application/json");
  if (state.auth && state.auth.currentUser) {
    try {
      headers.set("Authorization", `Bearer ${await state.auth.currentUser.getIdToken()}`);
    } catch (error) {
      /* без токена останутся только публичные права */
    }
  }
  const response = await fetch(url.toString(), Object.assign({}, options, { headers }));
  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch (error) {
      data = null;
    }
  }
  if (!response.ok) {
    const message =
      (data && data.error && data.error.message) ||
      `Ошибка Firestore ${response.status}`;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return data;
}

async function fsList(collection) {
  const items = [];
  let token = "";
  for (let page = 0; page < 10; page += 1) {
    const params = new URLSearchParams({ pageSize: "300" });
    if (token) params.set("pageToken", token);
    const data = await fsRequest(`${collection}?${params.toString()}`);
    (data.documents || []).forEach((doc) => items.push(fsDecodeDoc(doc)));
    token = data.nextPageToken || "";
    if (!token) break;
  }
  return items;
}

async function fsGetDoc(path) {
  try {
    return fsDecodeDoc(await fsRequest(path));
  } catch (error) {
    if (error.status === 404) return null;
    throw error;
  }
}

async function fsCreate(collection, id, data) {
  const params = new URLSearchParams({ documentId: id });
  await fsRequest(`${collection}?${params.toString()}`, {
    method: "POST",
    body: JSON.stringify({ fields: fsEncodeFields(data) }),
  });
}

async function fsPatch(path, data, mask) {
  const params = new URLSearchParams();
  mask.forEach((field) => params.append("updateMask.fieldPaths", field));
  await fsRequest(`${path}?${params.toString()}`, {
    method: "PATCH",
    body: JSON.stringify({ fields: fsEncodeFields(data) }),
  });
}

async function fsDelete(path) {
  await fsRequest(path, { method: "DELETE" });
}

async function applyFirebaseUser(user) {
  if (!user) {
    state.me = { authenticated: false, is_admin: false, user: null };
    return;
  }
  let isAdmin = false;
  try {
    isAdmin = Boolean(await fsGetDoc(`ht_admins/${encodeURIComponent(user.uid)}`));
  } catch (error) {
    console.warn("Не удалось проверить админа", error);
  }
  state.me = {
    authenticated: true,
    is_admin: isAdmin,
    user: {
      id: user.uid,
      first_name: user.displayName || user.email || "Админ",
      email: user.email || null,
      is_admin: isAdmin,
      via: "firebase",
    },
  };
}

async function initFirebase() {
  await loadScript(`${FB_SDK}firebase-app-compat.js`);
  await loadScript(`${FB_SDK}firebase-auth-compat.js`);
  firebase.initializeApp(window.HONORTECH_FIREBASE);
  state.auth = firebase.auth();
  try {
    await state.auth.setPersistence(firebase.auth.Auth.Persistence.LOCAL);
  } catch (error) {
    /* приватный режим — остаёмся на сессии вкладки */
  }
  await new Promise((resolve) => {
    const unsubscribe = state.auth.onAuthStateChanged(async (user) => {
      unsubscribe();
      await applyFirebaseUser(user);
      resolve();
    });
  });
}

function firebaseErrorMessage(error) {
  const code = String((error && error.code) || "");
  if (
    code.includes("invalid-credential") ||
    code.includes("wrong-password") ||
    code.includes("user-not-found") ||
    code.includes("invalid-email")
  ) {
    return "Неверный email или пароль";
  }
  if (code.includes("too-many-requests")) return "Слишком много попыток. Попробуй позже.";
  if (code.includes("operation-not-allowed")) return "Вход по email и паролю отключён";
  if (code.includes("network-request-failed")) return "Нет связи с Firebase";
  return (error && error.message) || "Ошибка входа";
}

async function firebaseLogin(email, password) {
  let credential;
  try {
    credential = await state.auth.signInWithEmailAndPassword(email, password);
  } catch (error) {
    throw new Error(firebaseErrorMessage(error));
  }
  await applyFirebaseUser(credential.user);
  if (!state.me.is_admin) {
    await state.auth.signOut();
    state.me = { authenticated: false, is_admin: false, user: null };
    throw new Error("Этот аккаунт не администратор");
  }
}

function attachmentUrl(url) {
  if (!url) return "";
  return url.includes("/upload/")
    ? url.replace("/upload/", "/upload/fl_attachment/")
    : url;
}

function fbFile(doc) {
  const data = doc || {};
  const category = categoryOf(data.category);
  const bot = (state.config && state.config.bot_username) || "HonorTechBot";
  const fileUrl = data.file_url || "";
  return {
    id: doc.id,
    category: data.category || "",
    category_title: category.title,
    title: data.title || "",
    description: data.description || "",
    file_name: data.file_name || "",
    file_size: Number(data.file_size) || 0,
    file_type: data.file_type || "document",
    downloads: Number(data.downloads) || 0,
    created_at: data.created_at || "",
    preview_url: data.preview_url || "",
    download_url: attachmentUrl(fileUrl),
    font_url: fileUrl,
    telegram_url: `https://t.me/${bot}?start=file_${doc.id}`,
    has_preview: Boolean(data.preview_url),
  };
}

function buildConfig(meta, files) {
  const list = files || [];
  const categories = CATEGORIES.map((category) => ({
    ...category,
    count: list.filter((file) => file.category === category.key).length,
  }));
  return {
    name: (meta && meta.name) || "HonorTech",
    bot_username: (meta && meta.bot_username) || "HonorTechBot",
    support_username: (meta && meta.support_username) || "what0007",
    categories,
  };
}

async function fbGetConfig() {
  const [meta, files] = await Promise.all([
    fsGetDoc("ht_meta/config"),
    fsList("ht_files"),
  ]);
  return buildConfig(meta || {}, files.map(fbFile));
}

async function fbListFiles(category, limit) {
  let items = await fsList("ht_files");
  if (category) items = items.filter((item) => item.category === category);
  const sorted = items
    .map(fbFile)
    .sort((a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")));
  return {
    items: sorted.slice(0, limit || 500),
    total: sorted.length,
  };
}

async function fbGetFile(id) {
  const doc = await fsGetDoc(`ht_files/${encodeURIComponent(id)}`);
  if (!doc) throw new Error("Материал не найден");
  return fbFile(doc);
}

async function fbStats() {
  const [files, users] = await Promise.all([
    fsList("ht_files"),
    fsList("ht_users").catch(() => []),
  ]);
  const by_category = {};
  CATEGORIES.forEach((category) => {
    by_category[category.key] = 0;
  });
  let downloads = 0;
  files.forEach((data) => {
    downloads += Number(data.downloads) || 0;
    if (by_category[data.category] != null) by_category[data.category] += 1;
  });
  return {
    users: users.length,
    files: files.length,
    downloads,
    by_category,
  };
}

async function cloudinaryUpload(file) {
  const config = window.HONORTECH_CLOUDINARY || {};
  if (!config.cloudName || !config.uploadPreset) {
    throw new Error("Загрузка файлов не настроена");
  }
  const body = new FormData();
  body.append("file", file);
  body.append("upload_preset", config.uploadPreset);
  const response = await fetch(
    `https://api.cloudinary.com/v1_1/${config.cloudName}/auto/upload`,
    { method: "POST", body }
  );
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = data && data.error && data.error.message;
    throw new Error(message || "Не удалось загрузить файл");
  }
  return data;
}

async function fbCreateFile(data) {
  const file = data.get("file");
  if (!file || !file.name) throw new Error("Выбери файл материала");
  const title = String(data.get("title") || "").trim();
  const description = String(data.get("description") || "").trim();
  if (!title) throw new Error("Введи название");
  if (title.length > 80) throw new Error("Название не должно быть длиннее 80 символов");

  const uploaded = await cloudinaryUpload(file);
  let previewUrl = "";
  let previewPublic = "";
  const preview = data.get("preview");
  if (preview && preview.name) {
    const up = await cloudinaryUpload(preview);
    previewUrl = up.secure_url || "";
    previewPublic = up.public_id || "";
  }

  const doc = {
    category: String(data.get("category") || ""),
    title,
    description,
    file_url: uploaded.secure_url || "",
    file_public_id: uploaded.public_id || "",
    file_name: uploaded.original_filename || file.name,
    file_size: Number(uploaded.bytes || file.size || 0),
    file_type: guessFileType(file.name, file.type),
    preview_url: previewUrl,
    preview_public_id: previewPublic,
    downloads: 0,
    created_at: new Date().toISOString(),
    created_by: (state.auth.currentUser && state.auth.currentUser.uid) || null,
  };
  const ref = `f${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
  await fsCreate("ht_files", ref, doc);
  return { id: ref, ...doc };
}

async function fbUpdateFile(id, data) {
  const patch = {};
  if (data.get("title") !== null) patch.title = String(data.get("title") || "").trim();
  if (data.get("description") !== null) {
    patch.description = String(data.get("description") || "").trim();
  }
  const preview = data.get("preview");
  if (preview && preview.name) {
    const up = await cloudinaryUpload(preview);
    patch.preview_url = up.secure_url || "";
    patch.preview_public_id = up.public_id || "";
  }
  if (!Object.keys(patch).length) return;
  await fsPatch(`ht_files/${encodeURIComponent(id)}`, patch, Object.keys(patch));
}

async function fbDeleteFile(id) {
  await fsDelete(`ht_files/${encodeURIComponent(id)}`);
}

async function fbTrackDownload(id) {
  try {
    const doc = await fsGetDoc(`ht_files/${encodeURIComponent(id)}`);
    if (!doc) return;
    await fsPatch(
      `ht_files/${encodeURIComponent(id)}`,
      { downloads: (Number(doc.downloads) || 0) + 1 },
      ["downloads"]
    );
  } catch (error) {
    /* счётчик не критичен для скачивания */
  }
}

/* -------------------------------------------------------------- backend --- */

const backend = {
  async getConfig() {
    return state.mode === "firebase" ? fbGetConfig() : api("/api/config");
  },
  async listFiles(category, limit) {
    if (state.mode === "firebase") return fbListFiles(category, limit);
    const params = new URLSearchParams();
    if (category) params.set("category", category);
    params.set("limit", String(limit || 500));
    return api(`/api/files?${params.toString()}`);
  },
  async getFile(id) {
    return state.mode === "firebase"
      ? fbGetFile(id)
      : api(`/api/files/${encodeURIComponent(id)}`);
  },
  async stats() {
    return state.mode === "firebase" ? fbStats() : api("/api/admin/stats");
  },
  async me() {
    return state.mode === "firebase" ? state.me : api("/api/me");
  },
  async login(email, password) {
    if (state.mode === "firebase") return firebaseLogin(email, password);
    await api("/api/admin/login", { method: "POST", body: { password } });
    state.me = await api("/api/me");
  },
  async logout() {
    if (state.mode === "firebase") {
      await state.auth.signOut();
      state.me = { authenticated: false, is_admin: false, user: null };
      return;
    }
    await api("/api/admin/logout", { method: "POST" });
    state.me = await api("/api/me");
  },
  async createFile(data) {
    return state.mode === "firebase"
      ? fbCreateFile(data)
      : api("/api/admin/files", { method: "POST", body: data });
  },
  async updateFile(id, data) {
    return state.mode === "firebase"
      ? fbUpdateFile(id, data)
      : api(`/api/admin/files/${encodeURIComponent(id)}`, { method: "PATCH", body: data });
  },
  async deleteFile(id) {
    return state.mode === "firebase"
      ? fbDeleteFile(id)
      : api(`/api/admin/files/${encodeURIComponent(id)}`, { method: "DELETE" });
  },
  trackDownload(id) {
    if (state.mode === "firebase") fbTrackDownload(id);
  },
};

/* --------------------------------------------------------------- routing --- */

function parseRoute() {
  const raw = (window.location.hash || "").replace(/^#/, "");
  const parts = raw.split("/").filter(Boolean);
  if (!raw && new URLSearchParams(window.location.search).get("admin") === "1") {
    return { name: "admin" };
  }
  if (parts[0] === "section" && parts[1]) {
    return { name: "section", key: decodeURIComponent(parts[1]) };
  }
  if (parts[0] === "file" && parts[1]) {
    return { name: "file", id: decodeURIComponent(parts[1]) };
  }
  if (parts[0] === "admin") {
    return { name: "admin" };
  }
  return { name: "home" };
}

function navigate(target) {
  if (window.location.hash === target) {
    render();
  } else {
    window.location.hash = target;
  }
}

/* ----------------------------------------------------------------- shell --- */

function renderNav() {
  const nav = document.getElementById("nav");
  if (!nav) return;
  const current = state.route.name;
  const isAdmin = !!(state.me && state.me.is_admin);
  const admin = isAdmin
    ? `<a class="nav-btn ${current === "admin" ? "active" : ""}" href="#/admin">Админ</a>`
    : "";
  const inner = nav.closest(".topbar-inner");
  if (inner) inner.classList.toggle("nav-wide", isAdmin);
  nav.innerHTML = `
    <a class="nav-btn ${current === "home" ? "active" : ""}" href="#/">Каталог</a>
    <a class="nav-btn" href="${e(supportUrl())}" ${
      supportUrl().startsWith("http") ? 'target="_blank" rel="noopener"' : ""
    }>Поддержка</a>
    ${admin}
  `;
}

function renderFooter() {
  const left = document.getElementById("footer-left");
  const right = document.getElementById("footer-right");
  if (left) left.textContent = "HonorTech © 2026 • Digital Atelier";
  if (right) {
    const bot = state.config && state.config.bot_username;
    if (state.me && state.me.is_admin) {
      right.innerHTML = '<a href="#/admin">Админ-панель</a>';
    } else if (bot) {
      right.innerHTML = `<a href="https://t.me/${e(
        bot
      )}" target="_blank" rel="noopener">Telegram</a>`;
    } else {
      right.innerHTML = "";
    }
  }
}

/* ------------------------------------------------------------------ home --- */

function homeView() {
  const config = state.config;
  const categories = config.categories;
  const total = categories.reduce((sum, item) => sum + (item.count || 0), 0);

  const cards = categories
    .map((category, index) => {
      const count = category.count || 0;
      const number = String(index + 1).padStart(2, "0");
      return `
        <a class="category-card" data-index="${number}" href="#/section/${encodeURIComponent(
          category.key
        )}">
          <div class="category-body">
            <div class="category-top">
              <span class="category-index">${number} / ${e(category.key.toUpperCase())}</span>
              <span class="arrow">↗</span>
            </div>
            <div class="category-title">${e(category.title)}</div>
            <div class="category-tagline">${e(category.tagline)}</div>
            <div class="category-foot">
              <span>${count} ${plural(count, "материал", "материала", "материалов")}</span>
              <span class="category-link">Смотреть →</span>
            </div>
          </div>
        </a>`;
    })
    .join("");

  const indexRows = categories
    .map(
      (category, index) => `
        <a class="hero-row" href="#/section/${encodeURIComponent(category.key)}">
          <span class="hero-row-index">${String(index + 1).padStart(2, "0")}</span>
          <span class="hero-row-title">${e(category.title)}</span>
          <span class="hero-row-count">${category.count || 0}</span>
        </a>`
    )
    .join("");

  return `
    <section class="hero">
      <div class="hero-copy">
        <div class="kicker">HonorTech / цифровая мастерская</div>
        <h1>Твой экран.<br>Твой характер.</h1>
        <p>Виджеты, темы, шрифты и приложения в одном минималистичном каталоге. Выбирай готовое, скачивай в один тап и собирай телефон, который выглядит как ты.</p>
        <div class="hero-actions">
          <a class="btn btn-primary" href="#catalog">Смотреть коллекции</a>
          <a class="btn btn-ghost" href="${e(supportUrl())}" ${
            supportUrl().startsWith("http") ? 'target="_blank" rel="noopener"' : ""
          }>Написать в поддержку</a>
        </div>
      </div>
      <aside class="hero-index">
        <div class="hero-index-head"><span>Индекс</span><span>2026</span></div>
        <div class="hero-index-list">${indexRows}</div>
        <div class="hero-index-foot">
          <span>${total} ${plural(total, "материал", "материала", "материалов")}</span>
          <span>обновляется</span>
        </div>
      </aside>
    </section>

    <div class="section-head" id="catalog">
      <h2>Коллекции</h2>
      <span>${categories.length} ${plural(
        categories.length,
        "раздел",
        "раздела",
        "разделов"
      )} • ${total} ${plural(total, "материал", "материала", "материалов")}</span>
    </div>

    <section class="categories">${cards}</section>

    <section class="manifesto">
      <h2>Меньше шума.<br>Больше стиля.</h2>
      <p>HonorTech — это аккуратно отобранные материалы без визуального мусора. Чёрное и белое, крупная типографика и внимание к деталям. Всё, что нужно, уже внутри Telegram.</p>
    </section>
  `;
}

/* --------------------------------------------------------------- section --- */

function fileMedia(file, className) {
  if (!file.has_preview) {
    return `<div class="media-placeholder ${className}">
      <span>${e(file.category_title)}</span>
      <strong>${e(file.title)}</strong>
    </div>`;
  }
  return `<img
    src="${e(file.preview_url)}"
    alt="${e(file.title)}"
    loading="lazy"
    onerror="this.style.display='none'; this.parentElement.classList.add('missing')"
  >`;
}

function downloadButton(file, className) {
  if (!file.download_url) {
    return `<span class="btn ${className}">Файл скоро появится</span>`;
  }
  return `<a class="btn ${className}" href="${e(file.download_url)}" data-download="${e(
    file.id
  )}" target="_blank" rel="noopener" download>Скачать</a>`;
}

function fileCard(file) {
  return `
    <article class="file-card">
      <a class="file-media" href="#/file/${encodeURIComponent(file.id)}">
        ${fileMedia(file, "")}
      </a>
      <div class="file-body">
        <div class="file-meta">${e(file.category_title)} • ${file.downloads} ${plural(
          file.downloads,
          "скачивание",
          "скачивания",
          "скачиваний"
        )}</div>
        <h3 class="file-title">${e(file.title)}</h3>
        <p class="file-desc">${e(file.description || "Авторский материал HonorTech.")}</p>
        <div class="file-actions">
          ${downloadButton(file, "btn-primary")}
          <a class="btn btn-ghost" href="#/file/${encodeURIComponent(file.id)}">Подробнее</a>
        </div>
      </div>
    </article>`;
}

async function sectionView(key) {
  const category = categoryOf(key);
  const data = await backend.listFiles(key, 200);
  const items = data.items || [];
  const cards = items.map(fileCard).join("");

  return `
    <section class="page-head">
      <a class="back" href="#/">← Все коллекции</a>
      <div class="page-kicker">Коллекция / ${e(category.title)}</div>
      <h1>${e(category.title)}</h1>
      <p>${e(category.description)}</p>
    </section>

    <div class="section-head">
      <h2>Материалы</h2>
      <span>${items.length} ${plural(items.length, "файл", "файла", "файлов")}</span>
    </div>

    ${
      items.length
        ? `<section class="files">${cards}</section>`
        : emptyView(
            "В этом разделе пока нет материалов.",
            "Загляни чуть позже — админ уже готовит обновление."
          )
    }
  `;
}

/* ---------------------------------------------------------------- detail --- */

function fontTester(file) {
  if (file.category !== "fonts" || !file.font_url) return "";
  const sample = "HonorTech 2026 — Твой экран. Твой характер.";
  return `
    <div class="font-tester" id="font-tester" data-font-url="${e(
      file.font_url
    )}" data-font-id="${e(file.id)}">
      <div class="tester-head">
        <span>Предпросмотр шрифта</span>
        <span>набери свой текст</span>
      </div>
      <textarea id="font-input" rows="2" maxlength="140" spellcheck="false">${e(
        sample
      )}</textarea>
      <div class="font-sample" id="font-sample">${e(sample)}</div>
      <p class="font-status" id="font-status">Загружаю шрифт…</p>
    </div>
  `;
}

async function fileView(id) {
  const file = await backend.getFile(id);
  const telegram = file.telegram_url
    ? `<a class="btn btn-ghost btn-lg" href="${e(
        file.telegram_url
      )}" target="_blank" rel="noopener">Скачать в Telegram</a>`
    : "";

  return `
    <section class="detail">
      <div class="detail-media">
        ${fileMedia(file, "detail-placeholder")}
      </div>
      <div class="detail-info">
        <a class="back" href="#/section/${encodeURIComponent(file.category)}">← ${e(
          file.category_title
        )}</a>
        <div class="page-kicker">${e(file.category_title)} / материал #${e(file.id)}</div>
        <h1>${e(file.title)}</h1>
        <p class="detail-desc">${e(file.description || "Авторский материал HonorTech.")}</p>

        ${fontTester(file)}

        <div class="meta-grid">
          <div class="meta-item"><small>Формат</small><strong>${e(fileLabel(file))}</strong></div>
          <div class="meta-item"><small>Размер</small><strong>${humanSize(
            file.file_size
          )}</strong></div>
          <div class="meta-item"><small>Скачиваний</small><strong>${
            file.downloads
          }</strong></div>
          <div class="meta-item"><small>Добавлено</small><strong>${formatDate(
            file.created_at
          )}</strong></div>
        </div>

        <div class="detail-actions">
          ${downloadButton(file, "btn-primary btn-lg")}
          ${telegram}
          <a class="btn btn-ghost btn-lg" href="${e(supportUrl())}" ${
            supportUrl().startsWith("http") ? 'target="_blank" rel="noopener"' : ""
          }>Поддержка ${e(supportLabel())}</a>
        </div>
        <p class="note">Файл откроется сразу в браузере. Если скачивание не началось, используй кнопку «Скачать в Telegram».</p>
      </div>
    </section>
  `;
}

/* ----------------------------------------------------------------- admin --- */

function loginView() {
  const insideTelegram = Boolean(tg && tg.initData);
  const isFirebase = state.mode === "firebase";
  let note;
  if (isFirebase) {
    note = insideTelegram
      ? "Вход для администратора HonorTech. Автовход по Telegram появится позже — пока используй email и пароль администратора."
      : "Вход для администратора HonorTech. Используй email и пароль администратора.";
  } else {
    note = insideTelegram
      ? "Ты открыл приложение из Telegram, но этот аккаунт не входит в список администраторов бота. Добавь свой ID в ADMIN_IDS."
      : "Админ-панель доступна администраторам бота. Внутри Telegram вход происходит автоматически. На сайте введи пароль из WEB_ADMIN_PASSWORD.";
  }
  const emailField = isFirebase
    ? `<label class="field">
         <span>Email</span>
         <input type="email" name="email" autocomplete="username" required>
       </label>`
    : "";
  return `
    <div class="login-wrap">
      <div class="login-card">
        <div class="page-kicker">HonorTech / admin</div>
        <h1>Вход</h1>
        <p>${e(note)}</p>
        <form class="form" id="login-form">
          ${emailField}
          <label class="field">
            <span>Пароль</span>
            <input type="password" name="password" autocomplete="current-password" required>
          </label>
          <button class="btn btn-primary btn-lg" type="submit">Войти</button>
        </form>
      </div>
    </div>
  `;
}

function adminFilesView(items, total) {
  if (!items.length) {
    return emptyView("Каталог пуст.", "Нажми «Добавить» и опубликуй первый материал.");
  }
  const rows = items
    .map(
      (file) => `
        <div class="admin-row">
          <div class="admin-thumb">
            ${
              file.has_preview
                ? `<img src="${e(file.preview_url)}" alt="" loading="lazy">`
                : `<span class="thumb-empty">—</span>`
            }
          </div>
          <div class="admin-main">
            <strong>${e(file.title)}</strong>
            <small>${e(file.category_title)} • ${humanSize(file.file_size)} • ${formatDate(
              file.created_at
            )}</small>
          </div>
          <div class="admin-actions">
            <a class="btn btn-ghost" href="#/file/${encodeURIComponent(file.id)}">Открыть</a>
            <button class="btn btn-ghost" type="button" onclick="app.editFile('${e(
              file.id
            )}')">Изменить</button>
            <button class="btn btn-danger" type="button" onclick="app.deleteFile('${e(
              file.id
            )}')">Удалить</button>
          </div>
        </div>`
    )
    .join("");

  return `
    <div class="panel">
      <h2>Все материалы <span class="panel-count">${total}</span></h2>
      <div class="admin-list">${rows}</div>
    </div>
  `;
}

function addFormView() {
  const options = state.config.categories
    .map(
      (category) =>
        `<option value="${e(category.key)}">${e(category.title)}</option>`
    )
    .join("");

  return `
    <div class="panel">
      <h2>Новый материал</h2>
      <form class="form" id="add-form">
        <label class="field">
          <span>Раздел</span>
          <select name="category" required>${options}</select>
        </label>
        <label class="field">
          <span>Название</span>
          <input name="title" maxlength="80" required placeholder="Например, Monochrome Widgets">
        </label>
        <label class="field">
          <span>Описание</span>
          <textarea name="description" maxlength="500" placeholder="Коротко о материале"></textarea>
        </label>
        <div class="form-row">
          <label class="field">
            <span>Файл материала</span>
            <input type="file" name="file" required>
          </label>
          <label class="field">
            <span>Превью (изображение)</span>
            <input type="file" name="preview" accept="image/*">
          </label>
        </div>
        <button class="btn btn-primary btn-lg" type="submit">Опубликовать</button>
      </form>
    </div>
  `;
}

function statCard(value, label) {
  return `<div class="stat"><b>${value}</b><span>${e(label)}</span></div>`;
}

async function statsView() {
  const stats = await backend.stats();
  const byCategory = state.config.categories
    .map(
      (category) => `
        <div class="admin-row">
          <div class="admin-main">
            <strong>${e(category.title)}</strong>
            <small>${e(category.key)}</small>
          </div>
          <div class="admin-actions">
            <strong>${(stats.by_category && stats.by_category[category.key]) || 0}</strong>
          </div>
        </div>`
    )
    .join("");

  return `
    <div class="panel">
      <h2>Статистика</h2>
      <div class="stats-grid">
        ${statCard(stats.users, "Пользователи")}
        ${statCard(stats.files, "Материалы")}
        ${statCard(stats.downloads, "Скачивания")}
        ${statCard(state.config.categories.length, "Разделы")}
      </div>
      <div class="section-head"><h2 class="subhead">По разделам</h2></div>
      <div class="admin-list">${byCategory}</div>
    </div>
  `;
}

async function adminView() {
  if (!state.me || !state.me.is_admin) return loginView();

  const tabs = [
    ["files", "Материалы"],
    ["add", "Добавить"],
    ["stats", "Статистика"],
  ];
  const tabsHtml = tabs
    .map(
      ([key, label]) =>
        `<button class="tab ${
          state.adminTab === key ? "active" : ""
        }" type="button" onclick="app.setAdminTab('${key}')">${label}</button>`
    )
    .join("");

  let body = "";
  if (state.adminTab === "add") {
    body = addFormView();
  } else if (state.adminTab === "stats") {
    body = await statsView();
  } else {
    const data = await backend.listFiles(null, 500);
    body = adminFilesView(data.items || [], data.total || 0);
  }

  const via = state.me.user && state.me.user.via;
  const canLogout =
    via === "password" || via === "firebase"
      ? `<button class="btn btn-ghost" type="button" onclick="app.logout()">Выйти</button>`
      : "";

  return `
    <section class="page-head">
      <a class="back" href="#/">← На сайт</a>
      <div class="page-kicker">HonorTech / управление</div>
      <h1>Админ-панель</h1>
      <p>Добавляй материалы, меняй превью и следи за статистикой. Всё, что загружено здесь, сразу появляется в боте — и наоборот.</p>
    </section>
    <div class="tabs">
      ${tabsHtml}
      <span class="tabs-spacer"></span>
      ${canLogout}
    </div>
    ${body}
  `;
}

/* ----------------------------------------------------------------- modal --- */

function closeModal() {
  const root = document.getElementById("modal-root");
  if (root) root.innerHTML = "";
}

async function editFile(id) {
  try {
    const file = await backend.getFile(id);
    const root = document.getElementById("modal-root");
    root.innerHTML = `
      <div class="modal-backdrop" onclick="if (event.target === this) app.closeModal()">
        <div class="modal">
          <h2>Изменить материал</h2>
          <form class="form" id="edit-form">
            <label class="field">
              <span>Название</span>
              <input name="title" value="${e(file.title)}" maxlength="80" required>
            </label>
            <label class="field">
              <span>Описание</span>
              <textarea name="description" maxlength="500">${e(file.description)}</textarea>
            </label>
            <label class="field">
              <span>Новое превью (необязательно)</span>
              <input type="file" name="preview" accept="image/*">
            </label>
            <div class="modal-actions">
              <button class="btn btn-ghost" type="button" onclick="app.closeModal()">Отмена</button>
              <button class="btn btn-primary" type="submit">Сохранить</button>
            </div>
          </form>
        </div>
      </div>
    `;

    const form = document.getElementById("edit-form");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new FormData(form);
      const preview = data.get("preview");
      if (!preview || !preview.name) data.delete("preview");
      const submit = form.querySelector('button[type="submit"]');
      submit.disabled = true;
      submit.textContent = "Сохраняем…";
      try {
        await backend.updateFile(id, data);
        closeModal();
        toast("Изменения сохранены");
        render();
      } catch (error) {
        toast(error.message);
        submit.disabled = false;
        submit.textContent = "Сохранить";
      }
    });
  } catch (error) {
    toast(error.message);
  }
}

async function deleteFile(id) {
  if (!window.confirm("Удалить материал? Действие необратимо.")) return;
  try {
    await backend.deleteFile(id);
    toast("Материал удалён");
    render();
  } catch (error) {
    toast(error.message);
  }
}

/* ------------------------------------------------------------- rendering --- */

function bindView() {
  const loginForm = document.getElementById("login-form");
  if (loginForm) {
    loginForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new FormData(loginForm);
      const emailField = loginForm.querySelector('[name="email"]');
      const email = emailField ? String(emailField.value || "").trim() : "";
      const submit = loginForm.querySelector('button[type="submit"]');
      submit.disabled = true;
      submit.textContent = "Проверяем…";
      try {
        await backend.login(email, data.get("password") || "");
        toast("Добро пожаловать");
        render();
      } catch (error) {
        toast(error.message);
        submit.disabled = false;
        submit.textContent = "Войти";
      }
    });
  }

  const addForm = document.getElementById("add-form");
  if (addForm) {
    addForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new FormData(addForm);
      const submit = addForm.querySelector('button[type="submit"]');
      submit.disabled = true;
      submit.textContent = "Публикуем…";
      try {
        await backend.createFile(data);
        state.adminTab = "files";
        toast("Материал опубликован");
        render();
      } catch (error) {
        toast(error.message);
        submit.disabled = false;
        submit.textContent = "Опубликовать";
      }
    });
  }
}

async function loadFontBuffer(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const buffer = await response.arrayBuffer();
  if (!buffer.byteLength) throw new Error("empty font");
  const bytes = new Uint8Array(buffer);
  const isZip = bytes.length > 4 && bytes[0] === 0x50 && bytes[1] === 0x4b;
  if (!isZip) return buffer;

  await loadScript("https://cdn.jsdelivr.net/npm/jszip@3.10.1/dist/jszip.min.js");
  if (typeof JSZip === "undefined") throw new Error("JSZip не загрузился");
  const archive = await JSZip.loadAsync(buffer);
  const names = Object.keys(archive.files).filter(
    (name) => !archive.files[name].dir && /\.(ttf|otf|woff2?|ttc)$/i.test(name)
  );
  let best = null;
  for (const name of names) {
    const data = await archive.files[name].async("arraybuffer");
    if (!best || data.byteLength > best.byteLength) best = data;
  }
  if (!best) throw new Error("В архиве нет шрифта");
  return best;
}

async function bindFontTester() {
  const tester = document.getElementById("font-tester");
  if (!tester) return;
  const input = document.getElementById("font-input");
  const sample = document.getElementById("font-sample");
  const status = document.getElementById("font-status");
  if (!input || !sample || !status) return;

  const apply = () => {
    sample.textContent = input.value.trim() || "HonorTech";
  };
  input.addEventListener("input", apply);
  apply();

  const url = tester.dataset.fontUrl;
  const family = `HTFont${String(tester.dataset.fontId || Date.now()).replace(/[^a-zA-Z0-9]/g, "")}`;
  try {
    const buffer = await loadFontBuffer(url);
    const face = new FontFace(family, buffer);
    await face.load();
    document.fonts.add(face);
    sample.style.fontFamily = `"${family}", monospace`;
    status.textContent = "Шрифт загружен. Введи свой текст выше.";
  } catch (error) {
    status.textContent =
      "Браузер не смог открыть этот файл шрифта. Скачай его и установи на телефон.";
  }
}

async function render() {
  state.route = parseRoute();
  renderNav();
  renderFooter();

  const view = document.getElementById("view");
  if (!view) return;

  const route = state.route;
  try {
    if (route.name === "section") {
      view.innerHTML = await sectionView(route.key);
    } else if (route.name === "file") {
      view.innerHTML = await fileView(route.id);
      bindFontTester();
    } else if (route.name === "admin") {
      view.innerHTML = await adminView();
      bindView();
    } else {
      view.innerHTML = homeView();
    }
    document.title =
      route.name === "home" ? "HonorTech — каталог" : "HonorTech — материалы";
  } catch (error) {
    view.innerHTML = errorView(error.message);
  }

  window.scrollTo({ top: 0, behavior: "auto" });
}

/* ------------------------------------------------------------------ init --- */

function initTelegram() {
  if (!tg) return;
  try {
    tg.ready();
    tg.expand();
    if (tg.setHeaderColor) tg.setHeaderColor("#f2f0ea");
    if (tg.setBackgroundColor) tg.setBackgroundColor("#f2f0ea");
  } catch (error) {
    /* Telegram WebApp may be partially available in a regular browser. */
  }
}

async function init() {
  initTelegram();
  try {
    if (firebaseConfigured()) {
      try {
        await initFirebase();
        state.mode = "firebase";
      } catch (error) {
        console.warn("Firebase недоступен, включаю локальный режим", error);
        state.mode = "local";
      }
    }
    state.config = await backend.getConfig();
    state.me = await backend.me();
  } catch (error) {
    const view = document.getElementById("view");
    if (view) {
      view.innerHTML = errorView(`Не удалось загрузить каталог. ${error.message}`);
    }
    return;
  }
  await render();
}

document.addEventListener("click", (event) => {
  const link = event.target.closest("a[data-download]");
  if (!link) return;
  const id = link.getAttribute("data-download");
  if (id) backend.trackDownload(id);
});

window.addEventListener("hashchange", () => {
  const raw = window.location.hash || "";
  if (raw && !raw.startsWith("#/")) return;
  render();
});

window.app = {
  editFile,
  deleteFile,
  closeModal,
  setAdminTab(tab) {
    state.adminTab = tab;
    render();
  },
  async logout() {
    try {
      await backend.logout();
      toast("Вы вышли из админки");
      if (window.location.hash !== "#/admin") navigate("#/admin");
      else render();
    } catch (error) {
      toast(error.message);
    }
  },
};

init();
