import { api, clearToken, getToken, setUnauthorizedHandler } from './api.js';
import { icon } from './icons.js';
import { renderClassesPage } from './pages/classes.js';
import { renderDashboardPage } from './pages/dashboard.js';
import { renderFeeCollectionPage } from './pages/feeCollection.js';
import { renderFeeStructuresPage } from './pages/feeStructures.js';
import { renderLoginPage } from './pages/login.js';
import { renderPaymentHistoryPage } from './pages/paymentHistory.js';
import { renderPendingFeesPage } from './pages/pendingFees.js';
import { renderReceiptsPage } from './pages/receipts.js';
import { renderReportsPage } from './pages/reports.js';
import { renderSettingsPage } from './pages/settings.js';
import { renderStudentsPage } from './pages/students.js';
import { renderUsersPage } from './pages/users.js';
import { esc, fmtMoney, loadingHtml, setCurrencySymbol, showToast } from './utils.js';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: 'layoutDashboard', group: 'Overview' },
  { id: 'students', label: 'Students', icon: 'users', group: 'Academics' },
  { id: 'classes', label: 'Classes & Sections', icon: 'layers', group: 'Academics' },
  { id: 'fee-structure', label: 'Fee Structure', icon: 'listChecks', group: 'Billing & Finance' },
  { id: 'fee-collection', label: 'Fee Collection', icon: 'creditCard', group: 'Billing & Finance' },
  { id: 'pending-fees', label: 'Pending Fees', icon: 'alertCircle', group: 'Billing & Finance' },
  { id: 'payment-history', label: 'Payment History', icon: 'history', group: 'Billing & Finance' },
  { id: 'receipts', label: 'Receipts', icon: 'receipt', group: 'Billing & Finance' },
  { id: 'reports', label: 'Reports', icon: 'barChart', group: 'Analytics & Admin' },
  { id: 'users', label: 'User Management', icon: 'shield', group: 'Analytics & Admin', adminOnly: true },
  { id: 'settings', label: 'Settings', icon: 'settings', group: 'Analytics & Admin' },
];

const appRoot = document.getElementById('app');

let state = {
  user: null,
  settings: null,
  page: 'dashboard',
  params: {},
};

function canEdit(minLevel = 'Admin') {
  const role = state.user?.role || 'Viewer';
  if (minLevel === 'Accountant') {
    return ['Super Admin', 'Admin', 'Accountant'].includes(role);
  }
  return ['Super Admin', 'Admin'].includes(role);
}

async function logout() {
  try {
    await api.post('/api/auth/logout', {});
  } catch (_) {}
  clearToken();
  state.user = null;
  showToast('You have been logged out.');
  showLogin();
}

function showLogin() {
  renderLoginPage(appRoot, {
    onLoginSuccess: (res) => {
      state.user = res.user;
      state.settings = res.settings;
      setCurrencySymbol(res.settings?.currency_symbol);
      state.page = 'dashboard';
      state.params = {};
      renderShell();
    },
  });
}

function renderSidebarNav() {
  let lastGroup = '';
  return NAV_ITEMS.filter((item) => !item.adminOnly || canEdit('Admin'))
    .map((item) => {
      let groupHtml = '';
      if (item.group !== lastGroup) {
        lastGroup = item.group;
        groupHtml = `<div class="nav-section-label">${esc(item.group)}</div>`;
      }
      const active = state.page === item.id ? 'active' : '';
      return `
        ${groupHtml}
        <button class="nav-item ${active}" data-nav="${item.id}">
          ${icon(item.icon, 18)}
          <span>${esc(item.label)}</span>
        </button>
      `;
    })
    .join('');
}

