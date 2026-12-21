// Generic In-App Modal Dialog Manager (replaces browser alert, confirm, prompt)
const AppModal = {
  activeResolver: null,

  _esc(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  },

  alert({ title = "Upozornění", message = "", confirmText = "Rozumím", isHtml = false } = {}) {
    return new Promise((resolve) => {
      this.activeResolver = () => resolve(true);
      const backdrop = document.getElementById('app-modal-backdrop');
      const titleEl = document.getElementById('app-modal-title');
      const bodyEl = document.getElementById('app-modal-body');
      const actionsEl = document.getElementById('app-modal-actions');
      if (!backdrop || !bodyEl) {
        return resolve(true);
      }

      titleEl.textContent = title;
      bodyEl.innerHTML = `<div style="margin:0; font-size:0.9rem; line-height:1.5; color:var(--text-main);">${isHtml ? message : this._esc(message)}</div>`;
      actionsEl.innerHTML = `
        <button type="button" class="btn btn-primary btn-sm" id="app-modal-ok-btn">${this._esc(confirmText)}</button>
      `;

      backdrop.style.display = 'flex';
      const okBtn = document.getElementById('app-modal-ok-btn');
      if (okBtn) {
        okBtn.focus();
        okBtn.onclick = () => this.close(true);
      }
    });
  },

  confirm({ title = "Potvrzení akce", message = "Opravdu chcete provést tuto akci?", confirmText = "Potvrdit", cancelText = "Zrušit", danger = false } = {}) {
    return new Promise((resolve) => {
      this.activeResolver = (val) => resolve(!!val);
      const backdrop = document.getElementById('app-modal-backdrop');
      const titleEl = document.getElementById('app-modal-title');
      const bodyEl = document.getElementById('app-modal-body');
      const actionsEl = document.getElementById('app-modal-actions');
      if (!backdrop || !bodyEl) {
        return resolve(false);
      }

      titleEl.textContent = title;
      bodyEl.innerHTML = `<p style="margin:0; font-size:0.9rem; line-height:1.5; color:var(--text-main);">${this._esc(message)}</p>`;
      actionsEl.innerHTML = `
        <button type="button" class="btn btn-secondary btn-sm" id="app-modal-cancel-btn">${this._esc(cancelText)}</button>
        <button type="button" class="btn ${danger ? 'btn-danger' : 'btn-primary'} btn-sm" id="app-modal-confirm-btn">${this._esc(confirmText)}</button>
      `;

      backdrop.style.display = 'flex';
      const cBtn = document.getElementById('app-modal-confirm-btn');
      const cancelBtn = document.getElementById('app-modal-cancel-btn');
      if (cancelBtn) cancelBtn.onclick = () => this.close(false);
      if (cBtn) {
        cBtn.focus();
        cBtn.onclick = () => this.close(true);
      }
    });
  },

  prompt({ title = "Zadání hodnoty", message = "", defaultValue = "", placeholder = "", confirmText = "Uložit", cancelText = "Zrušit", inputType = "text" } = {}) {
    return new Promise((resolve) => {
      this.activeResolver = (val) => resolve(val);
      const backdrop = document.getElementById('app-modal-backdrop');
      const titleEl = document.getElementById('app-modal-title');
      const bodyEl = document.getElementById('app-modal-body');
      const actionsEl = document.getElementById('app-modal-actions');
      if (!backdrop || !bodyEl) {
        return resolve(null);
      }

      titleEl.textContent = title;
      bodyEl.innerHTML = `
        ${message ? `<p style="margin:0 0 10px 0; font-size:0.88rem; color:var(--text-main);">${this._esc(message)}</p>` : ''}
        <input type="${inputType}" id="app-modal-prompt-input" class="form-control" value="${this._esc(String(defaultValue || ''))}" placeholder="${this._esc(placeholder)}" style="width:100%; box-sizing:border-box;">
      `;
      actionsEl.innerHTML = `
        <button type="button" class="btn btn-secondary btn-sm" id="app-modal-cancel-btn">${this._esc(cancelText)}</button>
        <button type="button" class="btn btn-primary btn-sm" id="app-modal-confirm-btn">${this._esc(confirmText)}</button>
      `;

      backdrop.style.display = 'flex';
      const inp = document.getElementById('app-modal-prompt-input');
      const cBtn = document.getElementById('app-modal-confirm-btn');
      const cancelBtn = document.getElementById('app-modal-cancel-btn');
      if (cancelBtn) cancelBtn.onclick = () => this.close(null);

      const submit = () => {
        const val = inp ? inp.value : '';
        this.close(val);
      };

      if (cBtn) cBtn.onclick = submit;
      if (inp) {
        inp.focus();
        inp.select();
        inp.onkeydown = (e) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            submit();
          } else if (e.key === 'Escape') {
            e.preventDefault();
            this.close(null);
          }
        };
      }
    });
  },

  showForm({ title = "Formulář", fields = [], confirmText = "Uložit", cancelText = "Zrušit" } = {}) {
    return new Promise((resolve) => {
      this.activeResolver = (val) => resolve(val);
      const backdrop = document.getElementById('app-modal-backdrop');
      const titleEl = document.getElementById('app-modal-title');
      const bodyEl = document.getElementById('app-modal-body');
      const actionsEl = document.getElementById('app-modal-actions');
      if (!backdrop || !bodyEl) return resolve(null);

      titleEl.textContent = title;
      
      const formHtml = fields.map(f => {
        const fieldKey = f.id || f.name;
        if (f.type === 'select') {
          const opts = (f.options || []).map(o => {
            const val = typeof o === 'object' ? o.value : o;
            const lbl = typeof o === 'object' ? o.label : o;
            const sel = String(val) === String(f.value) ? 'selected' : '';
            return `<option value="${this._esc(String(val))}" ${sel}>${this._esc(String(lbl))}</option>`;
          }).join('');
          return `
            <div class="form-group" style="margin-bottom:12px;">
              <label class="form-label" style="font-size:0.82rem; font-weight:600; display:block; margin-bottom:4px;">${this._esc(f.label)}</label>
              <select id="modal-field-${fieldKey}" class="form-control" style="width:100%;">${opts}</select>
            </div>
          `;
        } else if (f.type === 'textarea') {
          return `
            <div class="form-group" style="margin-bottom:12px;">
              <label class="form-label" style="font-size:0.82rem; font-weight:600; display:block; margin-bottom:4px;">${this._esc(f.label)}</label>
              <textarea id="modal-field-${fieldKey}" class="form-control" rows="${f.rows || 3}" style="width:100%; box-sizing:border-box;">${this._esc(String(f.value || ''))}</textarea>
            </div>
          `;
        } else {
          const stepAttr = f.step ? `step="${f.step}"` : '';
          const minAttr = f.min !== undefined ? `min="${f.min}"` : '';
          return `
            <div class="form-group" style="margin-bottom:12px;">
              <label class="form-label" style="font-size:0.82rem; font-weight:600; display:block; margin-bottom:4px;">${this._esc(f.label)}</label>
              <input type="${f.type || 'text'}" id="modal-field-${fieldKey}" class="form-control" value="${this._esc(String(f.value !== undefined ? f.value : ''))}" ${stepAttr} ${minAttr} style="width:100%; box-sizing:border-box;">
            </div>
          `;
        }
      }).join('');

      bodyEl.innerHTML = `<form id="app-modal-form" onsubmit="event.preventDefault();">${formHtml}</form>`;
      actionsEl.innerHTML = `
        <button type="button" class="btn btn-secondary btn-sm" id="app-modal-cancel-btn">${this._esc(cancelText)}</button>
        <button type="button" class="btn btn-primary btn-sm" id="app-modal-confirm-btn">${this._esc(confirmText)}</button>
      `;

      backdrop.style.display = 'flex';
      const cBtn = document.getElementById('app-modal-confirm-btn');
      const cancelBtn = document.getElementById('app-modal-cancel-btn');
      if (cancelBtn) cancelBtn.onclick = () => this.close(null);

      const collect = () => {
        const result = {};
        for (const f of fields) {
          const fieldKey = f.id || f.name;
          const el = document.getElementById(`modal-field-${fieldKey}`);
          if (el) {
            const parsedVal = f.type === 'number' ? (parseFloat(el.value) || 0) : el.value;
            result[fieldKey] = parsedVal;
            if (f.id) result[f.id] = parsedVal;
            if (f.name) result[f.name] = parsedVal;
          }
        }
        this.close(result);
      };

      if (cBtn) cBtn.onclick = collect;
      const firstInp = bodyEl.querySelector('input, select, textarea');
      if (firstInp) {
        firstInp.focus();
        if (firstInp.select) firstInp.select();
      }
    });
  },

  close(result = null) {
    const backdrop = document.getElementById('app-modal-backdrop');
    if (backdrop) backdrop.style.display = 'none';
    if (this.activeResolver) {
      const res = this.activeResolver;
      this.activeResolver = null;
      res(result);
    }
  }
};
window.AppModal = AppModal;

