import { api } from '../api.js';
import { icon } from '../icons.js';
import { closeModal, esc, loadingHtml, openModal, showToast, statusBadge } from '../utils.js';

export async function renderUsersPage(container, { currentUser }) {
  if (!['Super Admin', 'Admin'].includes(currentUser.role)) {
    container.innerHTML = `<div class="card empty-state">${icon('lock', 38)}<h3>Admin Access Required</h3><p>Only Administrators can manage staff accounts and audit logs.</p></div>`;
    return;
  }

  let tab = 'users';

  async function render() {
    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1>User Management &amp; Audit Trail</h1>
          <p>Manage administrator, accountant, and viewer accounts and inspect financial audit logs.</p>
        </div>
        ${tab === 'users' ? `<button class="btn btn-primary" id="btn-add-user">${icon('plus', 16)} Add User</button>` : ''}
      </div>

      <div class="tabs">
        <button class="tab-btn ${tab === 'users' ? 'active' : ''}" id="tab-users">Staff Accounts</button>
        <button class="tab-btn ${tab === 'audit' ? 'active' : ''}" id="tab-audit">System Audit Logs</button>
      </div>

      <div class="card" id="users-content">${loadingHtml()}</div>
    `;

    document.getElementById('tab-users').onclick = () => {
      tab = 'users';
      render();
    };
    document.getElementById('tab-audit').onclick = () => {
      tab = 'audit';
      render();
    };

    const content = document.getElementById('users-content');
    if (tab === 'users') {
      const res = await api.get('/api/users');
      content.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>ID</th><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Created</th><th>Action</th></tr>
            </thead>
            <tbody>
              ${res.items
                .map(
                  (u) => `
                <tr>
                  <td>#${u.id}</td>
                  <td><strong>${esc(u.name)}</strong></td>
                  <td>${esc(u.email)}</td>
                  <td><span class="badge badge-blue">${esc(u.role)}</span></td>
                  <td>${statusBadge(u.status)}</td>
                  <td>${esc(u.created_at)}</td>
                  <td><button class="btn btn-outline btn-sm" data-edit-user="${u.id}">${icon('edit', 14)} Edit</button></td>
                </tr>
              `
                )
                .join('')}
            </tbody>
          </table>
        </div>
      `;

      document.getElementById('btn-add-user')?.addEventListener('click', () => openUserModal());
      content.querySelectorAll('[data-edit-user]').forEach((btn) =>
        btn.addEventListener('click', () => {
          const u = res.items.find((x) => x.id === Number(btn.dataset.editUser));
          openUserModal(u);
        })
      );
    } else {
      const res = await api.get('/api/audit-logs');
      content.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>ID</th><th>Action</th><th>Entity</th><th>Performed By</th><th>Details</th><th>Timestamp</th></tr>
            </thead>
            <tbody>
              ${res.items
                .map(
                  (a) => `
                <tr>
                  <td>#${a.id}</td>
                  <td><code>${esc(a.action)}</code></td>
                  <td>${esc(a.entity_type)} ${a.entity_id ? `#${a.entity_id}` : ''}</td>
                  <td>${esc(a.user_name || 'System')}</td>
                  <td>${esc(a.details)}</td>
                  <td style="white-space:nowrap">${esc(a.created_at)}</td>
                </tr>
              `
                )
                .join('')}
            </tbody>
          </table>
        </div>
      `;
    }
  }

  function openUserModal(existing = null) {
    const isEdit = Boolean(existing);
    openModal({
      title: isEdit ? `Edit User: ${existing.name}` : 'Create Staff Account',
      size: 'modal-sm',
      bodyHtml: `
        <form id="user-form">
          <div class="form-group">
            <label class="form-label">Full Name *</label>
            <input name="name" class="form-control" required value="${esc(existing?.name || '')}" />
          </div>
          ${
            !isEdit
              ? `<div class="form-group">
                   <label class="form-label">Email Address *</label>
                   <input name="email" type="email" class="form-control" required />
                 </div>`
              : ''
          }
          <div class="form-group">
            <label class="form-label">Role *</label>
            <select name="role" class="form-control">
              ${['Super Admin', 'Admin', 'Accountant', 'Viewer']
                .map((r) => `<option value="${r}" ${existing?.role === r ? 'selected' : ''}>${r}</option>`)
                .join('')}
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">Status *</label>
            <select name="status" class="form-control">
              <option value="Active" ${!existing || existing.status === 'Active' ? 'selected' : ''}>Active</option>
              <option value="Inactive" ${existing?.status === 'Inactive' ? 'selected' : ''}>Inactive</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">${isEdit ? 'New Password (leave blank to keep current)' : 'Password (min 6 chars) *'}</label>
            <input name="password" type="password" class="form-control" ${isEdit ? '' : 'required minlength="6"'} />
          </div>
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" id="u-cancel">Cancel</button><button class="btn btn-primary" id="u-save">${isEdit ? 'Save Changes' : 'Create User'}</button>`,
    });
    document.getElementById('u-cancel').onclick = closeModal;
    document.getElementById('u-save').onclick = async () => {
      const payload = Object.fromEntries(new FormData(document.getElementById('user-form')).entries());
      try {
        if (isEdit) {
          await api.put(`/api/users/${existing.id}`, payload);
          showToast('User updated.');
        } else {
          await api.post('/api/users', payload);
          showToast('User created.');
        }
        closeModal();
        render();
      } catch (err) {
        showToast(err.message, 'error');
      }
    };
  }

  await render();
}