function renderShell() {
  const initials = (state.user?.name || 'A')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  appRoot.innerHTML = `
    <div class="app-shell">
      <aside class="sidebar" id="sidebar">
        <div class="sidebar-brand">
          <div class="brand-lockup" style="gap:10px">
            <div class="brand-badge" style="width:38px;height:38px">${icon('graduationCap', 20)}</div>
            <div>
              <div style="font-weight:800;font-size:16px;color:#fff">EduPay</div>
              <div style="font-size:11px;color:#94a3b8">Billing System</div>
            </div>
          </div>
        </div>

        <nav class="sidebar-nav" id="sidebar-nav">
          ${renderSidebarNav()}
          <div style="margin-top:auto;padding-top:10px;border-top:1px solid rgba(255,255,255,0.08)">
            <button class="nav-item danger" id="nav-logout">
              ${icon('logOut', 18)}
              <span>Logout</span>
            </button>
          </div>
        </nav>

        <div class="sidebar-footer">
          <div style="font-weight:600;color:#e2e8f0">${esc(state.settings?.school_name || 'EduPay School')}</div>
          <div>Host: Mohit Patel</div>
        </div>
      </aside>

      <div class="main-area">
        <header class="topbar">
          <div class="topbar-left">
            <button class="mobile-menu-btn" id="mobile-menu-btn" aria-label="Menu">${icon('menu', 20)}</button>
            <div class="global-search">
              <span class="search-icon">${icon('search', 16)}</span>
              <input id="global-search-input" type="text" placeholder="Quick search student, admission no, or receipt..." autocomplete="off" />
              <div id="global-search-dropdown" class="search-dropdown" style="display:none"></div>
            </div>
          </div>

          <div class="topbar-right">
            <span class="academic-pill" id="topbar-ay">AY ${esc(state.settings?.academic_year || '2026-27')}</span>
            <div style="position:relative">
              <button class="profile-btn" id="profile-btn">
                <div class="avatar">${esc(initials)}</div>
                <div style="text-align:left;line-height:1.2">
                  <div style="font-weight:700;font-size:12.5px;color:var(--navy)">${esc(state.user?.name)}</div>
                  <div style="font-size:11px;color:var(--text-muted)">${esc(state.user?.role)}</div>
                </div>
              </button>
              <div class="profile-menu" id="profile-menu" style="display:none">
                <button class="profile-menu-item" id="pm-settings">${icon('settings', 15)} School Settings</button>
                <button class="profile-menu-item" id="pm-logout" style="color:var(--red)">${icon('logOut', 15)} Sign Out</button>
              </div>
            </div>
          </div>
        </header>

        <main class="page-content" id="page-content">
          ${loadingHtml()}
        </main>
      </div>
    </div>
  `;

  document.getElementById('mobile-menu-btn').addEventListener('click', () => {
    document.getElementById('sidebar').classList.toggle('open');
  });

  document.getElementById('sidebar-nav').querySelectorAll('[data-nav]').forEach((btn) =>
    btn.addEventListener('click', () => {
      document.getElementById('sidebar').classList.remove('open');
      navigate(btn.dataset.nav);
    })
  );

  document.getElementById('nav-logout').addEventListener('click', logout);

  const profMenu = document.getElementById('profile-menu');
  document.getElementById('profile-btn').addEventListener('click', (e) => {
    e.stopPropagation();
    profMenu.style.display = profMenu.style.display === 'none' ? 'block' : 'none';
  });
  document.getElementById('pm-settings').addEventListener('click', () => {
    profMenu.style.display = 'none';
    navigate('settings');
  });
  document.getElementById('pm-logout').addEventListener('click', logout);

  // Global search
  const gsInput = document.getElementById('global-search-input');
  const gsDrop = document.getElementById('global-search-dropdown');
  let gsTimer;
  gsInput.addEventListener('input', () => {
    clearTimeout(gsTimer);
    const q = gsInput.value.trim();
    if (!q) {
      gsDrop.style.display = 'none';
      return;
    }
    gsTimer = setTimeout(async () => {
      try {
        const res = await api.get(`/api/search?q=${encodeURIComponent(q)}`);
        const stuHtml = res.students.length
          ? `<div class="search-group-title">Students</div>` +
            res.students
              .map(
                (s) => `<div class="search-hit" data-gs-stu="${s.id}"><span><strong>${esc(s.name)}</strong> (${esc(s.admission_no)})</span><small>${esc(s.class_name)}</small></div>`
              )
              .join('')
          : '';
        const rcHtml = res.receipts.length
          ? `<div class="search-group-title">Receipts</div>` +
            res.receipts
              .map(
                (r) => `<div class="search-hit" data-gs-rc="${r.id}"><span><strong>${esc(r.receipt_no)}</strong> &bull; ${esc(r.student_name)}</span><strong>${fmtMoney(r.total_amount)}</strong></div>`
              )
              .join('')
          : '';
        gsDrop.innerHTML =
          stuHtml || rcHtml
            ? stuHtml + rcHtml
            : `<div style="padding:14px;text-align:center;color:var(--text-muted)">No matches found</div>`;
        gsDrop.style.display = 'block';

        gsDrop.querySelectorAll('[data-gs-stu]').forEach((el) =>
          el.addEventListener('click', () => {
            gsDrop.style.display = 'none';
            gsInput.value = '';
            navigate('students', { viewStudentId: Number(el.dataset.gsStu) });
          })
        );
        gsDrop.querySelectorAll('[data-gs-rc]').forEach((el) =>
          el.addEventListener('click', () => {
            gsDrop.style.display = 'none';
            gsInput.value = '';
            navigate('receipts', { receiptId: Number(el.dataset.gsRc) });
          })
        );
      } catch (_) {}
    }, 200);
  });

  document.addEventListener('click', (e) => {
    if (!e.target.closest('.global-search')) gsDrop.style.display = 'none';
    if (!e.target.closest('.profile-btn') && !e.target.closest('.profile-menu')) profMenu.style.display = 'none';
  });

  loadCurrentPage();
}

