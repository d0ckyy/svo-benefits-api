import json

from app.schemas.sanatorium import get_injury_type_options


def build_sanatoriums_admin_html() -> str:
    html = """<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Админка санаториев</title>
  <style>
    :root {
      color-scheme: light;
      --panel: rgba(255, 252, 248, 0.94);
      --line: #d4c9bb;
      --text: #202020;
      --muted: #655b4f;
      --accent: #0f766e;
      --accent-soft: #dff4f1;
      --danger: #b42318;
      --danger-soft: #fee4e2;
      --success: #027a48;
      --shadow: 0 18px 40px rgba(52, 42, 24, 0.08);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", Tahoma, sans-serif;
      background:
        radial-gradient(circle at top left, rgba(255, 255, 255, 0.9), transparent 30%),
        linear-gradient(180deg, #efe6d8 0%, #f7f3ec 45%, #f4efe7 100%);
      color: var(--text);
    }
    .page {
      max-width: 1440px;
      margin: 0 auto;
      padding: 24px;
    }
    .hero {
      margin-bottom: 20px;
      padding: 28px;
      border: 1px solid rgba(212, 201, 187, 0.9);
      border-radius: 24px;
      background:
        linear-gradient(135deg, rgba(255, 252, 248, 0.98), rgba(231, 245, 241, 0.92)),
        linear-gradient(160deg, rgba(15, 118, 110, 0.08), transparent 65%);
      box-shadow: var(--shadow);
    }
    .hero h1 {
      margin: 0 0 10px;
      font-size: 32px;
      line-height: 1.1;
    }
    .hero p {
      margin: 0;
      max-width: 900px;
      color: var(--muted);
      font-size: 15px;
    }
    .grid {
      display: grid;
      grid-template-columns: 420px 1fr;
      gap: 20px;
    }
    .card {
      background: var(--panel);
      border: 1px solid rgba(212, 201, 187, 0.85);
      border-radius: 24px;
      padding: 20px;
      box-shadow: var(--shadow);
      backdrop-filter: blur(8px);
    }
    .card h2 {
      margin: 0 0 6px;
      font-size: 20px;
    }
    .card p {
      margin: 0 0 16px;
      color: var(--muted);
      font-size: 13px;
    }
    .field {
      margin-bottom: 14px;
    }
    .field label {
      display: block;
      margin-bottom: 6px;
      color: var(--muted);
      font-size: 13px;
    }
    .field input,
    .field textarea {
      width: 100%;
      padding: 11px 13px;
      border-radius: 14px;
      border: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.96);
      color: var(--text);
      font-size: 14px;
    }
    .field textarea {
      min-height: 120px;
      resize: vertical;
      line-height: 1.45;
    }
    .coords {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
    }
    .check-grid {
      display: grid;
      grid-template-columns: 1fr;
      gap: 8px;
      max-height: 260px;
      overflow: auto;
      padding: 8px;
      border: 1px solid var(--line);
      border-radius: 16px;
      background: rgba(255, 255, 255, 0.82);
    }
    .check {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 8px 10px;
      border-radius: 12px;
      background: rgba(244, 246, 248, 0.85);
    }
    .check input {
      margin-top: 2px;
      width: min-content;
    }
    .actions {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      margin-top: 14px;
    }
    button {
      border: 0;
      border-radius: 14px;
      padding: 11px 16px;
      font-size: 14px;
      cursor: pointer;
      background: var(--accent);
      color: #fff;
      box-shadow: 0 10px 22px rgba(15, 118, 110, 0.2);
    }
    button.secondary {
      background: var(--accent-soft);
      color: var(--accent);
      box-shadow: none;
    }
    button.ghost {
      background: #fff;
      color: var(--text);
      border: 1px solid var(--line);
      box-shadow: none;
    }
    button.danger {
      background: var(--danger-soft);
      color: var(--danger);
      box-shadow: none;
    }
    .status {
      display: none;
      margin-top: 14px;
      padding: 13px 14px;
      border-radius: 14px;
      font-size: 14px;
      white-space: pre-wrap;
    }
    .status.show { display: block; }
    .status.info { background: #eff8ff; color: #175cd3; }
    .status.success { background: #ecfdf3; color: var(--success); }
    .status.error { background: #fef3f2; color: var(--danger); }
    .toolbar {
      display: flex;
      align-items: end;
      justify-content: space-between;
      gap: 14px;
      margin-bottom: 16px;
      flex-wrap: wrap;
    }
    .toolbar p {
      margin: 4px 0 0;
      color: var(--muted);
      font-size: 13px;
    }
    .muted {
      color: var(--muted);
      font-size: 13px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 14px;
    }
    th, td {
      padding: 13px 10px;
      border-bottom: 1px solid rgba(212, 201, 187, 0.7);
      vertical-align: top;
      text-align: left;
    }
    th {
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .name {
      font-weight: 600;
      margin-bottom: 4px;
    }
    .description {
      max-width: 320px;
      color: var(--muted);
      line-height: 1.45;
    }
    .pills {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .pill {
      display: inline-flex;
      align-items: center;
      padding: 5px 10px;
      border-radius: 8px;
      background: rgba(15, 118, 110, 0.1);
      color: var(--accent);
      font-size: 12px;
      line-height: 1.2;
    }
    .row-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .row-actions button {
      padding: 8px 12px;
      font-size: 13px;
    }
    .hidden {
      display: none;
    }
    .empty {
      padding: 18px 10px;
      color: var(--muted);
    }
    @media (max-width: 1080px) {
      .grid { grid-template-columns: 1fr; }
    }
    @media (max-width: 640px) {
      .page { padding: 14px; }
      .hero, .card { padding: 18px; border-radius: 18px; }
      .coords { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="page">
    <section class="hero">
      <h1>Санатории для мобильного приложения</h1>
      <p>Здесь менеджер управляет списком санаториев для мобильного приложения. Для подбора у каждого санатория задаются коды <code>injuryTypes</code> с травмами и профилями лечения, а человекочитаемое направление лечения остаётся отдельным текстовым полем.</p>
    </section>

    <div class="grid">
      <section class="card">
        <h2 id="form-title">Новый санаторий</h2>
        <p id="form-note">Создание новой записи. Для сохранения укажите хотя бы один код травмы или профиля лечения, если санаторий должен участвовать в автоматическом подборе.</p>

        <form id="sanatorium-form">
          <input id="editing-id" type="hidden" />

          <div class="field">
            <label for="name">Название</label>
            <input id="name" name="name" placeholder="Например, Санаторий Волжские берега" required />
          </div>

          <div class="field">
            <label for="address">Адрес</label>
            <input id="address" name="address" placeholder="Полный адрес" required />
          </div>

          <div class="coords">
            <div class="field">
              <label for="latitude">Широта</label>
              <input id="latitude" name="latitude" type="number" step="any" min="-90" max="90" placeholder="54.1838" required />
            </div>

            <div class="field">
              <label for="longitude">Долгота</label>
              <input id="longitude" name="longitude" type="number" step="any" min="-180" max="180" placeholder="45.1749" required />
            </div>
          </div>

          <div class="field">
            <label for="treatment_direction">Направление лечения</label>
            <input id="treatment_direction" name="treatment_direction" placeholder="Например, реабилитация, кардиология, неврология" required />
          </div>

          <div class="field">
            <label>Травмы и профили для подбора в приложении</label>
            <div id="injury-types-box" class="check-grid"></div>
          </div>

          <div class="field">
            <label for="description">Описание санатория</label>
            <textarea id="description" name="description" placeholder="Описание для списка и карточки в приложении" required></textarea>
          </div>

          <div class="actions">
            <button type="submit" id="submit-button">Добавить санаторий</button>
            <button type="button" class="ghost hidden" id="cancel-edit-button">Отменить редактирование</button>
            <button type="button" class="secondary" id="refresh-button">Обновить список</button>
          </div>
        </form>
        <div id="status" class="status"></div>
      </section>

      <section class="card">
        <div class="toolbar">
          <div>
            <h2 style="margin:0;">Список санаториев</h2>
            <p>Публичный источник для мобильного приложения: <code>GET /api/v1/sanatoriums</code></p>
          </div>
          <div class="muted" id="count-label">Загрузка...</div>
        </div>
        <div style="overflow:auto;">
          <table>
            <thead>
              <tr>
                <th>Название и адрес</th>
                <th>Координаты</th>
                <th>Травмы</th>
                <th>Направление лечения</th>
                <th>Описание</th>
                <th>Действия</th>
              </tr>
            </thead>
            <tbody id="sanatoriums-body">
              <tr><td colspan="6" class="empty">Загрузка списка...</td></tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>
  </div>

  <script>
    const adminApiBase = window.location.pathname.replace(/\\/ui\\/?$/, "");
    const injuryTypeOptions = __INJURY_OPTIONS__;
    const injuryTypeLabels = Object.fromEntries(injuryTypeOptions.map((item) => [item.value, item.label]));
    const form = document.getElementById("sanatorium-form");
    const editingIdInput = document.getElementById("editing-id");
    const formTitle = document.getElementById("form-title");
    const formNote = document.getElementById("form-note");
    const submitButton = document.getElementById("submit-button");
    const cancelEditButton = document.getElementById("cancel-edit-button");
    const refreshButton = document.getElementById("refresh-button");
    const nameInput = document.getElementById("name");
    const addressInput = document.getElementById("address");
    const latitudeInput = document.getElementById("latitude");
    const longitudeInput = document.getElementById("longitude");
    const treatmentDirectionInput = document.getElementById("treatment_direction");
    const descriptionInput = document.getElementById("description");
    const injuryTypesBox = document.getElementById("injury-types-box");
    const body = document.getElementById("sanatoriums-body");
    const countLabel = document.getElementById("count-label");
    const statusBox = document.getElementById("status");
    let currentItems = [];

    function setStatus(kind, text) {
      statusBox.className = "status show " + kind;
      statusBox.textContent = text;
    }

    function clearStatus() {
      statusBox.className = "status";
      statusBox.textContent = "";
    }

    function extractErrorMessage(payload, fallback) {
      if (!payload || typeof payload !== "object") {
        return fallback;
      }
      if (typeof payload.detail === "string" && payload.detail.trim()) {
        return payload.detail;
      }
      if (Array.isArray(payload.detail) && payload.detail.length) {
        return payload.detail.map((item) => {
          if (!item || typeof item !== "object") {
            return String(item);
          }
          const path = Array.isArray(item.loc) ? item.loc.join(".") : "";
          return path ? `${path}: ${item.msg || "Ошибка валидации"}` : (item.msg || "Ошибка валидации");
        }).join("; ");
      }
      return fallback;
    }

    function escapeHtml(text) {
      return String(text)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
    }

    function truncate(text, maxLength) {
      const value = String(text);
      return value.length > maxLength ? value.slice(0, maxLength - 3) + "..." : value;
    }

    function renderInjuryTypeCheckboxes() {
      injuryTypesBox.innerHTML = injuryTypeOptions.map((item) => `
        <label class="check">
          <input type="checkbox" value="${item.value}" data-injury-type="${item.value}" />
          <span>${escapeHtml(item.label)}</span>
        </label>
      `).join("");
    }

    function getSelectedInjuryTypes() {
      return Array.from(injuryTypesBox.querySelectorAll("input[data-injury-type]:checked")).map((input) => input.value);
    }

    function setSelectedInjuryTypes(values) {
      const selected = new Set(values || []);
      Array.from(injuryTypesBox.querySelectorAll("input[data-injury-type]")).forEach((input) => {
        input.checked = selected.has(input.value);
      });
    }

    function renderInjuryPills(values) {
      if (!values || !values.length) {
        return '<span class="muted">Не задано</span>';
      }
      return `<div class="pills">${values.map((value) => `<span class="pill">${escapeHtml(injuryTypeLabels[value] || value)}</span>`).join("")}</div>`;
    }

    function resetForm() {
      editingIdInput.value = "";
      form.reset();
      setSelectedInjuryTypes([]);
      formTitle.textContent = "Новый санаторий";
      formNote.textContent = "Создание новой записи. Для сохранения укажите хотя бы один код травмы или профиля лечения, если санаторий должен участвовать в автоматическом подборе.";
      submitButton.textContent = "Добавить санаторий";
      cancelEditButton.classList.add("hidden");
    }

    function startEdit(id) {
      const item = currentItems.find((candidate) => String(candidate.id) === String(id));
      if (!item) {
        setStatus("error", "Не удалось найти санаторий для редактирования.");
        return;
      }

      editingIdInput.value = String(item.id);
      nameInput.value = item.name || "";
      addressInput.value = item.address || "";
      latitudeInput.value = item.latitude ?? "";
      longitudeInput.value = item.longitude ?? "";
      treatmentDirectionInput.value = item.treatmentDirection || "";
      descriptionInput.value = item.description || "";
      setSelectedInjuryTypes(item.injuryTypes || []);

      formTitle.textContent = "Редактирование санатория";
      formNote.textContent = `Редактируется запись #${item.id}. После сохранения мобильное приложение будет получать обновлённые значения.`;
      submitButton.textContent = "Сохранить изменения";
      cancelEditButton.classList.remove("hidden");
      window.scrollTo({ top: 0, behavior: "smooth" });
    }

    function renderSanatoriums(items) {
      currentItems = items || [];
      if (!currentItems.length) {
        body.innerHTML = '<tr><td colspan="6" class="empty">Санатории пока не добавлены.</td></tr>';
        return;
      }

      body.innerHTML = currentItems.map((item) => `
        <tr>
          <td>
            <div class="name">${escapeHtml(item.name)}</div>
            <div class="muted">${escapeHtml(item.address)}</div>
          </td>
          <td>${item.latitude}, ${item.longitude}</td>
          <td>${renderInjuryPills(item.injuryTypes)}</td>
          <td>${escapeHtml(item.treatmentDirection)}</td>
          <td class="description" title="${escapeHtml(item.description)}">${escapeHtml(truncate(item.description, 180))}</td>
          <td>
            <div class="row-actions">
              <button type="button" class="secondary" data-edit="${item.id}">Редактировать</button>
              <button type="button" class="danger" data-delete="${item.id}">Удалить</button>
            </div>
          </td>
        </tr>
      `).join("");
    }

    async function loadSanatoriums() {
      const response = await fetch(`${adminApiBase}?limit=500&offset=0`);
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(extractErrorMessage(payload, "Не удалось получить список санаториев"));
      }
      countLabel.textContent = "Всего: " + (payload.total || 0);
      renderSanatoriums(payload.items || []);
    }

    async function saveSanatorium() {
      const editingId = editingIdInput.value.trim();
      const payload = {
        name: nameInput.value.trim(),
        address: addressInput.value.trim(),
        latitude: Number(latitudeInput.value),
        longitude: Number(longitudeInput.value),
        treatmentDirection: treatmentDirectionInput.value.trim(),
        injuryTypes: getSelectedInjuryTypes(),
        description: descriptionInput.value.trim()
      };

      const method = editingId ? "PUT" : "POST";
      const url = editingId ? `${adminApiBase}/${editingId}` : adminApiBase;
      setStatus("info", editingId ? "Санаторий обновляется..." : "Санаторий сохраняется...");

      const response = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const result = await response.json();

      if (!response.ok) {
        setStatus("error", extractErrorMessage(result, "Не удалось сохранить санаторий"));
        return false;
      }

      setStatus("success", editingId ? "Санаторий обновлён." : "Санаторий добавлен.");
      resetForm();
      await loadSanatoriums();
      return true;
    }

    async function removeSanatorium(id) {
      setStatus("info", "Санаторий удаляется...");
      const response = await fetch(`${adminApiBase}/${id}`, { method: "DELETE" });
      if (!response.ok) {
        let detail = "Не удалось удалить санаторий";
        try {
          const payload = await response.json();
          detail = extractErrorMessage(payload, detail);
        } catch (error) {
          // noop
        }
        throw new Error(detail);
      }

      if (editingIdInput.value === String(id)) {
        resetForm();
      }
      setStatus("success", "Санаторий удалён.");
      await loadSanatoriums();
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearStatus();
      await saveSanatorium();
    });

    cancelEditButton.addEventListener("click", () => {
      clearStatus();
      resetForm();
    });

    refreshButton.addEventListener("click", async () => {
      try {
        clearStatus();
        await loadSanatoriums();
      } catch (error) {
        setStatus("error", error.message || String(error));
      }
    });

    body.addEventListener("click", async (event) => {
      const target = event.target;
      if (!(target instanceof HTMLElement)) {
        return;
      }

      const editId = target.dataset.edit;
      if (editId) {
        clearStatus();
        startEdit(editId);
        return;
      }

      const deleteId = target.dataset.delete;
      if (deleteId) {
        if (!window.confirm("Удалить этот санаторий?")) {
          return;
        }
        try {
          await removeSanatorium(deleteId);
        } catch (error) {
          setStatus("error", error.message || String(error));
        }
      }
    });

    renderInjuryTypeCheckboxes();
    resetForm();
    loadSanatoriums().catch((error) => {
      setStatus("error", error.message || String(error));
      body.innerHTML = '<tr><td colspan="6" class="empty">Не удалось загрузить список санаториев.</td></tr>';
    });
  </script>
</body>
</html>"""
    return html.replace("__INJURY_OPTIONS__", json.dumps(get_injury_type_options(), ensure_ascii=False))
