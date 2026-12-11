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
  statusBadge,
  todayISO,
} from '../utils.js';

export async function renderStudentsPage(container, { navigate, canEdit, params = {} }) {
  container.innerHTML = loadingHtml('Loading students...');
  const classesRes = await api.get('/api/classes');
  const classes = classesRes.items;

  const state = {
    search: '',
    class_id: '',
    section_id: '',
    status: '',
    sort_by: 'id',
    sort_dir: 'desc',
    page: 1,
  };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Student Management</h1>
        <p>Register, search, edit, and view student fee profiles.</p>
      </div>
      ${canEdit('Admin') ? `<button class="btn btn-primary" id="btn-new-student">${icon('plus', 16)} Add Student</button>` : ''}
    </div>

    <div class="card">
      <div class="filter-bar">
        <input type="text" id="stu-search" class="form-control search-input" placeholder="Search by name, admission no, phone..." />
        <select id="stu-class" class="form-control">
          <option value="">All Classes</option>
          ${classes.map((c) => `<option value="${c.id}">${esc(c.class_name)}</option>`).join('')}
        </select>
        <select id="stu-section" class="form-control">
          <option value="">All Sections</option>
        </select>
        <select id="stu-status" class="form-control">
          <option value="">All Statuses</option>
          <option value="Active">Active</option>
          <option value="Inactive">Inactive</option>
        </select>
      </div>

      <div id="students-table-area">${loadingHtml()}</div>
    </div>
  `;

  const secSelect = document.getElementById('stu-section');
  const syncFilterSections = () => {
    const cid = Number(document.getElementById('stu-class').value);
    const cls = classes.find((c) => c.id === cid);
    secSelect.innerHTML = `<option value="">All Sections</option>` +
      (cls ? cls.sections.map((s) => `<option value="${s.id}">Section ${esc(s.section_name)}</option>`).join('') : '');
    state.section_id = '';
  };

  async function loadStudents() {
    const q = new URLSearchParams({
      search: state.search,
      class_id: state.class_id,
      section_id: state.section_id,
      status: state.status,
      sort_by: state.sort_by,
      sort_dir: state.sort_dir,
      page: String(state.page),
      limit: '10',
    });
    const res = await api.get(`/api/students?${q.toString()}`);
    const area = document.getElementById('students-table-area');
    if (!area) return;

    if (!res.items.length) {
      area.innerHTML = `
        <div class="empty-state">
          ${icon('users', 36)}
          <h3>No Students Found</h3>
          <p>Try adjusting your search or class filters.</p>
        </div>
      `;
      return;
    }

    area.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th class="sortable" data-sort="admission_no">Admission No</th>
              <th class="sortable" data-sort="name">Student Name</th>
              <th class="sortable" data-sort="class_name">Class / Sec</th>
              <th>Parent &amp; Phone</th>
              <th>Total Fee</th>
              <th>Pending</th>
              <th class="sortable" data-sort="status">Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            ${res.items
              .map(
                (st) => `
              <tr>
                <td><code>${esc(st.admission_no)}</code></td>
                <td><strong>${esc(st.name)}</strong><br><small style="color:var(--text-muted)">Adm: ${fmtDate(st.admission_date)}</small></td>
                <td>${esc(st.class_name)} - ${esc(st.section_name)}</td>
                <td>${esc(st.father_name)}<br><small style="color:var(--text-muted)">${esc(st.phone)}</small></td>
                <td>${fmtMoney(st.total_fees)}</td>
                <td style="font-weight:700;color:${st.pending_balance > 0 ? 'var(--red)' : 'var(--emerald)'}">${fmtMoney(st.pending_balance)}</td>
                <td>${statusBadge(st.status)}</td>
                <td>
                  <div class="actions-row" style="gap:5px">
                    <button class="btn btn-outline btn-icon" data-view="${st.id}" title="View Profile">${icon('eye', 15)}</button>
                    <button class="btn btn-outline btn-icon" data-collect="${st.id}" title="Collect Fee">${icon('creditCard', 15)}</button>
                    ${
                      canEdit('Admin')
                        ? `<button class="btn btn-outline btn-icon" data-edit="${st.id}" title="Edit">${icon('edit', 15)}</button>
                           <button class="btn btn-outline btn-icon" data-del="${st.id}" data-name="${esc(st.name)}" title="Delete" style="color:var(--red)">${icon('trash', 15)}</button>`
                        : ''
                    }
                  </div>
                </td>
              </tr>
            `
              )
              .join('')}
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <span>Showing page ${res.page} of ${res.total_pages} (${res.total} total students)</span>
        <div class="actions-row">
          <button class="btn btn-outline btn-sm" id="pg-prev" ${res.page <= 1 ? 'disabled' : ''}>Previous</button>
          <button class="btn btn-outline btn-sm" id="pg-next" ${res.page >= res.total_pages ? 'disabled' : ''}>Next</button>
        </div>
      </div>
    `;

    area.querySelectorAll('th.sortable').forEach((th) => {
      th.addEventListener('click', () => {
        const col = th.dataset.sort;
        if (state.sort_by === col) state.sort_dir = state.sort_dir === 'asc' ? 'desc' : 'asc';
        else {
          state.sort_by = col;
          state.sort_dir = 'asc';
        }
        loadStudents();
      });
    });

    document.getElementById('pg-prev')?.addEventListener('click', () => {
      state.page -= 1;
      loadStudents();
    });
    document.getElementById('pg-next')?.addEventListener('click', () => {
      state.page += 1;
      loadStudents();
    });

    area.querySelectorAll('[data-view]').forEach((btn) =>
      btn.addEventListener('click', () => openProfileModal(Number(btn.dataset.view)))
    );
    area.querySelectorAll('[data-collect]').forEach((btn) =>
      btn.addEventListener('click', () => navigate('fee-collection', { studentId: Number(btn.dataset.collect) }))
    );
    area.querySelectorAll('[data-edit]').forEach((btn) =>
      btn.addEventListener('click', async () => {
        const detail = await api.get(`/api/students/${btn.dataset.edit}`);
        openStudentFormModal(detail.student);
      })
    );
    area.querySelectorAll('[data-del]').forEach((btn) =>
      btn.addEventListener('click', () => {
        confirmDialog({
          title: 'Delete Student',
          message: `Are you sure you want to delete ${btn.dataset.name}? Students with payment history cannot be permanently deleted.`,
          confirmText: 'Delete Student',
          onConfirm: async () => {
            const resDel = await api.del(`/api/students/${btn.dataset.del}`);
            showToast(resDel.message);
            await loadStudents();
          },
        });
      })
    );
  }

  async function openProfileModal(studentId) {
    openModal({ title: 'Student Profile & Fee History', size: 'modal-lg', bodyHtml: loadingHtml() });
    const data = await api.get(`/api/students/${studentId}`);
    const { student: st, fee_summary: fs, payments } = data;
    openModal({
      title: `${st.name} (${st.admission_no})`,
      size: 'modal-lg',
      bodyHtml: `
        <div class="grid-3" style="margin-bottom:16px">
          <div class="card" style="padding:14px">
            <div class="kpi-label">Total Assigned Fees</div>
            <div class="kpi-value" style="font-size:20px">${fmtMoney(fs.total_fees)}</div>
          </div>
          <div class="card" style="padding:14px">
            <div class="kpi-label">Total Paid</div>
            <div class="kpi-value" style="font-size:20px;color:var(--emerald)">${fmtMoney(fs.paid_amount)}</div>
          </div>
          <div class="card" style="padding:14px">
            <div class="kpi-label">Remaining Balance</div>
            <div class="kpi-value" style="font-size:20px;color:${fs.remaining_balance > 0 ? 'var(--red)' : 'var(--emerald)'}">${fmtMoney(fs.remaining_balance)}</div>
          </div>
        </div>

        <div class="receipt-meta-grid">
          <div><strong>Class &amp; Section:</strong> ${esc(st.class_name)} - ${esc(st.section_name)}</div>
          <div><strong>Status:</strong> ${statusBadge(st.status)}</div>
          <div><strong>Father's Name:</strong> ${esc(st.father_name)}</div>
          <div><strong>Mother's Name:</strong> ${esc(st.mother_name)}</div>
          <div><strong>Gender / DOB:</strong> ${esc(st.gender)} &bull; ${fmtDate(st.dob)}</div>
          <div><strong>Admission Date:</strong> ${fmtDate(st.admission_date)}</div>
          <div><strong>Phone:</strong> ${esc(st.phone)}</div>
          <div><strong>Email:</strong> ${esc(st.email || '-')}</div>
          <div style="grid-column:1/-1"><strong>Address:</strong> ${esc(st.address)}</div>
        </div>

        <h4 style="margin:14px 0 8px;color:var(--navy)">Fee Assignments</h4>
        <div class="table-wrap" style="margin-bottom:16px">
          <table>
            <thead><tr><th>Category</th><th>Due Date</th><th>Total</th><th>Paid</th><th>Pending</th><th>Status</th></tr></thead>
            <tbody>
              ${
                fs.assignments.length
                  ? fs.assignments
                      .map(
                        (a) => `
                  <tr>
                    <td>${esc(a.category_name)} <small style="color:var(--text-muted)">(${esc(a.frequency)})</small></td>
                    <td>${fmtDate(a.due_date)}</td>
                    <td>${fmtMoney(a.total_amount)}</td>
                    <td>${fmtMoney(a.paid_amount)}</td>
                    <td><strong>${fmtMoney(a.pending_amount)}</strong></td>
                    <td>${statusBadge(a.status)}</td>
                  </tr>`
                      )
                      .join('')
                  : `<tr><td colspan="6" style="text-align:center;color:var(--text-muted)">No fees assigned yet.</td></tr>`
              }
            </tbody>
          </table>
        </div>

        <h4 style="margin:14px 0 8px;color:var(--navy)">Payment History</h4>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Receipt No</th><th>Date</th><th>Method</th><th>Amount</th><th>Status</th></tr></thead>
            <tbody>
              ${
                payments.length
                  ? payments
                      .map(
                        (p) => `
                  <tr>
                    <td><strong>${esc(p.receipt_no)}</strong></td>
                    <td>${fmtDate(p.payment_date)}</td>
                    <td>${esc(p.payment_method)}</td>
                    <td>${fmtMoney(p.total_amount)}</td>
                    <td>${statusBadge(p.status)}</td>
                  </tr>`
                      )
                      .join('')
                  : `<tr><td colspan="5" style="text-align:center;color:var(--text-muted)">No payments recorded.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      `,
      footerHtml: `
        <button class="btn btn-outline" id="prof-close">Close</button>
        ${fs.remaining_balance > 0 ? `<button class="btn btn-sky" id="prof-pay">Collect Fee</button>` : ''}
      `,
    });
    document.getElementById('prof-close')?.addEventListener('click', closeModal);
    document.getElementById('prof-pay')?.addEventListener('click', () => {
      closeModal();
      navigate('fee-collection', { studentId: st.id });
    });
  }

  function openStudentFormModal(student = null) {
    const isEdit = Boolean(student);
    const defaultClassId = student ? student.class_id : classes[0]?.id || '';
    const renderSecOpts = (cid, selectedSid = '') => {
      const cls = classes.find((c) => c.id === Number(cid));
      return (cls?.sections || [])
        .map((s) => `<option value="${s.id}" ${Number(selectedSid) === s.id ? 'selected' : ''}>Section ${esc(s.section_name)}</option>`)
        .join('');
    };

    openModal({
      title: isEdit ? `Edit Student: ${student.name}` : 'Register New Student',
      size: 'modal-lg',
      bodyHtml: `
        <form id="student-form" class="form-grid">
          <div class="form-group">
            <label class="form-label">Admission Number *</label>
            <input name="admission_no" class="form-control" required value="${esc(student?.admission_no || '')}" placeholder="e.g. ADM-2026-025" />
          </div>
          <div class="form-group">
            <label class="form-label">Full Name *</label>
            <input name="name" class="form-control" required value="${esc(student?.name || '')}" placeholder="Student full name" />
          </div>
          <div class="form-group">
            <label class="form-label">Father's Name *</label>
            <input name="father_name" class="form-control" required value="${esc(student?.father_name || '')}" />
          </div>
          <div class="form-group">
            <label class="form-label">Mother's Name *</label>
            <input name="mother_name" class="form-control" required value="${esc(student?.mother_name || '')}" />
          </div>
          <div class="form-group">
            <label class="form-label">Gender *</label>
            <select name="gender" class="form-control" required>
              ${['Male', 'Female', 'Other'].map((g) => `<option value="${g}" ${student?.gender === g ? 'selected' : ''}>${g}</option>`).join('')}
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">Date of Birth *</label>
            <input name="dob" type="date" class="form-control" required value="${esc(student?.dob || '2016-05-15')}" />
          </div>
          <div class="form-group">
            <label class="form-label">Phone Number *</label>
            <input name="phone" class="form-control" required value="${esc(student?.phone || '')}" placeholder="10-digit mobile number" />
          </div>
          <div class="form-group">
            <label class="form-label">Email</label>
            <input name="email" type="email" class="form-control" value="${esc(student?.email || '')}" placeholder="parent@example.com" />
          </div>
          <div class="form-group">
            <label class="form-label">Class *</label>
            <select name="class_id" id="sf-class" class="form-control" required>
              ${classes.map((c) => `<option value="${c.id}" ${Number(defaultClassId) === c.id ? 'selected' : ''}>${esc(c.class_name)}</option>`).join('')}
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">Section *</label>
            <select name="section_id" id="sf-section" class="form-control" required>
              ${renderSecOpts(defaultClassId, student?.section_id)}
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">Admission Date *</label>
            <input name="admission_date" type="date" class="form-control" required value="${esc(student?.admission_date || todayISO())}" />
          </div>
          <div class="form-group">
            <label class="form-label">Status *</label>
            <select name="status" class="form-control" required>
              <option value="Active" ${!student || student.status === 'Active' ? 'selected' : ''}>Active</option>
              <option value="Inactive" ${student?.status === 'Inactive' ? 'selected' : ''}>Inactive</option>
            </select>
          </div>
          <div class="form-group full">
            <label class="form-label">Residential Address *</label>
            <input name="address" class="form-control" required value="${esc(student?.address || '')}" />
          </div>
          ${
            !isEdit
              ? `<div class="form-group full">
                   <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                     <input type="checkbox" name="auto_assign_fees" checked />
                     <span>Automatically assign current class fee structures to this student</span>
                   </label>
                 </div>`
              : ''
          }
          <div id="sf-error" class="form-error full" style="display:none"></div>
        </form>
      `,
      footerHtml: `
        <button class="btn btn-outline" id="sf-cancel">Cancel</button>
        <button class="btn btn-primary" id="sf-save">${isEdit ? 'Save Changes' : 'Register Student'}</button>
      `,
    });

    document.getElementById('sf-class').addEventListener('change', (e) => {
      document.getElementById('sf-section').innerHTML = renderSecOpts(e.target.value);
    });
    document.getElementById('sf-cancel').addEventListener('click', closeModal);
    document.getElementById('sf-save').addEventListener('click', async () => {
      const form = document.getElementById('student-form');
      const errEl = document.getElementById('sf-error');
      errEl.style.display = 'none';
      const fd = new FormData(form);
      const payload = Object.fromEntries(fd.entries());
      payload.auto_assign_fees = form.querySelector('[name="auto_assign_fees"]')?.checked ?? true;

      try {
        if (isEdit) {
          await api.put(`/api/students/${student.id}`, payload);
          showToast('Student updated successfully.');
        } else {
          await api.post('/api/students', payload);
          showToast('Student registered successfully.');
        }
        closeModal();
        await loadStudents();
      } catch (err) {
        errEl.textContent = err.message;
        errEl.style.display = 'block';
      }
    });
  }

  let searchTimer;
  document.getElementById('stu-search').addEventListener('input', (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.search = e.target.value.trim();
      state.page = 1;
      loadStudents();
    }, 220);
  });
  document.getElementById('stu-class').addEventListener('change', (e) => {
    state.class_id = e.target.value;
    state.page = 1;
    syncFilterSections();
    loadStudents();
  });
  document.getElementById('stu-section').addEventListener('change', (e) => {
    state.section_id = e.target.value;
    state.page = 1;
    loadStudents();
  });
  document.getElementById('stu-status').addEventListener('change', (e) => {
    state.status = e.target.value;
    state.page = 1;
    loadStudents();
  });
  document.getElementById('btn-new-student')?.addEventListener('click', () => openStudentFormModal());

  await loadStudents();
  if (params.openNew && canEdit('Admin')) openStudentFormModal();
  if (params.viewStudentId) openProfileModal(params.viewStudentId);
}