function navigate(page, params = {}) {
  state.page = page;
  state.params = params;
  document.querySelectorAll('#sidebar-nav .nav-item[data-nav]').forEach((el) => {
    el.classList.toggle('active', el.dataset.nav === page);
  });
  loadCurrentPage();
}

async function loadCurrentPage() {
  const container = document.getElementById('page-content');
  if (!container) return;
  const ctx = {
    navigate,
    canEdit,
    currentUser: state.user,
    settings: state.settings,
    params: state.params,
    onSettingsUpdated: (newSettings) => {
      state.settings = newSettings;
      setCurrencySymbol(newSettings.currency_symbol);
      const ayEl = document.getElementById('topbar-ay');
      if (ayEl) ayEl.textContent = `AY ${newSettings.academic_year}`;
    },
  };

  try {
    switch (state.page) {
      case 'dashboard':
        await renderDashboardPage(container, ctx);
        break;
      case 'students':
        await renderStudentsPage(container, ctx);
        break;
      case 'classes':
        await renderClassesPage(container, ctx);
        break;
      case 'fee-structure':
        await renderFeeStructuresPage(container, ctx);
        break;
      case 'fee-collection':
        await renderFeeCollectionPage(container, ctx);
        break;
      case 'pending-fees':
        await renderPendingFeesPage(container, ctx);
        break;
      case 'payment-history':
        await renderPaymentHistoryPage(container, ctx);
        break;
      case 'receipts':
        await renderReceiptsPage(container, ctx);
        break;
      case 'reports':
        await renderReportsPage(container, ctx);
        break;
      case 'users':
        await renderUsersPage(container, ctx);
        break;
      case 'settings':
        await renderSettingsPage(container, ctx);
        break;
      default:
        await renderDashboardPage(container, ctx);
    }
  } catch (err) {
    container.innerHTML = `<div class="card empty-state">${icon('alertCircle', 36)}<h3>Failed to Load Module</h3><p>${esc(err.message)}</p></div>`;
  }
}

function setupIntroSplash() {
  const splash = document.getElementById('intro-splash');
  const video = document.getElementById('intro-video');
  const skipBtn = document.getElementById('intro-skip-btn');
  if (!splash || !video) return;

  let fallbackTimer = null;

  const hideSplash = () => {
    if (fallbackTimer) {
      clearTimeout(fallbackTimer);
      fallbackTimer = null;
    }
    splash.classList.add('hidden');
    video.pause();
  };

  const playSplash = () => {
    splash.classList.remove('hidden');
    video.currentTime = 0;
    const playPromise = video.play();
    if (playPromise && typeof playPromise.catch === 'function') {
      playPromise.catch(() => {
        // If browser blocks autoplay, show poster briefly then reveal app
        fallbackTimer = setTimeout(hideSplash, 2600);
      });
    }
    if (fallbackTimer) clearTimeout(fallbackTimer);
    fallbackTimer = setTimeout(hideSplash, 5200);
  };

  video.addEventListener('ended', hideSplash);
  video.addEventListener('error', () => {
    fallbackTimer = setTimeout(hideSplash, 1500);
  });
  skipBtn?.addEventListener('click', hideSplash);

  window.replayEduPayIntro = playSplash;
  playSplash();
}

async function bootstrap() {
  setupIntroSplash();
  setUnauthorizedHandler(() => {
    state.user = null;
    showLogin();
  });

  if (!getToken()) {
    showLogin();
    return;
  }

  try {
    const me = await api.get('/api/auth/me');
    state.user = me.user;
    state.settings = me.settings;
    setCurrencySymbol(me.settings?.currency_symbol);
    renderShell();
  } catch (_) {
    clearToken();
    showLogin();
  }
}

bootstrap();
