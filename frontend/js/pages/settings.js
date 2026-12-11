import { api } from '../api.js';
import { icon } from '../icons.js';
import { esc, loadingHtml, showToast } from '../utils.js';

export async function renderSettingsPage(container, { canEdit, onSettingsUpdated }) {
  container.innerHTML = loadingHtml('Loading school settings...');
  const res = await api.get('/api/settings');
  const s = res.settings;
  const editable = canEdit('Admin');

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1>School &amp; Billing Settings</h1>
        <p>Configure institution details printed on fee receipts, academic year, and currency.</p>
      </div>
    </div>

    <div class="card" style="max-width:760px">
      <form id="settings-form" class="form-grid">
        <div class="form-group full">
          <label class="form-label">School / Institution Name *</label>
          <input name="school_name" class="form-control" value="${esc(s.school_name)}" ${editable ? '' : 'disabled'} required />
        </div>
        <div class="form-group full">
          <label class="form-label">School Address *</label>
          <input name="school_address" class="form-control" value="${esc(s.school_address)}" ${editable ? '' : 'disabled'} required />
        </div>
        <div class="form-group">
          <label class="form-label">Contact Phone *</label>
          <input name="school_phone" class="form-control" value="${esc(s.school_phone)}" ${editable ? '' : 'disabled'} required />
        </div>
        <div class="form-group">
          <label class="form-label">Billing Email *</label>
          <input name="school_email" type="email" class="form-control" value="${esc(s.school_email)}" ${editable ? '' : 'disabled'} required />
        </div>
        <div class="form-group">
          <label class="form-label">Current Academic Year *</label>
          <input name="academic_year" class="form-control" value="${esc(s.academic_year)}" ${editable ? '' : 'disabled'} required />
        </div>
        <div class="form-group">
          <label class="form-label">Currency Symbol *</label>
          <input name="currency_symbol" class="form-control" value="${esc(s.currency_symbol)}" ${editable ? '' : 'disabled'} required />
        </div>
        <div class="form-group">
          <label class="form-label">Receipt Number Prefix *</label>
          <input name="receipt_prefix" class="form-control" value="${esc(s.receipt_prefix)}" ${editable ? '' : 'disabled'} required />
        </div>
        ${
          editable
            ? `<div class="form-group full" style="margin-top:8px">
                 <button type="submit" class="btn btn-primary" style="align-self:flex-start">${icon('checkCircle', 16)} Save Settings</button>
               </div>`
            : ''
        }
      </form>
    </div>
  `;

  document.getElementById('settings-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    try {
      const updated = await api.put('/api/settings', payload);
      showToast(updated.message);
      onSettingsUpdated(updated.settings);
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
}