// Main Application Controller with Dark Mode, Settings Overlay, Acrobat Tools, and Role-Based Access
const App = {
  currentUser: null,
  semesters: [],
  activeSemesterId: null,
  slots: [],
  measurements: [],
  commentPresets: [],
  deductionPresets: [],
  currentProtocol: null,
  currentProtocolIndex: -1,
  loadedProtocols: [],
  allUsers: [],
  currentView: 'dashboard',
  layoutMode: localStorage.getItem('praktika_layout_mode') || 'split',
  toolbarPos: localStorage.getItem('praktika_toolbar_pos') || 'vertical',
  theme: localStorage.getItem('praktika_theme') || 'light',
  gradingDockSide: localStorage.getItem('praktika_grading_dock_side') || 'right',
  aiDrawerDockSide: localStorage.getItem('praktika_ai_dock_side') || 'left',
  aiDrawerFloating: localStorage.getItem('praktika_ai_floating') === 'true',
  allowBothPanelsSameSide: localStorage.getItem('praktika_allow_both_panels_same_side') === 'true',
  currentAutodetectPromise: null,
  currentAutodetectPending: false,
  selectedProtocolIds: new Set(),
  currentSort: { column: 'student', dir: 'asc' },

  async init() {
    this.applyTheme(this.theme);
    const savedCol = localStorage.getItem('praktika_sort_column');
    const savedDir = localStorage.getItem('praktika_sort_dir');
    if (savedCol) {
      this.currentSort = { column: savedCol, dir: savedDir || 'asc' };
    }
    await this.checkAuth();
    await this.loadInitialMetadata();
    await this.loadPresets();
    this.setupEventListeners();
    this.initColumnVisibility();
    this.setupDragAndDrop();
    this.setupClientErrorLogging();
    this.setupGradingDockDrag();
    this.setupAIDrawerDrag();
    this.setupAllPanelResizers();
    this.setupAIChatInputAutoGrow();

    // Ensure docking sides default to opposite sides if not allowed on same side
    if (!this.allowBothPanelsSameSide && this.gradingDockSide === this.aiDrawerDockSide) {
      this.aiDrawerDockSide = (this.gradingDockSide === 'right') ? 'left' : 'right';
      localStorage.setItem('praktika_ai_dock_side', this.aiDrawerDockSide);
    }
    this.ensureOppositePanels('init');
    this.updateGradingDockSideButton();
    this.updateAIDockSideButton();
    this.checkAIKeyStatus();
    this.loadMoodleConfig();
    this.showView('dashboard');
    this.applyLayoutMode();
    this.applyToolbarPosition();

    // Background interval check for autosave every 30 seconds
    setInterval(() => {
      if (this.isDirty && this.currentView === 'studio') {
        this.triggerAutosave();
      }
    }, 30000);
  },

  // Theme Management
  applyTheme(theme) {
    this.theme = theme;
    localStorage.setItem('praktika_theme', theme);
    document.documentElement.setAttribute('data-theme', theme);
    const themeIcon = document.getElementById('theme-toggle-icon');
    const themeLabel = document.getElementById('theme-toggle-label');
    if (themeIcon) {
      themeIcon.textContent = theme === 'dark' ? '☀️' : '🌙';
    }
    if (themeLabel) {
      themeLabel.textContent = theme === 'dark' ? 'Světlý režim' : 'Tmavý režim';
    }
  },

  toggleTheme() {
    const next = this.theme === 'dark' ? 'light' : 'dark';
    this.applyTheme(next);
    this.showToast(next === 'dark' ? 'Tmavý režim aktivován' : 'Světlý režim aktivován');
  },

  // Toolbar position (Vertical Acrobat style vs Horizontal)
  applyToolbarPosition() {
    const studio = document.getElementById('studio-wrapper');
    if (!studio) return;
    if (this.toolbarPos === 'vertical') {
      studio.classList.add('toolbar-vertical');
    } else {
      studio.classList.remove('toolbar-vertical');
    }
  },

  setToolbarPosition(pos) {
    this.toolbarPos = pos;
    localStorage.setItem('praktika_toolbar_pos', pos);
    this.applyToolbarPosition();
  },

  // Auth & Roles
  async checkAuth() {
    try {
      const resp = await fetch('/api/auth/me');
      if (resp.ok) {
        this.currentUser = await resp.json();
        this.updateUserUI();
      } else {
        this.showLoginModal();
      }
    } catch(e) {
      this.showLoginModal();
    }
  },

  updateUserUI() {
    const userBadge = document.getElementById('user-profile-badge');
    if (userBadge && this.currentUser) {
      const roleText = this.currentUser.role === 'admin' ? 'Správce aplikace' : 'Asistent';
      const parts = (this.currentUser.full_name || 'U').split(' ').filter(p => p && !p.includes('.'));
      const initials = (parts.length >= 2 ? (parts[0][0] + parts[parts.length - 1][0]) : (parts[0] || 'U').slice(0, 2)).toUpperCase();
      userBadge.innerHTML = `
        <div class="sidebar-user-pill" onclick="App.openSwitchUserModal()" title="${this.escape(this.currentUser.full_name)} (${roleText}) – Kliknutím změníte uživatele">
          <div class="user-avatar-badge">${initials}</div>
          <div class="user-details">
            <div class="user-name" title="${this.escape(this.currentUser.full_name)}">${this.escape(this.currentUser.full_name)}</div>
            <div class="user-role">${roleText}</div>
          </div>
          <div class="user-switch-indicator" title="Změnit uživatele">⇄</div>
        </div>
      `;
      this.updateSettingsAdminVisibility();
    }
  },

  openSwitchUserModal() {
    const modal = document.getElementById('switch-user-modal');
    const info = document.getElementById('switch-user-current-info');
    if (info && this.currentUser) {
      info.textContent = `Přihlášen: ${this.currentUser.full_name} (@${this.currentUser.username})`;
    }
    const userInp = document.getElementById('switch-username');
    const pwInp = document.getElementById('switch-password');
    if (userInp) userInp.value = '';
    if (pwInp) pwInp.value = '';
    if (modal) {
      modal.classList.add('active');
      if (userInp) setTimeout(() => userInp.focus(), 60);
    }
  },

  closeSwitchUserModal() {
    const modal = document.getElementById('switch-user-modal');
    if (modal) modal.classList.remove('active');
  },

  async handleSwitchUser(e) {
    if (e) e.preventDefault();
    const username = document.getElementById('switch-username').value.trim();
    const password = document.getElementById('switch-password').value;

    try {
      const resp = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password })
      });
      if (resp.ok) {
        const data = await resp.json();
        this.currentUser = data.user;
        this.closeSwitchUserModal();
        this.updateUserUI();
        await this.loadInitialMetadata();
        this.showToast(`Přepnuto na uživatele: ${this.currentUser.full_name}`);
        if (this.currentView === 'dashboard') {
          this.loadProtocols();
        }
      } else {
        await AppModal.alert({ title: "Chyba přihlášení", message: "Chybné uživatelské jméno nebo heslo." });
      }
    } catch(err) {
      await AppModal.alert({ title: "Chyba přihlášení", message: "Chyba při změně uživatele: " + err.message });
    }
  },

  async logout() {
    await fetch('/api/auth/logout', { method: 'POST' });
    this.currentUser = null;
    window.location.reload();
  },

  showLoginModal() {
    const modal = document.getElementById('login-modal');
    if (modal) modal.classList.add('active');
  },

  hideLoginModal() {
    const modal = document.getElementById('login-modal');
    if (modal) modal.classList.remove('active');
  },

  async handleLogin(e) {
    if (e) e.preventDefault();
    const username = document.getElementById('login-username').value.trim();
    const password = document.getElementById('login-password').value;

    try {
      const resp = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password })
      });
      if (resp.ok) {
        const data = await resp.json();
        this.currentUser = data.user;
        this.hideLoginModal();
        this.updateUserUI();
        await this.loadInitialMetadata();
        this.showToast(`Vítejte, ${this.currentUser.full_name}!`);
      } else {
        await AppModal.alert({ title: "Chyba přihlášení", message: "Chybné uživatelské jméno nebo heslo." });
      }
    } catch(err) {
      await AppModal.alert({ title: "Chyba přihlášení", message: "Chyba při přihlašování: " + err.message });
    }
  },

  // Metadata Loading
  async loadInitialMetadata() {
    try {
      const [semResp, measResp] = await Promise.all([
        fetch('/api/semesters'),
        fetch('/api/measurements')
      ]);

      if (semResp.ok) {
        this.semesters = await semResp.json();
        const active = this.semesters.find(s => s.is_active);
        this.activeSemesterId = active ? active.id : (this.semesters[0] ? this.semesters[0].id : null);
        this.renderSemesterSelectors();
      }

      if (measResp.ok) {
        this.measurements = await measResp.json();
        this.renderMeasurementSelectors();
      }

      await this.loadSlotsForSemester(this.activeSemesterId);

      if (this.currentUser && this.currentUser.role === 'admin') {
        const evalSel = document.getElementById('filter-evaluator-select');
        if (evalSel && !evalSel.value) {
          evalSel.value = 'me';
        }
        try {
          const uResp = await fetch('/api/users');
          if (uResp.ok) {
            this.allUsers = await uResp.json();
            this.populateEvaluatorFilterOptions();
          }
        } catch(e) {}
      }

      await this.loadProtocols();
    } catch (e) {
      console.error("Error loading metadata:", e);
    }
  },

  async loadSlotsForSemester(semId) {
    if (!semId) return;
    try {
      const resp = await fetch(`/api/slots?semester_id=${semId}`);
      if (resp.ok) {
        this.slots = await resp.json();
        this.renderSlotSelectors();
      }
    } catch(e) {
      console.error("Error loading slots:", e);
    }
  },

  async loadPresets() {
    try {
      const [commResp, dedResp] = await Promise.all([
        fetch('/api/presets?type=comment'),
        fetch('/api/presets?type=deduction')
      ]);
      if (commResp.ok) {
        const data = await commResp.json();
        this.commentPresets = data.map(p => p.text);
      }
      if (dedResp.ok) {
        this.deductionPresets = await dedResp.json();
      }
    } catch(e) {
      console.warn("Could not load presets:", e);
    }
  },

  renderSemesterSelectors() {
    const globalSelect = document.getElementById('global-semester-select');
    const filterSelect = document.getElementById('filter-semester-select');
    const uploadSelect = document.getElementById('upload-semester-select');

    const globalOptions = this.semesters.map(s => `
      <option value="${s.id}" ${s.id === this.activeSemesterId ? 'selected' : ''}>${s.code}</option>
    `).join('');
    const fullOptions = this.semesters.map(s => `
      <option value="${s.id}" ${s.id === this.activeSemesterId ? 'selected' : ''}>${s.code} (${s.name})</option>
    `).join('');

    if (globalSelect) {
      globalSelect.innerHTML = globalOptions;
      globalSelect.onchange = (e) => {
        this.handleGlobalSemesterChange(e.target.value);
      };
    }
    if (filterSelect) {
      filterSelect.innerHTML = `<option value="">Všechny semestry</option>` + fullOptions;
      if (this.activeSemesterId) filterSelect.value = this.activeSemesterId;
    }
    if (uploadSelect) {
      uploadSelect.innerHTML = fullOptions;
      if (this.activeSemesterId) uploadSelect.value = this.activeSemesterId;
    }
  },

  async handleGlobalSemesterChange(val) {
    const semId = parseInt(val);
    if (!semId) return;
    this.activeSemesterId = semId;

    try {
      await fetch(`/api/semesters/${semId}/activate`, { method: 'POST' });
    } catch (e) {
      console.warn("Could not activate semester on server:", e);
    }

    const filterSelect = document.getElementById('filter-semester-select');
    if (filterSelect) filterSelect.value = semId;
    const uploadSelect = document.getElementById('upload-semester-select');
    if (uploadSelect) uploadSelect.value = semId;

    await this.loadSlotsForSemester(semId);
    await this.loadProtocols();
    this.showToast("Aktivní semestr změněn a protokoly načteny.");
  },

  renderSlotSelectors() {
    const filterSelect = document.getElementById('filter-slot-select');
    const uploadSelect = document.getElementById('upload-slot-select');

    const options = this.slots.map(sl => {
      const coursePrefix = sl.course_code ? `[${sl.course_code}] ` : '';
      return `<option value="${sl.id}" data-course="${sl.course_code || 'FPRA1'}">${coursePrefix}${sl.day_of_week} ${sl.time_start}–${sl.time_end}</option>`;
    }).join('');

    if (filterSelect) filterSelect.innerHTML = `<option value="">Všechny termíny</option>` + options;
    if (uploadSelect) {
      uploadSelect.innerHTML = options;
      this.handleUploadSlotChange();
    }
  },

  handleUploadSlotChange() {
    const uploadSlot = document.getElementById('upload-slot-select');
    const uploadMeas = document.getElementById('upload-measurement-select');
    if (!uploadSlot || !uploadMeas) return;

    const selectedOpt = uploadSlot.options[uploadSlot.selectedIndex];
    const course = selectedOpt ? selectedOpt.getAttribute('data-course') : null;
    const currentVal = uploadMeas.value;

    const filtered = course
      ? this.measurements.filter(m => !m.course_code || m.course_code === course)
      : this.measurements;

    uploadMeas.innerHTML = (filtered.length > 0 ? filtered : this.measurements).map(m => `
      <option value="${m.id}">Úloha ${m.number}: ${m.name}</option>
    `).join('');

    if (currentVal && Array.from(uploadMeas.options).some(o => o.value === currentVal)) {
      uploadMeas.value = currentVal;
    }
  },

  renderMeasurementSelectors() {
    const filterSelect = document.getElementById('filter-measurement-select');
    const uploadSelect = document.getElementById('upload-measurement-select');

    const options = this.measurements.map(m => `
      <option value="${m.id}">Úloha ${m.number}: ${m.name}</option>
    `).join('');

    if (filterSelect) filterSelect.innerHTML = `<option value="">Všechny úlohy</option>` + options;
    if (uploadSelect) uploadSelect.innerHTML = options;
  },

  // View Navigation
  showView(viewName) {
    this.currentView = viewName;
    if (viewName !== 'studio') {
      this.stopAIPolling(false);
    }
    document.querySelectorAll('.view-section').forEach(el => el.style.display = 'none');
    document.querySelectorAll('.sidebar-nav-btn, .nav-link').forEach(el => el.classList.remove('active'));

    const targetEl = document.getElementById(`view-${viewName}`);
    const navBtn = document.getElementById(`nav-btn-${viewName}`);
    if (targetEl) targetEl.style.display = viewName === 'studio' ? 'flex' : 'block';
    if (navBtn) navBtn.classList.add('active');

    // Auto-collapse sidebar in studio mode for maximum screen estate, expand in dashboard
    const sidebar = document.getElementById('app-sidebar');
    if (sidebar) {
      if (viewName === 'studio') {
        sidebar.classList.add('collapsed');
      } else {
        sidebar.classList.remove('collapsed');
      }
    }

    if (viewName === 'dashboard') {
      this.loadProtocols();
    } else if (viewName === 'management') {
      this.loadManagementTables();
    }
  },

  toggleSidebarCollapse() {
    const sb = document.getElementById('app-sidebar');
    if (sb) {
      sb.classList.toggle('collapsed');
    }
  },

  toggleGradingDock() {
    const dock = document.getElementById('studio-grading-dock');
    if (!dock) return;
    const isOpening = (dock.style.display === 'none' || !dock.style.display);
    dock.style.display = isOpening ? 'flex' : 'none';

    if (isOpening) {
      this.updateGradingDockSideButton();
      this.ensureOppositePanels('grading');
    }
  },

  updateGradingDockSideButton() {
    const btn = document.getElementById('dock-btn-side');
    if (!btn) return;
    if (this.gradingDockSide === 'left') {
      btn.title = "Přikotvit bodování vpravo";
      btn.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m13 17 5-5-5-5"/><path d="m6 17 5-5-5-5"/></svg>`;
    } else {
      btn.title = "Přikotvit bodování vlevo";
      btn.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m11 17-5-5 5-5"/><path d="m18 17-5-5 5-5"/></svg>`;
    }
  },

  setGradingDockSide(side, triggerOther = true) {
    const dock = document.getElementById('studio-grading-dock');
    if (!dock) return;
    this.gradingDockSide = side;
    dock.classList.remove('docked-left', 'docked-right', 'floating-mode');
    dock.classList.add(side === 'left' ? 'docked-left' : 'docked-right');
    dock.style.left = '';
    dock.style.top = '';
    dock.style.right = '';
    this.updateGradingDockSideButton();
    localStorage.setItem('praktika_grading_dock_side', side);

    if (triggerOther && !this.allowBothPanelsSameSide) {
      const aiDrawer = document.getElementById('studio-ai-drawer');
      if (aiDrawer && !aiDrawer.classList.contains('floating-mode')) {
        if (this.aiDrawerDockSide === side) {
          this.setAIDrawerSide(side === 'right' ? 'left' : 'right', false);
        }
      }
    }
  },

  toggleGradingDockSide() {
    this.setGradingDockSide(this.gradingDockSide === 'right' ? 'left' : 'right', true);
  },

  ensureOppositePanels(trigger = 'ai') {
    if (this.allowBothPanelsSameSide) return;
    const aiDrawer = document.getElementById('studio-ai-drawer');
    const gradingDock = document.getElementById('studio-grading-dock');
    if (!aiDrawer || !gradingDock) return;

    if (aiDrawer.classList.contains('floating-mode') || gradingDock.classList.contains('floating-mode')) return;

    if (this.gradingDockSide === this.aiDrawerDockSide) {
      if (trigger === 'grading') {
        this.setAIDrawerSide(this.gradingDockSide === 'right' ? 'left' : 'right', false);
      } else {
        if (this.gradingDockSide === 'right') {
          this.setAIDrawerSide('left', false);
        } else {
          this.setGradingDockSide('right', false);
          this.setAIDrawerSide('left', false);
        }
      }
    } else {
      aiDrawer.classList.remove('docked-left', 'docked-right');
      aiDrawer.classList.add(this.aiDrawerDockSide === 'left' ? 'docked-left' : 'docked-right');
      gradingDock.classList.remove('docked-left', 'docked-right');
      gradingDock.classList.add(this.gradingDockSide === 'left' ? 'docked-left' : 'docked-right');
      this.updateAIDockSideButton();
      this.updateGradingDockSideButton();
    }
  },

  toggleDockFloatingMode() {
    const dock = document.getElementById('studio-grading-dock');
    const btn = document.getElementById('dock-btn-mode');
    if (!dock) return;
    if (!dock.classList.contains('floating-mode')) {
      dock.classList.remove('docked-right', 'docked-left');
      dock.classList.add('floating-mode');
      if (btn) {
        btn.title = this.gradingDockSide === 'left' ? "Přikotvit bodování vlevo" : "Přikotvit bodování vpravo";
        btn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="15" y1="3" x2="15" y2="21"/><path d="m11 9 3 3-3 3"/></svg>`;
      }
    } else {
      dock.classList.remove('floating-mode');
      dock.classList.add(this.gradingDockSide === 'left' ? 'docked-left' : 'docked-right');
      dock.style.left = '';
      dock.style.top = '';
      dock.style.right = '';
      if (btn) {
        btn.title = "Přepnout na volně plovoucí okno";
        btn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path><polyline points="15 3 21 3 21 9"></polyline><line x1="10" y1="14" x2="21" y2="3"></line></svg>`;
      }
    }
  },

  setupGradingDockDrag() {
    const header = document.getElementById('grading-dock-header');
    const dock = document.getElementById('studio-grading-dock');
    const snapGuide = document.getElementById('dock-snap-preview');
    if (!header || !dock) return;

    let isDragging = false;
    let startX = 0, startY = 0, initialLeft = 0, initialTop = 0;
    let willSnap = false;

    header.addEventListener('mousedown', (e) => {
      if (e.target.closest('.dock-ctrl-btn') || !dock.classList.contains('floating-mode')) return;
      isDragging = true;
      willSnap = false;
      dock.style.transition = 'none';
      startX = e.clientX;
      startY = e.clientY;
      const rect = dock.getBoundingClientRect();
      initialLeft = rect.left;
      initialTop = rect.top;
      e.preventDefault();
    });

    window.addEventListener('mousemove', (e) => {
      if (!isDragging) return;
      const dx = e.clientX - startX;
      const dy = e.clientY - startY;
      const newLeft = Math.max(10, Math.min(window.innerWidth - 380, initialLeft + dx));
      const newTop = Math.max(10, Math.min(window.innerHeight - 100, initialTop + dy));
      dock.style.left = `${newLeft}px`;
      dock.style.top = `${newTop}px`;
      dock.style.right = 'auto';

      // Detect proximity to right edge for Windows-like snapping (< 70px)
      const rightDistance = window.innerWidth - (newLeft + dock.offsetWidth);
      if (rightDistance < 70 || e.clientX > window.innerWidth - 60) {
        willSnap = true;
        if (snapGuide) snapGuide.classList.add('active');
      } else {
        willSnap = false;
        if (snapGuide) snapGuide.classList.remove('active');
      }
    });

    window.addEventListener('mouseup', () => {
      if (!isDragging) return;
      isDragging = false;
      if (snapGuide) snapGuide.classList.remove('active');

      if (willSnap) {
        // Smooth snap animation into right dock
        dock.style.transition = 'all 0.22s cubic-bezier(0.16, 1, 0.3, 1)';
        dock.style.left = `${window.innerWidth - 380}px`;
        dock.style.top = '0px';
        setTimeout(() => {
          dock.classList.remove('floating-mode');
          dock.classList.add('docked-right');
          dock.style.left = '';
          dock.style.top = '';
          dock.style.right = '';
          dock.style.transition = '';
          const btn = document.getElementById('dock-btn-mode');
          if (btn) {
            btn.title = "Přepnout na volně plovoucí okno";
            btn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path><polyline points="15 3 21 3 21 9"></polyline><line x1="10" y1="14" x2="21" y2="3"></line></svg>`;
          }
        }, 220);
      }
    });
  },

  updateAIDockSideButton() {
    const btn = document.getElementById('ai-dock-btn-side');
    if (!btn) return;
    if (this.aiDrawerDockSide === 'left') {
      btn.title = "Přikotvit panel vpravo";
      btn.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m13 17 5-5-5-5"/><path d="m6 17 5-5-5-5"/></svg>`;
    } else {
      btn.title = "Přikotvit panel vlevo";
      btn.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m11 17-5-5 5-5"/><path d="m18 17-5-5 5-5"/></svg>`;
    }
  },

  setAIDrawerSide(side, triggerOther = true) {
    const drawer = document.getElementById('studio-ai-drawer');
    if (!drawer) return;
    this.aiDrawerDockSide = side;
    drawer.classList.remove('docked-left', 'docked-right', 'floating-mode');
    drawer.classList.add(side === 'left' ? 'docked-left' : 'docked-right');
    drawer.style.left = '';
    drawer.style.top = '';
    drawer.style.right = '';
    this.updateAIDockSideButton();
    localStorage.setItem('praktika_ai_dock_side', side);

    if (triggerOther && !this.allowBothPanelsSameSide) {
      const dock = document.getElementById('studio-grading-dock');
      if (dock && !dock.classList.contains('floating-mode')) {
        if (this.gradingDockSide === side) {
          this.setGradingDockSide(side === 'right' ? 'left' : 'right', false);
        }
      }
    }
  },

  toggleAIDrawerSide() {
    this.setAIDrawerSide(this.aiDrawerDockSide === 'right' ? 'left' : 'right', true);
  },

  toggleAIFloatingMode() {
    const drawer = document.getElementById('studio-ai-drawer');
    if (!drawer) return;
    const btn = document.getElementById('ai-dock-btn-mode');

    if (drawer.classList.contains('floating-mode')) {
      // Return to docked
      drawer.classList.remove('floating-mode');
      drawer.classList.add(this.aiDrawerDockSide === 'left' ? 'docked-left' : 'docked-right');
      drawer.style.left = '';
      drawer.style.top = '';
      drawer.style.right = '';
      this.aiDrawerFloating = false;
      if (btn) {
        btn.title = "Přepnout na volně plovoucí okno";
        btn.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 3h6v6"></path><path d="M10 14L21 3"></path><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path></svg>`;
      }
    } else {
      // Float
      drawer.classList.remove('docked-left', 'docked-right');
      drawer.classList.add('floating-mode');
      drawer.style.top = '60px';
      drawer.style.left = this.aiDrawerDockSide === 'left' ? '40px' : `${Math.max(20, window.innerWidth - 440)}px`;
      drawer.style.right = 'auto';
      this.aiDrawerFloating = true;
      if (btn) {
        btn.title = "Přikotvit panel";
        btn.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="15" y1="3" x2="15" y2="21"/><path d="m11 9 3 3-3 3"/></svg>`;
      }
    }
    localStorage.setItem('praktika_ai_floating', this.aiDrawerFloating ? 'true' : 'false');
  },

  setupAIDrawerDrag() {
    const header = document.getElementById('ai-drawer-header');
    const drawer = document.getElementById('studio-ai-drawer');
    const snapGuideRight = document.getElementById('dock-snap-preview');
    const snapGuideLeft = document.getElementById('dock-snap-preview-left');
    if (!header || !drawer) return;

    let isDragging = false;
    let startX = 0, startY = 0, initialLeft = 0, initialTop = 0;
    let willSnap = null; // 'left' | 'right' | null

    header.addEventListener('mousedown', (e) => {
      if (e.target.closest('.dock-ctrl-btn, .btn') || !drawer.classList.contains('floating-mode')) return;
      isDragging = true;
      willSnap = null;
      drawer.style.transition = 'none';
      startX = e.clientX;
      startY = e.clientY;
      const rect = drawer.getBoundingClientRect();
      initialLeft = rect.left;
      initialTop = rect.top;
      e.preventDefault();
    });

    window.addEventListener('mousemove', (e) => {
      if (!isDragging) return;
      const dx = e.clientX - startX;
      const dy = e.clientY - startY;
      const newLeft = Math.max(10, Math.min(window.innerWidth - 380, initialLeft + dx));
      const newTop = Math.max(10, Math.min(window.innerHeight - 100, initialTop + dy));
      drawer.style.left = `${newLeft}px`;
      drawer.style.top = `${newTop}px`;
      drawer.style.right = 'auto';

      // Snap left (< 70px or cursor < 70px)
      if (newLeft < 70 || e.clientX < 70) {
        willSnap = 'left';
        if (snapGuideLeft) snapGuideLeft.classList.add('active');
        if (snapGuideRight) snapGuideRight.classList.remove('active');
      }
      // Snap right (< 70px from right or cursor > right - 70px)
      else if (window.innerWidth - (newLeft + drawer.offsetWidth) < 70 || e.clientX > window.innerWidth - 70) {
        willSnap = 'right';
        if (snapGuideRight) snapGuideRight.classList.add('active');
        if (snapGuideLeft) snapGuideLeft.classList.remove('active');
      } else {
        willSnap = null;
        if (snapGuideLeft) snapGuideLeft.classList.remove('active');
        if (snapGuideRight) snapGuideRight.classList.remove('active');
      }
    });

    window.addEventListener('mouseup', () => {
      if (!isDragging) return;
      isDragging = false;
      if (snapGuideLeft) snapGuideLeft.classList.remove('active');
      if (snapGuideRight) snapGuideRight.classList.remove('active');

      if (willSnap === 'left') {
        drawer.style.transition = 'all 0.22s cubic-bezier(0.16, 1, 0.3, 1)';
        drawer.style.left = '0px';
        drawer.style.top = '0px';
        setTimeout(() => {
          drawer.classList.remove('floating-mode', 'docked-right');
          drawer.classList.add('docked-left');
          drawer.style.left = '';
          drawer.style.top = '';
          drawer.style.right = '';
          drawer.style.transition = '';
          this.aiDrawerDockSide = 'left';
          this.aiDrawerFloating = false;
          localStorage.setItem('praktika_ai_dock_side', 'left');
          localStorage.setItem('praktika_ai_floating', 'false');
          this.updateAIDockSideButton();
          const btn = document.getElementById('ai-dock-btn-mode');
          if (btn) {
            btn.title = "Přepnout na volně plovoucí okno";
            btn.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 3h6v6"></path><path d="M10 14L21 3"></path><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path></svg>`;
          }
        }, 220);
      } else if (willSnap === 'right') {
        drawer.style.transition = 'all 0.22s cubic-bezier(0.16, 1, 0.3, 1)';
        drawer.style.left = `${window.innerWidth - drawer.offsetWidth}px`;
        drawer.style.top = '0px';
        setTimeout(() => {
          drawer.classList.remove('floating-mode', 'docked-left');
          drawer.classList.add('docked-right');
          drawer.style.left = '';
          drawer.style.top = '';
          drawer.style.right = '';
          drawer.style.transition = '';
          this.aiDrawerDockSide = 'right';
          this.aiDrawerFloating = false;
          localStorage.setItem('praktika_ai_dock_side', 'right');
          localStorage.setItem('praktika_ai_floating', 'false');
          this.updateAIDockSideButton();
          const btn = document.getElementById('ai-dock-btn-mode');
          if (btn) {
            btn.title = "Přepnout na volně plovoucí okno";
            btn.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 3h6v6"></path><path d="M10 14L21 3"></path><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path></svg>`;
          }
        }, 220);
      }
    });
  },

  setupPanelResize(panelEl, handleEl, defaultIsRight, storageKey) {
    if (!panelEl || !handleEl) return;

    const savedWidth = localStorage.getItem(storageKey);
    if (savedWidth) {
      const w = parseInt(savedWidth, 10);
      if (w >= 280 && w <= 800) {
        panelEl.style.width = `${w}px`;
      }
    }

    let isResizing = false;
    let startX = 0;
    let startWidth = 0;

    const onMouseDown = (e) => {
      if (e.button !== 0) return;
      isResizing = true;
      startX = e.clientX;
      startWidth = panelEl.offsetWidth;
      handleEl.classList.add('active');
      document.body.style.cursor = 'ew-resize';
      document.body.style.userSelect = 'none';

      const onMouseMove = (ev) => {
        if (!isResizing) return;
        const isRight = panelEl.classList.contains('docked-right');
        const diff = isRight ? (startX - ev.clientX) : (ev.clientX - startX);
        const newWidth = Math.max(280, Math.min(800, startWidth + diff));
        panelEl.style.width = `${newWidth}px`;
      };

      const onMouseUp = () => {
        if (!isResizing) return;
        isResizing = false;
        handleEl.classList.remove('active');
        document.body.style.cursor = '';
        document.body.style.userSelect = '';
        document.removeEventListener('mousemove', onMouseMove);
        document.removeEventListener('mouseup', onMouseUp);
        localStorage.setItem(storageKey, panelEl.offsetWidth);
      };

      document.addEventListener('mousemove', onMouseMove);
      document.addEventListener('mouseup', onMouseUp);
      e.preventDefault();
      e.stopPropagation();
    };

    handleEl.addEventListener('mousedown', onMouseDown);
  },

  setupAllPanelResizers() {
    const aiDrawer = document.getElementById('studio-ai-drawer');
    const aiHandle = document.getElementById('ai-drawer-resize-handle');
    if (aiDrawer && aiHandle) {
      this.setupPanelResize(aiDrawer, aiHandle, true, 'praktika_ai_drawer_width');
    }

    const gradingDock = document.getElementById('studio-grading-dock');
    const gradingHandle = document.getElementById('grading-dock-resize-handle');
    if (gradingDock && gradingHandle) {
      this.setupPanelResize(gradingDock, gradingHandle, true, 'praktika_grading_dock_width');
    }
  },

  async checkAIKeyStatus() {
    try {
      const resp = await fetch('/api/settings/ai');
      if (resp.ok) {
        const data = await resp.json();
        this.aiSettings = data;
        const hasKey = !!(data.has_key || data.has_free_key || data.has_paid_key || data.has_openai_key || (data.gemini_api_key && data.gemini_api_key.trim().length > 0) || (data.gemini_api_key_paid && data.gemini_api_key_paid.trim().length > 0));
        const warnBanner = document.getElementById('ai-drawer-key-warning');
        if (warnBanner) {
          warnBanner.style.display = hasKey ? 'none' : 'flex';
        }
        if (!this.currentAIResult) {
          this.updateAllAIModelBadges();
        }
        return hasKey;
      }
    } catch(e) {}
    return false;
  },

  setLayoutMode(mode) {
    this.layoutMode = mode;
    localStorage.setItem('praktika_layout_mode', mode);
    this.applyLayoutMode();
  },

  toggleLayoutMode() {
    const nextMode = this.layoutMode === 'split' ? 'fullscreen' : 'split';
    this.setLayoutMode(nextMode);
    this.showToast(nextMode === 'split' ? "Rozdělená obrazovka" : "Plná obrazovka (se šuplíkem)");
  },

  applyLayoutMode() {
    const studio = document.getElementById('studio-wrapper');
    const toggleBtn = document.getElementById('btn-toggle-layout');
    if (!studio) return;

    if (this.layoutMode === 'fullscreen') {
      studio.classList.add('fullscreen-mode');
      if (toggleBtn) toggleBtn.innerHTML = '<span>◫ Rozdělit</span>';
    } else {
      studio.classList.remove('fullscreen-mode');
      if (toggleBtn) toggleBtn.innerHTML = '<span>🗖 Na celou obrazovku</span>';
    }
  },

  toggleDrawer() {
    const pane = document.getElementById('studio-grading-pane');
    if (pane) pane.classList.toggle('open');
  },

  // Protocols Dashboard
  async loadProtocols() {
    const semFilter = document.getElementById('filter-semester-select');
    const slotFilter = document.getElementById('filter-slot-select');
    const measFilter = document.getElementById('filter-measurement-select');
    const statusFilter = document.getElementById('filter-status-select');
    const searchInput = document.getElementById('filter-search-input');

    const params = new URLSearchParams();
    if (semFilter && semFilter.value) params.append('semester_id', semFilter.value);
    else if (this.activeSemesterId) params.append('semester_id', this.activeSemesterId);

    const evalFilter = document.getElementById('filter-evaluator-select');
    if (slotFilter && slotFilter.value) params.append('slot_id', slotFilter.value);
    if (measFilter && measFilter.value) params.append('measurement_id', measFilter.value);
    if (evalFilter && evalFilter.value) {
      params.append('evaluator_id', evalFilter.value);
    } else {
      params.append('evaluator_id', 'me');
    }
    if (statusFilter && statusFilter.value) params.append('status_filter', statusFilter.value);
    if (searchInput && searchInput.value.trim()) params.append('search', searchInput.value.trim());

    try {
      const resp = await fetch(`/api/protocols?${params.toString()}`);
      if (resp.ok) {
        let protocols = await resp.json();
        const viewedFilter = document.getElementById('filter-viewed-select');
        if (viewedFilter && viewedFilter.value) {
          if (viewedFilter.value === 'viewed') {
            protocols = protocols.filter(p => (p.student_view_count || 0) > 0);
          } else if (viewedFilter.value === 'unviewed') {
            protocols = protocols.filter(p => (p.student_view_count || 0) === 0);
          }
        }
        this.loadedProtocols = protocols;
        this.updateSortIndicators();
        this.renderProtocolsTable(this.applySort(protocols));
        this.updateDashboardStats(protocols);
      }
    } catch (e) {
      console.error("Error loading protocols:", e);
    }
  },

  handleSortClick(columnKey) {
    if (this.currentSort && this.currentSort.column === columnKey) {
      this.currentSort.dir = this.currentSort.dir === 'asc' ? 'desc' : 'asc';
    } else {
      this.currentSort = { column: columnKey, dir: 'asc' };
    }
    localStorage.setItem('praktika_sort_column', this.currentSort.column);
    localStorage.setItem('praktika_sort_dir', this.currentSort.dir);
    this.updateSortIndicators();
    if (this.loadedProtocols) {
      this.renderProtocolsTable(this.applySort(this.loadedProtocols));
    }
  },

  updateSortIndicators() {
    const cols = ['student', 'measurement', 'slot', 'submitted', 'status', 'score', 'evaluator', 'views'];
    const curCol = this.currentSort ? this.currentSort.column : null;
    const curDir = this.currentSort ? this.currentSort.dir : 'asc';
    for (const col of cols) {
      const el = document.getElementById(`sort-ind-${col}`);
      if (!el) continue;
      if (col === curCol) {
        el.textContent = curDir === 'asc' ? '▲' : '▼';
        el.classList.add('active');
      } else {
        el.textContent = '⇅';
        el.classList.remove('active');
      }
    }
  },

  applySort(protocols) {
    if (!protocols || !this.currentSort || !this.currentSort.column) return protocols || [];
    const { column, dir } = this.currentSort;
    const factor = dir === 'desc' ? -1 : 1;

    return [...protocols].sort((a, b) => {
      switch (column) {
        case 'student':
          return factor * (a.student_name || '').localeCompare(b.student_name || '', 'cs', { sensitivity: 'base' });
        case 'measurement': {
          const nA = (a.measurement_number !== undefined && a.measurement_number !== null) ? a.measurement_number : -1;
          const nB = (b.measurement_number !== undefined && b.measurement_number !== null) ? b.measurement_number : -1;
          if (nA !== nB) return factor * (nA - nB);
          return factor * (a.measurement_name || '').localeCompare(b.measurement_name || '', 'cs');
        }
        case 'slot': {
          const days = { 'Pondělí': 1, 'Úterý': 2, 'Středa': 3, 'Čtvrtek': 4, 'Pátek': 5, 'Sobota': 6, 'Neděle': 7 };
          const dA = days[a.day_of_week] || 99;
          const dB = days[b.day_of_week] || 99;
          if (dA !== dB) return factor * (dA - dB);
          return factor * (a.time_start || '').localeCompare(b.time_start || '');
        }
        case 'submitted': {
          const sA = a.submitted_at || a.created_at || '';
          const sB = b.submitted_at || b.created_at || '';
          return factor * sA.localeCompare(sB);
        }
        case 'status': {
          const order = { new: 0, in_progress: 1, revision: 2, graded: 3 };
          const vA = order[a.status] !== undefined ? order[a.status] : 99;
          const vB = order[b.status] !== undefined ? order[b.status] : 99;
          return factor * (vA - vB);
        }
        case 'score': {
          const scA = (a.total_points !== null && a.total_points !== undefined) ? a.total_points : -1;
          const scB = (b.total_points !== null && b.total_points !== undefined) ? b.total_points : -1;
          return factor * (scA - scB);
        }
        case 'evaluator':
          return factor * (a.evaluator_name || '').localeCompare(b.evaluator_name || '', 'cs', { sensitivity: 'base' });
        case 'views': {
          const vA = a.student_view_count || 0;
          const vB = b.student_view_count || 0;
          if (vA !== vB) return factor * (vA - vB);
          return factor * ((a.student_view_total_seconds || 0) - (b.student_view_total_seconds || 0));
        }
        default:
          return 0;
      }
    });
  },

  populateEvaluatorFilterOptions() {
    const sel = document.getElementById('filter-evaluator-select');
    if (!sel || !this.allUsers) return;
    const curVal = sel.value || 'me';
    sel.innerHTML = `
      <option value="me">Moje protokoly</option>
      <option value="all">Všichni hodnotitelé</option>
      <option value="others">Ostatní asistenti</option>
      <option value="unassigned">Nepřiřazené</option>
      <optgroup label="Konkrétní asistent">
        ${this.allUsers.map(u => `<option value="${u.id}">${this.escape(u.full_name)} (@${u.username})</option>`).join('')}
      </optgroup>
    `;
    sel.value = curVal || 'me';
  },

  updateDashboardStats(protocols) {
    const totalEl = document.getElementById('stat-total-protocols');
    const gradedEl = document.getElementById('stat-graded-protocols');
    const pendingEl = document.getElementById('stat-pending-protocols');
    const avgEl = document.getElementById('stat-avg-score');

    if (!totalEl) return;
    const total = protocols.length;
    const graded = protocols.filter(p => p.status === 'graded').length;
    const pending = total - graded;

    let avg = 0;
    if (graded > 0) {
      const sum = protocols.filter(p => p.status === 'graded').reduce((acc, p) => acc + p.total_points, 0);
      avg = (sum / graded).toFixed(2);
    }

    totalEl.textContent = total;
    gradedEl.textContent = graded;
    pendingEl.textContent = pending;
    avgEl.textContent = graded > 0 ? `${avg} / 10` : '—';
  },

  ALL_TOGGLEABLE_COLUMNS: ['measurement', 'slot', 'submitted', 'status', 'score', 'evaluator', 'views'],

  initColumnVisibility() {
    let saved = null;
    try {
      const raw = localStorage.getItem('praktika_visible_columns');
      if (raw) saved = JSON.parse(raw);
    } catch (_) {}

    if (Array.isArray(saved) && saved.length > 0) {
      this.visibleColumns = new Set(saved);
    } else {
      this.visibleColumns = new Set(this.ALL_TOGGLEABLE_COLUMNS);
    }
    this.applyColumnVisibility();
  },

  toggleColumnsDropdown(e) {
    if (e) {
      e.stopPropagation();
      e.preventDefault();
    }
    const dd = document.getElementById('table-columns-dropdown');
    if (!dd) return;
    const isShown = dd.style.display === 'block';
    this.closeAllActionMenus();
    dd.style.display = isShown ? 'none' : 'block';
  },

  setColumnVisible(colKey, isVisible) {
    if (!this.visibleColumns) {
      this.visibleColumns = new Set(this.ALL_TOGGLEABLE_COLUMNS);
    }
    if (isVisible) {
      this.visibleColumns.add(colKey);
    } else {
      this.visibleColumns.delete(colKey);
    }
    try {
      localStorage.setItem('praktika_visible_columns', JSON.stringify(Array.from(this.visibleColumns)));
    } catch (_) {}
    this.applyColumnVisibility();
  },

  resetColumnVisibility(showAll = true) {
    if (showAll) {
      this.visibleColumns = new Set(this.ALL_TOGGLEABLE_COLUMNS);
    } else {
      // Compact preset: keep core information
      this.visibleColumns = new Set(['measurement', 'submitted', 'status', 'score']);
    }
    try {
      localStorage.setItem('praktika_visible_columns', JSON.stringify(Array.from(this.visibleColumns)));
    } catch (_) {}
    this.applyColumnVisibility();
  },

  applyColumnVisibility() {
    if (!this.visibleColumns) {
      this.visibleColumns = new Set(this.ALL_TOGGLEABLE_COLUMNS);
    }
    const table = document.getElementById('protocols-main-table');
    this.ALL_TOGGLEABLE_COLUMNS.forEach(colKey => {
      const isVisible = this.visibleColumns.has(colKey);
      const chk = document.getElementById(`col-toggle-${colKey}`);
      if (chk) chk.checked = isVisible;

      if (table) {
        const cls = `hide-col-${colKey}`;
        if (isVisible) {
          table.classList.remove(cls);
        } else {
          table.classList.add(cls);
        }
      }
    });
  },

  stopAIPolling(resetButton = true) {
    if (this._aiPollInterval) {
      clearInterval(this._aiPollInterval);
      this._aiPollInterval = null;
    }
    if (this._aiTimerTickInterval) {
      clearInterval(this._aiTimerTickInterval);
      this._aiTimerTickInterval = null;
    }
    if (resetButton) {
      const btn = document.getElementById('btn-run-ai-action');
      if (btn) {
        btn.textContent = '↻ Spustit';
        btn.disabled = false;
      }
    }
  },

  pollAIStatus(protoId, opts = {}) {
    this.stopAIPolling(false);

    const mode = opts.mode || 'merge';
    const showAlertOnError = Boolean(opts.showAlertOnError);
    const openDrawerOnReady = Boolean(opts.openDrawerOnReady);

    const btn = document.getElementById('btn-run-ai-action');
    if (btn && this.currentProtocol && this.currentProtocol.id === protoId) {
      btn.textContent = 'Analyzuji...';
      btn.disabled = true;
    }

    let startedAtMs = Date.now();
    let hasServerTime = false;
    let currentStageLabel = 'Probíhá hloubková analýza protokolu pomocí AI...';
    let runningMeta = '';
    let secondsElapsed = 0;

    const renderProgress = () => {
      if (!this.currentProtocol || this.currentProtocol.id !== protoId) return;
      secondsElapsed = Math.max(0, Math.floor((Date.now() - startedAtMs) / 1000));
      const sumText = document.getElementById('ai-drawer-summary-text');
      if (sumText) {
        const metaBadge = runningMeta
          ? `<div style="margin-bottom:4px;"><span style="display:inline-block; font-size:0.68rem; font-family:'JetBrains Mono',monospace; font-weight:700; padding:1px 6px; border-radius:4px; background:rgba(99,102,241,0.14); color:var(--primary);">⏳ Probíhá: ${this.escape(runningMeta)}</span></div>`
          : '';
        sumText.innerHTML = `${metaBadge}<em>${this.escape(currentStageLabel)}</em> <span id="ai-timer-count" style="font-weight:600; color:var(--primary); font-family:'JetBrains Mono'; margin-left:6px;">(${secondsElapsed}s)</span>`;
      }
    };

    renderProgress();

    // Smooth 1s visual timer tick synced to server started_at
    this._aiTimerTickInterval = setInterval(() => {
      if (!this.currentProtocol || this.currentProtocol.id !== protoId) {
        this.stopAIPolling(false);
        return;
      }
      renderProgress();
    }, 1000);

    const pollOnce = async () => {
      if (!this.currentProtocol || this.currentProtocol.id !== protoId) {
        this.stopAIPolling(false);
        return;
      }
      secondsElapsed = Math.max(0, Math.floor((Date.now() - startedAtMs) / 1000));

      if (secondsElapsed > 360) {
        this.stopAIPolling(true);
        const timeoutMsg = "AI analýza překročila časový limit 360 sekund. Zkuste to prosím znovu nebo zvolte rychlejší model / nižší úroveň uvažování (Thinking level) v Nastavení.";
        const fallbackCont = document.getElementById('ai-drawer-fallback-container');
        if (fallbackCont && this.currentProtocol && this.currentProtocol.id === protoId) {
          fallbackCont.innerHTML = `<div class="ai-fallback-alert" style="background:rgba(239,68,68,0.12); border:1px solid var(--accent-red); color:var(--accent-red); padding:8px 10px; border-radius:6px; font-size:0.8rem; margin-bottom:8px;">⚠️ ${this.escape(timeoutMsg)}</div>`;
          fallbackCont.style.display = 'block';
        }
        if (showAlertOnError && this.currentProtocol && this.currentProtocol.id === protoId) {
          await AppModal.alert({ title: "Časový limit analýzy", message: timeoutMsg });
        }
        return;
      }

      try {
        const resp = await fetch(`/api/protocols/${protoId}/ai-status`);
        if (!resp.ok) return;
        const data = await resp.json();
        if (!this.currentProtocol || this.currentProtocol.id !== protoId) {
          this.stopAIPolling(false);
          return;
        }

        if (data.status === 'analyzing' && data.progress) {
          if (typeof data.progress.elapsed_seconds === 'number') {
            const serverStartedMs = Date.now() - (data.progress.elapsed_seconds * 1000);
            if (!hasServerTime || Math.abs(serverStartedMs - startedAtMs) > 2500) {
              startedAtMs = serverStartedMs;
              hasServerTime = true;
            }
          }
          if (data.progress.stage_label) {
            currentStageLabel = data.progress.stage_label;
          }
          const metaParts = [];
          if (data.progress.model) metaParts.push(this.formatModelDisplayName(data.progress.model));
          if (data.progress.thinking_level) metaParts.push(data.progress.thinking_level);
          if (data.progress.key_tier) metaParts.push(String(data.progress.key_tier).toUpperCase());
          runningMeta = metaParts.join(' · ');
          renderProgress();
        } else if (data.status === 'ready' && data.proposals) {
          this.stopAIPolling(true);
          this.currentProtocol.ai_proposals = data.proposals;
          this.currentProtocol.ai_status = 'ready';
          this.setAIResult(data.proposals);
          if (window.PDFStudio) {
            window.PDFStudio.setAIProposals(data.proposals.annotations || []);
            window.PDFStudio.renderAIProposals();
          }
          if (openDrawerOnReady) {
            const drawer = document.getElementById('studio-ai-drawer');
            if (drawer) drawer.style.display = 'flex';
            this.ensureOppositePanels('ai');
          }
          this.showToast(mode === 'replace' ? "AI analýza byla kompletně přegenerována!" : "AI analýza na pozadí byla dokončena!");
        } else if (data.status === 'failed') {
          this.stopAIPolling(true);
          this.currentProtocol.ai_status = 'failed';
          const errMsg = data.error || "Neznámá chyba AI analýzy.";
          const fallbackCont = document.getElementById('ai-drawer-fallback-container');
          if (fallbackCont) {
            fallbackCont.innerHTML = `<div class="ai-fallback-alert" style="background:rgba(239,68,68,0.12); border:1px solid var(--accent-red); color:var(--accent-red); padding:8px 10px; border-radius:6px; font-size:0.8rem; margin-bottom:8px;">⚠️ ${this.escape(errMsg)}</div>`;
            fallbackCont.style.display = 'block';
          }
          if (showAlertOnError) {
            await AppModal.alert({ title: "Chyba AI analýzy", message: errMsg });
          }
        } else if (data.status === 'idle') {
          this.stopAIPolling(true);
        }
      } catch (e) {
        console.warn("Poll AI status error:", e);
      }
    };

    // Immediate sync so re-entering a running protocol shows real elapsed time & stage right away
    pollOnce();
    this._aiPollInterval = setInterval(pollOnce, 2000);
  },

  renderProtocolsTable(protocols) {
    const tbody = document.getElementById('protocols-tbody');
    if (!tbody) return;

    if (protocols.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="10" style="text-align:center; padding:36px; color:var(--text-muted);">
            Žádné protokoly nebyly nalezeny pro zadaný filtr.<br>
            <button class="btn btn-primary btn-sm" style="margin-top:12px;" onclick="App.openUploadModal()">+ Nahrát nový protokol</button>
          </td>
        </tr>
      `;
      this.updateBulkActionBar();
      return;
    }

    tbody.innerHTML = protocols.map(p => {
      let statusBadge = p.status === 'graded'
        ? `<span class="status-badge status-graded">✓ Opraveno</span>`
        : p.status === 'revision'
        ? `<span class="status-badge status-revision">⟳ K přepracování</span>`
        : p.status === 'in_progress'
        ? `<span class="status-badge status-in_progress">✎ Rozpracováno</span>`
        : `<span class="status-badge status-new">Nový</span>`;

      if (p.moodle_uploaded_at) {
        statusBadge += `
          <div style="margin-top:3px;">
            <span class="badge" style="background:rgba(16,185,129,0.15); color:#10b981; border:1px solid rgba(16,185,129,0.3); font-size:0.68rem; padding:2px 5px; border-radius:3px; font-weight:600; white-space:nowrap;" title="Hodnocení odesláno do Moodle: ${this.escape(p.moodle_uploaded_at)}">
              Moodle ✓
            </span>
          </div>`;
      }

      const hasGrade = p.grade && p.grade !== '—';
      const gradeBadge = hasGrade
        ? `<span class="grade-badge-sm" style="background:${GradingEngine.getGradeBg(p.grade)}; color:${GradingEngine.getGradeColor(p.grade)}; border:1px solid ${GradingEngine.getGradeColor(p.grade)};">${p.grade}</span>`
        : `<span style="color:#94a3b8; font-size:0.75rem;">—</span>`;

      const hasPoints = (p.total_points !== null && p.total_points !== undefined);
      const scoreDisplay = hasPoints
        ? `<span class="score-val">${GradingEngine.formatPoints(p.total_points)}</span> <span class="score-max">/ 10</span>`
        : `<span style="color:#94a3b8; font-size:0.75rem;">—</span>`;

      const slotDisplay = `${p.day_of_week} ${p.time_start}–${p.time_end}`;
      const slotSub = (p.slot_room || (p.slot_name && p.slot_name !== p.slot_room))
        ? (p.slot_room ? `${p.slot_room}${p.slot_name && p.slot_name !== p.slot_room ? ' • ' + p.slot_name : ''}` : p.slot_name)
        : '';

      // Format date display for Odevzdáno
      let submittedDisplay = '<span style="color:var(--text-muted); font-size:0.75rem;">—</span>';
      if (p.submitted_at) {
        const d = new Date(p.submitted_at);
        if (!isNaN(d.getTime())) {
          const dayStr = d.toLocaleDateString('cs-CZ', { day: 'numeric', month: 'numeric', year: 'numeric' });
          const timeStr = d.toLocaleTimeString('cs-CZ', { hour: '2-digit', minute: '2-digit' });
          const measSub = p.measured_at ? `<div style="font-size:0.73rem; color:var(--text-muted); line-height:1.2;" title="Datum fyzického měření v laboratoři">měřeno ${this.escape(p.measured_at)}</div>` : '';
          submittedDisplay = `
            <div style="font-weight:500; font-size:0.82rem; white-space:nowrap; line-height:1.25;">${dayStr} <span style="color:var(--text-muted); font-size:0.73rem; font-weight:normal;">${timeStr}</span></div>
            ${measSub}
          `;
        } else {
          submittedDisplay = `<span style="font-size:0.80rem;">${this.escape(p.submitted_at)}</span>`;
        }
      } else if (p.created_at) {
        const d = new Date(p.created_at);
        const dayStr = isNaN(d.getTime()) ? p.created_at : d.toLocaleDateString('cs-CZ', { day: 'numeric', month: 'numeric', year: 'numeric' });
        submittedDisplay = `<div style="font-weight:500; font-size:0.82rem;">${dayStr}</div>`;
      }

      const isOwner = (this.currentUser && p.evaluator_id === this.currentUser.id);
      const isAdmin = (this.currentUser && this.currentUser.role === 'admin');
      const isUnassigned = !p.evaluator_id;

      let evaluatorDisplay = '';
      if (isAdmin && this.allUsers && this.allUsers.length > 0) {
        evaluatorDisplay = `
          <select class="form-control" style="font-size:0.78rem; padding:2px 5px; max-width:125px; display:inline-block;" onchange="App.assignProtocol(${p.id}, this.value)" title="Přiřadit asistenta">
            <option value="">Nepřiřazeno</option>
            ${this.allUsers.map(u => `<option value="${u.id}" ${p.evaluator_id === u.id ? 'selected' : ''}>${this.escape(u.full_name)}</option>`).join('')}
          </select>`;
      } else {
        if (isOwner) {
          evaluatorDisplay = `
            <div style="display:inline-flex; align-items:center; gap:4px;">
              <span style="font-size:0.80rem; font-weight:600; color:var(--primary); max-width:100px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${this.escape(p.evaluator_name || 'Moje')}</span>
              <button class="btn btn-secondary btn-xs" style="padding:1px 4px;" onclick="App.assignProtocol(${p.id}, '')" title="Uvolnit protokol ze svých">✕</button>
            </div>
          `;
        } else if (isUnassigned) {
          evaluatorDisplay = `
            <div style="display:inline-flex; align-items:center; gap:4px;">
              <em style="color:#94a3b8; font-size:0.78rem;">Nepřiřazeno</em>
              <button class="btn btn-secondary btn-xs" style="padding:1px 4px;" onclick="App.assignProtocol(${p.id}, ${this.currentUser ? this.currentUser.id : 'null'})" title="Přiřadit tento protokol sobě">+ Moje</button>
            </div>
          `;
        } else {
          evaluatorDisplay = `<span style="font-size:0.80rem; max-width:120px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; display:inline-block;" title="${this.escape(p.evaluator_name)}">${this.escape(p.evaluator_name)}</span>`;
        }
      }

      const canDelete = isAdmin || isOwner || isUnassigned;
      const isChecked = this.selectedProtocolIds.has(p.id) ? 'checked' : '';

      return `
        <tr>
          <td style="text-align:center; width:36px;">
            <input type="checkbox" class="protocol-checkbox" value="${p.id}" ${isChecked} onchange="App.handleProtocolCheckboxChange()">
          </td>
          <td class="col-student">
            <div style="font-weight:600; color:var(--text-main); font-size:0.86rem; line-height:1.25; max-width:180px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" title="${this.escape(p.student_name)}">${this.escape(p.student_name)}</div>
            <div style="font-size:0.74rem; color:var(--text-muted); line-height:1.2; max-width:180px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" title="${this.escape(p.source_filename)}">${this.escape(p.source_filename)}</div>
          </td>
          <td class="col-measurement">
            <div style="font-weight:600; font-size:0.84rem; line-height:1.25;">Úloha ${p.measurement_number}</div>
            <div style="font-size:0.74rem; color:var(--text-muted); line-height:1.2; max-width:150px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" title="${this.escape(p.measurement_name)}">${this.escape(p.measurement_name)}</div>
          </td>
          <td class="col-slot">
            <div style="font-size:0.82rem; white-space:nowrap; font-weight:500; line-height:1.25;">${slotDisplay}</div>
            ${slotSub ? `<div style="font-size:0.73rem; color:var(--text-muted); line-height:1.2; max-width:130px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" title="${this.escape(slotSub)}">${this.escape(slotSub)}</div>` : ''}
          </td>
          <td class="col-submitted">
            ${submittedDisplay}
          </td>
          <td class="col-status">${statusBadge}</td>
          <td class="col-score" style="white-space:nowrap;">
            <div class="score-cell-container">
              <div class="score-points-wrapper">
                ${scoreDisplay}
              </div>
              ${gradeBadge}
            </div>
          </td>
          <td class="col-evaluator">${evaluatorDisplay}</td>
          <td class="col-views">
            ${(p.student_view_count || 0) > 0 ? `
              <span class="badge-student-view viewed" style="font-size:0.72rem; padding:2px 6px;" onclick="App.openStudentViewsModal(${p.id})" title="Zobrazeno ${p.student_view_count}× (aktivní čas ${this.formatDuration(p.student_view_total_seconds)}). Klikněte pro detailní historii.">
                👁️ ${p.student_view_count}× • ${this.formatDuration(p.student_view_total_seconds)}
              </span>
            ` : `
              <span class="badge-student-view unviewed" style="font-size:0.72rem; padding:2px 6px;" title="Student si opravený protokol zatím nezobrazil">
                👁️ 0×
              </span>
            `}
          </td>
          <td class="col-actions" style="text-align:right; white-space:nowrap;">
            <div style="display:inline-flex; align-items:center; gap:4px;">
              <button class="btn btn-primary btn-xs" onclick="App.openStudio(${p.id})">
                ${p.status === 'graded' ? 'Upravit' : 'Opravit'}
              </button>
              ${p.status === 'graded' ? `
                <button class="btn btn-secondary btn-xs" onclick="App.openMoodleUploadForProtocol(${p.id})" title="${p.moodle_uploaded_at ? 'Znovu odeslat hodnocení do Moodle (odesláno ' + this.formatDateTime(p.moodle_uploaded_at) + ')' : 'Nahrát hodnocení do Moodle'}">
                  🎓${p.moodle_uploaded_at ? '✓' : ''}
                </button>
              ` : ''}
              <button class="btn btn-secondary btn-xs" onclick="App.openEditMetadataModal(${p.id})" title="Upravit studenta, termín či úlohu">✏️</button>
              ${p.corrected_filename ? `
                <a class="btn btn-secondary btn-xs" href="/api/protocols/${p.id}/pdf/corrected" target="_blank" title="Zobrazit opravené PDF">PDF</a>
              ` : ''}
              <div class="action-dropdown" id="action-dropdown-${p.id}">
                <button class="btn btn-secondary btn-xs" onclick="App.toggleRowActionMenu(${p.id}, event)" title="Další akce">⋮</button>
                <div class="action-dropdown-menu" id="action-menu-${p.id}">
                  ${p.share_token ? `
                    <button type="button" class="action-dropdown-item" onclick="App.copyStudentLink('${p.share_token}'); App.closeAllActionMenus();">
                      <span>🔗</span> Kopírovat odkaz
                    </button>
                  ` : ''}
                  ${p.corrected_filename ? `
                    <a class="action-dropdown-item" href="/api/protocols/${p.id}/export/bodovani.txt" download onclick="App.closeAllActionMenus();">
                      <span>📄</span> Stáhnout .txt
                    </a>
                  ` : ''}
                  ${canDelete ? `
                    <button type="button" class="action-dropdown-item danger" onclick="App.deleteProtocol(${p.id}); App.closeAllActionMenus();">
                      <span>🗑️</span> Smazat protokol
                    </button>
                  ` : ''}
                </div>
              </div>
            </div>
          </td>
        </tr>
      `;
    }).join('');

    // Sync select-all checkbox and bulk bar
    const selectAll = document.getElementById('select-all-protocols');
    if (selectAll) {
      const checkboxes = tbody.querySelectorAll('.protocol-checkbox');
      selectAll.checked = checkboxes.length > 0 && Array.from(checkboxes).every(cb => cb.checked);
    }
    this.updateBulkActionBar();
    this.applyColumnVisibility();
  },

  async copyStudentLink(token) {
    if (!token) return;
    const url = `${window.location.origin}/v/${token}`;
    try {
      await navigator.clipboard.writeText(url);
      this.showToast("Odkaz pro studenta byl zkopírován do schránky!");
    } catch (e) {
      window.prompt("Odkaz pro studenta:", url);
    }
  },

  toggleRowActionMenu(protoId, event) {
    if (event) {
      event.stopPropagation();
      event.preventDefault();
    }
    const menu = document.getElementById(`action-menu-${protoId}`);
    if (!menu) return;
    const isShown = menu.classList.contains('show');
    this.closeAllActionMenus();
    if (!isShown) {
      const btn = event ? event.currentTarget : null;
      if (btn) {
        const rect = btn.getBoundingClientRect();
        if (window.innerHeight - rect.bottom < 150) {
          menu.classList.add('drop-up');
        } else {
          menu.classList.remove('drop-up');
        }
      }
      menu.classList.add('show');
    }
  },

  closeAllActionMenus() {
    document.querySelectorAll('.action-dropdown-menu.show').forEach(m => {
      m.classList.remove('show');
    });
  },

  async assignProtocol(protoId, evaluatorId) {
    const evalId = evaluatorId ? parseInt(evaluatorId) : null;
    try {
      const resp = await fetch(`/api/protocols/${protoId}/assign`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ evaluator_id: evalId })
      });
      if (resp.ok) {
        this.showToast("Přiřazení asistenta uloženo.");
        this.loadProtocols();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba přiřazení", message: err.detail || "Nelze změnit přiřazení protokolu." });
      }
    } catch(e) {
      await AppModal.alert({ title: "Chyba přiřazení", message: e.message });
    }
  },

  // Open Correction Studio
  async openStudio(protoId) {
    const seq = (this._openStudioSeq = (this._openStudioSeq || 0) + 1);
    this.stopAIPolling(true);
    const fallbackCont = document.getElementById('ai-drawer-fallback-container');
    if (fallbackCont) fallbackCont.style.display = 'none';
    const drawerModelSel = document.getElementById('ai-drawer-model-select');
    if (drawerModelSel) drawerModelSel.value = '';
    const drawerThinkSel = document.getElementById('ai-drawer-thinking-select');
    if (drawerThinkSel) drawerThinkSel.value = '';
    const chatThinkBadge = document.getElementById('ai-chat-thinking-badge');
    if (chatThinkBadge) chatThinkBadge.style.display = 'none';
    const chatTierBadge = document.getElementById('ai-chat-tier-badge');
    if (chatTierBadge) chatTierBadge.style.display = 'none';
    this.updateConfiguredAIBadge();
    try {
      this.setAIResult(null);
      const resp = await fetch(`/api/protocols/${protoId}`);
      if (seq !== this._openStudioSeq) return;
      if (!resp.ok) throw new Error("Nelze načíst detail protokolu");
      this.currentProtocol = await resp.json();
      if (seq !== this._openStudioSeq) return;
      this.currentProtocolIndex = (this.loadedProtocols || []).findIndex(p => p.id === protoId);

      const sTitle = document.getElementById('studio-student-title');
      const sFloatTitle = document.getElementById('studio-floating-student-title');
      if (sTitle) sTitle.textContent = this.currentProtocol.student_name;
      if (sFloatTitle) sFloatTitle.textContent = this.currentProtocol.student_name;

      const metaText = `Úloha ${this.currentProtocol.measurement_number}: ${this.currentProtocol.measurement_name} | ${this.currentProtocol.day_of_week} ${this.currentProtocol.time_start}`;
      const sMeta = document.getElementById('studio-meta-badge');
      const sFloatMeta = document.getElementById('studio-floating-meta-badge');
      if (sMeta) sMeta.textContent = metaText;
      if (sFloatMeta) sFloatMeta.textContent = metaText;

      // Show studio immediately so the user sees loading progress instead of double-clicking,
      // and so PDF.js textLayer/layout calculates against a visible container (not display:none)
      this.showView('studio');
      this.ensureOppositePanels('open');
      this.switchAITab('proposals');

      // Init Grading Engine
      await GradingEngine.init(document.getElementById('studio-grading-container'), () => {
        this.scheduleAutosave();
        this.updateGradingDockScore();
      });
      if (seq !== this._openStudioSeq) return;
      GradingEngine.loadData(this.currentProtocol.evaluation);

      // Init PDF Studio
      PDFStudio.init(document.getElementById('pdf-render-pane'), (newNote) => {
        this.scheduleAutosave();
      }, this.currentUser);

      // Load PDF with annotations & AI proposals
      await PDFStudio.loadPDF(
        `/api/protocols/${protoId}/pdf/source`,
        protoId,
        this.currentProtocol.annotations,
        this.currentProtocol.ai_proposals
      );
      if (seq !== this._openStudioSeq) return;

      if (this.currentProtocol.ai_proposals) {
        this.setAIResult(this.currentProtocol.ai_proposals);
      } else {
        this.setAIResult(null);
      }

      if (this.currentProtocol.ai_status === 'analyzing') {
        this.pollAIStatus(protoId);
      }

      this.isDirty = false;
      this.updateAutosaveIndicator('saved');
      this.updateGradingDockScore();

      const vBadge = document.getElementById('studio-student-views-badge');
      if (vBadge) {
        const vCount = this.currentProtocol.student_view_count || 0;
        const vSecs = this.currentProtocol.student_view_total_seconds || 0;
        if (vCount > 0) {
          vBadge.style.display = 'inline-flex';
          vBadge.className = 'badge-student-view viewed';
          vBadge.innerHTML = `👁️ ${vCount}× • ${this.formatDuration(vSecs)}`;
          vBadge.title = `Student zobrazil hodnocení ${vCount}× (aktivní čas ${this.formatDuration(vSecs)}). Klikněte pro historii návštěv.`;
        } else {
          vBadge.style.display = 'inline-flex';
          vBadge.className = 'badge-student-view unviewed';
          vBadge.innerHTML = '👁️ 0× zatím neotevřeno';
          vBadge.title = 'Student si toto hodnocení zatím neotevřel.';
        }
      }

      this.loadAIChatHistory(protoId);
    } catch(e) {
      if (seq !== this._openStudioSeq) return;
      await AppModal.alert({ title: "Chyba", message: "Chyba při otevírání protokolu: " + e.message });
    }
  },

  updateGradingDockScore() {
    const pill = document.getElementById('grading-dock-score-pill');
    if (pill && window.GradingEngine) {
      const total = GradingEngine.getTotalPoints();
      const mark = GradingEngine.getMark(total);
      pill.textContent = `${GradingEngine.formatPoints(total)} / 10 (${mark})`;
    }
  },

  openPreviousProtocol() {
    if (!this.loadedProtocols || this.currentProtocolIndex <= 0) {
      this.showToast("Jste na začátku seznamu protokolů.");
      return;
    }
    const prev = this.loadedProtocols[this.currentProtocolIndex - 1];
    this.openStudio(prev.id);
  },

  openNextProtocol() {
    if (!this.loadedProtocols || this.currentProtocolIndex >= this.loadedProtocols.length - 1) {
      this.showToast("Jste na konci seznamu protokolů.");
      return;
    }
    const next = this.loadedProtocols[this.currentProtocolIndex + 1];
    this.openStudio(next.id);
  },

  async saveCurrentEvaluation(andBurn = true, statusOverride = null) {
    if (!this.currentProtocol) return;
    const protoId = this.currentProtocol.id;

    const payload = {
      protocol_id: protoId,
      vysledky_score: GradingEngine.getCategoryScore('vysledky'),
      diskuze_score: GradingEngine.getCategoryScore('diskuze'),
      format_score: GradingEngine.getCategoryScore('format'),
      chyby_score: GradingEngine.getCategoryScore('chyby'),
      total_points: GradingEngine.getTotalPoints(),
      grade: GradingEngine.getMark(GradingEngine.getTotalPoints()),
      manual_grade_override: GradingEngine.state.manualGradeOverride,
      deductions: GradingEngine.state.deductions,
      general_comment: (window.GradingEngine && GradingEngine.state.generalComment) ? GradingEngine.state.generalComment : "",
      annotations: (window.PDFStudio && PDFStudio.annotations) ? PDFStudio.annotations : null,
      raw_output_1: GradingEngine.generateOutput1(),
      raw_output_2: GradingEngine.generateOutput2(),
      burn_to_pdf: andBurn,
      status: statusOverride || (andBurn ? 'graded' : 'in_progress')
    };

    try {
      const resp = await fetch(`/api/protocols/${protoId}/evaluation`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (resp.ok) {
        if (statusOverride === 'revision') {
          this.showToast("Protokol označen: K přepracování");
        } else {
          this.showToast(andBurn ? "Opravené PDF a bodovani.txt úspěšně uloženo!" : "Koncept hodnocení byl uložen.");
        }
        const refreshed = await fetch(`/api/protocols/${protoId}`).then(r => r.json());
        this.currentProtocol = refreshed;
      } else {
        await AppModal.alert({ title: "Chyba ukládání", message: "Chyba při ukládání hodnocení." });
      }
    } catch(e) {
      await AppModal.alert({ title: "Chyba spojení", message: "Chyba spojení: " + e.message });
    }
  },

  // Export handlers
  exportZip() {
    const sem = document.getElementById('filter-semester-select').value;
    const slot = document.getElementById('filter-slot-select').value;
    const meas = document.getElementById('filter-measurement-select').value;
    const stat = document.getElementById('filter-status-select').value;
    const params = new URLSearchParams();
    if (sem) params.append('semester_id', sem);
    if (slot) params.append('slot_id', slot);
    if (meas) params.append('measurement_id', meas);
    if (stat) params.append('status', stat);

    this.showToast("Generuji ZIP archiv ke stažení...");
    window.location.href = `/api/export/zip?${params.toString()}`;
  },

  exportCsv() {
    const sem = document.getElementById('filter-semester-select').value;
    const slot = document.getElementById('filter-slot-select').value;
    const meas = document.getElementById('filter-measurement-select').value;
    const stat = document.getElementById('filter-status-select').value;
    const params = new URLSearchParams();
    if (sem) params.append('semester_id', sem);
    if (slot) params.append('slot_id', slot);
    if (meas) params.append('measurement_id', meas);
    if (stat) params.append('status', stat);

    this.showToast("Generuji CSV tabulku známek...");
    window.location.href = `/api/export/csv?${params.toString()}`;
  },

  // Extract surname from filename (e.g. FPRA1_Boril_uloha1.pdf -> Boril)
  extractStudentName(filename) {
    if (!filename) return "Student";
    let base = filename.replace(/\.pdf$/i, '');
    const parts = base.split(/[_\-\s]+/);
    for (const part of parts) {
      if (part.length >= 3 && !/^FPRA/i.test(part) && !/^uloha/i.test(part) && !/^\d+$/.test(part)) {
        return part;
      }
    }
    return parts[0] || base;
  },

  // Dashboard Drag & Drop Import
  setupDragAndDrop() {
    const overlay = document.getElementById('home-drag-drop-overlay');
    if (!overlay) return;

    let dragCounter = 0;

    window.addEventListener('dragenter', (e) => {
      if (this.currentView !== 'dashboard') return;
      if (e.dataTransfer && e.dataTransfer.types && Array.from(e.dataTransfer.types).includes('Files')) {
        dragCounter++;
        overlay.style.display = 'flex';
      }
    });

    window.addEventListener('dragover', (e) => {
      if (this.currentView !== 'dashboard') return;
      if (e.dataTransfer && e.dataTransfer.types && Array.from(e.dataTransfer.types).includes('Files')) {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
      }
    });

    window.addEventListener('dragleave', (e) => {
      if (this.currentView !== 'dashboard') return;
      dragCounter--;
      if (dragCounter <= 0) {
        dragCounter = 0;
        overlay.style.display = 'none';
      }
    });

    window.addEventListener('drop', (e) => {
      if (this.currentView !== 'dashboard') return;
      dragCounter = 0;
      overlay.style.display = 'none';

      if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length > 0) {
        e.preventDefault();
        const files = Array.from(e.dataTransfer.files).filter(f => f.name.toLowerCase().endsWith('.pdf'));
        if (files.length === 0) {
          this.showToast("Přetažené soubory musí být ve formátu PDF.");
          return;
        }

        this.openUploadModal();
        const fileInput = document.getElementById('upload-file-input');
        if (fileInput) {
          const dt = new DataTransfer();
          files.forEach(f => dt.items.add(f));
          fileInput.files = dt.files;
          this.handleUploadFileSelect(fileInput);
        }
      }
    });
  },

  // Upload Modal
  openUploadModal() {
    const modal = document.getElementById('upload-modal');
    if (modal) modal.classList.add('active');
    const statusBox = document.getElementById('autodetect-status-box');
    if (statusBox) statusBox.style.display = 'none';
  },

  closeUploadModal() {
    const modal = document.getElementById('upload-modal');
    if (modal) modal.classList.remove('active');
  },

  async handleUploadFileSelect(input) {
    const files = input && input.files;
    if (!files || files.length === 0) return;

    const statusBox = document.getElementById('autodetect-status-box');
    const statusText = document.getElementById('autodetect-status-text');
    const statusSpinner = document.getElementById('autodetect-status-spinner');
    const nameInput = document.getElementById('upload-student-name');
    const semSelect = document.getElementById('upload-semester-select');
    const slotSelect = document.getElementById('upload-slot-select');
    const measSelect = document.getElementById('upload-measurement-select');

    if (files.length > 1) {
      this.currentAutodetectPending = false;
      this.currentAutodetectPromise = null;
      if (nameInput) {
        nameInput.value = '';
        nameInput.placeholder = 'Automatická detekce jména pro každý soubor zvlášť...';
      }
      if (statusBox) {
        statusBox.style.display = 'block';
        if (statusText) statusText.innerHTML = `<strong>✨ Dávkové nahrávání:</strong> Vybráno <strong>${files.length} souborů</strong>. Jméno studenta a úloha budou pro každý soubor automaticky vyčteny přímo z obsahu PDF.`;
        if (statusSpinner) statusSpinner.textContent = '✓';
      }
      return;
    }

    if (statusBox) {
      statusBox.style.display = 'block';
      if (statusText) statusText.textContent = `Analyzuji obsah PDF (${files[0].name}) pro autodetekci údajů...`;
      if (statusSpinner) statusSpinner.textContent = '⏳';
    }

    this.currentAutodetectPending = true;
    const p = (async () => {
      try {
        const fd = new FormData();
        fd.append('file', files[0]);
        const resp = await fetch('/api/protocols/autodetect', {
          method: 'POST',
          body: fd
        });

        if (resp.ok) {
          const data = await resp.json();
          // Prefill student name
          if (data.student_name && nameInput) {
            nameInput.value = data.student_name;
          }

          // Prefill semester if returned
          if (data.semester_id && semSelect) {
            semSelect.value = data.semester_id;
          }

          // Prefill slot if returned
          if (data.slot_id && slotSelect) {
            slotSelect.value = data.slot_id;
            this.handleUploadSlotChange();
          } else if (data.course_code && slotSelect) {
            for (let i = 0; i < slotSelect.options.length; i++) {
              if (slotSelect.options[i].getAttribute('data-course') === data.course_code) {
                slotSelect.selectedIndex = i;
                this.handleUploadSlotChange();
                break;
              }
            }
          }

          // Prefill measurement
          const taskNum = data.measurement_number || data.task_number;
          if (data.measurement_id && measSelect) {
            measSelect.value = data.measurement_id;
          } else if (taskNum && measSelect) {
            const match = Array.from(measSelect.options).find(o => o.textContent.includes(`Úloha ${taskNum}:`));
            if (match) measSelect.value = match.value;
          }

          if (statusBox) {
            const courseLabel = data.course_code ? `[${data.course_code}] ` : '';
            const taskLabel = taskNum ? ` | Úloha ${taskNum}` : '';
            if (statusText) {
              statusText.innerHTML = `<strong>✨ Autodetekce úspěšná:</strong> ${this.escape(data.student_name || 'Student')} (${courseLabel}${data.slot_name || ''}${taskLabel})`;
            }
            if (statusSpinner) statusSpinner.textContent = '✓';
          }
          return data;
        } else {
          if (statusBox) {
            if (statusText) statusText.textContent = 'Detekce z textu PDF se nezdařila, doplňte prosím údaje ručně.';
            if (statusSpinner) statusSpinner.textContent = 'ℹ️';
          }
          return null;
        }
      } catch(e) {
        console.warn("Autodetect failed:", e);
        if (statusBox) statusBox.style.display = 'none';
        return null;
      } finally {
        this.currentAutodetectPending = false;
      }
    })();

    this.currentAutodetectPromise = p;
    await p;
  },

  async handleProtocolUpload(e) {
    if (e && e.preventDefault) e.preventDefault();
    const fileInput = document.getElementById('upload-file-input');
    const semSelect = document.getElementById('upload-semester-select');
    const slotSelect = document.getElementById('upload-slot-select');
    const measSelect = document.getElementById('upload-measurement-select');
    const nameInput = document.getElementById('upload-student-name');
    const progressBox = document.getElementById('upload-progress-box');

    const files = fileInput.files;
    if (!files || files.length === 0) {
      await AppModal.alert({ title: "Chyba", message: "Vyberte prosím alespoň jeden PDF soubor." });
      return;
    }

    const submitBtn = document.getElementById('upload-submit-btn');
    submitBtn.disabled = true;

    if (progressBox) progressBox.style.display = 'block';

    // If autodetect is currently pending and user submitted immediately, wait for it to finish
    if (this.currentAutodetectPending && this.currentAutodetectPromise && !nameInput.value.trim()) {
      if (progressBox) {
        progressBox.textContent = 'Čekám na dokončení automatické detekce jména a úlohy...';
      }
      try {
        await this.currentAutodetectPromise;
      } catch(e) {}
    }

    let successCount = 0;
    const manualName = nameInput.value.trim();

    try {
      for (let i = 0; i < files.length; i++) {
        const file = files[i];
        // If single file and manualName entered, use manualName. If batch upload, leave empty to let backend autodetect from PDF content!
        const studentName = (files.length === 1 && manualName) ? manualName : '';

        submitBtn.textContent = `Nahrávám [${i + 1}/${files.length}]...`;
        if (progressBox) {
          progressBox.textContent = `Nahrávám [${i + 1}/${files.length}]: ${file.name}...`;
        }

        const formData = new FormData();
        formData.append('file', file);
        formData.append('semester_id', semSelect.value);
        formData.append('slot_id', slotSelect.value);
        formData.append('measurement_id', measSelect.value || '0');
        formData.append('student_name', studentName);

        const resp = await fetch('/api/protocols/upload', {
          method: 'POST',
          body: formData
        });

        if (resp.ok) {
          successCount++;
        } else {
          const err = await resp.json();
          console.error(`Chyba při nahrávání ${file.name}:`, err.detail);
        }
      }

      this.closeUploadModal();
      fileInput.value = '';
      nameInput.value = '';
      if (progressBox) progressBox.style.display = 'none';

      this.showToast(`Úspěšně nahráno ${successCount} z ${files.length} protokolů!`);
      this.loadProtocols();
    } catch(err) {
      await AppModal.alert({ title: "Chyba při nahrávání", message: err.message });
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Nahrát protokol';
      if (progressBox) progressBox.style.display = 'none';
    }
  },

  async deleteProtocol(protoId) {
    const ok = await AppModal.confirm({
      title: "Smazat protokol",
      message: "Opravdu chcete smazat tento protokol včetně všech opravených souborů?",
      confirmText: "Smazat",
      danger: true
    });
    if (!ok) return;
    try {
      const resp = await fetch(`/api/protocols/${protoId}`, { method: 'DELETE' });
      if (resp.ok) {
        this.showToast("Protokol byl smazán.");
        this.loadProtocols();
      } else {
        let err;
        try { err = await resp.json(); } catch(e) { err = { detail: resp.statusText }; }
        await AppModal.alert({ title: "Nelze smazat protokol", message: err.detail || "Chyba při mazání." });
      }
    } catch(e) {
      await AppModal.alert({ title: "Chyba při mazání", message: e.message });
    }
  },

  // Bulk Protocol Management
  toggleSelectAllProtocols(checked) {
    const checkboxes = document.querySelectorAll('.protocol-checkbox');
    checkboxes.forEach(cb => {
      cb.checked = checked;
      const pid = parseInt(cb.value);
      if (checked) {
        this.selectedProtocolIds.add(pid);
      } else {
        this.selectedProtocolIds.delete(pid);
      }
    });
    this.updateBulkActionBar();
  },

  handleProtocolCheckboxChange() {
    this.selectedProtocolIds.clear();
    const checkboxes = document.querySelectorAll('.protocol-checkbox');
    let allChecked = checkboxes.length > 0;
    checkboxes.forEach(cb => {
      if (cb.checked) {
        this.selectedProtocolIds.add(parseInt(cb.value));
      } else {
        allChecked = false;
      }
    });
    const selectAll = document.getElementById('select-all-protocols');
    if (selectAll) {
      selectAll.checked = allChecked && checkboxes.length > 0;
    }
    this.updateBulkActionBar();
  },

  clearProtocolSelection() {
    this.selectedProtocolIds.clear();
    const selectAll = document.getElementById('select-all-protocols');
    if (selectAll) selectAll.checked = false;
    document.querySelectorAll('.protocol-checkbox').forEach(cb => cb.checked = false);
    this.updateBulkActionBar();
  },

  updateBulkActionBar() {
    const bar = document.getElementById('bulk-actions-bar');
    const countEl = document.getElementById('bulk-selected-count');
    const count = this.selectedProtocolIds.size;
    if (bar) {
      bar.style.display = count > 0 ? 'flex' : 'none';
    }
    if (countEl) {
      countEl.textContent = `Vybráno: ${count} protokol${count === 1 ? '' : (count >= 2 && count <= 4 ? 'y' : 'ů')}`;
    }
  },

  async openBulkEditModal() {
    if (this.selectedProtocolIds.size === 0) return;
    const count = this.selectedProtocolIds.size;
    const subtitle = document.getElementById('bulk-edit-modal-subtitle');
    if (subtitle) {
      subtitle.textContent = `Upravit vybrané protokoly (${count} ks)`;
    }

    // Populate Semesters
    const semSelect = document.getElementById('bulk-edit-semester');
    semSelect.innerHTML = `<option value="">-- Ponechat beze změny --</option>` +
      this.semesters.map(s => `<option value="${s.id}">${s.code} (${s.name})</option>`).join('');

    // Slot
    const slotSelect = document.getElementById('bulk-edit-slot');
    slotSelect.innerHTML = `<option value="">-- Ponechat beze změny --</option>`;

    // Measurements
    const measSelect = document.getElementById('bulk-edit-measurement');
    measSelect.innerHTML = `<option value="">-- Ponechat beze změny --</option>` +
      this.measurements.map(m => `<option value="${m.id}">Úloha ${m.number}: ${m.name}</option>`).join('');

    // Evaluator
    const evalGroup = document.getElementById('bulk-edit-evaluator-group');
    const evalSelect = document.getElementById('bulk-edit-evaluator');
    const isAdmin = this.currentUser && this.currentUser.role === 'admin';
    if (evalGroup) evalGroup.style.display = isAdmin ? 'block' : 'none';
    if (evalSelect && isAdmin) {
      evalSelect.innerHTML = `<option value="">-- Ponechat beze změny --</option>` +
        `<option value="__unassigned__">Zrušit přiřazení (Nepřiřazeno)</option>` +
        (this.allUsers || []).map(u => `<option value="${u.id}">${this.escape(u.full_name)}</option>`).join('');
    }

    const modal = document.getElementById('bulk-edit-modal');
    if (modal) modal.classList.add('active');
  },

  async handleBulkEditSemesterChange(semId) {
    const slotSelect = document.getElementById('bulk-edit-slot');
    if (!slotSelect) return;
    if (!semId) {
      slotSelect.innerHTML = `<option value="">-- Ponechat beze změny --</option>`;
      return;
    }
    try {
      const resp = await fetch(`/api/slots?semester_id=${semId}`);
      if (resp.ok) {
        const slots = await resp.json();
        slotSelect.innerHTML = `<option value="">-- Ponechat beze změny --</option>` +
          slots.map(sl => {
            const roomSuffix = sl.room ? ` (${sl.room})` : '';
            return `<option value="${sl.id}">${sl.day_of_week} ${sl.time_start}–${sl.time_end}${roomSuffix}</option>`;
          }).join('');
      }
    } catch (e) {
      console.error("Error loading slots for bulk edit:", e);
    }
  },

  closeBulkEditModal() {
    const modal = document.getElementById('bulk-edit-modal');
    if (modal) modal.classList.remove('active');
  },

  async handleBulkSaveMetadata(e) {
    e.preventDefault();
    const ids = Array.from(this.selectedProtocolIds);
    if (ids.length === 0) return;

    const semVal = document.getElementById('bulk-edit-semester').value;
    const slotVal = document.getElementById('bulk-edit-slot').value;
    const measVal = document.getElementById('bulk-edit-measurement').value;
    const evalVal = document.getElementById('bulk-edit-evaluator')?.value;

    const payload = {
      protocol_ids: ids,
      semester_id: semVal ? parseInt(semVal) : null,
      slot_id: slotVal ? parseInt(slotVal) : null,
      measurement_id: measVal ? parseInt(measVal) : null,
    };
    if (evalVal === '__unassigned__') {
      payload.evaluator_id = -1; // Flag for unassign
    } else if (evalVal) {
      payload.evaluator_id = parseInt(evalVal);
    }

    try {
      const resp = await fetch('/api/protocols/bulk-update', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (resp.ok) {
        const res = await resp.json();
        this.closeBulkEditModal();
        this.clearProtocolSelection();
        this.showToast(`Úspěšně upraveno ${res.updated_count} protokolů.`);
        this.loadProtocols();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba hromadné úpravy", message: err.detail || "Nelze upravit vybrané protokoly." });
      }
    } catch (err) {
      await AppModal.alert({ title: "Chyba hromadné úpravy", message: err.message });
    }
  },

  async handleBulkDeleteProtocols() {
    const ids = Array.from(this.selectedProtocolIds);
    if (ids.length === 0) return;

    const confirmed = await AppModal.confirm({
      title: "Hromadné smazání protokolů",
      message: `Opravdu chcete nenávratně smazat ${ids.length} vybraných protokolů včetně jejich hodnocení, anotací a vygenerovaných souborů?`,
      confirmText: "Ano, smazat vybrané",
      cancelText: "Zrušit",
      danger: true
    });
    if (!confirmed) return;

    try {
      const resp = await fetch('/api/protocols/bulk-delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ protocol_ids: ids })
      });
      if (resp.ok) {
        const res = await resp.json();
        this.clearProtocolSelection();
        this.showToast(`Úspěšně smazáno ${res.deleted_count} protokolů.`);
        this.loadProtocols();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba smazání", message: err.detail || "Nelze smazat vybrané protokoly." });
      }
    } catch (e) {
      await AppModal.alert({ title: "Chyba smazání", message: e.message });
    }
  },

  // Settings Overlay Modal
  openSettingsModal() {
    const modal = document.getElementById('settings-modal');
    if (modal) {
      modal.classList.add('active');
      this.updateSettingsAdminVisibility();
      this.showSettingsTab('profile');
    }
  },

  closeSettingsModal() {
    const modal = document.getElementById('settings-modal');
    if (modal) modal.classList.remove('active');
  },

  updateSettingsAdminVisibility() {
    const isAdmin = !!(this.currentUser && this.currentUser.role === 'admin');
    const adminTabs = ['logs', 'users', 'database', 'diagnostics'];
    for (const tab of adminTabs) {
      const btn = document.getElementById(`settings-tab-btn-${tab}`);
      if (btn) btn.style.display = isAdmin ? 'flex' : 'none';
      const pane = document.getElementById(`settings-pane-${tab}`);
      if (!isAdmin && pane && pane.style.display !== 'none') {
        pane.style.display = 'none';
      }
    }
  },

  showSettingsTab(tabName) {
    this.updateSettingsAdminVisibility();

    document.querySelectorAll('.settings-tab-pane').forEach(p => p.style.display = 'none');
    document.querySelectorAll('.settings-nav-item, .settings-tab-btn').forEach(b => b.classList.remove('active'));

    const targetPane = document.getElementById(`settings-pane-${tabName}`);
    const targetBtn = document.getElementById(`settings-tab-btn-${tabName}`);
    if (targetPane) targetPane.style.display = 'block';
    if (targetBtn) targetBtn.classList.add('active');

    if (tabName === 'profile') {
      const nameInput = document.getElementById('profile-fullname-input');
      const uDisplay = document.getElementById('profile-username-display');
      const rDisplay = document.getElementById('profile-role-display');
      if (nameInput && this.currentUser) nameInput.value = this.currentUser.full_name || '';
      if (uDisplay && this.currentUser) uDisplay.value = `@${this.currentUser.username || ''}`;
      if (rDisplay && this.currentUser) rDisplay.value = this.currentUser.role === 'admin' ? 'Správce aplikace' : 'Asistent';
    }
    else if (tabName === 'appearance') this.loadZoomSettings();
    else if (tabName === 'tasks') this.loadSettingsTasks();
    else if (tabName === 'presets') this.loadSettingsPresets();
    else if (tabName === 'users') this.loadSettingsUsers();
    else if (tabName === 'ai') this.loadAISettings();
    else if (tabName === 'database') this.loadDatabaseStats();
    else if (tabName === 'logs') this.loadSystemLogs();
    else if (tabName === 'diagnostics') this.loadSystemDiagnostics();
    else if (tabName === 'moodle') this.loadMoodleConfig();
    else if (tabName === 'about') this.loadChangelog();
  },

  // System Logs Management (Admin Only)
  logsState: {
    offset: 0,
    limit: 50,
    total: 0
  },

  async loadSystemLogs(resetOffset = true) {
    if (resetOffset) this.logsState.offset = 0;
    const level = document.getElementById('logs-filter-level')?.value || '';
    const category = document.getElementById('logs-filter-category')?.value || '';
    const search = document.getElementById('logs-filter-search')?.value.trim() || '';
    const limitSelect = document.getElementById('logs-filter-limit')?.value;
    if (limitSelect) this.logsState.limit = parseInt(limitSelect, 10) || 50;

    const params = new URLSearchParams();
    if (level) params.append('level', level);
    if (category) params.append('category', category);
    if (search) params.append('search', search);
    params.append('limit', this.logsState.limit);
    params.append('offset', this.logsState.offset);

    const tbody = document.getElementById('logs-tbody');
    if (tbody) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:18px; color:var(--text-muted);">Načítání záznamů...</td></tr>`;
    }

    try {
      const resp = await fetch(`/api/system/logs?${params.toString()}`);
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || 'Chyba při načítání logů');
      }
      const data = await resp.json();
      this.logsState.total = data.total;
      this.renderSystemLogs(data.logs);
      this.updateLogsPagination();
    } catch (e) {
      if (tbody) {
        tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:18px; color:var(--accent-red);">Chyba: ${this.escape(e.message)}</td></tr>`;
      }
    }
  },

  renderSystemLogs(logs) {
    const tbody = document.getElementById('logs-tbody');
    if (!tbody) return;
    if (!logs || logs.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:24px; color:var(--text-muted);">Nebyly nalezeny žádné záznamy odpovídající filtrům.</td></tr>`;
      return;
    }

    tbody.innerHTML = logs.map(l => {
      const lvlClass = l.level === 'ERROR' ? 'log-level-error' : (l.level === 'WARNING' ? 'log-level-warning' : 'log-level-info');
      const formattedTime = l.timestamp ? l.timestamp.replace('T', ' ').substring(0, 19) : '—';
      return `
        <tr style="border-bottom:1px solid var(--border);">
          <td style="padding:6px 8px; font-family:'JetBrains Mono',monospace; font-size:0.73rem; color:var(--text-muted); white-space:nowrap;">${formattedTime}</td>
          <td style="padding:6px 8px;"><span class="log-level-badge ${lvlClass}">${this.escape(l.level)}</span></td>
          <td style="padding:6px 8px;"><span class="log-cat-badge">${this.escape(l.category)}</span></td>
          <td style="padding:6px 8px; font-weight:600; color:var(--text-main); white-space:nowrap;">${this.escape(l.user_name || 'Systém')}</td>
          <td style="padding:6px 8px; font-family:'JetBrains Mono',monospace; font-size:0.75rem; color:var(--primary);">${this.escape(l.action)}</td>
          <td style="padding:6px 8px; color:var(--text-main); word-break:break-word;">${this.escape(l.details || '—')}</td>
          <td style="padding:6px 8px; font-family:'JetBrains Mono',monospace; font-size:0.72rem; color:var(--text-muted);">${this.escape(l.ip_address || '—')}</td>
        </tr>
      `;
    }).join('');
  },

  updateLogsPagination() {
    const info = document.getElementById('logs-count-info');
    const prevBtn = document.getElementById('logs-prev-btn');
    const nextBtn = document.getElementById('logs-next-btn');

    const start = this.logsState.total > 0 ? (this.logsState.offset + 1) : 0;
    const end = Math.min(this.logsState.offset + this.logsState.limit, this.logsState.total);
    if (info) info.textContent = `Zobrazeno ${start}–${end} z ${this.logsState.total} záznamů`;

    if (prevBtn) prevBtn.disabled = this.logsState.offset === 0;
    if (nextBtn) nextBtn.disabled = (this.logsState.offset + this.logsState.limit) >= this.logsState.total;
  },

  prevLogsPage() {
    if (this.logsState.offset > 0) {
      this.logsState.offset = Math.max(0, this.logsState.offset - this.logsState.limit);
      this.loadSystemLogs(false);
    }
  },

  nextLogsPage() {
    if ((this.logsState.offset + this.logsState.limit) < this.logsState.total) {
      this.logsState.offset += this.logsState.limit;
      this.loadSystemLogs(false);
    }
  },

  exportSystemLogs(format = 'csv') {
    const level = document.getElementById('logs-filter-level')?.value || '';
    const category = document.getElementById('logs-filter-category')?.value || '';
    const search = document.getElementById('logs-filter-search')?.value.trim() || '';

    const params = new URLSearchParams();
    params.append('format', format);
    if (level) params.append('level', level);
    if (category) params.append('category', category);
    if (search) params.append('search', search);

    window.open(`/api/system/logs/export?${params.toString()}`, '_blank');
  },

  async promptClearLogs() {
    const res = await AppModal.showForm({
      title: "Promazání systémových logů",
      fields: [
        {
          id: "days",
          name: "days",
          label: "Smazat logy starší než:",
          type: "select",
          value: "30",
          options: [
            { value: "7", label: "Starší než 7 dní" },
            { value: "30", label: "Starší než 30 dní" },
            { value: "90", label: "Starší než 90 dní" },
            { value: "0", label: "Smazat VŠECHNY záznamy" }
          ]
        }
      ],
      confirmText: "Promazat logy"
    });
    if (!res) return;

    const days = parseInt(res.days, 10);
    try {
      const resp = await fetch(`/api/system/logs?days=${days}`, { method: 'DELETE' });
      if (resp.ok) {
        const data = await resp.json();
        this.showToast(data.message || `Promazáno.`);
        this.loadSystemLogs();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba", message: err.detail || "Nelze promazat logy." });
      }
    } catch (e) {
      await AppModal.alert({ title: "Chyba komunikace", message: e.message });
    }
  },

  // Per-user Zoom & Gesture settings
  loadZoomSettings() {
    const touchpadSens = localStorage.getItem('praktika_zoom_touchpad_sens') || '0.008';
    const wheelStep = localStorage.getItem('praktika_zoom_wheel_step') || '0.08';
    const touchSelect = document.getElementById('zoom-touchpad-sens-select');
    const wheelSelect = document.getElementById('zoom-wheel-step-select');
    if (touchSelect) touchSelect.value = touchpadSens;
    if (wheelSelect) wheelSelect.value = wheelStep;

    const allowBoth = localStorage.getItem('praktika_allow_both_panels_same_side') === 'true';
    const allowBothEl = document.getElementById('setting-allow-both-panels-same-side');
    if (allowBothEl) allowBothEl.checked = allowBoth;
  },

  handleAllowBothPanelsSameSideChange(checked) {
    this.allowBothPanelsSameSide = !!checked;
    localStorage.setItem('praktika_allow_both_panels_same_side', this.allowBothPanelsSameSide ? 'true' : 'false');
    if (!this.allowBothPanelsSameSide) {
      this.ensureOppositePanels('ai');
    }
    this.showToast(this.allowBothPanelsSameSide ? "Povoleno dokování obou panelů na stejné straně." : "Zapnuto oddělování postranních panelů na protější strany.");
  },

  handleZoomSettingChange(type, value) {
    if (type === 'touchpad') {
      localStorage.setItem('praktika_zoom_touchpad_sens', value);
      this.showToast("Citlivost touchpadu uložena.");
    } else if (type === 'wheel') {
      localStorage.setItem('praktika_zoom_wheel_step', value);
      this.showToast("Krok kolečka myši uložen.");
    }
  },

  // Database Management & Backups (Admin Only)
  async loadDatabaseStats() {
    const loading = document.getElementById('db-stats-loading');
    const container = document.getElementById('db-stats-container');
    if (loading) loading.style.display = 'block';
    if (container) container.style.display = 'none';

    try {
      const resp = await fetch('/api/database/stats');
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || "Chyba při načítání statistik");
      }
      const data = await resp.json();
      if (loading) loading.style.display = 'none';
      if (container) container.style.display = 'flex';

      const formatBytes = (bytes) => {
        if (!bytes || bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
      };

      const sizeEl = document.getElementById('db-stat-size');
      const walEl = document.getElementById('db-stat-wal');
      const protoEl = document.getElementById('db-stat-protocols');
      const evalEl = document.getElementById('db-stat-evaluations');
      const annotEl = document.getElementById('db-stat-annotations');
      const lastBackupEl = document.getElementById('db-stat-last-backup');

      if (sizeEl) sizeEl.textContent = formatBytes(data.db_size_bytes);
      if (walEl) walEl.textContent = `${formatBytes(data.wal_size_bytes)} (${data.journal_mode})`;
      if (protoEl) protoEl.textContent = data.protocols_count;
      if (evalEl) evalEl.textContent = data.evaluations_count;
      if (annotEl) annotEl.textContent = data.annotations_count;
      if (lastBackupEl) {
        if (data.latest_backup) {
          const dt = new Date(data.latest_backup.created_at).toLocaleString('cs-CZ');
          lastBackupEl.textContent = `${data.latest_backup.filename} (${dt}, ${formatBytes(data.latest_backup.size_bytes)})`;
        } else {
          lastBackupEl.textContent = "Zatím žádná záloha";
        }
      }
    } catch (err) {
      if (loading) loading.textContent = `Chyba: ${err.message}`;
    }
  },

  downloadDatabaseBackup() {
    window.location.href = '/api/database/backup';
    this.showToast("Stahování zálohy databáze zahájeno...");
  },

  async optimizeDatabase() {
    const btn = document.getElementById('btn-db-optimize');
    if (btn) btn.disabled = true;
    try {
      const resp = await fetch('/api/database/optimize', { method: 'POST' });
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || "Chyba při optimalizaci");
      }
      const data = await resp.json();
      this.showToast(data.message || "Databáze byla optimalizována.");
      await this.loadDatabaseStats();
    } catch (e) {
      await AppModal.alert({ title: "Chyba", message: e.message });
    } finally {
      if (btn) btn.disabled = false;
    }
  },

  async handleRestoreDatabase(e) {
    e.preventDefault();
    const fileInput = document.getElementById('db-restore-file-input');
    if (!fileInput || !fileInput.files || fileInput.files.length === 0) return;

    const ok = await AppModal.confirm({
      title: "Varování: Obnova databáze",
      message: "Opravdu chcete přepsat stávající databázi nahranou zálohou? Aplikace před obnovou automaticky vytvoří bezpečnostní zálohu, ale stávající stav bude nahrazen.",
      confirmText: "Obnovit databázi"
    });
    if (!ok) return;

    const btn = document.getElementById('btn-db-restore');
    if (btn) btn.disabled = true;

    try {
      const fd = new FormData();
      fd.append('file', fileInput.files[0]);
      const resp = await fetch('/api/database/restore', {
        method: 'POST',
        body: fd
      });
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || "Chyba při obnově databáze");
      }
      const data = await resp.json();
      await AppModal.alert({ title: "Úspěch", message: data.message || "Databáze byla úspěšně obnovena." });
      fileInput.value = '';
      await this.loadDatabaseStats();
      await this.loadProtocols();
    } catch (err) {
      await AppModal.alert({ title: "Chyba při obnově", message: err.message });
    } finally {
      if (btn) btn.disabled = false;
    }
  },

  // System Diagnostics & Gemini test (Admin Only)
  async loadSystemDiagnostics() {
    try {
      const resp = await fetch('/api/system/diagnostics');
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || "Chyba diagnostiky");
      }
      const data = await resp.json();
      const pyEl = document.getElementById('diag-python-ver');
      const osEl = document.getElementById('diag-os');
      const mupdfEl = document.getElementById('diag-pymupdf-ver');
      const sqlEl = document.getElementById('diag-sqlite-ver');
      const jEl = document.getElementById('diag-journal-mode');
      const dbPathEl = document.getElementById('diag-db-path');
      const provEl = document.getElementById('diag-provider-status');
      const keyEl = document.getElementById('diag-key-status');
      const modelEl = document.getElementById('diag-model-status');

      if (pyEl) pyEl.textContent = `${data.python_version} (LTS 64-bit)`;
      if (osEl) osEl.textContent = data.os;
      if (mupdfEl) mupdfEl.textContent = data.pymupdf_version;
      if (sqlEl) sqlEl.textContent = `SQLite v${data.sqlite_version}`;
      if (jEl) jEl.textContent = data.journal_mode;
      if (dbPathEl) {
        dbPathEl.textContent = data.db_path;
        dbPathEl.title = data.db_path;
      }
      if (provEl) provEl.textContent = data.ai_provider || 'Google Gemini';
      if (keyEl) keyEl.textContent = data.gemini_api_key_status;
      if (modelEl) modelEl.textContent = data.gemini_preferred_model;
    } catch (e) {
      console.warn("Diagnostics warning:", e);
    }
  },

  async testAiConnection() {
    const btn = document.getElementById('btn-test-gemini');
    const resultBox = document.getElementById('diag-test-result-box');
    if (btn) btn.disabled = true;
    if (resultBox) {
      resultBox.style.display = 'block';
      resultBox.style.background = 'rgba(99, 102, 241, 0.1)';
      resultBox.style.color = 'var(--text-main)';
      resultBox.textContent = "Odesílám testovací dotaz na aktivní AI API...";
    }

    try {
      const resp = await fetch('/api/system/test-ai', { method: 'POST' });
      let data;
      const contentType = resp.headers.get('content-type') || '';
      if (contentType.includes('application/json')) {
        data = await resp.json();
      } else {
        const text = await resp.text();
        const cleanText = text.replace(/<[^>]*>?/gm, ' ').replace(/\s+/g, ' ').trim();
        data = {
          success: false,
          error: cleanText.slice(0, 180) || `Server vrátil HTTP ${resp.status}`,
          message: cleanText.slice(0, 180) || `Server vrátil nečekaný formát (HTTP ${resp.status})`
        };
      }
      if (!resultBox) return;

      if (resp.ok && data.success) {
        resultBox.style.background = 'rgba(34, 197, 94, 0.15)';
        resultBox.style.color = 'var(--accent-green)';
        const provName = data.provider === 'openai_compatible' ? 'OpenAI/Groq' : 'Gemini';
        resultBox.innerHTML = `<strong>✓ Spojení úspěšné (${provName}):</strong> Model <code>${data.model}</code> odpověděl za <strong>${data.latency_ms} ms</strong>.`;
      } else {
        resultBox.style.background = 'rgba(239, 68, 68, 0.15)';
        resultBox.style.color = 'var(--accent-red)';
        resultBox.innerHTML = `<strong>✕ Chyba spojení:</strong> ${this.escape(data.message || data.error || "Neznámá chyba")}`;
      }
    } catch (err) {
      if (resultBox) {
        resultBox.style.background = 'rgba(239, 68, 68, 0.15)';
        resultBox.style.color = 'var(--accent-red)';
        resultBox.textContent = `Chyba požadavku: ${err.message}`;
      }
    } finally {
      if (btn) btn.disabled = false;
    }
  },

  async testGeminiConnection() {
    return this.testAiConnection();
  },

  // Settings: Tasks Management by Course (FPRA1 / FPRA2 / ZFM2)
  setTaskCourseFilter(courseCode) {
    this.taskCourseFilter = courseCode;
    ['FPRA1', 'FPRA2', 'ZFM2'].forEach(c => {
      const btn = document.getElementById(`course-tab-${c}`);
      if (btn) {
        if (c === courseCode) {
          btn.classList.add('active');
          btn.style.background = 'var(--primary)';
          btn.style.color = '#ffffff';
          btn.style.fontWeight = '700';
        } else {
          btn.classList.remove('active');
          btn.style.background = 'var(--card-bg)';
          btn.style.color = 'var(--text-main)';
          btn.style.fontWeight = 'normal';
        }
      }
    });
    this.loadSettingsTasks(courseCode);
  },

  async loadSettingsTasks(courseCode = null) {
    const container = document.getElementById('settings-tasks-list');
    if (!container) return;

    const course = courseCode || this.taskCourseFilter || 'FPRA1';
    this.taskCourseFilter = course;

    const isAdmin = (this.currentUser && this.currentUser.role === 'admin');
    const addTaskForm = document.getElementById('task-name')?.closest('form');
    if (addTaskForm) {
      addTaskForm.style.display = isAdmin ? 'flex' : 'none';
    }

    const resp = await fetch(`/api/measurements?course_code=${course}`);
    const tasks = await resp.json();

    if (!tasks || tasks.length === 0) {
      container.innerHTML = `<div style="padding:16px; text-align:center; color:var(--text-muted); font-size:0.85rem;">Žádné úlohy pro předmět ${course}. ${isAdmin ? 'Můžete přidat novou úlohu formulářem výše.' : ''}</div>`;
      return;
    }

    container.innerHTML = tasks.map(t => {
      const hasInstructions = !!(t.instructions_text && t.instructions_text.trim());
      const charCount = hasInstructions ? t.instructions_text.trim().length : 0;
      return `
      <div style="display:flex; align-items:center; justify-content:space-between; background:var(--bg); border:1px solid var(--border); padding:8px 12px; border-radius:4px; margin-bottom:6px;">
        <div style="flex:1; min-width:0; margin-right:12px;">
          <div style="font-weight:700; color:var(--text-main); font-size:0.88rem;">Úloha ${t.number}: ${this.escape(t.name)}</div>
          <div style="font-size:0.75rem; color:var(--text-muted); display:flex; align-items:center; gap:8px; margin-top:2px;">
            <span>Předmět: <strong style="color:var(--primary);">${t.course_code || course}</strong></span>
            <span>Semestr: <strong>${t.semester_type}</strong></span>
            ${hasInstructions ? `<span style="color:var(--accent-green); font-weight:600;">✓ Má zadání (${charCount} znaků)</span>` : '<span style="color:var(--text-muted); font-style:italic;">Zadání pro AI nezadáno</span>'}
          </div>
        </div>
        <div style="display:flex; gap:6px; flex-shrink:0;">
          <button class="btn btn-secondary btn-sm" onclick="App.openInstructionsModal(${t.id})" title="${isAdmin ? 'Zobrazit / upravit zadání' : 'Zobrazit zadání a pokyny'}">📝 Pokyny k úloze</button>
          ${isAdmin ? `
            <button class="btn btn-secondary btn-sm" onclick="App.editTask(${t.id}, '${this.escape(t.name)}')">Přejmenovat</button>
            <button class="btn btn-danger btn-sm" onclick="App.deleteTask(${t.id})">✕</button>
          ` : ''}
        </div>
      </div>
    `;
    }).join('');
  },

  async handleAddTask(e) {
    e.preventDefault();
    const course = this.taskCourseFilter || 'FPRA1';
    const semType = (course === 'FPRA1') ? 'ZS' : 'LS';
    const num = parseInt(document.getElementById('task-num').value);
    const name = document.getElementById('task-name').value.trim();
    if (!name || isNaN(num)) return;

    const resp = await fetch('/api/measurements', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        code: num < 10 ? `0${num}` : `${num}`,
        number: num,
        name: name,
        semester_type: semType,
        course_code: course
      })
    });
    if (resp.ok) {
      this.showToast(`Úloha přidána do ${course}!`);
      document.getElementById('task-name').value = '';
      this.loadSettingsTasks(course);
      this.loadInitialMetadata();
    } else {
      const err = await resp.json();
      await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při přidávání úlohy." });
    }
  },

  async editTask(id, currentName) {
    const newName = await AppModal.prompt({
      title: "Přejmenovat úlohu",
      message: "Upravte název laboratorní úlohy:",
      defaultValue: currentName,
      confirmText: "Uložit"
    });
    if (newName && newName.trim()) {
      const resp = await fetch(`/api/measurements/${id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: newName.trim() })
      });
      if (resp.ok) {
        this.showToast("Úloha byla upravena.");
        this.loadSettingsTasks(this.taskCourseFilter || 'FPRA1');
        this.loadInitialMetadata();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při úpravě úlohy." });
      }
    }
  },

  async deleteTask(id) {
    const ok = await AppModal.confirm({
      title: "Smazat úlohu",
      message: "Opravdu chcete smazat tuto úlohu?",
      confirmText: "Smazat",
      danger: true
    });
    if (!ok) return;
    const resp = await fetch(`/api/measurements/${id}`, { method: 'DELETE' });
    if (resp.ok) {
      this.showToast("Úloha byla smazána.");
      this.loadSettingsTasks(this.taskCourseFilter || 'FPRA1');
      this.loadInitialMetadata();
    } else {
      const err = await resp.json();
      await AppModal.alert({ title: "Chyba při mazání", message: err.detail || "Chyba při mazání." });
    }
  },

  async openInstructionsModal(measId) {
    const modal = document.getElementById('instructions-modal');
    const idInput = document.getElementById('instructions-meas-id');
    const titleEl = document.getElementById('instructions-modal-title');
    const textInput = document.getElementById('instructions-text-input');
    if (!modal) return;

    const isAdmin = (this.currentUser && this.currentUser.role === 'admin');
    if (textInput) textInput.readOnly = !isAdmin;

    const modalForm = modal.querySelector('form');
    const submitBtn = modalForm ? modalForm.querySelector('button[type="submit"]') : null;
    if (submitBtn) submitBtn.style.display = isAdmin ? '' : 'none';

    const uploadArea = document.getElementById('instructions-file-input')?.closest('div');
    if (uploadArea) uploadArea.style.display = isAdmin ? '' : 'none';

    idInput.value = measId;
    textInput.value = 'Načítám pokyny...';
    modal.classList.add('active');

    try {
      const resp = await fetch('/api/measurements');
      if (resp.ok) {
        const list = await resp.json();
        this.measurements = list;
        const found = list.find(m => m.id === measId);
        if (found) {
          if (titleEl) titleEl.textContent = `Pokyny k úloze ${found.number}: ${found.name}`;
          textInput.value = found.instructions_text || '';
        }
      }
    } catch(e) {
      textInput.value = '';
    }
  },

  closeInstructionsModal() {
    const modal = document.getElementById('instructions-modal');
    if (modal) modal.classList.remove('active');
  },

  async handleSaveInstructions(e) {
    e.preventDefault();
    const measId = parseInt(document.getElementById('instructions-meas-id').value);
    const instructionsText = document.getElementById('instructions-text-input').value;

    try {
      const resp = await fetch(`/api/measurements/${measId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ instructions_text: instructionsText })
      });
      if (resp.ok) {
        this.showToast("Pokyny k úloze byly úspěšně uloženy pro AI asistenta!");
        this.closeInstructionsModal();
        const semType = document.getElementById('task-sem-type')?.value || 'ZS';
        this.loadSettingsTasks(semType);
        await this.loadInitialMetadata();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při ukládání pokynů." });
      }
    } catch(err) {
      await AppModal.alert({ title: "Chyba při ukládání", message: err.message });
    }
  },

  async handleUploadInstructionsFile(event) {
    const file = event.target.files && event.target.files[0];
    if (!file) return;
    const measId = parseInt(document.getElementById('instructions-meas-id').value);
    if (!measId) {
      await AppModal.alert({ title: "Chyba", message: "Není vybrána žádná úloha." });
      return;
    }
    const formData = new FormData();
    formData.append('file', file);
    try {
      this.showToast("Načítám návod a Gemini AI vytváří hodnotící manuál...");
      const textInput = document.getElementById('instructions-text-input');
      if (textInput) textInput.value = "⏳ Zpracovávám soubor a generuji strukturovaný hodnotící manuál pomocí Gemini...";
      const resp = await fetch(`/api/measurements/${measId}/upload-instructions`, {
        method: 'POST',
        body: formData
      });
      if (resp.ok) {
        const data = await resp.json();
        if (textInput) {
          textInput.value = data.instructions_text || '';
        }
        if (data.rubric_generated) {
          this.showToast(`Hodnotící manuál vygenerován pomocí AI (${data.chars_extracted} znaků zdrojového textu)!`);
        } else {
          this.showToast(`Text návodu byl úspěšně načten (${data.chars_extracted} znaků)!`);
        }
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba zadání", message: err.detail || "Chyba při nahrávání zadání." });
      }
    } catch (e) {
      await AppModal.alert({ title: "Chyba souboru", message: "Chyba při nahrávání souboru: " + e.message });
    } finally {
      event.target.value = '';
    }
  },

  async generateRubricFromInstructions() {
    const measId = parseInt(document.getElementById('instructions-meas-id').value);
    const textInput = document.getElementById('instructions-text-input');
    const currentText = textInput ? textInput.value.trim() : '';

    if (!measId) {
      await AppModal.alert({ title: "Chyba", message: "Není vybrána žádná úloha." });
      return;
    }
    if (!currentText) {
      await AppModal.alert({ title: "Chybí text", message: "Nejprve nahrajte soubor zadání nebo vložte text pokynů do textového pole." });
      return;
    }

    const btn1 = document.getElementById('btn-generate-rubric');
    const btn2 = document.getElementById('btn-generate-rubric-top');
    const origHtml1 = btn1 ? btn1.innerHTML : '';
    const origHtml2 = btn2 ? btn2.innerHTML : '';
    if (btn1) { btn1.disabled = true; btn1.innerHTML = "⏳ Generuji..."; }
    if (btn2) { btn2.disabled = true; btn2.innerHTML = "⏳ Generuji..."; }

    try {
      this.showToast("Gemini syntetizuje text do strukturovaného hodnotícího manuálu...");
      const resp = await fetch(`/api/measurements/${measId}/generate-rubric`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ instructions_text: currentText })
      });
      if (resp.ok) {
        const data = await resp.json();
        if (textInput && data.instructions_text) {
          textInput.value = data.instructions_text;
        }
        this.showToast("Hodnotící manuál byl úspěšně vygenerován!");
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba generování", message: err.detail || "Chyba při generování manuálu." });
      }
    } catch (e) {
      await AppModal.alert({ title: "Chyba komunikace s AI", message: "Chyba při komunikaci s AI: " + e.message });
    } finally {
      if (btn1) { btn1.disabled = false; btn1.innerHTML = origHtml1; }
      if (btn2) { btn2.disabled = false; btn2.innerHTML = origHtml2; }
    }
  },

  // Settings: Presets Management
  async loadSettingsPresets() {
    const dedList = document.getElementById('settings-deductions-list');
    const commList = document.getElementById('settings-comments-list');

    const [dResp, cResp] = await Promise.all([
      fetch('/api/presets?type=deduction'),
      fetch('/api/presets?type=comment')
    ]);

    if (dedList && dResp.ok) {
      const deductions = await dResp.json();
      dedList.innerHTML = deductions.map(d => `
        <div style="display:flex; align-items:center; justify-content:space-between; background:var(--bg); border:1px solid var(--border); padding:6px 10px; border-radius:6px; margin-bottom:5px; font-size:0.83rem;">
          <div>
            <span style="font-weight:700; color:var(--accent-red);">-${d.pts}b [${d.category}]:</span>
            <span>${this.escape(d.text)}</span>
          </div>
          <button type="button" class="btn btn-danger btn-sm" onclick="App.deletePresetItem(${d.id})" title="Smazat tuto předvolbu">✕</button>
        </div>
      `).join('');
    }

    if (commList && cResp.ok) {
      const comments = await cResp.json();
      commList.innerHTML = comments.map(c => `
        <div style="display:flex; align-items:center; justify-content:space-between; background:var(--bg); border:1px solid var(--border); padding:6px 10px; border-radius:6px; margin-bottom:5px; font-size:0.83rem;">
          <div>${this.escape(c.text)}</div>
          <button type="button" class="btn btn-danger btn-sm" onclick="App.deletePresetItem(${c.id})" title="Smazat tuto předvolbu">✕</button>
        </div>
      `).join('');
    }
  },

  async handleAddDeductionPreset(e) {
    e.preventDefault();
    const cat = document.getElementById('preset-ded-cat').value;
    const pts = parseFloat(document.getElementById('preset-ded-pts').value);
    const text = document.getElementById('preset-ded-text').value.trim();
    if (!text) return;

    await fetch('/api/presets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ type: 'deduction', category: cat, pts, text })
    });
    this.showToast("Předvolba srážky přidána!");
    document.getElementById('preset-ded-text').value = '';
    this.loadSettingsPresets();
    this.loadPresets();
  },

  async handleAddCommentPreset(e) {
    e.preventDefault();
    const text = document.getElementById('preset-comm-text').value.trim();
    if (!text) return;

    await fetch('/api/presets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ type: 'comment', category: 'obecne', pts: 0.0, text })
    });
    this.showToast("Rychlý komentář přidán!");
    document.getElementById('preset-comm-text').value = '';
    this.loadSettingsPresets();
    this.loadPresets();
  },

  async deletePresetItem(id) {
    const ok = await AppModal.confirm({
      title: "Smazat předvolbu",
      message: "Opravdu si přejete smazat tuto předvolbu?",
      confirmText: "Smazat",
      danger: true
    });
    if (!ok) return;

    try {
      const resp = await fetch(`/api/presets/${id}`, { method: 'DELETE' });
      if (resp.ok) {
        this.showToast("Předvolba byla smazána.");
        this.loadSettingsPresets();
        this.loadPresets();
      } else {
        const err = await resp.json().catch(() => ({}));
        await AppModal.alert({
          title: "Nelze smazat předvolbu",
          message: err.detail || "Chyba při mazání předvolby ze serveru."
        });
      }
    } catch (e) {
      await AppModal.alert({
        title: "Chyba spojení",
        message: "Nelze se spojit se serverem: " + e.message
      });
    }
  },

  // Settings: Users Management (Admin only)
  async loadSettingsUsers() {
    const list = document.getElementById('settings-users-list');
    if (!list) return;

    const resp = await fetch('/api/users');
    const users = await resp.json();

    list.innerHTML = users.map(u => `
      <div style="display:flex; align-items:center; justify-content:space-between; background:var(--bg); border:1px solid var(--border); padding:8px 12px; border-radius:6px; margin-bottom:6px;">
        <div>
          <strong>${this.escape(u.full_name)}</strong>
          <span style="font-size:0.75rem; color:var(--text-muted); margin-left:6px;">(@${u.username})</span>
          <span class="status-badge ${u.role === 'admin' ? 'status-graded' : 'status-new'}" style="margin-left:6px;">
            ${u.role === 'admin' ? 'Správce aplikace' : 'Asistent'}
          </span>
          <span class="status-badge ${u.is_active ? 'status-graded' : 'status-revision'}" style="margin-left:4px; font-size:0.68rem;">
            ${u.is_active ? 'Aktivní' : 'Deaktivován'}
          </span>
        </div>
        <div style="display:flex; gap:6px; align-items:center;">
          <button class="btn btn-secondary btn-sm" style="font-size:0.75rem; padding:2px 8px;" onclick="App.editUserModal(${u.id}, '${this.escape(u.full_name || '')}', '${u.role}')" title="Upravit jméno či roli">✎ Upravit</button>
          <button class="btn btn-secondary btn-sm" style="font-size:0.75rem; padding:2px 8px;" onclick="App.adminResetPasswordPrompt(${u.id}, '${this.escape(u.full_name || u.username)}')">🔑 Reset hesla</button>
          ${u.id !== this.currentUser.id ? `
            <button class="btn btn-secondary btn-sm" style="font-size:0.75rem; padding:2px 8px;" onclick="App.toggleUserActive(${u.id}, ${!u.is_active})" title="${u.is_active ? 'Deaktivovat účet' : 'Aktivovat účet'}">
              ${u.is_active ? 'Deaktivovat' : 'Aktivovat'}
            </button>
            <button class="btn btn-danger btn-sm" style="font-size:0.75rem; padding:2px 8px;" onclick="App.deleteUserItem(${u.id})">Smazat</button>
          ` : '<span style="font-size:0.75rem; color:var(--text-muted); padding:0 4px;">(Vy)</span>'}
        </div>
      </div>
    `).join('');
  },

  async toggleUserActive(userId, newActive) {
    try {
      const resp = await fetch(`/api/users/${userId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_active: newActive })
      });
      if (resp.ok) {
        this.showToast(newActive ? "Účet byl aktivován." : "Účet byl deaktivován.");
        this.loadSettingsUsers();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při změně stavu účtu." });
      }
    } catch (e) {
      await AppModal.alert({ title: "Chyba komunikace", message: "Chyba při komunikaci: " + e.message });
    }
  },

  async editUserModal(userId, currentName, currentRole) {
    const res = await AppModal.showForm({
      title: "Upravit uživatele / asistenta",
      fields: [
        { id: "full_name", label: "Celé jméno vyučujícího / asistenta:", type: "text", value: currentName, required: true },
        { id: "role", label: "Oprávnění / role v systému:", type: "select", value: currentRole, options: [
          { value: "assistant", label: "Asistent (oprava přidělených protokolů)" },
          { value: "admin", label: "Správce aplikace (plný přístup, správa uživatelů a úloh)" }
        ]}
      ],
      confirmText: "Uložit změny"
    });
    if (!res || !res.full_name || !res.full_name.trim()) return;

    try {
      const resp = await fetch(`/api/users/${userId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ full_name: res.full_name.trim(), role: res.role })
      });
      if (resp.ok) {
        this.showToast("Údaje uživatele byly upraveny.");
        this.loadSettingsUsers();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při úpravě uživatele." });
      }
    } catch (e) {
      await AppModal.alert({ title: "Chyba komunikace", message: e.message });
    }
  },

  async handleCreateUser(e) {
    e.preventDefault();
    const username = document.getElementById('create-user-login').value.trim();
    const fullName = document.getElementById('create-user-name').value.trim();
    const password = document.getElementById('create-user-pw').value;
    const role = document.getElementById('create-user-role').value;

    const resp = await fetch('/api/users', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, full_name: fullName, password, role })
    });
    if (resp.ok) {
      this.showToast(`Uživatel ${fullName} vytvořen!`);
      document.getElementById('create-user-login').value = '';
      document.getElementById('create-user-name').value = '';
      document.getElementById('create-user-pw').value = '';
      this.loadSettingsUsers();
    } else {
      const err = await resp.json();
      await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při vytváření uživatele." });
    }
  },

  async deleteUserItem(id) {
    const ok = await AppModal.confirm({
      title: "Smazat uživatele",
      message: "Opravdu smazat tohoto uživatele? Tato akce je nevratná.",
      confirmText: "Smazat",
      danger: true
    });
    if (!ok) return;
    try {
      const resp = await fetch(`/api/users/${id}`, { method: 'DELETE' });
      if (resp.ok) {
        this.showToast("Uživatel byl smazán.");
        this.loadSettingsUsers();
      } else {
        let err;
        try { err = await resp.json(); } catch(e) { err = { detail: resp.statusText }; }
        await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při mazání uživatele." });
      }
    } catch(e) {
      await AppModal.alert({ title: "Chyba", message: e.message });
    }
  },

  async adminResetPasswordPrompt(userId, userName) {
    const newPw = await AppModal.prompt({
      title: "Resetovat heslo uživatele",
      message: `Zadejte nové přístupové heslo pro uživatele ${userName} (min. 3 znaky):`,
      placeholder: "Nové heslo...",
      inputType: "password",
      confirmText: "Nastavit heslo"
    });
    if (newPw === null) return;
    if (newPw.trim().length < 3) {
      await AppModal.alert({ title: "Neplatné heslo", message: "Nové heslo musí mít alespoň 3 znaky." });
      return;
    }
    try {
      const resp = await fetch(`/api/users/${userId}/reset-password`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ new_password: newPw.trim() })
      });
      if (resp.ok) {
        const data = await resp.json();
        this.showToast(data.message || "Heslo bylo úspěšně změněno!");
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při změně hesla." });
      }
    } catch (e) {
      await AppModal.alert({ title: "Chyba", message: e.message });
    }
  },

  async handleUpdateProfileName(e) {
    if (e && e.preventDefault) e.preventDefault();
    const input = document.getElementById('profile-fullname-input');
    if (!input || !input.value.trim()) {
      await AppModal.alert({ title: "Neplatné jméno", message: "Zadejte platné jméno." });
      return;
    }
    const newName = input.value.trim();
    try {
      const resp = await fetch('/api/auth/profile', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ full_name: newName })
      });
      if (resp.ok) {
        if (this.currentUser) this.currentUser.full_name = newName;
        localStorage.setItem('evaluator_display_name', newName);
        this.renderUserBadges();
        this.showToast("Vaše jméno pro komentáře bylo uloženo!");
        if (window.PDFStudio) window.PDFStudio.currentUser = this.currentUser;
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při ukládání jména." });
      }
    } catch (e) {
      await AppModal.alert({ title: "Chyba komunikace", message: "Chyba při komunikaci: " + e.message });
    }
  },

  togglePasswordVisibility(inputId, btn) {
    const input = document.getElementById(inputId);
    if (!input) return;
    if (input.type === 'password') {
      input.type = 'text';
      btn.textContent = '🙈';
      btn.title = 'Skrýt heslo';
    } else {
      input.type = 'password';
      btn.textContent = '👁';
      btn.title = 'Zobrazit heslo';
    }
  },

  async handleChangePassword(e) {
    e.preventDefault();
    const oldPassword = document.getElementById('pw-current').value;
    const newPassword = document.getElementById('pw-new').value;
    const confirmPassword = document.getElementById('pw-confirm').value;

    if (newPassword !== confirmPassword) {
      await AppModal.alert({ title: "Chyba hesla", message: "Nová hesla se neshodují." });
      return;
    }

    const resp = await fetch('/api/auth/change-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ old_password: oldPassword, new_password: newPassword })
    });
    if (resp.ok) {
      this.showToast("Heslo bylo úspěšně změněno!");
      document.getElementById('pw-current').value = '';
      document.getElementById('pw-new').value = '';
      document.getElementById('pw-confirm').value = '';
    } else {
      const err = await resp.json();
      await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při změně hesla." });
    }
  },

  // Termíny (Slots) deletion
  async deleteSlotItem(id) {
    const ok = await AppModal.confirm({
      title: "Smazat termín",
      message: "Opravdu smazat tento termín praktika?",
      confirmText: "Smazat",
      danger: true
    });
    if (!ok) return;
    const resp = await fetch(`/api/slots/${id}`, { method: 'DELETE' });
    if (resp.ok) {
      this.showToast("Termín byl smazán.");
      await this.loadSlotsForSemester(this.activeSemesterId);
      this.loadManagementTables();
    } else {
      const err = await resp.json();
      await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při mazání termínu." });
    }
  },

  async editSlotModal(id, currentCourse, currentDay, currentStart, currentEnd, currentName, currentRoom) {
    const res = await AppModal.showForm({
      title: "Upravit termín praktika",
      fields: [
        { id: "course_code", label: "Předmět praktika:", type: "select", value: currentCourse || "FPRA1", options: [
          { value: "FPRA1", label: "FPRA1 (Zimní semestr)" },
          { value: "FPRA2", label: "FPRA2 (Letní semestr)" },
          { value: "ZFM2", label: "ZFM2 (Letní semestr)" }
        ]},
        { id: "day_of_week", label: "Den v týdnu:", type: "select", value: currentDay || "Pondělí", options: [
          "Pondělí", "Úterý", "Středa", "Čtvrtek", "Pátek"
        ]},
        { id: "time_start", label: "Začátek (HH:MM):", type: "text", value: currentStart || "08:00" },
        { id: "time_end", label: "Konec (HH:MM):", type: "text", value: currentEnd || "11:00" },
        { id: "name", label: "Název skupiny / označení:", type: "text", value: currentName || "" },
        { id: "room", label: "Učebna / laborka:", type: "text", value: currentRoom || "" }
      ],
      confirmText: "Uložit termín"
    });
    if (!res) return;

    try {
      const resp = await fetch(`/api/slots/${id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          course_code: res.course_code,
          day_of_week: res.day_of_week,
          time_start: res.time_start,
          time_end: res.time_end,
          name: res.name || (res.room ? `Skupina (${res.room})` : `Skupina`),
          room: res.room
        })
      });
      if (resp.ok) {
        this.showToast("Termín byl upraven!");
        await this.loadSlotsForSemester(this.activeSemesterId);
        this.loadManagementTables();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při úpravě termínu." });
      }
    } catch(e) {
      await AppModal.alert({ title: "Chyba komunikace", message: e.message });
    }
  },

  async loadManagementTables() {
    const isAdmin = (this.currentUser && this.currentUser.role === 'admin');

    // Forms visibility
    const semForm = document.getElementById('new-sem-code')?.closest('form');
    if (semForm) semForm.style.display = isAdmin ? 'flex' : 'none';
    const slotForm = document.getElementById('new-slot-course')?.closest('form') || document.getElementById('new-slot-day')?.closest('form');
    if (slotForm) slotForm.style.display = isAdmin ? 'grid' : 'none';

    // Semesters
    const semTable = document.getElementById('manage-semesters-tbody');
    if (semTable) {
      const resp = await fetch('/api/semesters');
      const data = await resp.json();
      semTable.innerHTML = data.map(s => `
        <tr>
          <td><strong>${s.code}</strong></td>
          <td>${this.escape(s.name)}</td>
          <td>${s.is_active ? '<span class="status-badge status-graded">Aktivní</span>' : '<span class="status-badge status-new">Neaktivní</span>'}</td>
          <td style="text-align:right;">
            ${isAdmin ? `
              <div style="display:inline-flex; gap:4px;">
                ${!s.is_active ? `<button class="btn btn-secondary btn-sm" onclick="App.activateSemester(${s.id})" title="Nastavit jako aktivní semestr">Aktivovat</button>` : ''}
                <button class="btn btn-secondary btn-sm" onclick="App.editSemester(${s.id}, '${this.escape(s.code)}', '${this.escape(s.name)}')" title="Upravit semestr">✎ Upravit</button>
                <button class="btn btn-danger btn-sm" onclick="App.deleteSemester(${s.id}, '${this.escape(s.code)}')" title="Smazat semestr">✕</button>
              </div>
            ` : '<span style="font-size:0.75rem; color:var(--text-muted);">Jen pro čtení</span>'}
          </td>
        </tr>
      `).join('');
    }

    // Slots
    const slotTable = document.getElementById('manage-slots-tbody');
    if (slotTable) {
      const resp = await fetch(`/api/slots?semester_id=${this.activeSemesterId}`);
      const data = await resp.json();
      slotTable.innerHTML = data.map(sl => `
        <tr>
          <td><span class="status-badge" style="background:var(--primary-subtle); color:var(--primary); font-weight:700;">${sl.course_code || 'FPRA1'}</span></td>
          <td><strong>${sl.day_of_week}</strong></td>
          <td>${sl.time_start} – ${sl.time_end}</td>
          <td>${this.escape(sl.name)}</td>
          <td>${sl.room || '—'}</td>
          <td style="text-align:right;">
            ${isAdmin ? `
              <div style="display:inline-flex; gap:4px;">
                <button class="btn btn-secondary btn-sm" onclick="App.editSlotModal(${sl.id}, '${sl.course_code || 'FPRA1'}', '${sl.day_of_week}', '${sl.time_start}', '${sl.time_end}', '${this.escape(sl.name)}', '${this.escape(sl.room || '')}')" title="Upravit termín">✎ Upravit</button>
                <button class="btn btn-danger btn-sm" onclick="App.deleteSlotItem(${sl.id})" title="Smazat termín">✕</button>
              </div>
            ` : '<span style="font-size:0.75rem; color:var(--text-muted);">Jen pro čtení</span>'}
          </td>
        </tr>
      `).join('');
    }
  },

  async handleAddSemester(e) {
    e.preventDefault();
    const code = document.getElementById('new-sem-code').value.trim();
    const name = document.getElementById('new-sem-name').value.trim();
    if (!code || !name) return;

    const resp = await fetch('/api/semesters', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code, name, is_active: true })
    });
    if (resp.ok) {
      this.showToast(`Semestr ${code} vytvořen!`);
      document.getElementById('new-sem-code').value = '';
      document.getElementById('new-sem-name').value = '';
      await this.loadInitialMetadata();
      this.loadManagementTables();
    } else {
      const err = await resp.json();
      await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při vytváření semestru." });
    }
  },

  async editSemester(id, currentCode, currentName) {
    const res = await AppModal.showForm({
      title: "Upravit semestr",
      fields: [
        { id: "code", label: "Kód semestru (např. 2026ZS):", type: "text", value: currentCode, required: true },
        { id: "name", label: "Název semestru:", type: "text", value: currentName, required: true }
      ],
      confirmText: "Uložit semestr"
    });
    if (!res || !res.code || !res.name) return;

    try {
      const resp = await fetch(`/api/semesters/${id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: res.code.trim(), name: res.name.trim() })
      });
      if (resp.ok) {
        this.showToast("Semestr byl upraven!");
        await this.loadInitialMetadata();
        this.loadManagementTables();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při úpravě semestru." });
      }
    } catch (e) {
      await AppModal.alert({ title: "Chyba komunikace", message: e.message });
    }
  },

  async deleteSemester(id, code) {
    const ok = await AppModal.confirm({
      title: `Smazat semestr ${code}`,
      message: `Opravdu smazat semestr ${code}? Tato akce smaže i všechny přiřazené termíny týdne. Pokud semestr obsahuje protokoly studentů, nelze jej smazat.`,
      confirmText: "Smazat semestr",
      danger: true
    });
    if (!ok) return;
    try {
      const resp = await fetch(`/api/semesters/${id}`, { method: 'DELETE' });
      if (resp.ok) {
        this.showToast(`Semestr ${code} byl smazán.`);
        await this.loadInitialMetadata();
        this.loadManagementTables();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Nelze smazat semestr", message: err.detail || "Chyba při mazání semestru." });
      }
    } catch (e) {
      await AppModal.alert({ title: "Chyba komunikace", message: e.message });
    }
  },

  async activateSemester(semId) {
    await fetch(`/api/semesters/${semId}/activate`, { method: 'POST' });
    this.showToast("Aktivní semestr změněn.");
    await this.loadInitialMetadata();
    this.loadManagementTables();
  },

  async handleAddSlot(e) {
    e.preventDefault();
    const course = document.getElementById('new-slot-course')?.value || 'FPRA1';
    const day = document.getElementById('new-slot-day').value;
    const start = document.getElementById('new-slot-start').value;
    const end = document.getElementById('new-slot-end').value;
    const name = document.getElementById('new-slot-name').value.trim();
    const room = document.getElementById('new-slot-room').value.trim();

    const resp = await fetch('/api/slots', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        semester_id: this.activeSemesterId,
        course_code: course,
        day_of_week: day,
        time_start: start,
        time_end: end,
        name: name || (room ? `Skupina (${room})` : `Skupina`),
        room: room
      })
    });
    if (resp.ok) {
      this.showToast("Nový termín byl přidán!");
      document.getElementById('new-slot-name').value = '';
      await this.loadSlotsForSemester(this.activeSemesterId);
      this.loadManagementTables();
    } else {
      const err = await resp.json();
      await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při přidávání termínu." });
    }
  },

  // Protocol Metadata Editing Modal
  async openEditMetadataModal(protoId) {
    const p = (this.loadedProtocols || []).find(x => x.id === protoId);
    if (!p) return;

    document.getElementById('edit-meta-proto-id').value = p.id;
    document.getElementById('edit-meta-student').value = p.student_name;

    // Semesters
    const semSelect = document.getElementById('edit-meta-semester');
    semSelect.innerHTML = this.semesters.map(s => `
      <option value="${s.id}" ${s.id === p.semester_id ? 'selected' : ''}>${s.code} (${s.name})</option>
    `).join('');

    // Load slots for that semester and select current slot
    await this.populateEditMetaSlots(p.semester_id, p.slot_id);

    // Measurements
    const measSelect = document.getElementById('edit-meta-measurement');
    measSelect.innerHTML = this.measurements.map(m => `
      <option value="${m.id}" ${m.id === p.measurement_id ? 'selected' : ''}>Úloha ${m.number}: ${m.name}</option>
    `).join('');

    const modal = document.getElementById('edit-metadata-modal');
    if (modal) modal.classList.add('active');
  },

  async handleEditMetaSemesterChange(semId) {
    await this.populateEditMetaSlots(parseInt(semId));
  },

  async populateEditMetaSlots(semId, selectedSlotId = null) {
    const slotSelect = document.getElementById('edit-meta-slot');
    if (!slotSelect) return;
    try {
      const resp = await fetch(`/api/slots?semester_id=${semId}`);
      if (resp.ok) {
        const slots = await resp.json();
        slotSelect.innerHTML = slots.map(sl => {
          const roomSuffix = sl.room ? ` (${sl.room})` : '';
          const isSel = selectedSlotId && sl.id === selectedSlotId ? 'selected' : '';
          return `<option value="${sl.id}" ${isSel}>${sl.day_of_week} ${sl.time_start}–${sl.time_end}${roomSuffix}</option>`;
        }).join('');
      }
    } catch (e) {
      console.error("Error loading slots for edit metadata:", e);
    }
  },

  closeEditMetadataModal() {
    const modal = document.getElementById('edit-metadata-modal');
    if (modal) modal.classList.remove('active');
  },

  async handleSaveMetadata(e) {
    e.preventDefault();
    const protoId = parseInt(document.getElementById('edit-meta-proto-id').value);
    const studentName = document.getElementById('edit-meta-student').value.trim();
    const semesterId = parseInt(document.getElementById('edit-meta-semester').value);
    const slotId = parseInt(document.getElementById('edit-meta-slot').value);
    const measurementId = parseInt(document.getElementById('edit-meta-measurement').value);

    try {
      const resp = await fetch(`/api/protocols/${protoId}/metadata`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          student_name: studentName,
          semester_id: semesterId,
          slot_id: slotId,
          measurement_id: measurementId
        })
      });

      if (resp.ok) {
        this.showToast("Metadata protokolu byla úspěšně upravena!");
        this.closeEditMetadataModal();
        await this.loadProtocols();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba metadat", message: err.detail || "Chyba při ukládání metadat." });
      }
    } catch (err) {
      await AppModal.alert({ title: "Chyba spojení", message: "Chyba při ukládání metadat: " + err.message });
    }
  },

  // ==========================================
  // CONTINUOUS AUTO-SAVE SYSTEM
  // ==========================================
  isDirty: false,
  autosaveTimer: null,

  scheduleAutosave() {
    this.isDirty = true;
    this.updateAutosaveIndicator('dirty');
    clearTimeout(this.autosaveTimer);
    this.autosaveTimer = setTimeout(() => {
      this.triggerAutosave();
    }, 1500); // 1.5s debounce
  },

  async triggerAutosave() {
    if (!this.currentProtocol || !this.isDirty) return;
    this.updateAutosaveIndicator('saving');

    try {
      const engine = window.GradingEngine || (typeof GradingEngine !== 'undefined' ? GradingEngine : null);
      const payload = {
        annotations: (window.PDFStudio && PDFStudio.annotations) ? PDFStudio.annotations : null,
        evaluation: engine ? {
          vysledky_score: engine.getCategoryScore('vysledky'),
          diskuze_score: engine.getCategoryScore('diskuze'),
          format_score: engine.getCategoryScore('format'),
          chyby_score: engine.getCategoryScore('chyby'),
          total_points: engine.getTotalPoints(),
          grade: engine.getMark(engine.getTotalPoints()),
          manual_grade_override: engine.state.manualGradeOverride,
          deductions: engine.state.deductions,
          raw_output_1: engine.generateOutput1(),
          raw_output_2: engine.generateOutput2(),
          general_comment: engine.state.generalComment || ""
        } : null,
        ai_proposals: this.currentAIResult || { deductions: [], annotations: [] }
      };

      const resp = await fetch(`/api/protocols/${this.currentProtocol.id}/autosave`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (resp.ok) {
        this.isDirty = false;
        const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        this.updateAutosaveIndicator('saved', timeStr);
      } else {
        this.updateAutosaveIndicator('dirty');
      }
    } catch(e) {
      console.warn("Autosave failed:", e);
      this.updateAutosaveIndicator('dirty');
    }
  },

  updateAutosaveIndicator(state, timeStr) {
    const badge = document.getElementById('autosave-indicator');
    if (!badge) return;
    badge.className = `autosave-badge ${state}`;
    const txt = badge.querySelector('.autosave-text');
    if (!txt) return;

    if (state === 'saving') {
      txt.textContent = 'Ukládám...';
    } else if (state === 'dirty') {
      txt.textContent = 'Neuloženo';
    } else {
      txt.textContent = timeStr ? `Uloženo (${timeStr})` : 'Uloženo';
    }
  },

  // ==========================================
  // INLINE AI ASSISTANT SIDE PANEL & ACTIONS
  // ==========================================
  currentAIResult: null,

  setAIResult(data) {
    if (!data) {
      this.currentAIResult = null;
      if (window.PDFStudio) window.PDFStudio.setAIProposals([]);
      const btnText = document.getElementById('btn-ai-drawer-text');
      if (btnText) btnText.textContent = 'AI Asistent';
      const sumText = document.getElementById('ai-drawer-summary-text');
      if (sumText) sumText.textContent = 'Protokol zatím nebyl analyzován pomocí AI.';
      const dedCount = document.getElementById('ai-drawer-ded-count');
      if (dedCount) dedCount.textContent = '0';
      const dedList = document.getElementById('ai-drawer-deductions-list');
      if (dedList) dedList.innerHTML = `<div style="font-size:0.78rem; color:var(--text-muted); font-style:italic;">Žádné návrhy srážek.</div>`;
      const annCount = document.getElementById('ai-drawer-annot-count');
      if (annCount) annCount.textContent = '0';
      const annList = document.getElementById('ai-drawer-annotations-list');
      if (annList) annList.innerHTML = `<div style="font-size:0.78rem; color:var(--text-muted); font-style:italic;">Žádná označení v textu.</div>`;
      const tabProposalsCount = document.getElementById('ai-tab-proposals-count');
      if (tabProposalsCount) tabProposalsCount.textContent = '0';
      const fallbackCont = document.getElementById('ai-drawer-fallback-container');
      if (fallbackCont) { fallbackCont.innerHTML = ''; fallbackCont.style.display = 'none'; }
      const propBadge = document.getElementById('ai-proposals-model-badge');
      if (propBadge) {
        propBadge.textContent = '—';
        propBadge.title = 'Protokol zatím nebyl analyzován';
      }
      const thinkBadge = document.getElementById('ai-proposals-thinking-badge');
      if (thinkBadge) thinkBadge.style.display = 'none';
      const tierBadge = document.getElementById('ai-proposals-tier-badge');
      if (tierBadge) tierBadge.style.display = 'none';
      this.updateConfiguredAIBadge();
      return;
    }
    this.currentAIResult = data;
    if (this.currentProtocol) this.currentProtocol.ai_proposals = data;
    const protoId = this.currentProtocol?.id || 0;
    if (Array.isArray(data.deductions)) {
      data.deductions.forEach((d, i) => {
        if (!d.proposal_id) d.proposal_id = `ded_${protoId}_${i + 1}`;
      });
    }
    if (Array.isArray(data.annotations)) {
      data.annotations.forEach((a, i) => {
        if (!a.proposal_id) a.proposal_id = `annot_${protoId}_${i + 1}`;
      });
    }
    if (window.PDFStudio) {
      window.PDFStudio.setAIProposals(data.annotations || []);
    }

    const thinkBadge = document.getElementById('ai-proposals-thinking-badge');
    const tierBadge = document.getElementById('ai-proposals-tier-badge');
    const fallbackCont = document.getElementById('ai-drawer-fallback-container');

    if (thinkBadge) {
      if (data.thinking_level_used) {
        thinkBadge.textContent = data.thinking_level_used;
        thinkBadge.style.display = 'inline-block';
      } else {
        thinkBadge.style.display = 'none';
      }
    }
    if (tierBadge) {
      if (data.key_tier_used) {
        tierBadge.textContent = data.key_tier_used.toUpperCase();
        tierBadge.style.display = 'inline-block';
        tierBadge.style.background = data.key_tier_used === 'paid' ? 'rgba(245,158,11,0.18)' : 'rgba(16,185,129,0.18)';
        tierBadge.style.color = data.key_tier_used === 'paid' ? '#d97706' : 'var(--accent-green)';
      } else {
        tierBadge.style.display = 'none';
      }
    }
    if (fallbackCont) {
      if (data.fallback_note) {
        fallbackCont.innerHTML = `<div class="ai-fallback-alert" style="background:rgba(245,158,11,0.12); border:1px solid #f59e0b; color:#d97706; padding:6px 10px; border-radius:5px; font-size:0.75rem; margin-bottom:8px;">ℹ️ ${this.escape(data.fallback_note)}</div>`;
        fallbackCont.style.display = 'block';
      } else {
        fallbackCont.innerHTML = '';
        fallbackCont.style.display = 'none';
      }
    }

    const propBadge = document.getElementById('ai-proposals-model-badge');
    if (propBadge) {
      const usedDisplay = data.model_used ? this.formatModelDisplayName(data.model_used) : '—';
      propBadge.textContent = usedDisplay;
      propBadge.title = data.model_used ? `Model použitý pro tuto analýzu: ${data.model_used}` : 'Model neuveden';
    }
    this.updateConfiguredAIBadge();

    this.updateAIDrawerLists();
  },

  toggleAIRunMenu(e) {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    const menu = document.getElementById('ai-run-menu');
    if (!menu) return;
    const isShown = menu.style.display !== 'none';
    menu.style.display = isShown ? 'none' : 'block';
  },

  async runAIAnalysis(mode = 'merge') {
    const menu = document.getElementById('ai-run-menu');
    if (menu) menu.style.display = 'none';

    if (!this.currentProtocol) {
      await AppModal.alert({ title: "Upozornění", message: "Není otevřen žádný protokol k analýze." });
      return;
    }

    if (mode === 'replace') {
      const ok = await AppModal.confirm({
        title: "Kompletní přegenerování AI",
        message: "Opravdu chcete kompletně přegenerovat celou AI analýzu? Všechny dosavadní neschválené návrhy budou nahrazeny novými.",
        confirmText: "Nahradit vše",
        danger: true
      });
      if (!ok) return;
    }

    const protoId = this.currentProtocol.id;
    const btn = document.getElementById('btn-run-ai-action');
    if (btn) {
      btn.textContent = 'Analyzuji...';
      btn.disabled = true;
    }

    const sumText = document.getElementById('ai-drawer-summary-text');
    if (sumText) sumText.innerHTML = '<em>Spouštím AI analýzu na pozadí...</em> <span id="ai-timer-count" style="font-weight:600; color:var(--primary); font-family:\'JetBrains Mono\'; margin-left:6px;">(0s)</span>';

    const fallbackCont = document.getElementById('ai-drawer-fallback-container');
    if (fallbackCont) fallbackCont.style.display = 'none';

    try {
      const thinkingSelect = document.getElementById('ai-drawer-thinking-select');
      const thinkingLevel = thinkingSelect ? thinkingSelect.value : '';
      const modelSelect = document.getElementById('ai-drawer-model-select');
      const modelOverride = modelSelect ? modelSelect.value : '';
      let url = `/api/protocols/${protoId}/ai-analyze?mode=${mode}&background=true`;
      if (thinkingLevel) {
        url += `&thinking_level=${encodeURIComponent(thinkingLevel)}`;
      }
      if (modelOverride) {
        url += `&model=${encodeURIComponent(modelOverride)}`;
      }

      const resp = await fetch(url, { method: 'POST' });
      if (!resp.ok) {
        let errMessage = `Server vrátil HTTP ${resp.status}`;
        try {
          const errData = await resp.json();
          errMessage = errData.detail || errData.message || errMessage;
        } catch (_) {}
        if (this.currentProtocol && this.currentProtocol.id === protoId) {
          this.stopAIPolling(true);
          if (fallbackCont) {
            fallbackCont.innerHTML = `<div class="ai-fallback-alert" style="background:rgba(239,68,68,0.12); border:1px solid var(--accent-red); color:var(--accent-red); padding:8px 10px; border-radius:6px; font-size:0.8rem; margin-bottom:8px;">⚠️ ${this.escape(errMessage)}</div>`;
            fallbackCont.style.display = 'block';
          }
          await AppModal.alert({ title: "Chyba AI analýzy", message: errMessage });
        }
        return;
      }

      // If user already switched to another protocol while POST was in flight, do not touch the new protocol's UI
      if (!this.currentProtocol || this.currentProtocol.id !== protoId) {
        return;
      }

      this.currentProtocol.ai_status = 'analyzing';
      this.pollAIStatus(protoId, {
        mode,
        showAlertOnError: true,
        openDrawerOnReady: true
      });
    } catch (e) {
      if (this.currentProtocol && this.currentProtocol.id === protoId) {
        this.stopAIPolling(true);
        if (fallbackCont) {
          fallbackCont.innerHTML = `<div class="ai-fallback-alert" style="background:rgba(239,68,68,0.12); border:1px solid var(--accent-red); color:var(--accent-red); padding:8px 10px; border-radius:6px; font-size:0.8rem; margin-bottom:8px;">⚠️ Chyba při komunikaci s AI službou: ${this.escape(e.message)}</div>`;
          fallbackCont.style.display = 'block';
        }
        await AppModal.alert({ title: "Chyba komunikace", message: "Chyba při komunikaci s AI službou: " + e.message });
      }
    }
  },

  formatModelDisplayName(rawName) {
    let display = String(rawName || '').trim();
    if (display.startsWith('Google Gemini (')) {
      display = display.replace('Google Gemini (', '').replace(/\)$/, '');
    } else if (display.startsWith('OpenAI-Compatible (')) {
      display = display.replace('OpenAI-Compatible (', '').replace(/\)$/, '');
    }
    return display || 'gemini-4-hydrogen';
  },

  getConfiguredAIModelName() {
    if (this.aiSettings) {
      if (this.aiSettings.ai_provider === 'openai_compatible') {
        return this.aiSettings.openai_model || 'llama-3.3-70b-versatile';
      }
      return this.aiSettings.model_name || 'gemini-4-hydrogen';
    }
    const select = document.getElementById('ai-model-select');
    if (select && select.value) {
      if (select.value === 'custom') {
        return document.getElementById('ai-custom-model-input')?.value || 'gemini-4-hydrogen';
      }
      return select.value;
    }
    return 'gemini-4-hydrogen';
  },

  getActiveAIModelName() {
    return this.getConfiguredAIModelName();
  },

  updateConfiguredAIBadge() {
    const globalModel = this.formatModelDisplayName(this.getConfiguredAIModelName());
    const globalThinking = (this.aiSettings && this.aiSettings.gemini_thinking_level) || 'LOW';
    const keyMode = (this.aiSettings && this.aiSettings.gemini_key_mode) || '';

    const overrideModel = document.getElementById('ai-drawer-model-select')?.value || '';
    const overrideThinking = document.getElementById('ai-drawer-thinking-select')?.value || '';

    const effectiveModel = overrideModel ? this.formatModelDisplayName(overrideModel) : globalModel;
    const effectiveThinking = overrideThinking || globalThinking;
    const isOverridden = !!(overrideModel || overrideThinking);

    const keyModeShort = keyMode === 'paid_only' ? 'PAID' : (keyMode === 'free_only' ? 'FREE' : (keyMode === 'free_then_paid' ? 'FREE→PAID' : ''));
    const paidOnlyModels = ['gemini-4-neon', 'gemini-4-carbon', 'gemini-helium'];
    const effectiveTierHint = paidOnlyModels.some(pm => effectiveModel.toLowerCase().includes(pm)) ? 'PAID' : keyModeShort;

    const drawerBadge = document.getElementById('ai-drawer-model-badge');
    if (drawerBadge) {
      const prefix = isOverridden ? 'Přepsáno' : 'Nastaveno';
      const parts = [effectiveModel, effectiveThinking];
      if (effectiveTierHint) parts.push(effectiveTierHint);
      drawerBadge.textContent = `${prefix}: ${parts.join(' · ')}`;
      drawerBadge.style.color = isOverridden ? 'var(--primary)' : 'var(--text-muted)';
      drawerBadge.title = isOverridden
        ? `Pro další analýzu tohoto protokolu bude použito: ${parts.join(' · ')} (globální nastavení: ${globalModel} · ${globalThinking})`
        : `Aktuální globální nastavení pro další spuštění: ${parts.join(' · ')}`;
    }

    const chatSelModel = document.getElementById('ai-chat-model-select')?.value || '';
    const chatBadge = document.getElementById('ai-chat-model-badge');
    if (chatBadge) {
      const chatDisplay = chatSelModel ? this.formatModelDisplayName(chatSelModel) : globalModel;
      chatBadge.textContent = chatDisplay;
      chatBadge.title = chatSelModel ? `Vybraný model pro chat: ${chatDisplay}` : `Výchozí model z nastavení: ${chatDisplay}`;
    }
  },

  updateAllAIModelBadges(modelName) {
    // Keep backward compatibility: update configured drawer/chat badges without overwriting historical proposal model
    if (modelName) {
      const display = this.formatModelDisplayName(modelName);
      const propBadge = document.getElementById('ai-proposals-model-badge');
      if (propBadge && this.currentAIResult && this.currentAIResult.model_used) {
        propBadge.textContent = this.formatModelDisplayName(this.currentAIResult.model_used);
      }
      const chatBadge = document.getElementById('ai-chat-model-badge');
      if (chatBadge && !document.getElementById('ai-chat-model-select')?.value) {
        chatBadge.textContent = display;
      }
    }
    this.updateConfiguredAIBadge();
  },

  toggleAIDrawer() {
    const drawer = document.getElementById('studio-ai-drawer');
    if (!drawer) return;
    const isHidden = (drawer.style.display === 'none' || !drawer.style.display);
    drawer.style.display = isHidden ? 'flex' : 'none';
    if (isHidden) {
      this.updateAllAIModelBadges();
      this.updateAIDockSideButton();
      this.updateAIDrawerLists();
      this.ensureOppositePanels('ai');
    }
  },

  focusAIProposalFromCanvas(proposalId) {
    const drawer = document.getElementById('studio-ai-drawer');
    if (drawer && (drawer.style.display === 'none' || !drawer.style.display)) {
      this.toggleAIDrawer();
    } else {
      this.ensureOppositePanels('ai');
    }
    document.querySelectorAll('.ai-proposal-item').forEach(el => el.classList.remove('ai-item-active'));
    const sideCard = document.querySelector(`.ai-proposal-item[data-proposal-id="${proposalId}"]`);
    if (sideCard) {
      sideCard.classList.add('ai-item-active');
      sideCard.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  },

  focusAIProposal(proposalId) {
    if (!window.PDFStudio || !window.PDFStudio.container) return;
    const prop = (window.PDFStudio.aiProposals || []).find((p, i) => (p.proposal_id === proposalId || `ai_prop_${i}` === proposalId || `annot_${i}` === proposalId))
      || (this.currentAIResult?.annotations || []).find((p, i) => (p.proposal_id === proposalId || `ai_prop_${i}` === proposalId || `annot_${i}` === proposalId));
    if (!prop) return;

    // Highlight active card in side drawer
    document.querySelectorAll('.ai-proposal-item').forEach(el => el.classList.remove('ai-item-active'));
    const sideCard = document.querySelector(`.ai-proposal-item[data-proposal-id="${proposalId}"]`);
    if (sideCard) sideCard.classList.add('ai-item-active');

    const pageNum = parseInt(prop.page, 10) || 1;
    const pageWrap = window.PDFStudio.container.querySelector(`.pdf-page-container[data-page-number="${pageNum}"]`);
    if (!pageWrap) return;

    const container = window.PDFStudio.container;
    const targetEl = pageWrap.querySelector(`.ai-canvas-proposal[data-proposal-id="${proposalId}"]`)
      || (prop.proposal_id ? pageWrap.querySelector(`.ai-canvas-proposal[data-proposal-id="${prop.proposal_id}"]`) : null);
    if (targetEl) {
      document.querySelectorAll('.ai-canvas-proposal').forEach(el => el.classList.remove('ai-proposal-focused'));
      targetEl.classList.add('ai-proposal-focused');
      setTimeout(() => targetEl.classList.remove('ai-proposal-focused'), 3500);

      const targetRect = targetEl.getBoundingClientRect();
      const contRect = container.getBoundingClientRect();
      const offset = (targetRect.top - contRect.top) + container.scrollTop - (container.clientHeight / 2) + (targetRect.height / 2);
      container.scrollTo({ top: Math.max(0, offset), behavior: 'smooth' });

      if (window.PDFStudio && window.PDFStudio.showTooltip) {
        window.PDFStudio.showTooltip("✨ Návrh AI asistenta", prop.comment, targetRect.left + (targetRect.width / 2), targetRect.top);
        setTimeout(() => { if (window.PDFStudio) window.PDFStudio.hideTooltip(); }, 3500);
      }
    } else {
      const normRect = window.PDFStudio.normalizeRect(prop.rect);
      const topOffset = pageWrap.offsetTop + (normRect ? normRect[1] * window.PDFStudio.scale : 0) - (container.clientHeight / 2);
      container.scrollTo({ top: Math.max(0, topOffset), behavior: 'smooth' });
    }
  },

  focusAIDeduction(proposalId) {
    if (!this.currentAIResult || !Array.isArray(this.currentAIResult.deductions)) return;
    const ded = this.currentAIResult.deductions.find((d, i) => (d.proposal_id === proposalId || `ded_${i}` === proposalId));
    if (!ded) return;

    // Highlight active card in side drawer
    document.querySelectorAll('.ai-proposal-item').forEach(el => el.classList.remove('ai-item-active'));
    const sideCard = document.querySelector(`.ai-proposal-item[data-proposal-id="${proposalId}"]`);
    if (sideCard) sideCard.classList.add('ai-item-active');

    const pageNum = parseInt(ded.page, 10) || 1;
    if (window.PDFStudio && window.PDFStudio.container) {
      const pageWrap = window.PDFStudio.container.querySelector(`.pdf-page-container[data-page-number="${pageNum}"]`);
      if (pageWrap) {
        const topOffset = pageWrap.offsetTop - 20;
        window.PDFStudio.container.scrollTo({ top: Math.max(0, topOffset), behavior: 'smooth' });
      }
    }
  },

  updateAIDrawerLists() {
    this.updateAllAIModelBadges();
    if (!this.currentAIResult) return;
    const data = this.currentAIResult;

    // Model badge & fallback info
    if (data.model_used) {
      this.updateAllAIModelBadges(data.model_used);
    }

    const fallbackCont = document.getElementById('ai-drawer-fallback-container');
    if (fallbackCont) {
      if (data.fallback_note) {
        fallbackCont.innerHTML = `
          <div class="ai-fallback-alert">
            ${this.escape(data.fallback_note)}
          </div>
        `;
        fallbackCont.style.display = 'block';
      } else {
        fallbackCont.innerHTML = '';
        fallbackCont.style.display = 'none';
      }
    }

    const sumText = document.getElementById('ai-drawer-summary-text');
    if (sumText) sumText.textContent = data.summary || 'Protokol byl zkontrolován.';

    // Deductions
    const dedCount = document.getElementById('ai-drawer-ded-count');
    if (dedCount) dedCount.textContent = (data.deductions || []).length;

    const dedList = document.getElementById('ai-drawer-deductions-list');
    if (dedList) {
      if (!data.deductions || data.deductions.length === 0) {
        dedList.innerHTML = `<div style="font-size:0.78rem; color:var(--text-muted); font-style:italic;">Žádné další návrhy srážek.</div>`;
      } else {
        dedList.innerHTML = data.deductions.map((d, idx) => {
          const pId = d.proposal_id || `ded_${idx}`;
          const pageNum = d.page ? parseInt(d.page, 10) : 1;
          const ptsVal = d.pts || d.points || 0.25;
          return `
          <div class="ai-proposal-item" data-proposal-id="${pId}" onclick="App.focusAIDeduction('${pId}')" title="Kliknutím přejdete na stranu ${pageNum} v protokolu">
            <div class="ai-proposal-meta">
              <span class="ai-proposal-pts">-${GradingEngine.formatPoints(ptsVal)} b</span>
              <span style="font-weight:700; text-transform:capitalize; color:var(--text-main); font-size:0.75rem;">${d.category}</span>
              <span class="badge" style="font-size:0.68rem; padding:1px 5px; margin-left:auto;">Strana ${pageNum}</span>
            </div>
            <div style="font-weight:500; color:var(--text-main); font-size:0.8rem;">${this.escape(d.reason)}</div>
            <div class="ai-proposal-actions">
              <button class="btn btn-secondary btn-sm" style="font-size:0.7rem; padding:2px 6px;" onclick="event.stopPropagation(); App.rejectAIDeduction('${pId}')">✕ Zahodit</button>
              <button class="btn btn-primary btn-sm" style="font-size:0.7rem; padding:2px 6px;" onclick="event.stopPropagation(); App.approveAIDeduction('${pId}')">✓ Přidat do bodování</button>
            </div>
          </div>
        `;
        }).join('');
      }
    }

    // Annotations
    const annotProposals = (window.PDFStudio && window.PDFStudio.aiProposals) || (data.annotations || []);
    const annCount = document.getElementById('ai-drawer-annot-count');
    if (annCount) annCount.textContent = annotProposals.length;

    const annList = document.getElementById('ai-drawer-annotations-list');
    if (annList) {
      if (annotProposals.length === 0) {
        annList.innerHTML = `<div style="font-size:0.78rem; color:var(--text-muted); font-style:italic;">Žádná další označení v textu.</div>`;
      } else {
        annList.innerHTML = annotProposals.map((a, idx) => {
          const pId = a.proposal_id || `ai_prop_${idx}`;
          return `
          <div class="ai-proposal-item" data-proposal-id="${pId}" onclick="App.focusAIProposal('${pId}')" title="Kliknutím přejdete na návrh v textu protokolu">
            <div class="ai-proposal-meta">
              <span class="badge" style="font-size:0.7rem; padding:1px 5px;">Strana ${a.page}</span>
              <span style="font-weight:600; color:var(--primary); font-size:0.72rem;">${a.type === 'strikeout' ? 'Přeškrtnutí' : 'Zvýraznění'}</span>
            </div>
            <div style="font-weight:600; color:var(--text-main); font-size:0.78rem;">${this.escape(a.comment)}</div>
            <div class="ai-proposal-actions">
              <button class="btn btn-secondary btn-sm" style="font-size:0.7rem; padding:2px 6px;" onclick="event.stopPropagation(); App.rejectAIAnnotation('${pId}')">✕ Zahodit</button>
              <button class="btn btn-primary btn-sm" style="font-size:0.7rem; padding:2px 6px;" onclick="event.stopPropagation(); App.approveAIAnnotation('${pId}')">✓ Aplikovat do PDF</button>
            </div>
          </div>
        `;
        }).join('');
      }
    }

    // Update button text with badge
    const totalCount = ((data.deductions || []).length) + annotProposals.length;
    const btnText2 = document.getElementById('btn-ai-drawer-text');
    if (btnText2) {
      btnText2.textContent = totalCount > 0 ? `AI Asistent (${totalCount})` : `AI Asistent`;
    }
    const tabProposalsCount = document.getElementById('ai-tab-proposals-count');
    if (tabProposalsCount) {
      tabProposalsCount.textContent = totalCount;
    }
  },

  async executeAIProposalAction(action, proposalId = null, extraData = null) {
    if (!this.currentProtocol) return;
    const protoId = this.currentProtocol.id;

    try {
      const resp = await fetch(`/api/protocols/${protoId}/ai-proposals/action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: action,
          proposal_id: proposalId,
          annotation_data: extraData
        })
      });

      if (!resp.ok) {
        let err;
        try { err = await resp.json(); } catch(e) { err = { detail: resp.statusText }; }
        throw new Error(err.detail || "Chyba při zpracování akce");
      }

      const result = await resp.json();

      // Immediate DB update synchronization:
      if (result.ai_proposals) {
        this.currentProtocol.ai_proposals = result.ai_proposals;
        this.currentAIResult = result.ai_proposals;
        if (window.PDFStudio) {
          window.PDFStudio.aiProposals = result.ai_proposals.annotations || [];
        }
      }

      if (action === 'approve_annotation') {
        if (result.created_annotation && window.PDFStudio) {
          window.PDFStudio.addAnnotation(result.created_annotation);
          window.PDFStudio.redrawPageAnnotations(result.created_annotation.page);
        }
        const canvasEl = document.querySelector(`.ai-canvas-proposal[data-proposal-id="${proposalId}"]`);
        if (canvasEl) canvasEl.remove();
        this.showToast("Návrh byl schválen a aplikován do PDF.");
      } else if (action === 'reject_annotation') {
        const canvasEl = document.querySelector(`.ai-canvas-proposal[data-proposal-id="${proposalId}"]`);
        if (canvasEl) canvasEl.remove();
        this.showToast("Návrh byl zahozen.");
      } else if (action === 'approve_deduction') {
        if (result.deduction && window.GradingEngine) {
          window.GradingEngine.addDeduction(result.deduction.category, result.deduction.pts, result.deduction.reason);
        }
        this.updateGradingDockScore();
        this.showToast("Srážka byla přidána do bodování.");
      } else if (action === 'reject_deduction') {
        this.showToast("Návrh srážky byl zahozen.");
      } else if (action === 'approve_all_annotations') {
        if (window.PDFStudio) {
          (result.created_annotations || []).forEach(ann => {
            window.PDFStudio.addAnnotation(ann);
          });
          for (let p = 1; p <= (window.PDFStudio.totalPages || 1); p++) {
            window.PDFStudio.redrawPageAnnotations(p);
          }
          window.PDFStudio.renderAIProposals();
        }
        this.showToast("Všechny anotace byly aplikovány do PDF.");
      } else if (action === 'approve_all_deductions') {
        if (window.GradingEngine && Array.isArray(result.deductions)) {
          result.deductions.forEach(d => {
            window.GradingEngine.addDeduction(d.category, d.pts, d.reason);
          });
        }
        this.updateGradingDockScore();
        this.showToast("Všechny navržené srážky byly přidány do bodování.");
      }

      this.updateAIDrawerLists();
      if (window.PDFStudio && window.PDFStudio.renderAIProposals) {
        window.PDFStudio.renderAIProposals();
      }
    } catch (e) {
      console.error("AI action failed:", e);
      await AppModal.alert({ title: "Chyba", message: e.message || "Nepodařilo se provést akci s AI návrhem." });
    }
  },

  approveAIDeduction(target) {
    const pId = typeof target === 'string' ? target : (target && target.proposal_id);
    if (pId) this.executeAIProposalAction('approve_deduction', pId);
  },

  rejectAIDeduction(target) {
    const pId = typeof target === 'string' ? target : (target && target.proposal_id);
    if (pId) this.executeAIProposalAction('reject_deduction', pId);
  },

  approveAIAnnotation(target) {
    const pId = typeof target === 'string' ? target : (target && target.proposal_id);
    if (pId) this.executeAIProposalAction('approve_annotation', pId);
  },

  rejectAIAnnotation(target) {
    const pId = typeof target === 'string' ? target : (target && target.proposal_id);
    if (pId) this.executeAIProposalAction('reject_annotation', pId);
  },

  approveAllAIDeductions() {
    this.executeAIProposalAction('approve_all_deductions');
  },

  approveAllAIAnnotations() {
    this.executeAIProposalAction('approve_all_annotations');
  },

  // AI Drawer Tab Switching (Proposals vs Chat)
  switchAITab(tabName) {
    this.updateAllAIModelBadges();
    const proposalsBtn = document.getElementById('ai-tab-btn-proposals');
    const chatBtn = document.getElementById('ai-tab-btn-chat');
    const proposalsView = document.getElementById('ai-drawer-proposals-view');
    const chatView = document.getElementById('ai-drawer-chat-view');

    if (tabName === 'chat') {
      if (proposalsBtn) proposalsBtn.classList.remove('active');
      if (chatBtn) chatBtn.classList.add('active');
      if (proposalsView) proposalsView.style.display = 'none';
      if (chatView) chatView.style.display = 'flex';
      const badgeDot = document.getElementById('ai-chat-badge-dot');
      if (badgeDot) badgeDot.style.display = 'none';
      this.restoreAIChatModelPreference();

      const container = document.getElementById('ai-chat-messages-container');
      if (container) container.scrollTop = container.scrollHeight;

      const input = document.getElementById('ai-chat-input');
      if (input) {
        setTimeout(() => {
          this.setupAIChatInputAutoGrow();
          input.focus();
        }, 80);
      }
    } else {
      if (proposalsBtn) proposalsBtn.classList.add('active');
      if (chatBtn) chatBtn.classList.remove('active');
      if (proposalsView) proposalsView.style.display = 'flex';
      if (chatView) chatView.style.display = 'none';
    }
  },

  saveAIChatModelPreference(val) {
    try {
      if (val) {
        localStorage.setItem('praktika_ai_chat_model', val);
      } else {
        localStorage.removeItem('praktika_ai_chat_model');
      }
    } catch (e) {}
    this.updateConfiguredAIBadge();
  },

  restoreAIChatModelPreference() {
    const sel = document.getElementById('ai-chat-model-select');
    if (!sel) return;
    try {
      const saved = localStorage.getItem('praktika_ai_chat_model') || '';
      if (Array.from(sel.options).some(o => o.value === saved)) {
        sel.value = saved;
      }
    } catch (e) {}
    this.updateConfiguredAIBadge();
  },

  async loadAIChatHistory(protoId) {
    const container = document.getElementById('ai-chat-messages-container');
    if (!container) return;
    try {
      const resp = await fetch(`/api/protocols/${protoId}/ai/chat`);
      if (!resp.ok) return;
      const history = await resp.json();
      this.renderAIChatMessages(history);
    } catch (e) {
      console.warn("Chyba při načítání historie AI chatu:", e);
    }
  },

  renderFormattedText(content) {
    if (!content) return '';
    try {
      let text = String(content);

      // Sanitize unescaped LaTeX control characters (e.g. from JSON decodes of older messages)
      text = text
        .replace(/\x0crac/g, '\\frac')
        .replace(/\x08ar/g, '\\bar')
        .replace(/\x08eta/g, '\\beta')
        .replace(/\x0c/g, '')
        .replace(/\x08/g, '')
        .replace(/\r(?=(?:ight|ho|angle|ef)\b)/g, '\\r')
        .replace(/\t(?=(?:ext|heta|au|imes|o\b|an|ilde|riangle))/g, '\\t');

      const mathTokens = [];

      // 1. Extract and stash display math: $$...$$ and \[...\]
      text = text.replace(/\$\$([\s\S]*?)\$\$/g, (m, math) => {
        const id = `%%MATH_DISP_${mathTokens.length}%%`;
        let html = '';
        if (typeof katex !== 'undefined') {
          try {
            html = katex.renderToString(math.trim(), { displayMode: true, throwOnError: false });
          } catch(e) { html = m; }
        } else { html = `<pre>${this.escape(m)}</pre>`; }
        mathTokens.push(html);
        return id;
      });

      text = text.replace(/\\\[([\s\S]*?)\\\]/g, (m, math) => {
        const id = `%%MATH_DISP_${mathTokens.length}%%`;
        let html = '';
        if (typeof katex !== 'undefined') {
          try {
            html = katex.renderToString(math.trim(), { displayMode: true, throwOnError: false });
          } catch(e) { html = m; }
        } else { html = `<pre>${this.escape(m)}</pre>`; }
        mathTokens.push(html);
        return id;
      });

      // 2. Extract and stash inline math: $...$ and \(...\)
      text = text.replace(/\$([^\$\n\r]+?)\$/g, (m, math) => {
        const id = `%%MATH_INL_${mathTokens.length}%%`;
        let html = '';
        if (typeof katex !== 'undefined') {
          try {
            html = katex.renderToString(math.trim(), { displayMode: false, throwOnError: false });
          } catch(e) { html = m; }
        } else { html = `<code>${this.escape(m)}</code>`; }
        mathTokens.push(html);
        return id;
      });

      text = text.replace(/\\\(([\s\S]*?)\\\)/g, (m, math) => {
        const id = `%%MATH_INL_${mathTokens.length}%%`;
        let html = '';
        if (typeof katex !== 'undefined') {
          try {
            html = katex.renderToString(math.trim(), { displayMode: false, throwOnError: false });
          } catch(e) { html = m; }
        } else { html = `<code>${this.escape(m)}</code>`; }
        mathTokens.push(html);
        return id;
      });

      // 3. Parse Markdown using marked
      let parsedHtml = '';
      if (typeof marked !== 'undefined') {
        parsedHtml = marked.parse(text, { breaks: true, gfm: true });
      } else {
        parsedHtml = `<p>${this.escape(text).replace(/\n/g, '<br>')}</p>`;
      }

      // 4. Restore KaTeX math HTML tokens
      mathTokens.forEach((html, idx) => {
        parsedHtml = parsedHtml.replace(new RegExp(`%%MATH_(?:DISP|INL)_${idx}%%`, 'g'), html);
      });

      return parsedHtml;
    } catch (e) {
      console.warn("Formatting failed, fallback to escaped text:", e);
      return `<p>${this.escape(content).replace(/\n/g, '<br>')}</p>`;
    }
  },

  renderAIChatMessages(messages) {
    const container = document.getElementById('ai-chat-messages-container');
    if (!container) return;
    if (!Array.isArray(messages) || messages.length === 0) {
      container.innerHTML = `
        <div style="text-align:center; padding:24px 12px; color:var(--text-muted); font-size:0.8rem;">
          <div style="font-size:1.8rem; margin-bottom:8px;">💬</div>
          <div style="font-weight:700; margin-bottom:4px; color:var(--text-main);">Chat s AI asistentem</div>
          <div>Můžete se zeptat na fyzikální teorii nebo zadat úkol k protokolu (např. <em>„Zkontroluj vzorce a jednotky v diskuzi“</em>). Nalezené chyby budou navrženy přímo v textu protokolu.</div>
        </div>
      `;
      return;
    }

    container.innerHTML = messages.map(msg => {
      const isUser = msg.role === 'user';
      const timeStr = msg.timestamp ? new Date(msg.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '';
      return `
        <div class="ai-chat-msg ${isUser ? 'user' : 'assistant'}">
          <div class="ai-chat-bubble">${this.renderFormattedText(msg.text || msg.content || '')}</div>
          ${timeStr ? `<div class="ai-chat-time">${timeStr}</div>` : ''}
        </div>
      `;
    }).join('');

    container.scrollTop = container.scrollHeight;
  },

  setupAIChatInputAutoGrow() {
    const input = document.getElementById('ai-chat-input');
    if (!input) return;
    const adjust = () => {
      input.style.height = 'auto';
      input.style.height = Math.min(380, Math.max(105, input.scrollHeight)) + 'px';
    };
    if (!input.dataset.autogrowInit) {
      input.dataset.autogrowInit = 'true';
      input.addEventListener('input', adjust);
    }
    adjust();
  },

  showAIChatGuideModal() {
    const modal = document.getElementById('ai-chat-guide-modal');
    if (modal) modal.style.display = 'flex';
  },

  closeAIChatGuideModal() {
    const modal = document.getElementById('ai-chat-guide-modal');
    if (modal) modal.style.display = 'none';
  },

  pasteSamplePrompt(text) {
    this.closeAIChatGuideModal();
    this.switchAITab('chat');
    const input = document.getElementById('ai-chat-input');
    if (input) {
      input.value = text;
      input.style.height = 'auto';
      input.style.height = Math.min(380, Math.max(105, input.scrollHeight)) + 'px';
      input.focus();
    }
  },

  async sendAIChatMessage() {
    if (!this.currentProtocol) return;
    const input = document.getElementById('ai-chat-input');
    const sendBtn = document.getElementById('ai-chat-send-btn');
    if (!input || !sendBtn) return;
    const text = input.value.trim();
    if (!text) return;

    input.value = '';
    input.style.height = '105px';
    input.disabled = true;
    sendBtn.disabled = true;

    // Append user message immediately
    const container = document.getElementById('ai-chat-messages-container');
    if (container) {
      if (container.querySelector('div[style*="text-align:center"]')) {
        container.innerHTML = '';
      }
      const now = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      const userMsgEl = document.createElement('div');
      userMsgEl.className = 'ai-chat-msg user';
      userMsgEl.innerHTML = `
        <div class="ai-chat-bubble">${this.renderFormattedText(text)}</div>
        <div class="ai-chat-time">${now}</div>
      `;
      container.appendChild(userMsgEl);

      // Typing indicator
      const typingEl = document.createElement('div');
      typingEl.id = 'ai-chat-typing';
      typingEl.className = 'ai-chat-msg assistant';
      typingEl.innerHTML = `
        <div class="ai-chat-bubble ai-chat-typing-indicator">
          <span>AI asistent analyzuje dotaz...</span>
        </div>
      `;
      container.appendChild(typingEl);
      container.scrollTop = container.scrollHeight;
    }

    try {
      const chatThinkingVal = document.getElementById('ai-chat-thinking-select')?.value || undefined;
      const chatModelVal = document.getElementById('ai-chat-model-select')?.value || undefined;
      const resp = await fetch(`/api/protocols/${this.currentProtocol.id}/ai/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, thinking_level: chatThinkingVal, model: chatModelVal })
      });

      const typingEl = document.getElementById('ai-chat-typing');
      if (typingEl) typingEl.remove();

      if (!resp.ok) {
        let errMsg = `Chyba serveru HTTP ${resp.status}`;
        const contentType = resp.headers.get('content-type') || '';
        if (contentType.includes('application/json')) {
          try {
            const err = await resp.json();
            errMsg = err.detail || err.message || JSON.stringify(err);
          } catch(e) {
            errMsg = `Chyba serveru HTTP ${resp.status}`;
          }
        } else {
          const rawHtml = await resp.text();
          if (resp.status === 504 || rawHtml.includes('Gateway Time-out') || rawHtml.includes('Gateway Timeout')) {
            errMsg = "Vypršel časový limit požadavku (HTTP 504 Gateway Timeout). AI model neodpověděl včas nebo je přetížen. Zkuste dotaz zopakovat.";
          } else if (resp.status === 503) {
            errMsg = "AI model je momentálně přetížen (HTTP 503). Zkuste to prosím za okamžik.";
          } else {
            const cleanErr = rawHtml.replace(/<[^>]*>?/gm, ' ').replace(/\s+/g, ' ').trim();
            errMsg = cleanErr.slice(0, 180) || `Chyba serveru HTTP ${resp.status} (${resp.statusText})`;
          }
        }
        throw new Error(errMsg);
      }

      const resData = await resp.json();
      const reply = resData.reply || "";
      const now = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

      if (resData.model_used || resData.model) {
        const chatBadge = document.getElementById('ai-chat-model-badge');
        if (chatBadge) {
          const usedChatModel = this.formatModelDisplayName(resData.model_used || resData.model);
          chatBadge.textContent = usedChatModel;
          chatBadge.title = `Model použitý pro poslední odpověď v chatu: ${resData.model_used || resData.model}`;
        }
      }

      const chatThinkBadge = document.getElementById('ai-chat-thinking-badge');
      if (chatThinkBadge) {
        if (resData.thinking_level_used) {
          chatThinkBadge.textContent = resData.thinking_level_used;
          chatThinkBadge.style.display = 'inline-block';
        } else {
          chatThinkBadge.style.display = 'none';
        }
      }
      const chatTierBadge = document.getElementById('ai-chat-tier-badge');
      if (chatTierBadge) {
        if (resData.key_tier_used) {
          chatTierBadge.textContent = resData.key_tier_used.toUpperCase();
          chatTierBadge.style.display = 'inline-block';
          chatTierBadge.style.background = resData.key_tier_used === 'paid' ? 'rgba(245,158,11,0.18)' : 'rgba(16,185,129,0.18)';
          chatTierBadge.style.color = resData.key_tier_used === 'paid' ? '#d97706' : 'var(--accent-green)';
        } else {
          chatTierBadge.style.display = 'none';
        }
      }

      if (container) {
        const assistantMsgEl = document.createElement('div');
        assistantMsgEl.className = 'ai-chat-msg assistant';
        const fallbackNotice = resData.fallback_note ? `<div style="font-size:0.68rem; color:#d97706; margin-top:4px;">ℹ️ ${this.escape(resData.fallback_note)}</div>` : '';
        assistantMsgEl.innerHTML = `
          <div class="ai-chat-bubble">${this.renderFormattedText(reply)}${fallbackNotice}</div>
          <div class="ai-chat-time">${now}</div>
        `;
        container.appendChild(assistantMsgEl);
        container.scrollTop = container.scrollHeight;
      }

      // If AI returned structured annotation suggestions, integrate them as new proposals!
      if (Array.isArray(resData.annotations) && resData.annotations.length > 0) {
        if (!this.currentAIResult) {
          this.currentAIResult = { annotations: [], deductions: [] };
        }
        if (!Array.isArray(this.currentAIResult.annotations)) {
          this.currentAIResult.annotations = [];
        }
        const protoId = this.currentProtocol?.id || 0;
        resData.annotations.forEach((a, i) => {
          if (!a.proposal_id) a.proposal_id = `chat_annot_${protoId}_${Date.now()}_${i + 1}`;
          this.currentAIResult.annotations.push(a);
        });

        if (this.currentProtocol) {
          this.currentProtocol.ai_proposals = this.currentAIResult;
        }
        if (window.PDFStudio) {
          window.PDFStudio.setAIProposals(this.currentAIResult.annotations);
          window.PDFStudio.renderAIProposals();
        }
        this.updateAIDrawerLists();
        this.showToast(`✨ AI asistent navrhl ${resData.annotations.length} označení do textu protokolu!`);
      }
    } catch (e) {
      const typingEl = document.getElementById('ai-chat-typing');
      if (typingEl) typingEl.remove();
      if (container) {
        const errEl = document.createElement('div');
        errEl.className = 'ai-chat-msg assistant';
        errEl.innerHTML = `
          <div class="ai-chat-bubble" style="border-color:var(--accent-red); color:var(--text-main); background:rgba(239,68,68,0.06); padding:10px 12px; font-size:0.83rem; line-height:1.45;">
            <div style="font-weight:700; color:var(--accent-red); margin-bottom:4px; display:flex; align-items:center; gap:6px;">
              <span>⚠️</span> <span>Chyba při komunikaci s AI:</span>
            </div>
            <div style="margin-bottom:6px; word-break:break-word;">
              ${this.escape(e.message)}
            </div>
            <div style="font-size:0.75rem; color:var(--text-muted); border-top:1px dashed var(--border); padding-top:4px; margin-top:6px;">
              💡 Kompletní diagnostika chyby je zaznamenána v <strong>Nastavení ➔ Systémové logy</strong> (kategorie AI).
            </div>
          </div>
        `;
        container.appendChild(errEl);
        container.scrollTop = container.scrollHeight;
      }
      this.showToast("Chyba AI chatu: " + e.message, "error");
    } finally {
      input.disabled = false;
      sendBtn.disabled = false;
      input.focus();
    }
  },

  sendQuickChatPrompt(promptText) {
    const input = document.getElementById('ai-chat-input');
    if (input) {
      input.value = promptText;
      input.style.height = 'auto';
      input.style.height = Math.min(220, Math.max(56, input.scrollHeight)) + 'px';
      this.sendAIChatMessage();
    }
  },

  handleAIChatKeydown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      this.sendAIChatMessage();
    }
  },

  async clearAIChatHistory() {
    if (!this.currentProtocol) return;
    const ok = await AppModal.confirm({
      title: "Smazat historii chatu",
      message: "Opravdu chcete vymazat celou historii konverzace s AI asistentem k tomuto protokolu?"
    });
    if (!ok) return;

    try {
      const resp = await fetch(`/api/protocols/${this.currentProtocol.id}/ai/chat`, {
        method: 'DELETE'
      });
      if (resp.ok) {
        this.renderAIChatMessages([]);
        this.showToast("Historie chatu byla smazána.");
      } else {
        const err = await resp.json();
        throw new Error(err.detail || "Chyba při mazání chatu");
      }
    } catch (e) {
      this.showToast("Chyba při mazání chatu: " + e.message, "error");
    }
  },

  // Settings: AI API Key and Settings
  handleAiProviderChange(provider) {
    const isGemini = provider === 'gemini';
    const geminiContainer = document.getElementById('ai-gemini-container');
    const openaiContainer = document.getElementById('ai-openai-container');
    const badge = document.getElementById('ai-active-provider-badge');
    const geminiLink = document.getElementById('link-ai-get-gemini-key');
    const groqLink = document.getElementById('link-ai-get-groq-key');

    if (geminiContainer) geminiContainer.style.display = isGemini ? 'block' : 'none';
    if (openaiContainer) openaiContainer.style.display = isGemini ? 'none' : 'block';
    if (badge) badge.textContent = isGemini ? 'Google Gemini API' : 'OpenAI / Groq API';
    if (geminiLink) geminiLink.style.display = isGemini ? 'inline-block' : 'none';
    if (groqLink) groqLink.style.display = isGemini ? 'none' : 'inline-block';
  },

  applyAiPreset(preset) {
    const urlInput = document.getElementById('ai-openai-base-url');
    const modelInput = document.getElementById('ai-openai-model-input');
    const keyInput = document.getElementById('ai-openai-key-input');
    if (!urlInput || !modelInput) return;

    if (preset === 'groq') {
      urlInput.value = 'https://api.groq.com/openai/v1';
      modelInput.value = 'llama-3.3-70b-versatile';
      if (keyInput && !keyInput.value) keyInput.placeholder = 'gsk_...';
      this.showToast("Předvolba: Groq (Llama 3.3 70B)");
    } else if (preset === 'openrouter') {
      urlInput.value = 'https://openrouter.ai/api/v1';
      modelInput.value = 'meta-llama/llama-3.3-70b-instruct:free';
      if (keyInput && !keyInput.value) keyInput.placeholder = 'sk-or-v1-...';
      this.showToast("Předvolba: OpenRouter (Llama 3.3 Free)");
    } else if (preset === 'cerebras') {
      urlInput.value = 'https://api.cerebras.ai/v1';
      modelInput.value = 'llama-3.3-70b';
      if (keyInput && !keyInput.value) keyInput.placeholder = 'csk-...';
      this.showToast("Předvolba: Cerebras (Llama 3.3 70B)");
    } else if (preset === 'deepseek') {
      urlInput.value = 'https://api.deepseek.com/v1';
      modelInput.value = 'deepseek-chat';
      if (keyInput && !keyInput.value) keyInput.placeholder = 'sk-...';
      this.showToast("Předvolba: DeepSeek API");
    } else if (preset === 'ollama') {
      urlInput.value = 'http://localhost:11434/v1';
      modelInput.value = 'llama3.3:latest';
      if (keyInput) keyInput.value = '';
      this.showToast("Předvolba: Lokální Ollama");
    }
  },

  toggleOpenAiKeyVisibility() {
    const inp = document.getElementById('ai-openai-key-input');
    if (inp) {
      inp.type = inp.type === 'password' ? 'text' : 'password';
    }
  },

  async loadAISettings() {
    try {
      const resp = await fetch('/api/settings/ai');
      if (resp.ok) {
        const data = await resp.json();
        const toggle = document.getElementById('ai-enabled-toggle');
        const keyInput = document.getElementById('ai-api-key-input');
        const keyStatus = document.getElementById('ai-key-status');
        const modelSelect = document.getElementById('ai-model-select');
        const customInput = document.getElementById('ai-custom-model-input');
        const autoAnalyzeToggle = document.getElementById('ai-auto-analyze-toggle');
        const langSelect = document.getElementById('ai-language-select');

        // Provider radio & sections
        const providerRadios = document.getElementsByName('ai-provider-radio');
        const activeProvider = data.ai_provider || 'gemini';
        if (providerRadios && providerRadios.length) {
          for (let r of providerRadios) {
            r.checked = (r.value === activeProvider);
          }
        }
        this.handleAiProviderChange(activeProvider);

        // OpenAI-compatible fields
        const openAiUrl = document.getElementById('ai-openai-base-url');
        const openAiKey = document.getElementById('ai-openai-key-input');
        const openAiModel = document.getElementById('ai-openai-model-input');
        const openAiKeyStatus = document.getElementById('ai-openai-key-status');

        if (openAiUrl) openAiUrl.value = data.openai_base_url || 'https://api.groq.com/openai/v1';
        if (openAiKey) openAiKey.value = data.openai_api_key || '';
        if (openAiModel) openAiModel.value = data.openai_model || 'llama-3.3-70b-versatile';
        if (openAiKeyStatus) {
          if (data.has_openai_key || (data.openai_api_key && data.openai_api_key.trim().length > 0)) {
            const keyStr = data.openai_api_key || '••••••••';
            openAiKeyStatus.innerHTML = `✓ Klíč je nastaven (${keyStr.substring(0, 6)}...${keyStr.slice(-4)})`;
            openAiKeyStatus.style.color = 'var(--accent-green)';
          } else {
            openAiKeyStatus.innerHTML = `⚠️ Klíč není zadán (při použití bezplatného Groq / OpenRouter vložte API klíč).`;
            openAiKeyStatus.style.color = 'var(--accent-red)';
          }
        }

        if (toggle) toggle.checked = !!data.ai_enabled;
        if (keyInput) keyInput.value = data.gemini_api_key || '';
        const paidKeyInput = document.getElementById('ai-api-key-paid-input');
        if (paidKeyInput) paidKeyInput.value = data.gemini_api_key_paid || '';

        const keyModeSelect = document.getElementById('ai-key-mode-select');
        if (keyModeSelect && data.gemini_key_mode) keyModeSelect.value = data.gemini_key_mode;

        const thinkingSelect = document.getElementById('ai-thinking-level-select');
        if (thinkingSelect && data.gemini_thinking_level) thinkingSelect.value = data.gemini_thinking_level;

        if (autoAnalyzeToggle) autoAnalyzeToggle.checked = (data.auto_analyze_on_upload !== false);
        if (langSelect && data.ai_language) langSelect.value = data.ai_language;

        this.aiSettings = data;
        const activeM = (data.ai_provider === 'openai_compatible')
          ? (data.openai_model || 'llama-3.3-70b-versatile')
          : (data.model_name || 'gemini-4-hydrogen');
        this.updateAllAIModelBadges(activeM);

        if (modelSelect) {
          const m = data.model_name || 'gemini-4-hydrogen';
          const validModels = ['gemini-4-neon', 'gemini-4-carbon', 'gemini-helium', 'gemini-4-hydrogen', 'gemini-3.8-flash', 'gemini-3.6-flash', 'gemini-3.5-flash-lite', 'gemini-3.1-flash-lite'];
          if (validModels.includes(m)) {
            modelSelect.value = m;
            if (customInput) customInput.style.display = 'none';
          } else {
            modelSelect.value = 'custom';
            if (customInput) {
              customInput.style.display = 'block';
              customInput.value = m;
            }
          }
        }

        if (keyStatus) {
          if (data.has_free_key || (data.gemini_api_key && data.gemini_api_key.trim().length > 0)) {
            const keyStr = data.masked_free_key || data.gemini_api_key || '••••••••';
            keyStatus.innerHTML = `✓ Free API klíč je nastaven (${keyStr})`;
            keyStatus.style.color = 'var(--accent-green)';
          } else {
            keyStatus.innerHTML = `⚠️ Bezplatný API klíč není zadán.`;
            keyStatus.style.color = 'var(--accent-red)';
          }
        }

        const paidKeyStatus = document.getElementById('ai-key-paid-status');
        if (paidKeyStatus) {
          if (data.has_paid_key || (data.gemini_api_key_paid && data.gemini_api_key_paid.trim().length > 0)) {
            const keyStr = data.masked_paid_key || data.gemini_api_key_paid || '••••••••';
            paidKeyStatus.innerHTML = `✓ Placený API klíč je nastaven (${keyStr})`;
            paidKeyStatus.style.color = 'var(--accent-green)';
          } else {
            paidKeyStatus.innerHTML = `ℹ️ Placený záložní klíč není zadán (volitelné – zabraňuje výpadkům při vyčerpání Free kvóty).`;
            paidKeyStatus.style.color = 'var(--text-muted)';
          }
        }

        this.checkAIKeyStatus();
      }
    } catch (e) {
      console.error("Error loading AI settings:", e);
    }
  },

  handleAIModelSelectChange(val) {
    const customInput = document.getElementById('ai-custom-model-input');
    if (customInput) {
      customInput.style.display = val === 'custom' ? 'block' : 'none';
      if (val === 'custom') customInput.focus();
    }
  },

  async handleSaveAISettings(e) {
    e.preventDefault();
    const enabled = document.getElementById('ai-enabled-toggle').checked;
    const providerRadios = document.getElementsByName('ai-provider-radio');
    let provider = 'gemini';
    if (providerRadios && providerRadios.length) {
      for (let r of providerRadios) {
        if (r.checked) { provider = r.value; break; }
      }
    }

    const apiKey = (document.getElementById('ai-api-key-input')?.value || '').trim();
    const apiKeyPaid = (document.getElementById('ai-api-key-paid-input')?.value || '').trim();
    const keyMode = document.getElementById('ai-key-mode-select')?.value || 'free_then_paid';
    const thinkingLevel = document.getElementById('ai-thinking-level-select')?.value || 'MEDIUM';

    const modelSelect = document.getElementById('ai-model-select').value;
    const customModel = document.getElementById('ai-custom-model-input').value.trim();
    const autoAnalyze = document.getElementById('ai-auto-analyze-toggle').checked;
    const langSelect = document.getElementById('ai-language-select');
    const aiLanguage = langSelect ? langSelect.value : 'cs';
    const modelName = (modelSelect === 'custom' && customModel) ? customModel : modelSelect;

    const openAiUrl = (document.getElementById('ai-openai-base-url')?.value || '').trim();
    const openAiKey = (document.getElementById('ai-openai-key-input')?.value || '').trim();
    const openAiModel = (document.getElementById('ai-openai-model-input')?.value || '').trim();

    try {
      const resp = await fetch('/api/settings/ai', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          gemini_api_key: apiKey,
          gemini_api_key_paid: apiKeyPaid,
          gemini_key_mode: keyMode,
          gemini_thinking_level: thinkingLevel,
          ai_enabled: enabled,
          model_name: modelName,
          auto_analyze_on_upload: autoAnalyze,
          ai_language: aiLanguage,
          ai_provider: provider,
          openai_base_url: openAiUrl,
          openai_api_key: openAiKey,
          openai_model: openAiModel
        })
      });
      if (resp.ok) {
        this.showToast("Nastavení AI asistenta uloženo!");
        await this.loadAISettings();
        await this.checkAIKeyStatus();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba", message: err.detail || "Chyba při ukládání nastavení AI." });
      }
    } catch(err) {
      await AppModal.alert({ title: "Chyba", message: "Chyba spojení: " + err.message });
    }
  },

  toggleApiKeyVisibility(targetId = 'ai-api-key-input') {
    const inp = document.getElementById(targetId);
    if (inp) {
      inp.type = inp.type === 'password' ? 'text' : 'password';
    }
  },

  // Settings: Changelog
  async loadChangelog() {
    const container = document.getElementById('about-changelog-container');
    if (!container) return;

    try {
      const resp = await fetch('/api/changelog');
      if (resp.ok) {
        const data = await resp.json();
        if (window.marked && typeof window.marked.parse === 'function') {
          container.innerHTML = window.marked.parse(data.content);
        } else {
          let html = data.content
            .replace(/^#### (.*$)/gim, '<h5 style="margin-top:10px; margin-bottom:4px; color:var(--text-main); font-weight:700;">$1</h5>')
            .replace(/^### (.*$)/gim, '<h4 style="margin-top:12px; margin-bottom:4px; color:var(--primary); font-weight:700;">$1</h4>')
            .replace(/^## (.*$)/gim, '<h3 style="margin-top:16px; margin-bottom:6px; color:var(--primary); font-weight:800; border-bottom:1px solid var(--border); padding-bottom:4px;">$1</h3>')
            .replace(/^# (.*$)/gim, '<h2 style="margin-bottom:8px; color:var(--text-main); font-weight:800;">$1</h2>')
            .replace(/^\* (.*$)/gim, '<li style="margin-left:16px;">$1</li>')
            .replace(/^- (.*$)/gim, '<li style="margin-left:16px;">$1</li>')
            .replace(/\*\*(.*?)\*\*/gim, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/gim, '<em>$1</em>')
            .replace(/`([^`]+)`/gim, (m, p1) => `<code style="background:var(--bg); border:1px solid var(--border); padding:1px 4px; border-radius:3px; font-family:'JetBrains Mono'; font-size:0.85em;">${p1.replace(/</g, '&lt;').replace(/>/g, '&gt;')}</code>`);
          container.innerHTML = html;
        }
      } else {
        container.innerHTML = `<span style="color:var(--text-muted);">Nelze načíst historii změn.</span>`;
      }
    } catch (e) {
      container.innerHTML = `<span style="color:var(--text-muted);">Chyba při načítání changelogu: ${e.message}</span>`;
    }
  },

  setupEventListeners() {
    window.addEventListener('keydown', (e) => {
      // Intercept Ctrl+F / Cmd+F in Studio view in capture phase before browser handles it
      if ((e.ctrlKey || e.metaKey) && (e.key === 'f' || e.key === 'F')) {
        if (this.currentView === 'studio') {
          e.preventDefault();
          e.stopPropagation();
          e.stopImmediatePropagation();
          if (window.PDFStudio) window.PDFStudio.openSearch();
          return;
        }
      }

      // ESC closes search bar, modal or floating comment box
      if (e.key === 'Escape') {
        const appModal = document.getElementById('app-modal-backdrop');
        if (appModal && appModal.style.display !== 'none') {
          window.AppModal.close(null);
          return;
        }
        if (window.PDFStudio && window.PDFStudio.isSearchOpen) {
          window.PDFStudio.closeSearch();
          return;
        }
        if (window.PDFStudio && window.PDFStudio.floatingBoxEl && window.PDFStudio.floatingBoxEl.style.display !== 'none') {
          window.PDFStudio.closeCommentBox(true);
          return;
        }
        const overlay = document.getElementById('home-drag-drop-overlay');
        if (overlay && overlay.style.display !== 'none') {
          overlay.style.display = 'none';
          return;
        }
        this.closeUploadModal();
        this.closeSettingsModal();
        this.closeEditMetadataModal();
        this.closeBulkEditModal();
        this.closeAIReviewModal();
        this.closeInstructionsModal();
        this.closeSwitchUserModal();
        const guideModal = document.getElementById('ai-chat-guide-modal');
        if (guideModal && guideModal.style.display !== 'none') guideModal.style.display = 'none';
        return;
      }

      // Check if user is typing in a text field or form input
      const activeEl = document.activeElement;
      const isInput = activeEl && (
        activeEl.tagName === 'INPUT' ||
        activeEl.tagName === 'TEXTAREA' ||
        activeEl.tagName === 'SELECT' ||
        activeEl.isContentEditable
      );
      const isTextarea = activeEl && activeEl.tagName === 'TEXTAREA';

      // ENTER confirms active modal dialog (unless in textarea without Ctrl/Cmd)
      if (e.key === 'Enter' && !e.shiftKey && (!isTextarea || e.ctrlKey || e.metaKey)) {
        // 1. Generic AppModal
        const appModal = document.getElementById('app-modal-backdrop');
        if (appModal && appModal.style.display !== 'none') {
          e.preventDefault();
          const okBtn = document.getElementById('app-modal-confirm-btn') || document.getElementById('app-modal-ok-btn');
          if (okBtn) okBtn.click();
          return;
        }

        // 2. Upload Modal
        const uploadModal = document.getElementById('upload-modal');
        if (uploadModal && uploadModal.classList.contains('active')) {
          e.preventDefault();
          this.handleProtocolUpload(e);
          return;
        }

        // 3. Edit Metadata Modal
        const editMetaModal = document.getElementById('edit-metadata-modal');
        if (editMetaModal && editMetaModal.classList.contains('active')) {
          e.preventDefault();
          this.handleSaveMetadata(e);
          return;
        }

        // 4. Bulk Edit Modal
        const bulkModal = document.getElementById('bulk-edit-modal');
        if (bulkModal && bulkModal.classList.contains('active')) {
          e.preventDefault();
          this.handleBulkSaveMetadata(e);
          return;
        }

        // 5. Switch User Modal
        const switchUserModal = document.getElementById('switch-user-modal');
        if (switchUserModal && switchUserModal.classList.contains('active')) {
          e.preventDefault();
          this.handleSwitchUser(e);
          return;
        }

        // 6. Login Modal
        const loginModal = document.getElementById('login-modal');
        if (loginModal && loginModal.classList.contains('active')) {
          e.preventDefault();
          this.handleLogin(e);
          return;
        }

        // 7. Instructions / Guide Modal
        const instrModal = document.getElementById('instructions-modal');
        if (instrModal && instrModal.classList.contains('active')) {
          e.preventDefault();
          this.closeInstructionsModal();
          return;
        }
        const guideModal = document.getElementById('ai-chat-guide-modal');
        if (guideModal && guideModal.style.display !== 'none') {
          e.preventDefault();
          guideModal.style.display = 'none';
          return;
        }
      }

      const hasModal = document.querySelector('.modal-backdrop.active');

      if (this.currentView === 'studio' && !hasModal) {
        // Ctrl+S / Cmd+S: Save Draft
        if ((e.ctrlKey || e.metaKey) && (e.key === 's' || e.key === 'S')) {
          e.preventDefault();
          this.saveCurrentEvaluation(false);
          return;
        }

        // Ctrl+Enter / Cmd+Enter: Save & Burn Finished PDF
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
          e.preventDefault();
          this.saveCurrentEvaluation(true);
          return;
        }

        // Alt+ArrowLeft / Alt+ArrowRight: Previous / Next student protocol
        if (e.altKey && e.key === 'ArrowLeft') {
          e.preventDefault();
          this.openPreviousProtocol();
          return;
        }
        if (e.altKey && e.key === 'ArrowRight') {
          e.preventDefault();
          this.openNextProtocol();
          return;
        }

        // Single-key shortcuts and Undo (only active when not typing in form controls)
        if (!isInput) {
          // Delete / Backspace: Delete currently selected annotation on canvas
          if (e.key === 'Delete' || e.key === 'Backspace') {
            if (window.PDFStudio && window.PDFStudio.activeSelectedAnnot) {
              e.preventDefault();
              window.PDFStudio.deleteSelectedAnnotation();
              return;
            }
          }

          // Ctrl+Z: Undo annotation
          if ((e.ctrlKey || e.metaKey) && (e.key === 'z' || e.key === 'Z')) {
            e.preventDefault();
            if (window.PDFStudio) window.PDFStudio.undo();
            return;
          }

          const k = e.key.toLowerCase();
          if (k === 'v') {
            if (window.PDFStudio) window.PDFStudio.setTool('pan');
          } else if (k === 'h') {
            if (window.PDFStudio) window.PDFStudio.setTool('highlight');
          } else if (k === 's') {
            if (window.PDFStudio) window.PDFStudio.setTool('strikeout');
          } else if (k === 't') {
            if (window.PDFStudio) window.PDFStudio.setTool('text');
          } else if (k === 'n') {
            if (window.PDFStudio) window.PDFStudio.setTool('note');
          } else if (k === 'p') {
            if (window.PDFStudio) window.PDFStudio.setTool('pen');
          } else if (k === 'r') {
            if (window.PDFStudio) window.PDFStudio.setTool('rect');
          } else if (k === 'a') {
            if (window.PDFStudio) window.PDFStudio.setTool('arrow');
          } else if (e.key === '+' || e.key === '=') {
            if (window.PDFStudio) window.PDFStudio.zoom(0.15);
          } else if (e.key === '-' || e.key === '_') {
            if (window.PDFStudio) window.PDFStudio.zoom(-0.15);
          } else if (e.key === '0') {
            if (window.PDFStudio) window.PDFStudio.resetZoom();
          }
        }
      }
    }, true);

    document.addEventListener('click', (e) => {
      const menu = document.getElementById('ai-run-menu');
      if (menu && menu.style.display !== 'none') {
        const toggleBtn = document.getElementById('btn-run-ai-menu') || document.getElementById('btn-ai-run-dropdown');
        if (!menu.contains(e.target) && e.target !== toggleBtn && !toggleBtn?.contains(e.target)) {
          menu.style.display = 'none';
        }
      }
      if (!e.target.closest('.action-dropdown')) {
        this.closeAllActionMenus();
      }
      if (!e.target.closest('#columns-dropdown-wrapper')) {
        const dd = document.getElementById('table-columns-dropdown');
        if (dd) dd.style.display = 'none';
      }
    });
  },

  setupClientErrorLogging() {
    let errorCount = 0;
    setInterval(() => { errorCount = 0; }, 60000);

    const report = (msg, src, line, col, stack) => {
      if (errorCount++ > 6) return;
      const strMsg = String(msg || '');
      if (strMsg.includes('ResizeObserver') || strMsg.includes('Extension') || strMsg.includes('favicon')) return;

      fetch('/api/system/client-log', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: strMsg,
          source: src || '',
          lineno: line || 0,
          colno: col || 0,
          stack: (stack || '').slice(0, 500)
        })
      }).catch(() => {});
    };

    window.addEventListener('error', (e) => {
      report(e.message, e.filename, e.lineno, e.colno, e.error?.stack);
    });

    window.addEventListener('unhandledrejection', (e) => {
      report(e.reason?.message || String(e.reason), '', 0, 0, e.reason?.stack);
    });
  },

  // ==========================================
  // STUDENT VIEW ANALYTICS & SESSIONS
  // ==========================================
  formatDuration(sec) {
    const s = Math.max(0, parseInt(sec || 0, 10));
    if (s < 60) return `${s}s`;
    const m = Math.floor(s / 60);
    const remS = s % 60;
    if (m < 60) {
      return remS > 0 ? `${m}m ${remS}s` : `${m}m`;
    }
    const h = Math.floor(m / 60);
    const remM = m % 60;
    return `${h}h ${remM}m`;
  },

  formatDateTime(isoStr) {
    if (!isoStr) return '—';
    const d = new Date(isoStr);
    if (isNaN(d.getTime())) return isoStr;
    const dayStr = d.toLocaleDateString('cs-CZ', { day: 'numeric', month: 'numeric', year: 'numeric' });
    const timeStr = d.toLocaleTimeString('cs-CZ', { hour: '2-digit', minute: '2-digit' });
    return `${dayStr} ${timeStr}`;
  },

  async openStudentViewsModal(protoId) {
    const id = protoId || (this.currentProtocol ? this.currentProtocol.id : null);
    if (!id) return;

    try {
      const resp = await fetch(`/api/protocols/${id}/views`);
      if (!resp.ok) throw new Error("Nelze načíst historii zobrazení.");
      const data = await resp.json();

      const nameEl = document.getElementById('sv-student-name');
      const metaEl = document.getElementById('sv-student-meta');
      const countEl = document.getElementById('sv-total-count');
      const timeEl = document.getElementById('sv-total-time');
      const firstEl = document.getElementById('sv-first-seen');
      const lastEl = document.getElementById('sv-last-seen');
      const listEl = document.getElementById('sv-sessions-list');

      if (nameEl) nameEl.textContent = data.student_name;
      if (metaEl) metaEl.textContent = `Protokol #${data.protocol_id}`;
      if (countEl) countEl.textContent = `${data.view_count}×`;
      if (timeEl) timeEl.textContent = this.formatDuration(data.total_seconds);

      const fmtDate = (dStr) => {
        if (!dStr) return '—';
        try {
          const d = new Date(dStr);
          return d.toLocaleDateString('cs-CZ', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
        } catch(e) { return dStr; }
      };

      if (firstEl) firstEl.textContent = fmtDate(data.first_viewed_at);
      if (lastEl) lastEl.textContent = fmtDate(data.last_viewed_at);

      if (listEl) {
        if (!data.sessions || data.sessions.length === 0) {
          listEl.innerHTML = `<div style="padding:24px; text-align:center; color:var(--text-muted); font-size:0.82rem;">Student si tento protokol zatím neotevřel.</div>`;
        } else {
          listEl.innerHTML = data.sessions.map((s, idx) => `
            <div style="display:flex; justify-content:space-between; align-items:center; padding:9px 12px; border-bottom:1px solid var(--border); font-size:0.8rem;">
              <div>
                <span style="font-weight:700; color:var(--text-main); margin-right:8px;">Relace #${data.sessions.length - idx}</span>
                <span style="color:var(--text-muted); font-size:0.75rem;">${fmtDate(s.started_at)}</span>
              </div>
              <div style="display:flex; align-items:center; gap:8px;">
                <span class="badge" style="background:var(--hover); font-size:0.72rem;">${this.escape(s.device_type || 'Desktop')}</span>
                <span style="font-weight:700; color:var(--primary); font-family:'JetBrains Mono',monospace;">${this.formatDuration(s.duration_seconds)}</span>
              </div>
            </div>
          `).join('');
        }
      }

      const modal = document.getElementById('modal-student-views');
      if (modal) modal.style.display = 'flex';
    } catch(e) {
      this.showToast("Chyba při načítání historie: " + e.message, "error");
    }
  },

  openCurrentStudentViewsModal() {
    if (this.currentProtocol) {
      this.openStudentViewsModal(this.currentProtocol.id);
    }
  },

  closeStudentViewsModal() {
    const modal = document.getElementById('modal-student-views');
    if (modal) modal.style.display = 'none';
  },

  // ==========================================
  // MOODLE INTEGRATION (ČVUT kurz 16880)
  // ==========================================
  moodleCourseStructure: null,

  async loadMoodleConfig() {
    try {
      const resp = await fetch('/api/moodle/config');
      if (!resp.ok) return;
      const data = await resp.json();
      const urlInput = document.getElementById('moodle-url-input');
      const cidInput = document.getElementById('moodle-course-id-input');
      const statusPill = document.getElementById('moodle-status-pill');
      const cookieStatus = document.getElementById('moodle-cookie-status');

      if (urlInput) urlInput.value = data.moodle_url || 'https://moodle-vyuka.cvut.cz';
      if (cidInput) cidInput.value = data.course_id || '16880';
      if (cookieStatus) {
        cookieStatus.textContent = data.has_cookie ? `Nastavena (${data.masked_cookie})` : 'Nenastavena';
        cookieStatus.style.color = data.has_cookie ? 'var(--accent-green)' : 'var(--text-muted)';
      }
      if (statusPill) {
        if (data.has_cookie) {
          statusPill.className = 'moodle-status-pill connected';
          statusPill.textContent = '🟢 Cookie nastavena';
        } else {
          statusPill.className = 'moodle-status-pill disconnected';
          statusPill.textContent = '⚪ Nepřipojeno';
        }
      }
    } catch(e) {
      console.warn("Could not load Moodle config:", e);
    }
  },

  async handleSaveMoodleConfig(e) {
    if (e) e.preventDefault();
    const url = document.getElementById('moodle-url-input')?.value.trim();
    const cid = document.getElementById('moodle-course-id-input')?.value.trim();
    const cookie = document.getElementById('moodle-cookie-input')?.value.trim();

    try {
      const resp = await fetch('/api/moodle/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          moodle_url: url,
          course_id: cid,
          moodle_session: cookie
        })
      });
      if (resp.ok) {
        this.showToast("Konfigurace Moodle byla uložena!");
        const cInput = document.getElementById('moodle-cookie-input');
        if (cInput) cInput.value = '';
        await this.loadMoodleConfig();
      } else {
        const err = await resp.json();
        await AppModal.alert({ title: "Chyba", message: err.detail || "Nelze uložit konfiguraci." });
      }
    } catch(err) {
      await AppModal.alert({ title: "Chyba", message: err.message });
    }
  },

  async testMoodleConnection() {
    const btn = document.getElementById('btn-test-moodle-conn');
    const origText = btn ? btn.textContent : '⚡ Otestovat spojení';
    if (btn) { btn.disabled = true; btn.textContent = 'Ověřuji...'; }

    try {
      const resp = await fetch('/api/moodle/test-connection', { method: 'POST' });
      const data = await resp.json();
      const statusPill = document.getElementById('moodle-status-pill');

      if (resp.ok) {
        if (statusPill) {
          statusPill.className = 'moodle-status-pill connected';
          statusPill.textContent = `🟢 Připojeno: ${data.course_title || 'Kurz ověřen'}`;
        }
        await AppModal.alert({
          title: "Spojení s Moodle je v pořádku!",
          message: `Spojení s kurzem '${data.course_title || '16880'}' na moodle-vyuka.cvut.cz je plně funkční a relace je aktivní.`
        });
      } else {
        if (statusPill) {
          statusPill.className = 'moodle-status-pill disconnected';
          statusPill.textContent = '🔴 Neplatná relace';
        }
        await AppModal.alert({
          title: "Chyba spojení s Moodle",
          message: data.detail || "Spojení se nezdařilo. Zkontrolujte platnost cookie MoodleSession."
        });
      }
    } catch(err) {
      await AppModal.alert({ title: "Chyba komunikace", message: err.message });
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = origText; }
    }
  },

  toggleMoodleCookieVisibility() {
    const inp = document.getElementById('moodle-cookie-input');
    if (inp) {
      inp.type = inp.type === 'password' ? 'text' : 'password';
    }
  },

  showMoodleLoginInstructions() {
    AppModal.alert({
      title: "Jak získat cookie MoodleSession",
      isHtml: true,
      message: `
        1. V běžném prohlížeči (Chrome, Firefox, Edge) se přihlaste na <a href="https://moodle-vyuka.cvut.cz" target="_blank" style="color:var(--primary); font-weight:700;">moodle-vyuka.cvut.cz</a>.<br><br>
        2. Stiskněte klávesu <strong>F12</strong> (Vývojářské nástroje).<br><br>
        3. Přejděte na záložku <strong>Aplikace</strong> (Application) nebo <strong>Úložiště</strong> (Storage) ➔ vlevo rozklikněte <strong>Cookies</strong> ➔ <code>https://moodle-vyuka.cvut.cz</code>.<br><br>
        4. Najděte řádek s názvem <strong>MoodleSession</strong>, zkopírujte jeho hodnotu a vložte ji sem.<br><br>
        Nebo v terminálu na serveru spusťte: <code>./venv/bin/python scripts/moodle_login.py</code>
      `
    });
  },

  // ==========================================
  // Interactive Moodle Login & Keep-Alive
  // ==========================================
  moodleLoginPollTimer: null,
  moodleLoginResumeModal: false,

  resetMoodleLoginForm() {
    const iconEl = document.getElementById('moodle-login-modal-icon');
    const titleEl = document.getElementById('moodle-login-modal-title');
    const descEl = document.getElementById('moodle-login-modal-desc');
    const formBox = document.getElementById('moodle-login-form-container');
    const progressBox = document.getElementById('moodle-login-progress-container');
    const twoFaNumBox = document.getElementById('moodle-login-2fa-number-container');
    const twoFaPushBox = document.getElementById('moodle-login-2fa-push-container');
    const twoFaCodeBox = document.getElementById('moodle-login-2fa-code-container');
    const details = document.getElementById('moodle-login-modal-details');
    const footerActions = document.getElementById('moodle-login-footer-actions');
    const btnCancel = document.getElementById('btn-cancel-moodle-login');
    const btnRetry = document.getElementById('btn-retry-moodle-login');
    const btnClose = document.getElementById('btn-close-moodle-login');

    if (iconEl) iconEl.textContent = '🔐';
    if (titleEl) titleEl.textContent = 'Přihlášení do ČVUT Moodle';
    if (descEl) descEl.textContent = 'Zadejte své ČVUT přihlašovací údaje pro bezpečné získání relace MoodleSession.';

    if (formBox) formBox.style.display = 'block';
    if (progressBox) progressBox.style.display = 'none';
    if (twoFaNumBox) twoFaNumBox.style.display = 'none';
    if (twoFaPushBox) twoFaPushBox.style.display = 'none';
    if (twoFaCodeBox) twoFaCodeBox.style.display = 'none';
    if (details) { details.style.display = 'none'; details.textContent = ''; }
    if (footerActions) footerActions.style.display = 'none';

    if (btnCancel) btnCancel.style.display = 'inline-block';
    if (btnRetry) btnRetry.style.display = 'none';
    if (btnClose) btnClose.style.display = 'none';

    const pwdInput = document.getElementById('moodle-login-password');
    if (pwdInput) {
      pwdInput.value = '';
      pwdInput.type = 'password';
    }
    const pwdBtn = document.getElementById('btn-toggle-moodle-pwd');
    if (pwdBtn) pwdBtn.textContent = '👁️';

    const userInput = document.getElementById('moodle-login-username');
    if (userInput && !userInput.value.trim() && this.currentUser && this.currentUser.username) {
      userInput.value = this.currentUser.username;
    }
  },

  toggleMoodlePasswordVisibility() {
    const pwdInput = document.getElementById('moodle-login-password');
    const pwdBtn = document.getElementById('btn-toggle-moodle-pwd');
    if (!pwdInput) return;
    if (pwdInput.type === 'password') {
      pwdInput.type = 'text';
      if (pwdBtn) pwdBtn.textContent = '🙈';
    } else {
      pwdInput.type = 'password';
      if (pwdBtn) pwdBtn.textContent = '👁️';
    }
  },

  startInteractiveMoodleLogin(resumeMoodleModal = false) {
    this.moodleLoginResumeModal = !!resumeMoodleModal;
    if (this.moodleLoginPollTimer) {
      clearInterval(this.moodleLoginPollTimer);
      this.moodleLoginPollTimer = null;
    }

    const modal = document.getElementById('modal-moodle-interactive-login');
    if (modal) modal.style.display = 'flex';

    this.resetMoodleLoginForm();

    const userInput = document.getElementById('moodle-login-username');
    const pwdInput = document.getElementById('moodle-login-password');
    if (userInput && userInput.value) {
      if (pwdInput) pwdInput.focus();
    } else if (userInput) {
      userInput.focus();
    }
  },

  async submitMoodleCredentials(event) {
    if (event) event.preventDefault();

    const userInput = document.getElementById('moodle-login-username');
    const pwdInput = document.getElementById('moodle-login-password');
    const urlInput = document.getElementById('moodle-url-input');
    const courseInput = document.getElementById('moodle-course-id-input');

    const username = userInput ? userInput.value.trim() : '';
    let password = pwdInput ? pwdInput.value : '';
    const moodle_url = urlInput ? urlInput.value.trim() : 'https://moodle-vyuka.cvut.cz';
    const course_id = courseInput ? courseInput.value.trim() : '16880';

    if (!username || !password) {
      this.showToast("Zadejte prosím uživatelské jméno i heslo.", "warning");
      return;
    }

    const formBox = document.getElementById('moodle-login-form-container');
    const progressBox = document.getElementById('moodle-login-progress-container');
    const footerActions = document.getElementById('moodle-login-footer-actions');
    const btnCancel = document.getElementById('btn-cancel-moodle-login');
    const btnRetry = document.getElementById('btn-retry-moodle-login');
    const btnClose = document.getElementById('btn-close-moodle-login');
    const iconEl = document.getElementById('moodle-login-modal-icon');
    const titleEl = document.getElementById('moodle-login-modal-title');
    const descEl = document.getElementById('moodle-login-modal-desc');
    const details = document.getElementById('moodle-login-modal-details');

    if (formBox) formBox.style.display = 'none';
    if (progressBox) progressBox.style.display = 'block';
    if (footerActions) footerActions.style.display = 'flex';
    if (btnCancel) { btnCancel.style.display = 'inline-block'; btnCancel.disabled = false; }
    if (btnRetry) btnRetry.style.display = 'none';
    if (btnClose) btnClose.style.display = 'none';
    if (details) { details.style.display = 'none'; details.textContent = ''; }

    if (iconEl) iconEl.textContent = '⏳';
    if (titleEl) titleEl.textContent = 'Probíhá přihlašování...';
    if (descEl) descEl.textContent = 'Odesílám přihlašovací údaje do ČVUT Microsoft SSO...';

    try {
      const resp = await fetch('/api/moodle/interactive-login/credentials', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: username,
          password: password,
          moodle_url: moodle_url,
          course_id: course_id
        })
      });
      password = ""; // Immediate client-side zeroing
      if (pwdInput) pwdInput.value = "";

      const data = await resp.json();
      if (!resp.ok) {
        throw new Error(data.detail || data.message || "Nepodařilo se spustit přihlášení.");
      }

      if (this.moodleLoginPollTimer) clearInterval(this.moodleLoginPollTimer);
      this.moodleLoginPollTimer = setInterval(() => this.pollInteractiveMoodleLogin(), 1000);
      this.pollInteractiveMoodleLogin();
    } catch (err) {
      password = "";
      if (pwdInput) pwdInput.value = "";
      if (iconEl) iconEl.textContent = '❌';
      if (titleEl) titleEl.textContent = 'Chyba přihlašování';
      if (descEl) descEl.textContent = err.message || "Chyba při komunikaci se serverem.";
      if (progressBox) progressBox.style.display = 'none';
      if (btnCancel) btnCancel.style.display = 'none';
      if (btnRetry) btnRetry.style.display = 'inline-block';
      if (btnClose) btnClose.style.display = 'inline-block';
    }
  },

  async submitMoodle2FACode(event) {
    if (event) event.preventDefault();
    const codeInput = document.getElementById('moodle-login-2fa-code-input');
    const code = codeInput ? codeInput.value.trim() : '';
    if (!code) return;

    const descEl = document.getElementById('moodle-login-modal-desc');
    if (descEl) descEl.textContent = 'Ověřuji zadaný kód v Microsoft Authenticatoru...';

    try {
      const resp = await fetch('/api/moodle/interactive-login/submit-2fa', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: code })
      });
      if (codeInput) codeInput.value = '';
      if (!resp.ok) {
        const data = await resp.json();
        this.showToast(data.detail || data.message || "Chyba při odeslání kódu", "error");
      }
    } catch (e) {
      this.showToast("Chyba při odesílání 2FA kódu: " + e.message, "error");
    }
  },

  async pollInteractiveMoodleLogin() {
    try {
      const resp = await fetch('/api/moodle/interactive-login/status');
      if (!resp.ok) return;
      const data = await resp.json();

      const titleEl = document.getElementById('moodle-login-modal-title');
      const iconEl = document.getElementById('moodle-login-modal-icon');
      const descEl = document.getElementById('moodle-login-modal-desc');
      const progressBox = document.getElementById('moodle-login-progress-container');
      const twoFaNumBox = document.getElementById('moodle-login-2fa-number-container');
      const twoFaNumBadge = document.getElementById('moodle-login-2fa-number-badge');
      const twoFaPushBox = document.getElementById('moodle-login-2fa-push-container');
      const twoFaCodeBox = document.getElementById('moodle-login-2fa-code-container');
      const details = document.getElementById('moodle-login-modal-details');
      const footerActions = document.getElementById('moodle-login-footer-actions');
      const btnCancel = document.getElementById('btn-cancel-moodle-login');
      const btnRetry = document.getElementById('btn-retry-moodle-login');
      const btnClose = document.getElementById('btn-close-moodle-login');

      if (footerActions) footerActions.style.display = 'flex';

      if (data.status === 'starting' || data.status === 'authenticating') {
        if (iconEl) iconEl.textContent = '⏳';
        if (titleEl) titleEl.textContent = 'Probíhá přihlašování...';
        if (descEl) descEl.textContent = data.message || 'Ověřuji přihlašovací údaje na ČVUT Microsoft SSO...';
        if (progressBox) progressBox.style.display = 'block';
        if (twoFaNumBox) twoFaNumBox.style.display = 'none';
        if (twoFaPushBox) twoFaPushBox.style.display = 'none';
        if (twoFaCodeBox) twoFaCodeBox.style.display = 'none';
        if (btnCancel) { btnCancel.style.display = 'inline-block'; btnCancel.disabled = false; }
        if (btnRetry) btnRetry.style.display = 'none';
        if (btnClose) btnClose.style.display = 'none';
      } else if (data.status === 'awaiting_2fa_number') {
        if (iconEl) iconEl.textContent = '📱';
        if (titleEl) titleEl.textContent = 'Dvoufázové ověření (2FA)';
        if (descEl) descEl.textContent = 'V aplikaci Microsoft Authenticator / Outlook na svém telefonu vyberte toto číslo:';
        if (progressBox) progressBox.style.display = 'none';
        if (twoFaNumBox) twoFaNumBox.style.display = 'block';
        if (twoFaNumBadge) twoFaNumBadge.textContent = data.two_factor_number || '--';
        if (twoFaPushBox) twoFaPushBox.style.display = 'none';
        if (twoFaCodeBox) twoFaCodeBox.style.display = 'none';
        if (btnCancel) { btnCancel.style.display = 'inline-block'; btnCancel.disabled = false; }
        if (btnRetry) btnRetry.style.display = 'none';
        if (btnClose) btnClose.style.display = 'none';
      } else if (data.status === 'awaiting_2fa_push') {
        if (iconEl) iconEl.textContent = '📱';
        if (titleEl) titleEl.textContent = 'Dvoufázové ověření (2FA)';
        if (descEl) descEl.innerHTML = 'Schvalte žádost o přihlášení v aplikaci <strong>Microsoft Authenticator / Outlook</strong> na svém telefonu.';
        if (progressBox) progressBox.style.display = 'none';
        if (twoFaNumBox) twoFaNumBox.style.display = 'none';
        if (twoFaPushBox) twoFaPushBox.style.display = 'block';
        if (twoFaCodeBox) twoFaCodeBox.style.display = 'none';
        if (btnCancel) { btnCancel.style.display = 'inline-block'; btnCancel.disabled = false; }
        if (btnRetry) btnRetry.style.display = 'none';
        if (btnClose) btnClose.style.display = 'none';
      } else if (data.status === 'awaiting_2fa_code') {
        if (iconEl) iconEl.textContent = '🔑';
        if (titleEl) titleEl.textContent = 'Zadání ověřovacího kódu (2FA)';
        if (descEl) descEl.textContent = data.message || 'Zadejte ověřovací kód z SMS nebo Authenticatoru:';
        if (progressBox) progressBox.style.display = 'none';
        if (twoFaNumBox) twoFaNumBox.style.display = 'none';
        if (twoFaPushBox) twoFaPushBox.style.display = 'none';
        if (twoFaCodeBox) {
          twoFaCodeBox.style.display = 'block';
          const codeIn = document.getElementById('moodle-login-2fa-code-input');
          if (codeIn && document.activeElement !== codeIn) codeIn.focus();
        }
        if (btnCancel) { btnCancel.style.display = 'inline-block'; btnCancel.disabled = false; }
        if (btnRetry) btnRetry.style.display = 'none';
        if (btnClose) btnClose.style.display = 'none';
      } else if (data.status === 'success') {
        if (this.moodleLoginPollTimer) {
          clearInterval(this.moodleLoginPollTimer);
          this.moodleLoginPollTimer = null;
        }
        if (iconEl) iconEl.textContent = '✅';
        if (titleEl) titleEl.textContent = 'Přihlášení úspěšné!';
        if (descEl) descEl.innerHTML = `<strong>Relace MoodleSession byla úspěšně získána a uložena!</strong><br><span style="font-size:0.8rem; color:var(--text-muted);">Klíč: ${this.escape(data.cookie_preview || '')}</span>`;
        if (progressBox) progressBox.style.display = 'none';
        if (twoFaNumBox) twoFaNumBox.style.display = 'none';
        if (twoFaPushBox) twoFaPushBox.style.display = 'none';
        if (twoFaCodeBox) twoFaCodeBox.style.display = 'none';
        if (details) details.style.display = 'none';
        if (btnCancel) btnCancel.style.display = 'none';
        if (btnRetry) btnRetry.style.display = 'none';
        if (btnClose) btnClose.style.display = 'inline-block';

        this.showToast("MoodleSession byla úspěšně získána a uložena!");
        await this.loadMoodleConfig();

        if (this.moodleLoginResumeModal) {
          setTimeout(async () => {
            this.closeInteractiveMoodleLoginModal();
            const banner = document.getElementById('moodle-session-alert-banner');
            if (banner) banner.style.display = 'none';
            await this.refreshMoodleStructure();
          }, 1200);
        }
      } else if (data.status === 'error') {
        if (this.moodleLoginPollTimer) {
          clearInterval(this.moodleLoginPollTimer);
          this.moodleLoginPollTimer = null;
        }
        if (iconEl) iconEl.textContent = '❌';
        if (titleEl) titleEl.textContent = 'Přihlášení se nezdařilo';
        if (descEl) descEl.textContent = data.message || "Při přihlašování došlo k chybě.";
        if (data.error_detail && details) {
          details.style.display = 'block';
          details.textContent = data.error_detail;
        }
        if (progressBox) progressBox.style.display = 'none';
        if (twoFaNumBox) twoFaNumBox.style.display = 'none';
        if (twoFaPushBox) twoFaPushBox.style.display = 'none';
        if (twoFaCodeBox) twoFaCodeBox.style.display = 'none';
        if (btnCancel) btnCancel.style.display = 'none';
        if (btnRetry) btnRetry.style.display = 'inline-block';
        if (btnClose) btnClose.style.display = 'inline-block';
      } else if (data.status === 'cancelled') {
        if (this.moodleLoginPollTimer) {
          clearInterval(this.moodleLoginPollTimer);
          this.moodleLoginPollTimer = null;
        }
        if (iconEl) iconEl.textContent = '⚠️';
        if (titleEl) titleEl.textContent = 'Přihlašování zrušeno';
        if (descEl) descEl.textContent = data.message || "Přihlašování bylo zrušeno.";
        if (progressBox) progressBox.style.display = 'none';
        if (twoFaNumBox) twoFaNumBox.style.display = 'none';
        if (twoFaPushBox) twoFaPushBox.style.display = 'none';
        if (twoFaCodeBox) twoFaCodeBox.style.display = 'none';
        if (btnCancel) btnCancel.style.display = 'none';
        if (btnRetry) btnRetry.style.display = 'inline-block';
        if (btnClose) btnClose.style.display = 'inline-block';
      }
    } catch (e) {
      console.warn("Poll login error:", e);
    }
  },

  async cancelInteractiveMoodleLogin() {
    if (this.moodleLoginPollTimer) {
      clearInterval(this.moodleLoginPollTimer);
      this.moodleLoginPollTimer = null;
    }
    try {
      await fetch('/api/moodle/interactive-login/cancel', { method: 'POST' });
    } catch(e) {}
    this.closeInteractiveMoodleLoginModal();
  },

  closeInteractiveMoodleLoginModal() {
    if (this.moodleLoginPollTimer) {
      clearInterval(this.moodleLoginPollTimer);
      this.moodleLoginPollTimer = null;
    }
    const modal = document.getElementById('modal-moodle-interactive-login');
    if (modal) modal.style.display = 'none';
  },

  async triggerMoodleKeepalive() {
    try {
      const resp = await fetch('/api/moodle/keepalive', { method: 'POST' });
      const data = await resp.json();
      if (resp.ok && data.alive) {
        this.showToast("💓 " + (data.message || "Relace Moodle je aktivní."));
        await this.loadMoodleConfig();
      } else {
        this.showToast("⚠️ Relace Moodle vypršela nebo je neplatná.", "error");
        await this.loadMoodleConfig();
      }
    } catch (err) {
      this.showToast("Chyba keepalive: " + err.message, "error");
    }
  },

  async openMoodleModal() {
    const modal = document.getElementById('modal-moodle-sync');
    if (!modal) return;
    modal.style.display = 'flex';
    this.switchMoodleTab('download');
    // Preload assigned tasks for fast local filtering
    if (!this.myTasksSelectedIds || this.myTasksSelectedIds.size === 0) {
      try {
        const resp = await fetch('/api/users/me/assigned-tasks');
        if (resp.ok) {
          const data = await resp.json();
          this.myTasksSelectedIds = new Set(data.assigned_ids || []);
        }
      } catch(e) {}
    }
    await this.refreshMoodleStructure();
  },

  closeMoodleModal() {
    const modal = document.getElementById('modal-moodle-sync');
    if (modal) modal.style.display = 'none';
  },

  // ==========================================
  // My Tasks Modal ("Moje úlohy") Management
  // ==========================================
  myTasksData: null,
  myTasksSelectedIds: new Set(),
  myTasksActiveCourse: 'FPRA1',

  async openMyTasksModal() {
    const modal = document.getElementById('modal-my-tasks');
    if (!modal) return;
    modal.style.display = 'flex';
    const badge = document.getElementById('my-tasks-selected-count-badge');
    if (badge) badge.textContent = "Načítám vyučované úlohy...";

    try {
      const resp = await fetch('/api/users/me/assigned-tasks');
      if (!resp.ok) throw new Error("Chyba načítání přiřazených úloh.");
      const data = await resp.json();
      this.myTasksData = data;
      this.myTasksSelectedIds = new Set(data.assigned_ids || []);
      
      this.renderMyTasksPanes();
      this.switchMyTasksCourseTab(this.myTasksActiveCourse || 'FPRA1');
      this.updateMyTasksBadge();
    } catch (err) {
      if (badge) badge.textContent = `Chyba: ${err.message}`;
    }
  },

  closeMyTasksModal() {
    const modal = document.getElementById('modal-my-tasks');
    if (modal) modal.style.display = 'none';
  },

  switchMyTasksCourseTab(courseCode) {
    this.myTasksActiveCourse = courseCode;
    ['FPRA1', 'FPRA2', 'ZFM2'].forEach(c => {
      const btn = document.getElementById(`btn-my-tasks-tab-${c}`);
      const pane = document.getElementById(`my-tasks-list-${c}`);
      if (btn) {
        if (c === courseCode) {
          btn.className = "btn btn-primary btn-sm my-tasks-tab-btn";
        } else {
          btn.className = "btn btn-secondary btn-sm my-tasks-tab-btn";
        }
      }
      if (pane) {
        pane.style.display = (c === courseCode) ? 'grid' : 'none';
      }
    });
  },

  renderMyTasksPanes() {
    if (!this.myTasksData || !this.myTasksData.measurements) return;
    const courses = ['FPRA1', 'FPRA2', 'ZFM2'];
    courses.forEach(c => {
      const pane = document.getElementById(`my-tasks-list-${c}`);
      if (!pane) return;
      const tasks = this.myTasksData.measurements.filter(m => (m.course_code || '').toUpperCase() === c);
      if (tasks.length === 0) {
        pane.innerHTML = `<div style="grid-column:1/-1; color:var(--text-muted); font-size:0.83rem; padding:12px; text-align:center;">V tomto předmětu nejsou v databázi definovány žádné úlohy.</div>`;
        return;
      }
      pane.innerHTML = tasks.map(t => {
        const isChecked = this.myTasksSelectedIds.has(t.id);
        const numLabel = t.number !== null ? `Úloha ${t.number}` : (t.code || `ID ${t.id}`);
        return `
          <label class="my-tasks-item ${isChecked ? 'selected' : ''}" id="my-task-item-${t.id}">
            <input type="checkbox" value="${t.id}" ${isChecked ? 'checked' : ''} onchange="App.handleMyTaskItemToggle(${t.id}, this.checked)">
            <div style="flex:1; min-width:0;">
              <div style="font-weight:700; font-size:0.85rem; color:var(--text-main); margin-bottom:2px;">
                ${this.escape(numLabel)}: ${this.escape(t.name)}
              </div>
              <div style="font-size:0.75rem; color:var(--text-muted);">
                ${this.escape(t.code || '')} ${t.semester_type ? `• ${this.escape(t.semester_type)}` : ''}
              </div>
            </div>
          </label>
        `;
      }).join('');
    });
  },

  handleMyTaskItemToggle(taskId, checked) {
    if (checked) {
      this.myTasksSelectedIds.add(taskId);
    } else {
      this.myTasksSelectedIds.delete(taskId);
    }
    const itemEl = document.getElementById(`my-task-item-${taskId}`);
    if (itemEl) {
      if (checked) itemEl.classList.add('selected');
      else itemEl.classList.remove('selected');
    }
    this.updateMyTasksBadge();
  },

  toggleMyTasksCourseSelection(selectAll) {
    if (!this.myTasksData || !this.myTasksData.measurements) return;
    const currentCourse = this.myTasksActiveCourse || 'FPRA1';
    const tasks = this.myTasksData.measurements.filter(m => (m.course_code || '').toUpperCase() === currentCourse);
    tasks.forEach(t => {
      if (selectAll) {
        this.myTasksSelectedIds.add(t.id);
      } else {
        this.myTasksSelectedIds.delete(t.id);
      }
      const itemEl = document.getElementById(`my-task-item-${t.id}`);
      if (itemEl) {
        const cb = itemEl.querySelector('input[type="checkbox"]');
        if (cb) cb.checked = selectAll;
        if (selectAll) itemEl.classList.add('selected');
        else itemEl.classList.remove('selected');
      }
    });
    this.updateMyTasksBadge();
  },

  updateMyTasksBadge() {
    const badge = document.getElementById('my-tasks-selected-count-badge');
    if (badge) {
      const count = this.myTasksSelectedIds.size;
      badge.textContent = `Vybráno celkem: ${count} úloh`;
    }
  },

  async saveMyTasks() {
    const btn = document.getElementById('btn-save-my-tasks');
    if (btn) btn.disabled = true;
    try {
      const taskIds = Array.from(this.myTasksSelectedIds);
      const resp = await fetch('/api/users/me/assigned-tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ task_ids: taskIds })
      });
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || "Chyba při ukládání.");
      }
      this.showToast(`Uloženo ${taskIds.length} vyučovaných úloh!`);
      this.closeMyTasksModal();

      // If Moodle modal is open and "Moje úlohy" is selected, refresh pending submissions
      const moodleSelect = document.getElementById('moodle-assign-select');
      if (moodleSelect && moodleSelect.value === 'my_tasks') {
        this.loadMoodlePendingSubmissions();
      }
    } catch (err) {
      await AppModal.alert({ title: "Chyba", message: err.message });
    } finally {
      if (btn) btn.disabled = false;
    }
  },

  switchMoodleTab(tab) {
    const btnDl = document.getElementById('btn-moodle-tab-download');
    const btnUl = document.getElementById('btn-moodle-tab-upload');
    const contDl = document.getElementById('moodle-tab-download-content');
    const contUl = document.getElementById('moodle-tab-upload-content');

    if (tab === 'download') {
      if (btnDl) btnDl.className = 'btn btn-primary btn-sm';
      if (btnUl) btnUl.className = 'btn btn-secondary btn-sm';
      if (contDl) contDl.style.display = 'flex';
      if (contUl) contUl.style.display = 'none';
    } else {
      if (btnDl) btnDl.className = 'btn btn-secondary btn-sm';
      if (btnUl) btnUl.className = 'btn btn-primary btn-sm';
      if (contDl) contDl.style.display = 'none';
      if (contUl) contUl.style.display = 'flex';
      this.loadMoodleUploadStudents();
    }
  },

  async refreshMoodleStructure() {
    const titleEl = document.getElementById('moodle-modal-title');
    const assignSel = document.getElementById('moodle-assign-select');
    const uploadAssignSel = document.getElementById('moodle-upload-assign-select');
    const groupSel = document.getElementById('moodle-group-select');
    const uploadGroupSel = document.getElementById('moodle-upload-group-select');

    if (assignSel) assignSel.innerHTML = '<option value="all">Načítám úlohy z Moodle...</option>';
    if (groupSel) groupSel.innerHTML = '<option value="all">Načítám skupiny z Moodle...</option>';

    try {
      const resp = await fetch('/api/moodle/course-structure');
      if (resp.status === 401) {
        const banner = document.getElementById('moodle-session-alert-banner');
        if (banner) banner.style.display = 'flex';
        if (assignSel) assignSel.innerHTML = '<option value="all">⚠️ Neplatná relace MoodleSession</option>';
        if (groupSel) groupSel.innerHTML = '<option value="all">--</option>';
        return;
      }
      const banner = document.getElementById('moodle-session-alert-banner');
      if (banner) banner.style.display = 'none';
      if (!resp.ok) throw new Error("Chyba při komunikaci s Moodle.");

      const data = await resp.json();
      this.moodleCourseStructure = data;

      if (titleEl && data.course_title) {
        titleEl.textContent = `Moodle: ${data.course_title}`;
      }

      // Populate assignment selects (filter strictly to protocols matching P{number})
      const protocolAssignments = (data.assignments || []).filter(a => a.is_protocol);
      const assignmentsToShow = protocolAssignments.length > 0 ? protocolAssignments : (data.assignments || []);

      if (assignSel && data.assignments) {
        let assignOpts = `<option value="all">Všechny úlohy</option>`;
        assignOpts += `<option value="my_tasks">⭐ Moje úlohy</option>`;
        assignOpts += assignmentsToShow.map(a => {
          const badge = a.needs_grading_count > 0 ? ` (${a.needs_grading_count} k hodnocení)` : (a.submitted_count > 0 ? ` (${a.submitted_count} odevzdáno)` : '');
          return `<option value="${a.cmid}">${this.escape(a.title)}${badge}</option>`;
        }).join('');
        assignSel.innerHTML = assignOpts;
      }

      if (uploadAssignSel && data.assignments) {
        let uploadAssignOpts = `<option value="all">Všechny úlohy</option>`;
        uploadAssignOpts += `<option value="my_tasks">⭐ Moje úlohy</option>`;
        uploadAssignOpts += assignmentsToShow.map(a => `<option value="${a.cmid}">${this.escape(a.title)}</option>`).join('');
        uploadAssignSel.innerHTML = uploadAssignOpts;
        if (this.myTasksSelectedIds && this.myTasksSelectedIds.size > 0) {
          uploadAssignSel.value = 'my_tasks';
        } else {
          uploadAssignSel.value = 'all';
        }
      }

      // Populate group selects
      if (data.groups) {
        let grpOpts = `<option value="all">Všechny skupiny</option>`;
        grpOpts += data.groups.filter(g => g.id !== 'all').map(g => {
          const cnt = g.count ? ` (${g.count} studentů)` : '';
          return `<option value="${g.id}">${this.escape(g.name)}${cnt}</option>`;
        }).join('');

        if (groupSel) groupSel.innerHTML = grpOpts;
        if (uploadGroupSel) uploadGroupSel.innerHTML = grpOpts;
      }

      await this.loadMoodlePendingSubmissions();
    } catch(err) {
      if (assignSel) assignSel.innerHTML = `<option value="all">Chyba: ${this.escape(err.message)}</option>`;
    }
  },

  allMoodlePendingSubmissions: null,

  handleMoodleFilterChange() {
    if (this.allMoodlePendingSubmissions && this.allMoodlePendingSubmissions.length > 0) {
      this.filterAndRenderMoodlePendingSubmissions();
    } else {
      this.loadMoodlePendingSubmissions(false);
    }
  },

  handleMoodleToggleHideDuplicates(hide) {
    this.filterAndRenderMoodlePendingSubmissions();
  },

  async loadMoodlePendingSubmissions(forceRefresh = false) {
    const tbody = document.getElementById('moodle-pending-tbody');
    const refreshBtn = document.getElementById('btn-moodle-refresh-pending');
    if (refreshBtn) refreshBtn.disabled = true;

    if (tbody && (forceRefresh || !this.allMoodlePendingSubmissions)) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:24px; color:var(--text-muted);">${forceRefresh ? 'Obnovuji protokoly z Moodle...' : 'Hledám neohodnocené protokoly v Moodle...'}</td></tr>`;
    }

    try {
      const q = new URLSearchParams();
      if (forceRefresh) q.set('force_refresh', 'true');

      const resp = await fetch(`/api/moodle/pending-submissions?${q.toString()}`);
      if (resp.status === 401) {
        const banner = document.getElementById('moodle-session-alert-banner');
        if (banner) banner.style.display = 'flex';
        if (tbody) {
          tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:28px; color:var(--accent-red);">
            ⚠️ Moodle relace vypršela. Klikněte prosím na <strong>Přihlásit se do Moodle</strong> v horním pruhu pro rychlé obnovení.
          </td></tr>`;
        }
        return;
      }
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || "Chyba při vyhledávání.");
      }
      const banner = document.getElementById('moodle-session-alert-banner');
      if (banner) banner.style.display = 'none';

      const items = await resp.json();
      this.allMoodlePendingSubmissions = items;
      this.filterAndRenderMoodlePendingSubmissions();
    } catch(err) {
      if (tbody) {
        tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:24px; color:var(--danger);">Chyba: ${this.escape(err.message)}</td></tr>`;
      }
    } finally {
      if (refreshBtn) refreshBtn.disabled = false;
    }
  },

  filterAndRenderMoodlePendingSubmissions() {
    const allItems = this.allMoodlePendingSubmissions || [];
    const tbody = document.getElementById('moodle-pending-tbody');
    const countBadge = document.getElementById('moodle-pending-count-badge');
    const breakdownBadge = document.getElementById('moodle-pending-breakdown-badge');
    const selectedCountEl = document.getElementById('moodle-selected-count');
    const selectAllCb = document.getElementById('moodle-pending-select-all');
    const cmid = document.getElementById('moodle-assign-select')?.value || 'all';
    const group = document.getElementById('moodle-group-select')?.value || 'all';
    const hideDuplicates = document.getElementById('moodle-hide-duplicates')?.checked ?? false;

    // Filter items in memory (<1ms)
    let items = allItems;
    if (cmid === 'my_tasks') {
      const myIds = this.myTasksSelectedIds || new Set();
      items = items.filter(it => it.matched_task_id && myIds.has(it.matched_task_id));
    } else if (cmid && cmid !== 'all') {
      items = items.filter(it => String(it.cmid) === String(cmid));
    }

    if (group && group !== 'all') {
      items = items.filter(it => it.student_group === group);
    }

    if (hideDuplicates) {
      items = items.filter(it => !it.already_in_db);
    }

    this.moodlePendingItems = items;

    const newItems = items.filter(it => !it.already_in_db);
    const dupItems = items.filter(it => it.already_in_db);

    if (countBadge) countBadge.textContent = String(items.length);
    if (breakdownBadge) {
      if (items.length > 0) {
        breakdownBadge.textContent = `(${newItems.length} nových • ${dupItems.length} v databázi)`;
      } else {
        breakdownBadge.textContent = '';
      }
    }

    if (selectAllCb) {
      selectAllCb.checked = (newItems.length > 0 && dupItems.length === 0);
    }

    if (items.length === 0) {
      if (selectedCountEl) selectedCountEl.textContent = '0';
      if (tbody) {
        tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:28px; color:var(--text-muted);">
          Pro vybraný filtr nebyly nalezeny žádné neohodnocené odevzdané protokoly.
        </td></tr>`;
      }
      return;
    }

    // Build rows
    const slotsList = this.slots || [];
    const measList = this.measurements || [];

    tbody.innerHTML = items.map((it, idx) => {
      // Build Slot options
      let slotOptions = '';
      if (it.can_auto_create_slot && it.student_group) {
        slotOptions += `<option value="create_new" selected>✨ Vytvořit termín '${this.escape(it.student_group)}'</option>`;
      }
      slotOptions += slotsList.map(s => {
        const isSelected = (!it.can_auto_create_slot && it.matched_slot_id === s.id);
        return `<option value="${s.id}" ${isSelected ? 'selected' : ''}>${this.escape(s.day_of_week)} ${this.escape(s.time_start)} - ${this.escape(s.name)}</option>`;
      }).join('');

      // Build Measurement options
      let measOptions = measList.map(m => {
        const isSelected = (it.matched_task_id === m.id);
        return `<option value="${m.id}" ${isSelected ? 'selected' : ''}>Úloha ${m.number}: ${this.escape(m.name)}</option>`;
      }).join('');

      const isDuplicate = !!it.already_in_db;
      const statusBadge = isDuplicate 
        ? `<span class="moodle-tag duplicate" title="Protokol v databázi existuje (${this.escape(it.existing_status || 'založeno')})">⚠️ V DB (${this.escape(it.existing_status || 'existuje')})</span>`
        : `<span class="moodle-tag new">✨ Nový</span>`;
      const rowClass = isDuplicate ? 'moodle-row-duplicate' : '';

      const subDateHtml = it.submission_date 
        ? `<div style="font-size:0.72rem; color:var(--text-muted); margin-top:2px;" title="Datum odevzdání v Moodle">📅 ${this.escape(it.submission_date)}${it.submission_time ? ' ' + this.escape(it.submission_time) : ''}</div>`
        : '';

      return `
        <tr class="${rowClass}" data-index="${idx}" data-duplicate="${isDuplicate ? '1' : '0'}">
          <td style="text-align:center;">
            <input type="checkbox" class="moodle-pending-cb" data-index="${idx}" ${!isDuplicate ? 'checked' : ''} onchange="App.updateMoodlePendingSelectedCount()">
          </td>
          <td>
            <strong>${this.escape(it.student_name)}</strong>
            ${it.moodle_user_id ? `<span style="font-size:0.72rem; color:var(--text-muted); display:block;">ID: ${it.moodle_user_id}</span>` : ''}
          </td>
          <td>
            <span class="moodle-tag matched">${this.escape(it.student_group || 'Bez skupiny')}</span>
          </td>
          <td>
            <span style="font-size:0.75rem; font-weight:600;">${this.escape(it.task_title)}</span>
          </td>
          <td>
            <a href="${it.file_url}" target="_blank" style="color:var(--primary); font-size:0.75rem; word-break:break-all;" title="Stáhnout náhled">${this.escape(it.filename)}</a>
            ${subDateHtml}
          </td>
          <td>
            <select class="moodle-select-sm" id="moodle-pending-slot-${idx}">
              ${slotOptions}
            </select>
          </td>
          <td>
            <select class="moodle-select-sm" id="moodle-pending-meas-${idx}">
              ${measOptions}
            </select>
          </td>
          <td style="text-align:center;">
            ${statusBadge}
          </td>
        </tr>
      `;
    }).join('');

    this.updateMoodlePendingSelectedCount();
  },

  selectOnlyNewMoodlePending() {
    const cbs = document.querySelectorAll('.moodle-pending-cb');
    cbs.forEach(cb => {
      const idx = parseInt(cb.dataset.index, 10);
      const it = this.moodlePendingItems && this.moodlePendingItems[idx];
      cb.checked = it ? !it.already_in_db : false;
    });
    const selectAllCb = document.getElementById('moodle-pending-select-all');
    if (selectAllCb) selectAllCb.checked = false;
    this.updateMoodlePendingSelectedCount();
  },

  toggleSelectAllMoodlePending(checked) {
    document.querySelectorAll('.moodle-pending-cb').forEach(cb => cb.checked = checked);
    this.updateMoodlePendingSelectedCount();
  },

  updateMoodlePendingSelectedCount() {
    const sel = document.querySelectorAll('.moodle-pending-cb:checked').length;
    const el = document.getElementById('moodle-selected-count');
    if (el) el.textContent = String(sel);
  },

  async handleMoodleDownloadSelected() {
    if (!this.moodlePendingItems || this.moodlePendingItems.length === 0) return;

    const checkedBoxes = Array.from(document.querySelectorAll('.moodle-pending-cb:checked'));
    if (checkedBoxes.length === 0) {
      await AppModal.alert({ title: "Upozornění", message: "Vyberte alespoň jeden protokol k importu." });
      return;
    }

    const hasDuplicates = checkedBoxes.some(cb => {
      const idx = parseInt(cb.dataset.index, 10);
      return this.moodlePendingItems && this.moodlePendingItems[idx] && this.moodlePendingItems[idx].already_in_db;
    });

    if (hasDuplicates) {
      const ok = await AppModal.confirm({
        title: "Upozornění na duplicity",
        message: "Některé z vybraných prací již v databázi máte (např. rozpracované nebo ohodnocené). Pokud budete pokračovat, jejich původní soubor protokolu bude přepsán nově staženým z Moodle. Chcete pokračovat?",
        confirmText: "Ano, přepsat a importovat",
        cancelText: "Zrušit"
      });
      if (!ok) return;
    }

    const itemsToDownload = checkedBoxes.map(cb => {
      const idx = parseInt(cb.dataset.index, 10);
      const it = this.moodlePendingItems[idx];
      const slotVal = document.getElementById(`moodle-pending-slot-${idx}`)?.value;
      const measVal = parseInt(document.getElementById(`moodle-pending-meas-${idx}`)?.value, 10);

      const autoCreate = (slotVal === 'create_new');
      const slotId = autoCreate ? null : parseInt(slotVal, 10);

      return {
        cmid: it.cmid,
        student_name: it.student_name,
        file_url: it.file_url,
        filename: it.filename,
        measurement_id: measVal,
        slot_id: slotId,
        group_name: it.student_group || '',
        auto_create_slot: autoCreate,
        submission_iso: it.submission_iso || '',
        submission_date: it.submission_date || ''
      };
    });

    const btn = document.getElementById('btn-moodle-start-download');
    const origText = btn ? btn.textContent : '📥 Stáhnout a importovat';
    if (btn) { btn.disabled = true; btn.textContent = 'Stahuji a zakládám protokoly...'; }

    try {
      const resp = await fetch('/api/moodle/download-selected', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ items: itemsToDownload })
      });

      const data = await resp.json();
      if (resp.ok) {
        if (this.allMoodlePendingSubmissions) {
          itemsToDownload.forEach(down => {
            const match = this.allMoodlePendingSubmissions.find(p => p.student_name === down.student_name && String(p.cmid) === String(down.cmid));
            if (match) {
              match.already_in_db = true;
              match.existing_status = 'čeká na hodnocení';
            }
          });
        }
        this.closeMoodleModal();
        await AppModal.alert({
          title: "Import protokolů z Moodle dokončen",
          message: `Úspěšně staženo a importováno ${data.imported_count} protokolů.`
        });
        await this.loadProtocols();
      } else {
        await AppModal.alert({
          title: "Chyba při importu",
          message: data.detail || "Chyba při stahování prací z Moodle."
        });
      }
    } catch(err) {
      await AppModal.alert({ title: "Chyba komunikace", message: err.message });
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = origText; }
    }
  },

  async loadMoodleUploadStudents() {
    const tbody = document.getElementById('moodle-upload-tbody');
    const countBadge = document.getElementById('moodle-upload-count-badge');
    const selectedCountEl = document.getElementById('moodle-upload-selected-count');
    const cmid = document.getElementById('moodle-upload-assign-select')?.value;
    const group = document.getElementById('moodle-upload-group-select')?.value || 'all';

    if (tbody) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:24px; color:var(--text-muted);">Načítám opravené protokoly...</td></tr>`;
    }

    try {
      const q = new URLSearchParams();
      if (cmid) q.set('cmid', cmid);
      if (group && group !== 'all') q.set('group', group);

      const resp = await fetch(`/api/moodle/gradable-protocols?${q.toString()}`);
      if (!resp.ok) throw new Error("Chyba při načítání opravených prací.");

      const items = await resp.json();
      this.moodleGradableItems = items;

      if (countBadge) countBadge.textContent = String(items.length);
      if (selectedCountEl) selectedCountEl.textContent = String(items.length);

      if (items.length === 0) {
        if (tbody) {
          tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:28px; color:var(--text-muted);">
            V aplikaci nebyly nalezeny žádné dokončené/opravené protokoly pro vybraný filtr.
          </td></tr>`;
        }
        return;
      }

      tbody.innerHTML = items.map((it, idx) => {
        const inMoodleBadge = it.in_moodle 
          ? `<span class="moodle-tag matched" title="Student nalezen v Moodle">Spárováno (${it.moodle_user_id})</span>`
          : `<span class="moodle-tag unmatched" title="Student nebyl v kurzu Moodle jednoznačně nalezen">Nespárováno</span>`;

        const uploadStatusBadge = it.moodle_uploaded_at
          ? `<div style="font-size:0.72rem; color:var(--success); font-weight:600; margin-top:3px;" title="Hodnocení odesláno do Moodle: ${this.escape(it.moodle_uploaded_at)}">✓ Odesláno (${this.formatDateTime(it.moodle_uploaded_at)})</div>`
          : `<div style="font-size:0.72rem; color:var(--text-muted); margin-top:3px;">Zatím neodesláno</div>`;

        const gradeOptions = ['A', 'B', 'C', 'D', 'E', 'F'].map(g => 
          `<option value="${g}" ${it.grade_letter === g ? 'selected' : ''}>${g}</option>`
        ).join('');

        return `
          <tr data-index="${idx}" id="moodle-upload-row-${it.protocol_id}">
            <td style="text-align:center;">
              <input type="checkbox" class="moodle-upload-cb" data-index="${idx}" data-proto-id="${it.protocol_id}" checked onchange="App.updateMoodleUploadSelectedCount()">
            </td>
            <td>
              <strong>${this.escape(it.student_name)}</strong>
              <div style="font-size:0.72rem; color:var(--text-muted);">${this.escape(it.task_name)}</div>
            </td>
            <td>
              <span class="moodle-tag matched">${this.escape(it.slot_name || '—')}</span>
            </td>
            <td>
              <strong style="color:var(--primary); font-size:0.85rem;">${it.points} / ${it.max_points} b</strong>
            </td>
            <td>
              <select class="moodle-select-sm" id="moodle-upload-grade-${idx}" style="font-weight:700; width:64px;">
                ${gradeOptions}
              </select>
            </td>
            <td>
              <div style="max-width:180px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-size:0.75rem; color:var(--text-muted);" title="${this.escape(it.comment)}">
                ${this.escape(it.comment)}
              </div>
            </td>
            <td>
              ${inMoodleBadge}
              ${uploadStatusBadge}
            </td>
          </tr>
        `;
      }).join('');

    } catch(err) {
      if (tbody) {
        tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:24px; color:var(--danger);">Chyba: ${this.escape(err.message)}</td></tr>`;
      }
    }
  },

  toggleSelectAllMoodleStudents(checked) {
    document.querySelectorAll('.moodle-upload-cb').forEach(cb => cb.checked = checked);
    this.updateMoodleUploadSelectedCount();
  },

  updateMoodleUploadSelectedCount() {
    const sel = document.querySelectorAll('.moodle-upload-cb:checked').length;
    const el = document.getElementById('moodle-upload-selected-count');
    if (el) el.textContent = String(sel);
  },

  async executeMoodleUpload() {
    const cmid = document.getElementById('moodle-upload-assign-select')?.value || 'all';
    const uploadPdf = document.getElementById('moodle-opt-upload-pdf')?.checked ?? true;
    const uploadGrade = document.getElementById('moodle-opt-upload-grade')?.checked ?? true;
    const uploadComment = document.getElementById('moodle-opt-upload-comment')?.checked ?? true;

    if (!cmid) {
      await AppModal.alert({ title: "Chyba", message: "Vyberte prosím cílovou úlohu v Moodle." });
      return;
    }

    const checkedBoxes = Array.from(document.querySelectorAll('.moodle-upload-cb:checked'));
    if (checkedBoxes.length === 0) {
      await AppModal.alert({ title: "Upozornění", message: "Vyberte alespoň jednoho studenta k odeslání." });
      return;
    }

    const students = checkedBoxes.map(cb => {
      const idx = parseInt(cb.dataset.index, 10);
      const it = this.moodleGradableItems[idx];
      const gradeLetter = document.getElementById(`moodle-upload-grade-${idx}`)?.value || it.grade_letter;

      return {
        protocol_id: it.protocol_id,
        cmid: it.cmid || (cmid !== 'all' && cmid !== 'my_tasks' ? cmid : undefined),
        upload_pdf: uploadPdf,
        upload_grade: uploadGrade,
        grade_letter: gradeLetter,
        comment: it.comment
      };
    });

    const targetDesc = (cmid === 'my_tasks') ? 'podle mých vyučovaných úloh' : ((cmid === 'all') ? 'podle odpovídajících úloh v Moodle' : `úloha cmid=${cmid}`);
    const ok = await AppModal.confirm({
      title: "Potvrzení odeslání do Moodle",
      message: `Opravdu chcete odeslat hodnocení pro ${students.length} studentů do Moodle (${targetDesc})?`
    });
    if (!ok) return;

    const btn = document.getElementById('btn-moodle-start-upload');
    const origText = btn ? btn.textContent : '📤 Odeslat hodnocení do Moodle';
    if (btn) { btn.disabled = true; btn.textContent = 'Odesílám do Moodle...'; }

    try {
      const resp = await fetch('/api/moodle/upload-feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          cmid: cmid,
          group_id: '0',
          upload_pdf: uploadPdf,
          upload_grade: uploadGrade,
          upload_comment: uploadComment,
          students: students
        })
      });

      const data = await resp.json();
      if (resp.ok) {
        this.closeMoodleModal();
        await AppModal.alert({
          title: "Odeslání dokončeno",
          message: `Hodnocení pro ${data.uploaded_count} studentů bylo úspěšně odesláno a zpracováno v Moodle.`
        });
        await this.loadProtocols();
      } else {
        await AppModal.alert({
          title: "Chyba při odesílání",
          message: data.detail || "Chyba při nahrávání do Moodle."
        });
      }
    } catch(err) {
      await AppModal.alert({ title: "Chyba komunikace", message: err.message });
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = origText; }
    }
  },

  async openMoodleUploadForProtocol(protoId) {
    this.openMoodleModal();
    this.switchMoodleTab('upload');

    const proto = (this.protocols || []).find(p => p.id === protoId);

    const uploadAssignSel = document.getElementById('moodle-upload-assign-select');
    if (uploadAssignSel && proto) {
      let matchedOpt = null;
      for (const opt of uploadAssignSel.options) {
        if (opt.value && opt.value !== 'all' && opt.value !== 'my_tasks') {
          const text = opt.textContent;
          if (new RegExp(`^P0?${proto.measurement_number}\\b`, 'i').test(text) ||
              text.includes(`Úloha ${proto.measurement_number}`)) {
            matchedOpt = opt.value;
            break;
          }
        }
      }
      if (matchedOpt) {
        uploadAssignSel.value = matchedOpt;
      } else {
        uploadAssignSel.value = 'all';
      }
    }

    await this.loadMoodleUploadStudents();

    // Pre-select only this specific protocol and uncheck others
    const cbs = document.querySelectorAll('.moodle-upload-cb');
    let targetRow = null;
    cbs.forEach(cb => {
      const idx = parseInt(cb.dataset.index, 10);
      const it = this.moodleGradableItems && this.moodleGradableItems[idx];
      const match = (it && it.protocol_id === protoId);
      cb.checked = match;
      if (match) {
        targetRow = cb.closest('tr');
        if (targetRow) {
          targetRow.style.backgroundColor = 'rgba(59, 130, 246, 0.2)';
          setTimeout(() => {
            if (targetRow) targetRow.style.backgroundColor = '';
          }, 3500);
        }
      }
    });

    const selectAllCb = document.getElementById('moodle-upload-select-all');
    if (selectAllCb) selectAllCb.checked = false;
    this.updateMoodleUploadSelectedCount();

    if (targetRow) {
      targetRow.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  },

  showToast(msg) {
    const toast = document.getElementById('toast');
    const msgEl = document.getElementById('toast-msg');
    if (toast && msgEl) {
      msgEl.textContent = msg;
      toast.classList.add('show');
      setTimeout(() => toast.classList.remove('show'), 3000);
    }
  },

  escape(str) {
    if (!str) return '';
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
};

window.App = App;

window.addEventListener('DOMContentLoaded', () => {
  App.init();
});
