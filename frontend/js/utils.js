import { icon } from './icons.js';

let currencySymbol = '₹';

export function setCurrencySymbol(sym) {
  if (sym) currencySymbol = sym;
}

export function getCurrencySymbol() {
  return currencySymbol;
}

export function esc(val) {
  if (val === null || val === undefined) return '';
  return String(val)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export function fmtMoney(val) {
  const n = Number(val || 0);
  return `${currencySymbol}${n.toLocaleString('en-IN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function fmtDate(iso) {
  if (!iso || iso === '-') return '-';
  const d = new Date(`${iso.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(d.getTime())) return esc(iso);
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

export function todayISO() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function statusBadge(status) {
  const map = {
    Paid: 'badge-green',
    Completed: 'badge-green',
    Active: 'badge-green',
    'Partially Paid': 'badge-amber',
    Unpaid: 'badge-blue',
    Overdue: 'badge-red',
    Reversed: 'badge-red',
    Inactive: 'badge-slate',
  };
  const cls = map[status] || 'badge-slate';
  return `<span class="badge ${cls}">${esc(status)}</span>`;
}

export function showToast(message, type = 'success') {
  const container = document.getElementById('toast-container');
  if (!container) return;
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  const ic = type === 'error' ? icon('alertCircle', 18) : icon('checkCircle', 18);
  el.innerHTML = `<span style="color:${type === 'error' ? 'var(--red)' : 'var(--emerald)'};margin-top:1px">${ic}</span><div>${esc(message)}</div>`;
  container.appendChild(el);
  setTimeout(() => {
    el.style.opacity = '0';
    el.style.transition = 'opacity 0.25s';
    setTimeout(() => el.remove(), 260);
  }, 3800);
}

export function openModal({ title, bodyHtml, footerHtml = '', size = '' }) {
  const root = document.getElementById('modal-root');
  root.innerHTML = `
    <div class="modal-backdrop" id="modal-backdrop">
      <div class="modal ${size}" role="dialog" aria-modal="true">
        <div class="modal-header">
          <h3>${esc(title)}</h3>
          <button class="btn btn-outline btn-icon" id="modal-close-btn" aria-label="Close">${icon('x', 18)}</button>
        </div>
        <div class="modal-body">${bodyHtml}</div>
        ${footerHtml ? `<div class="modal-footer">${footerHtml}</div>` : ''}
      </div>
    </div>
  `;
  const close = () => closeModal();
  document.getElementById('modal-close-btn')?.addEventListener('click', close);
  document.getElementById('modal-backdrop')?.addEventListener('click', (e) => {
    if (e.target.id === 'modal-backdrop') close();
  });
}

export function closeModal() {
  const root = document.getElementById('modal-root');
  if (root) root.innerHTML = '';
}

export function confirmDialog({ title, message, confirmText = 'Confirm', danger = true, onConfirm }) {
  openModal({
    title,
    size: 'modal-sm',
    bodyHtml: `<p style="margin:0;color:var(--text-muted)">${esc(message)}</p>`,
    footerHtml: `
      <button class="btn btn-outline" id="confirm-cancel">Cancel</button>
      <button class="btn ${danger ? 'btn-danger' : 'btn-primary'}" id="confirm-ok">${esc(confirmText)}</button>
    `,
  });
  document.getElementById('confirm-cancel')?.addEventListener('click', closeModal);
  document.getElementById('confirm-ok')?.addEventListener('click', async () => {
    const btn = document.getElementById('confirm-ok');
    btn.disabled = true;
    try {
      await onConfirm();
      closeModal();
    } catch (err) {
      btn.disabled = false;
      showToast(err.message || 'Action failed.', 'error');
    }
  });
}

export function loadingHtml(label = 'Loading records...') {
  return `<div style="display:flex;align-items:center;justify-content:center;gap:10px;padding:42px;color:var(--text-muted)"><div class="spinner spinner-sm"></div><span>${esc(label)}</span></div>`;
}
