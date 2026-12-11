import { api } from '../api.js';
import { icon } from '../icons.js';
import { esc, fmtDate, fmtMoney, loadingHtml, showToast, statusBadge } from '../utils.js';

export async function renderReceiptsPage(container, { params = {} }) {
  container.innerHTML = loadingHtml('Loading receipts...');

  container.innerHTML = `
    <div class="page-header no-print">
      <div>
        <h1>Fee Receipts</h1>
        <p>Search, view, print, and download official PDF school fee receipts.</p>
      </div>
    </div>

    <div class="grid-2" style="grid-template-columns: 360px 1fr; align-items:start">
      <div class="card no-print">
        <div class="form-group">
          <label class="form-label">Search Receipt Number or Student</label>
          <input id="rc-search" class="form-control" placeholder="e.g. EDU-RCPT-2026-0001 or Aarav..." />
        </div>
        <div id="rc-list" style="display:flex;flex-direction:column;gap:8px;max-height:640px;overflow-y:auto">
          ${loadingHtml('Fetching receipts...')}
        </div>
      </div>

      <div id="rc-preview-pane">
        <div class="card empty-state">
          ${icon('receipt', 40)}
          <h3>Select a Receipt</h3>
          <p>Click any receipt from the list on the left to preview, print, or download as PDF.</p>
        </div>
      </div>
    </div>
  `;

  let activeId = params.receiptId || null;

  async function loadList() {
    const q = document.getElementById('rc-search').value.trim();
    const res = await api.get(`/api/receipts?search=${encodeURIComponent(q)}`);
    const list = document.getElementById('rc-list');
    if (!res.items.length) {
      list.innerHTML = `<div class="empty-state" style="padding:24px"><p>No receipts found.</p></div>`;
      return;
    }

    if (!activeId) activeId = res.items[0].id;

    list.innerHTML = res.items
      .map(
        (r) => `
      <button class="btn btn-outline" data-rc-id="${r.id}" style="width:100%;justify-content:space-between;text-align:left;padding:10px 12px;border-color:${Number(activeId) === r.id ? 'var(--sky)' : 'var(--border)'};background:${Number(activeId) === r.id ? '#f0f9ff' : '#fff'}">
        <div>
          <div style="font-weight:700;color:var(--navy)">${esc(r.receipt_no)}</div>
          <div style="font-size:12px;color:var(--text-muted)">${esc(r.student_name)} &bull; ${fmtDate(r.payment_date)}</div>
        </div>
        <div style="text-align:right">
          <div style="font-weight:700;color:${r.status === 'Reversed' ? 'var(--red)' : 'var(--emerald)'}">${fmtMoney(r.total_amount)}</div>
          <div style="font-size:11px">${esc(r.payment_method)}</div>
        </div>
      </button>
    `
      )
      .join('');

    list.querySelectorAll('[data-rc-id]').forEach((btn) =>
      btn.addEventListener('click', () => {
        activeId = Number(btn.dataset.rcId);
        loadList();
        loadReceiptDetail(activeId);
      })
    );
  }

  async function loadReceiptDetail(id) {
    const pane = document.getElementById('rc-preview-pane');
    pane.innerHTML = `<div class="card">${loadingHtml('Rendering official receipt...')}</div>`;
    const { receipt: r } = await api.get(`/api/receipts/${id}`);
    const sch = r.school || {};

    pane.innerHTML = `
      <div class="actions-row no-print" style="justify-content:flex-end;margin-bottom:12px">
        <button class="btn btn-outline" id="rc-print-btn">${icon('printer', 16)} Print Receipt</button>
        <button class="btn btn-primary" id="rc-pdf-btn">${icon('download', 16)} Download PDF</button>
      </div>

      <div class="receipt-paper">
        <div class="receipt-banner">
          <div style="display:flex;align-items:center;gap:14px">
            <div class="brand-badge" style="width:52px;height:52px;border:2px solid #fff">${icon('graduationCap', 28)}</div>
            <div>
              <div style="font-size:20px;font-weight:800">${esc(sch.school_name || 'EduPay Academy')}</div>
              <div style="font-size:12.5px;opacity:0.85">${esc(sch.school_address || '')}</div>
              <div style="font-size:12px;opacity:0.8">Phone: ${esc(sch.school_phone || '')} &nbsp;|&nbsp; Email: ${esc(sch.school_email || '')}</div>
            </div>
          </div>
          <div style="text-align:right">
            <div style="font-size:11px;text-transform:uppercase;opacity:0.8">Receipt Number</div>
            <div style="font-size:16px;font-weight:800">${esc(r.receipt_no)}</div>
          </div>
        </div>

        <div class="receipt-ribbon">
          <span>OFFICIAL SCHOOL FEE PAYMENT RECEIPT</span>
          <span>${statusBadge(r.status)}</span>
        </div>

        <div class="receipt-body">
          <div class="receipt-meta-grid">
            <div><strong>Student Name:</strong> ${esc(r.student_name)}</div>
            <div><strong>Payment Date:</strong> ${fmtDate(r.payment_date)}</div>
            <div><strong>Admission No:</strong> <code>${esc(r.admission_no)}</code></div>
            <div><strong>Payment Method:</strong> ${esc(r.payment_method)}</div>
            <div><strong>Class &amp; Section:</strong> ${esc(r.class_name)} - ${esc(r.section_name)}</div>
            <div><strong>Transaction Ref:</strong> ${esc(r.transaction_reference || 'N/A')}</div>
            <div><strong>Father's Name:</strong> ${esc(r.father_name)}</div>
            <div><strong>Academic Year:</strong> ${esc(sch.academic_year || '2026-27')}</div>
            <div><strong>Received By:</strong> ${esc(r.received_by_name)}</div>
            <div><strong>Remarks:</strong> ${esc(r.remarks || '-')}</div>
          </div>

          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>Fee Category</th>
                  <th>Due Date</th>
                  <th>Assigned Fee</th>
                  <th>Amount Paid Now</th>
                </tr>
              </thead>
              <tbody>
                ${r.allocations
                  .map(
                    (a, idx) => `
                  <tr>
                    <td>${idx + 1}</td>
                    <td><strong>${esc(a.category_name)}</strong> <small style="color:var(--text-muted)">(${esc(a.frequency)})</small></td>
                    <td>${fmtDate(a.due_date)}</td>
                    <td>${fmtMoney(a.assignment_total)}</td>
                    <td><strong>${fmtMoney(a.amount_allocated)}</strong></td>
                  </tr>
                `
                  )
                  .join('')}
              </tbody>
            </table>
          </div>

          <div class="receipt-summary-box">
            <div class="receipt-summary-row">
              <span>Total Assigned Fees:</span>
              <strong>${fmtMoney(r.student_total_fees)}</strong>
            </div>
            <div class="receipt-summary-row">
              <span>Previously Paid Amount:</span>
              <span>${fmtMoney(r.previously_paid)}</span>
            </div>
            <div class="receipt-summary-row" style="color:var(--emerald);font-weight:700">
              <span>Current Payment Amount:</span>
              <span>${fmtMoney(r.total_amount)}</span>
            </div>
            <div class="receipt-summary-row" style="border-top:1px solid var(--border);margin-top:6px;padding-top:8px;font-weight:800;color:${r.remaining_balance > 0 ? 'var(--red)' : 'var(--emerald)'}">
              <span>Remaining Balance:</span>
              <span>${fmtMoney(r.remaining_balance)}</span>
            </div>
          </div>

          <div class="receipt-signatures">
            <div class="sig-line">Parent / Student Signature</div>
            <div class="sig-line" style="color:var(--navy);font-weight:700">Authorized Signatory</div>
          </div>
          <p style="text-align:center;font-size:11.5px;color:var(--text-muted);margin:20px 0 0">
            This is a computer-generated receipt issued by EduPay Billing Management System.
          </p>
        </div>
      </div>
    `;

    document.getElementById('rc-print-btn').addEventListener('click', () => window.print());
    document.getElementById('rc-pdf-btn').addEventListener('click', () => {
      api.download(`/api/receipts/${r.id}/pdf`, `${r.receipt_no}.pdf`).catch((err) => showToast(err.message, 'error'));
    });
  }

  let timer;
  document.getElementById('rc-search').addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(loadList, 220);
  });

  await loadList();
  if (activeId) {
    await loadReceiptDetail(activeId);
  }
}
