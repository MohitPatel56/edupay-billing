import { api } from '../api.js';
import { icon } from '../icons.js';
import {
  closeModal,
  confirmDialog,
  esc,
  fmtDate,
  fmtMoney,
  loadingHtml,
  openModal,
  showToast,
  todayISO,
} from '../utils.js';

export async function renderFeeStructuresPage(container, { canEdit, settings }) {
  container.innerHTML = loadingHtml('Loading fee structures...');
  const [clsRes, catRes] = await Promise.all([
    api.get('/api/classes'),
    api.get('/api/fee-categories'),
  ]);
  const classes = clsRes.items;
  let categories = catRes.items;
  let selectedClassId = '';
  let selectedYear = settings?.academic_year || '2026-27';

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Fee Structure Management</h1>
        <p>Define class-wise fee categories, billing frequencies, due dates, and assign fees to students.</p>
      </div>
      ${
        canEdit('Admin')
          ? `<div class="actions-row">
               <button class="btn btn-outline" id="btn-add-cat">${icon('plus', 16)} New Category</button>
               <button class="btn btn-sky" id="btn-assign-class">${icon('listChecks', 16)} Assign to Class</button>
               <button class="btn btn-primary" id="btn-add-fs">${icon('plus', 16)} Add Fee Structure</button>
             </div>`
          : ''
      }
    </div>

    <div class="card" style="margin-bottom:18px">
      <div class="filter-bar" style="margin-bottom:0">
        <select id="fs-filter-class" class="form-control">
          <option value="">All Classes</option>
          ${classes.map((c) => `<option value="${c.id}">${esc(c.class_name)}</option>`).join('')}
        </select>
        <input id="fs-filter-year" class="form-control" value="${esc(selectedYear)}" placeholder="Academic Year (e.g. 2026-27)" />
        <button class="btn btn-outline" id="fs-apply-filter">Filter</button>
      </div>
    </div>

    <div id="fs-summary-cards" class="grid-3" style="margin-bottom:18px"></div>

    <div class="card">
      <div id="fs-table-area">${loadingHtml()}</div>
    </div>
  `;

  async function loadStructures() {
    const q = new URLSearchParams({ class_id: selectedClassId, academic_year: selectedYear });
    const res = await api.get(`/api/fee-structures?${q.toString()}`);

    const summaryArea = document.getElementById('fs-summary-cards');
    const classEntries = Object.entries(res.class_totals || {});
    summaryArea.innerHTML = classEntries
      .map(
        ([cname, total]) => `
      <div class="kpi-card">
        <div>
          <div class="kpi-label">${esc(cname)} Total Fee</div>
          <div class="kpi-value" style="font-size:20px">${fmtMoney(total)}</div>
          <div class="kpi-sub">Academic Year ${esc(selectedYear || 'All')}</div>
        </div>
        <div class="kpi-icon blue">${icon('layers', 20)}</div>
      </div>
    `
      )
      .join('');

    const area = document.getElementById('fs-table-area');
    if (!res.items.length) {
      area.innerHTML = `<div class="empty-state">${icon('listChecks', 34)}<h3>No Fee Structures Found</h3><p>Click "Add Fee Structure" to configure fees for this class.</p></div>`;
      return;
    }

    area.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Class</th>
              <th>Fee Category</th>
              <th>Frequency</th>
              <th>Academic Year</th>
              <th>Due Date</th>
              <th>Amount</th>
              <th>Assigned Students</th>
              ${canEdit('Admin') ? '<th>Actions</th>' : ''}
            </tr>
          </thead>
          <tbody>
            ${res.items
              .map(
                (fs) => `
              <tr>
                <td><strong>${esc(fs.class_name)}</strong></td>
                <td>${esc(fs.category_name)}</td>
                <td><span class="badge badge-blue">${esc(fs.frequency)}</span></td>
                <td>${esc(fs.academic_year)}</td>
                <td>${fmtDate(fs.due_date)}</td>
                <td><strong>${fmtMoney(fs.amount)}</strong></td>
                <td>${fs.assigned_count}</td>
                ${
                  canEdit('Admin')
                    ? `<td>
                         <div class="actions-row" style="gap:5px">
                           <button class="btn btn-outline btn-icon" data-edit-fs="${fs.id}" title="Edit">${icon('edit', 14)}</button>
                           <button class="btn btn-outline btn-icon" data-del-fs="${fs.id}" title="Delete" style="color:var(--red)">${icon('trash', 14)}</button>
                         </div>
                       </td>`
                    : ''
                }
              </tr>
            `
              )
              .join('')}
          </tbody>
        </table>
      </div>
    `;

    area.querySelectorAll('[data-edit-fs]').forEach((btn) =>
      btn.addEventListener('click', () => {
        const item = res.items.find((x) => x.id === Number(btn.dataset.editFs));
        openStructureModal(item);
      })
    );
    area.querySelectorAll('[data-del-fs]').forEach((btn) =>
      btn.addEventListener('click', () => {
        confirmDialog({
          title: 'Delete Fee Structure',
          message: 'Delete this fee structure? Structures with completed payments cannot be removed.',
          confirmText: 'Delete',
          onConfirm: async () => {
            await api.del(`/api/fee-structures/${btn.dataset.delFs}`);
            showToast('Fee structure deleted.');
            loadStructures();
          },
        });
      })
    );
  }

  function openStructureModal(existing = null) {
    const isEdit = Boolean(existing);
    openModal({
      title: isEdit ? `Edit Fee Structure (${existing.class_name} - ${existing.category_name})` : 'Create Fee Structure',
      size: 'modal-sm',
      bodyHtml: `
        <form id="fs-form">
          ${
            !isEdit
              ? `<div class="form-group">
                   <label class="form-label">Class *</label>
                   <select name="class_id" class="form-control" required>
                     ${classes.map((c) => `<option value="${c.id}" ${Number(selectedClassId) === c.id ? 'selected' : ''}>${esc(c.class_name)}</option>`).join('')}
                   </select>
                 </div>
                 <div class="form-group">
                   <label class="form-label">Fee Category *</label>
                   <select name="fee_category_id" class="form-control" required>
                     ${categories.map((cat) => `<option value="${cat.id}">${esc(cat.category_name)}</option>`).join('')}
                   </select>
                 </div>`
              : ''
          }
          <div class="form-group">
            <label class="form-label">Amount *</label>
            <input name="amount" type="number" step="0.01" min="1" class="form-control" required value="${existing ? existing.amount : ''}" placeholder="e.g. 15000.00" />
          </div>
          <div class="form-group">
            <label class="form-label">Billing Frequency *</label>
            <select name="frequency" class="form-control" required>
              ${['Yearly', 'Half-Yearly', 'Quarterly', 'Monthly', 'One-Time']
                .map((f) => `<option value="${f}" ${existing?.frequency === f ? 'selected' : ''}>${f}</option>`)
                .join('')}
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">Academic Year *</label>
            <input name="academic_year" class="form-control" required value="${esc(existing?.academic_year || selectedYear || '2026-27')}" />
          </div>
          <div class="form-group">
            <label class="form-label">Due Date *</label>
            <input name="due_date" type="date" class="form-control" required value="${esc(existing?.due_date || todayISO())}" />
          </div>
          ${
            !isEdit
              ? `<label style="display:flex;align-items:center;gap:8px;cursor:pointer;font-size:13px">
                   <input type="checkbox" name="assign_to_students" checked />
                   <span>Assign immediately to all active students in this class</span>
                 </label>`
              : ''
          }
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" id="fs-cancel">Cancel</button><button class="btn btn-primary" id="fs-save">${isEdit ? 'Save Changes' : 'Create Structure'}</button>`,
    });
    document.getElementById('fs-cancel').onclick = closeModal;
    document.getElementById('fs-save').onclick = async () => {
      const form = document.getElementById('fs-form');
      const payload = Object.fromEntries(new FormData(form).entries());
      payload.assign_to_students = form.querySelector('[name="assign_to_students"]')?.checked ?? true;
      try {
        if (isEdit) {
          await api.put(`/api/fee-structures/${existing.id}`, payload);
          showToast('Fee structure updated.');
        } else {
          const r = await api.post('/api/fee-structures', payload);
          showToast(`${r.message} (${r.assigned_students} student(s) assigned)`);
        }
        closeModal();
        loadStructures();
      } catch (err) {
        showToast(err.message, 'error');
      }
    };
  }

  document.getElementById('fs-apply-filter').addEventListener('click', () => {
    selectedClassId = document.getElementById('fs-filter-class').value;
    selectedYear = document.getElementById('fs-filter-year').value.trim();
    loadStructures();
  });
  document.getElementById('fs-filter-class').addEventListener('change', (e) => {
    selectedClassId = e.target.value;
    loadStructures();
  });

  document.getElementById('btn-add-fs')?.addEventListener('click', () => openStructureModal());
  document.getElementById('btn-add-cat')?.addEventListener('click', () => {
    openModal({
      title: 'Add Fee Category',
      size: 'modal-sm',
      bodyHtml: `
        <div class="form-group">
          <label class="form-label">Category Name *</label>
          <input id="cat-name" class="form-control" placeholder="e.g. Hostel Fee" />
        </div>
        <div class="form-group">
          <label class="form-label">Description</label>
          <input id="cat-desc" class="form-control" placeholder="Optional description" />
        </div>
      `,
      footerHtml: `<button class="btn btn-outline" id="cat-cancel">Cancel</button><button class="btn btn-primary" id="cat-save">Create</button>`,
    });
    document.getElementById('cat-cancel').onclick = closeModal;
    document.getElementById('cat-save').onclick = async () => {
      try {
        const res = await api.post('/api/fee-categories', {
          category_name: document.getElementById('cat-name').value,
          description: document.getElementById('cat-desc').value,
        });
        categories = res.items;
        showToast('Fee category created.');
        closeModal();
      } catch (err) {
        showToast(err.message, 'error');
      }
    };
  });

  document.getElementById('btn-assign-class')?.addEventListener('click', () => {
    openModal({
      title: 'Assign Class Fee Structures to Students',
      size: 'modal-sm',
      bodyHtml: `
        <p style="margin-top:0;color:var(--text-muted);font-size:13px">
          Assigns all fee structures configured for the selected class to every active student in that class (already assigned fees are safely skipped).
        </p>
        <div class="form-group">
          <label class="form-label">Select Class</label>
          <select id="ac-class" class="form-control">
            ${classes.map((c) => `<option value="${c.id}">${esc(c.class_name)}</option>`).join('')}
          </select>
        </div>
        <div class="form-group">
          <label class="form-label">Academic Year</label>
          <input id="ac-year" class="form-control" value="${esc(selectedYear || '2026-27')}" />
        </div>
      `,
      footerHtml: `<button class="btn btn-outline" id="ac-cancel">Cancel</button><button class="btn btn-primary" id="ac-run">Assign Fees</button>`,
    });
    document.getElementById('ac-cancel').onclick = closeModal;
    document.getElementById('ac-run').onclick = async () => {
      try {
        const res = await api.post('/api/fee-structures/assign-class', {
          class_id: Number(document.getElementById('ac-class').value),
          academic_year: document.getElementById('ac-year').value.trim(),
        });
        showToast(res.message);
        closeModal();
        loadStructures();
      } catch (err) {
        showToast(err.message, 'error');
      }
    };
  });

  await loadStructures();
}
