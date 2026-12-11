import { api } from '../api.js';
import { icon } from '../icons.js';
import {
  closeModal,
  esc,
  fmtDate,
  fmtMoney,
  loadingHtml,
  openModal,
  showToast,
  statusBadge,
} from '../utils.js';

export async function renderPaymentHistoryPage(container, { navigate, canEdit }) {
  const state = {
    search: '',
    method: '',
    status: '',
    date_from: '',
    date_to: '',
    page: 1,
  };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Payment History &amp; Ledger</h1>
        <p>Immutable financial transaction log with receipt printing, CSV export, and audit-tracked reversals.</p>
      </div>
      <button class="btn btn-outline" id="ph-export-csv">${icon('download', 16)} Export CSV</button>
    </div>

    <div class="card">
      <div class="filter-bar">
        <input id="ph-search" class="form-control search-input" placeholder="Search receipt no, student, admission no, ref..." />
        <select id="ph-method" class="form-control">
          <option value="">All Methods</option>
          <option value="UPI">UPI</option>
          <option value="Cash">Cash</option>
          <option value="Card">Card</option>
          <option value="Bank Transfer">Bank Transfer</option>
        </select>
        <select id="ph-status" class="form-control">
          <option value="">All Statuses</option>
          <option value="Completed">Completed</option>
          <option value="Reversed">Reversed</option>
        </select>
        <input id="ph-from" type="date" class="form-control" title="From Date" />
        <input id="ph-to" type="date" class="form-control" title="To Date" />
      </div>

      <div id="ph-table-area">${loadingHtml('Loading transactions...')}</div>
    </div>
  `;

  function buildParams(includePaging = true) {
    const p = new URLSearchParams();
    if (state.search) p.set('search', state.search);
    if (state.method) p.set('method', state.method);
    if (state.status) p.set('status', state.status);
    if (state.date_from) p.set('date_from', state.date_from);
    if (state.date_to) p.set('date_to', state.date_to);
    if (includePaging) {
      p.set('page', String(state.page));
      p.set('limit', '12');
    }
    return p.toString();
  }

  async function loadPayments() {
    const res = await api.get(`/api/payments?${buildParams(true)}`);
    const area = document.getElementById('ph-table-area');
    if (!area) return;

    if (!res.items.length) {
      area.innerHTML = `<div class="empty-state">${icon('history', 36)}<h3>No Transactions Found</h3><p>Adjust your date or method filters.</p></div>`;
      return;
    }

    area.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>TX ID</th>
              <th>Receipt No</th>
              <th>Student</th>
              <th>Payment Date</th>
              <th>Method</th>
              <th>Amount</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            ${res.items
              .map(
                (tx) => `
              <tr>
                <td>#${tx.id}</td>
                <td><strong>${esc(tx.receipt_no)}</strong></td>
                <td>${esc(tx.student_name)}<br><small style="color:var(--text-muted)">${esc(tx.admission_no)} &bull; ${esc(tx.class_name)}</small></td>
                <td>${fmtDate(tx.payment_date)}</td>
                <td>${esc(tx.payment_method)}<br><small style="color:var(--text-muted)">${esc(tx.transaction_reference || '-')}</small></td>
                <td style="font-weight:700;color:${tx.status === 'Reversed' ? 'var(--red)' : 'var(--emerald)'}">${fmtMoney(tx.total_amount)}</td>
                <td>${statusBadge(tx.status)}</td>
                <td>
                  <div class="actions-row" style="gap:5px">
                    <button class="btn btn-outline btn-icon" data-detail="${tx.id}" title="Details">${icon('eye', 14)}</button>
                    <button class="btn btn-outline btn-icon" data-receipt="${tx.id}" title="Open Receipt">${icon('printer', 14)}</button>
                    ${
                      canEdit('Admin') && tx.status === 'Completed'
                        ? `<button class="btn btn-outline btn-icon" data-reverse="${tx.id}" data-rno="${esc(tx.receipt_no)}" title="Reverse Transaction" style="color:var(--red)">${icon('rotateCcw', 14)}</button>`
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
        <span>Page ${res.page} of ${res.total_pages} (${res.total} total transactions)</span>
        <div class="actions-row">
          <button class="btn btn-outline btn-sm" id="ph-prev" ${res.page <= 1 ? 'disabled' : ''}>Previous</button>
          <button class="btn btn-outline btn-sm" id="ph-next" ${res.page >= res.total_pages ? 'disabled' : ''}>Next</button>
        </div>
      </div>
    `;

    document.getElementById('ph-prev')?.addEventListener('click', () => {
      state.page -= 1;
      loadPayments();
    });
    document.getElementById('ph-next')?.addEventListener('click', () => {
      state.page += 1;
      loadPayments();
    });

    area.querySelectorAll('[data-receipt]').forEach((btn) =>
      btn.addEventListener('click', () => navigate('receipts', { receiptId: Number(btn.dataset.receipt) }))
    );

    area.querySelectorAll('[data-detail]').forEach((btn) =>
      btn.addEventListener('click', async () => {
        const resDet = await api.get(`/api/payments/${btn.dataset.detail}`);
        const p = resDet.payment;
        openModal({
          title: `Transaction #${p.id} — ${p.receipt_no}`,
          size: 'modal-lg',
          bodyHtml: `
            <div class="receipt-meta-grid">
              <div><strong>Student:</strong> ${esc(p.student_name)} (${esc(p.admission_no)})</div>
              <div><strong>Class:</strong> ${esc(p.class_name)} - ${esc(p.section_name)}</div>
              <div><strong>Payment Date:</strong> ${fmtDate(p.payment_date)}</div>
              <div><strong>Method:</strong> ${esc(p.payment_method)} (${esc(p.transaction_reference || 'No Ref')})</div>
              <div><strong>Amount:</strong> <strong>${fmtMoney(p.total_amount)}</strong></div>
              <div><strong>Status:</strong> ${statusBadge(p.status)}</div>
              <div><strong>Received By:</strong> ${esc(p.received_by_name)}</div>
              <div><strong>Remarks:</strong> ${esc(p.remarks || '-')}</div>
            </div>
            <h4 style="margin:10px 0 8px;color:var(--navy)">Fee Allocations</h4>
            <div class="table-wrap" style="margin-bottom:14px">
              <table>
                <thead><tr><th>Fee Category</th><th>Due Date</th><th>Allocated Amount</th></tr></thead>
                <tbody>
                  ${p.allocations
                    .map((a) => `<tr><td>${esc(a.category_name)}</td><td>${fmtDate(a.due_date)}</td><td><strong>${fmtMoney(a.amount_allocated)}</strong></td></tr>`)
                    .join('')}
                </tbody>
              </table>
            </div>
            <h4 style="margin:10px 0 8px;color:var(--navy)">Audit Trail</h4>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Action</th><th>By</th><th>Details</th><th>Timestamp</th></tr></thead>
                <tbody>
                  ${resDet.audit_logs
                    .map((a) => `<tr><td><code>${esc(a.action)}</code></td><td>${esc(a.user_name || 'System')}</td><td>${esc(a.details)}</td><td>${esc(a.created_at)}</td></tr>`)
                    .join('')}
                </tbody>
              </table>
            </div>
          `,
          footerHtml: `<button class="btn btn-outline" id="td-close">Close</button><button class="btn btn-primary" id="td-rcpt">View Receipt</button>`,
        });
        document.getElementById('td-close').onclick = closeModal;
        document.getElementById('td-rcpt').onclick = () => {
          closeModal();
          navigate('receipts', { receiptId: p.id });
        };
      })
    );

    area.querySelectorAll('[data-reverse]').forEach((btn) =>
      btn.addEventListener('click', () => {
        openModal({
          title: `Reverse Transaction ${btn.dataset.rno}`,
          size: 'modal-sm',
          bodyHtml: `
            <p style="margin-top:0;color:var(--text-muted);font-size:13px">
              Financial records are never permanently deleted. Reversing marks this receipt as <strong>Reversed</strong>, recalculates student pending fees, and logs an audit entry.
            </p>
            <div class="form-group">
              <label class="form-label">Reversal Reason (Required) *</label>
              <textarea id="rev-reason" class="form-control" rows="3" placeholder="e.g. Duplicate entry or cheque bounced"></textarea>
            </div>
          `,
          footerHtml: `<button class="btn btn-outline" id="rev-cancel">Cancel</button><button class="btn btn-danger" id="rev-ok">Confirm Reversal</button>`,
        });
        document.getElementById('rev-cancel').onclick = closeModal;
        document.getElementById('rev-ok').onclick = async () => {
          const reason = document.getElementById('rev-reason').value.trim();
          if (reason.length < 4) {
            showToast('Please provide a reversal reason (at least 4 characters).', 'error');
            return;
          }
          try {
            const r = await api.post(`/api/payments/${btn.dataset.reverse}/reverse`, { reason });
            showToast(r.message);
            closeModal();
            loadPayments();
          } catch (err) {
            showToast(err.message, 'error');
          }
        };
      })
    );
  }

  let t;
  document.getElementById('ph-search').addEventListener('input', (e) => {
    clearTimeout(t);
    t = setTimeout(() => {
      state.search = e.target.value.trim();
      state.page = 1;
      loadPayments();
    }, 220);
  });
  document.getElementById('ph-method').addEventListener('change', (e) => {
    state.method = e.target.value;
    state.page = 1;
    loadPayments();
  });
  document.getElementById('ph-status').addEventListener('change', (e) => {
    state.status = e.target.value;
    state.page = 1;
    loadPayments();
  });
  document.getElementById('ph-from').addEventListener('change', (e) => {
    state.date_from = e.target.value;
    state.page = 1;
    loadPayments();
  });
  document.getElementById('ph-to').addEventListener('change', (e) => {
    state.date_to = e.target.value;
    state.page = 1;
    loadPayments();
  });
  document.getElementById('ph-export-csv').addEventListener('click', () => {
    api.download(`/api/payments/export?${buildParams(false)}`, 'edupay_payment_history.csv').catch((err) => showToast(err.message, 'error'));
  });

  await loadPayments();
}
