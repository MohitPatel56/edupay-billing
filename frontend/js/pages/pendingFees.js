import { api } from '../api.js';
import { icon } from '../icons.js';
import { esc, fmtDate, fmtMoney, loadingHtml, statusBadge } from '../utils.js';

export async function renderPendingFeesPage(container, { navigate }) {
  container.innerHTML = loadingHtml('Loading pending fees...');
  const clsRes = await api.get('/api/classes');
  const classes = clsRes.items;

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Pending &amp; Overdue Fees</h1>
        <p>Monitor unpaid, partially paid, and overdue student fee balances.</p>
      </div>
      <button class="btn btn-sky" id="pf-collect-btn">${icon('creditCard', 16)} Go to Fee Collection</button>
    </div>

    <div class="card">
      <div class="filter-bar">
        <input id="pf-search" class="form-control search-input" placeholder="Search by student name or admission number..." />
        <select id="pf-class" class="form-control">
          <option value="">All Classes</option>
          ${classes.map((c) => `<option value="${c.id}">${esc(c.class_name)}</option>`).join('')}
        </select>
        <select id="pf-status" class="form-control">
          <option value="PendingOnly">All Pending (Unpaid / Partial / Overdue)</option>
          <option value="Overdue">Overdue Only</option>
          <option value="Partially Paid">Partially Paid</option>
          <option value="Unpaid">Unpaid</option>
          <option value="Paid">Paid</option>
        </select>
      </div>

      <div id="pf-table-area">${loadingHtml()}</div>
    </div>
  `;

  async function loadPending() {
    const q = new URLSearchParams({
      search: document.getElementById('pf-search').value.trim(),
      class_id: document.getElementById('pf-class').value,
      status: document.getElementById('pf-status').value,
    });
    const res = await api.get(`/api/pending-fees?${q.toString()}`);
    const area = document.getElementById('pf-table-area');
    if (!res.items.length) {
      area.innerHTML = `<div class="empty-state">${icon('checkCircle', 36)}<h3>No Matching Records</h3><p>Try switching the status filter or class.</p></div>`;
      return;
    }

    area.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Admission No</th>
              <th>Student Name</th>
              <th>Class &amp; Sec</th>
              <th>Total Fees</th>
              <th>Paid Amount</th>
              <th>Pending Amount</th>
              <th>Next Due Date</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            ${res.items
              .map(
                (it) => `
              <tr>
                <td><code>${esc(it.admission_no)}</code></td>
                <td><strong>${esc(it.student_name)}</strong><br><small style="color:var(--text-muted)">${esc(it.phone)}</small></td>
                <td>${esc(it.class_name)} - ${esc(it.section_name)}</td>
                <td>${fmtMoney(it.total_fees)}</td>
                <td style="color:var(--emerald)">${fmtMoney(it.paid_amount)}</td>
                <td style="font-weight:700;color:${it.pending_amount > 0 ? 'var(--red)' : 'var(--emerald)'}">${fmtMoney(it.pending_amount)}</td>
                <td>${fmtDate(it.due_date)}</td>
                <td>${statusBadge(it.status)}</td>
                <td>
                  ${
                    it.pending_amount > 0
                      ? `<button class="btn btn-sky btn-sm" data-collect="${it.student_id}">${icon('creditCard', 14)} Collect</button>`
                      : `<span style="color:var(--text-muted);font-size:12px">Settled</span>`
                  }
                </td>
              </tr>
            `
              )
              .join('')}
          </tbody>
        </table>
      </div>
    `;

    area.querySelectorAll('[data-collect]').forEach((btn) =>
      btn.addEventListener('click', () => navigate('fee-collection', { studentId: Number(btn.dataset.collect) }))
    );
  }

  let timer;
  document.getElementById('pf-search').addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(loadPending, 220);
  });
  document.getElementById('pf-class').addEventListener('change', loadPending);
  document.getElementById('pf-status').addEventListener('change', loadPending);
  document.getElementById('pf-collect-btn').addEventListener('click', () => navigate('fee-collection'));

  await loadPending();
}
