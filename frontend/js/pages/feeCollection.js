import { api } from '../api.js';
import { icon } from '../icons.js';
import { esc, fmtDate, fmtMoney, loadingHtml, showToast, statusBadge, todayISO } from '../utils.js';

export async function renderFeeCollectionPage(container, { navigate, canEdit, params = {} }) {
  container.innerHTML = loadingHtml('Loading fee collection counter...');
  const initialStudentsRes = await api.get('/api/students?limit=20&status=Active');

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Fee Collection &amp; Billing</h1>
        <p>Search a student by admission number or name to collect full or partial fee installments.</p>
      </div>
    </div>

    <div class="card" style="margin-bottom:18px">
      <div class="form-group" style="margin-bottom:8px">
        <label class="form-label">Search Student (Name or Admission Number)</label>
        <div class="actions-row">
          <input id="fc-search" class="form-control" style="flex:1" placeholder="Type student name or admission no (e.g. ADM-2026-002 or Ananya)..." />
          <button class="btn btn-primary" id="fc-search-btn">${icon('search', 16)} Search</button>
        </div>
      </div>
      <div id="fc-search-results" style="display:flex;flex-wrap:wrap;gap:8px;margin-top:10px"></div>
    </div>

    <div id="fc-workspace">
      <div class="card empty-state">
        ${icon('creditCard', 38)}
        <h3>Select a Student to Begin Billing</h3>
        <p>Pick a student from the quick list above or search by admission number.</p>
      </div>
    </div>
  `;

  let currentBilling = null;

  function renderStudentChips(students) {
    const box = document.getElementById('fc-search-results');
    if (!students.length) {
      box.innerHTML = `<span style="color:var(--text-muted);font-size:13px">No active students matched your search.</span>`;
      return;
    }
    box.innerHTML = students
      .slice(0, 10)
      .map(
        (s) => `
      <button class="btn btn-outline btn-sm" data-pick-stu="${s.id}" style="border-color:${s.pending_balance > 0 ? '#bae6fd' : '#cbd5e1'}">
        <strong>${esc(s.name)}</strong>
        <span style="color:var(--text-muted)">(${esc(s.admission_no)})</span>
        ${
          s.pending_balance > 0
            ? `<span class="badge badge-amber" style="margin-left:4px">${fmtMoney(s.pending_balance)} due</span>`
            : `<span class="badge badge-green" style="margin-left:4px">Paid</span>`
        }
      </button>
    `
      )
      .join('');
    box.querySelectorAll('[data-pick-stu]').forEach((btn) =>
      btn.addEventListener('click', () => loadStudentBilling(Number(btn.dataset.pickStu)))
    );
  }

  async function searchStudents() {
    const q = document.getElementById('fc-search').value.trim();
    const res = await api.get(`/api/students?status=Active&limit=12&search=${encodeURIComponent(q)}`);
    renderStudentChips(res.items);
  }

  async function loadStudentBilling(studentId) {
    const ws = document.getElementById('fc-workspace');
    ws.innerHTML = loadingHtml('Fetching student fee ledger...');
    const data = await api.get(`/api/billing/student/${studentId}`);
    currentBilling = data;
    const { student: st, fee_summary: fs } = data;
    const unpaidItems = fs.assignments.filter((a) => a.pending_amount > 0);

    ws.innerHTML = `
      <div class="kpi-grid" style="margin-bottom:18px">
        <div class="kpi-card">
          <div>
            <div class="kpi-label">Total Assigned Fees</div>
            <div class="kpi-value">${fmtMoney(fs.total_fees)}</div>
            <div class="kpi-sub">${esc(st.name)} (${esc(st.admission_no)})</div>
          </div>
          <div class="kpi-icon navy">${icon('listChecks', 22)}</div>
        </div>
        <div class="kpi-card">
          <div>
            <div class="kpi-label">Amount Already Paid</div>
            <div class="kpi-value" style="color:var(--emerald)">${fmtMoney(fs.paid_amount)}</div>
            <div class="kpi-sub">Class ${esc(st.class_name)} - ${esc(st.section_name)}</div>
          </div>
          <div class="kpi-icon green">${icon('checkCircle', 22)}</div>
        </div>
        <div class="kpi-card">
          <div>
            <div class="kpi-label">Pending Balance</div>
            <div class="kpi-value" style="color:${fs.remaining_balance > 0 ? 'var(--red)' : 'var(--emerald)'}">${fmtMoney(fs.remaining_balance)}</div>
            <div class="kpi-sub">${unpaidItems.length} pending fee item(s)</div>
          </div>
          <div class="kpi-icon ${fs.remaining_balance > 0 ? 'red' : 'green'}">${icon('wallet', 22)}</div>
        </div>
      </div>

      <div class="grid-2" style="align-items:start">
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Fee Ledger Breakdown</h3>
            <span class="badge badge-blue">${esc(st.class_name)} - ${esc(st.section_name)}</span>
          </div>
          <div style="font-size:12.5px;color:var(--text-muted);margin-bottom:12px">
            Father: <strong>${esc(st.father_name)}</strong> &bull; Phone: <strong>${esc(st.phone)}</strong>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr><th>Fee Category</th><th>Due Date</th><th>Total</th><th>Paid</th><th>Pending</th><th>Status</th></tr>
              </thead>
              <tbody>
                ${
                  fs.assignments.length
                    ? fs.assignments
                        .map(
                          (a) => `
                    <tr>
                      <td><strong>${esc(a.category_name)}</strong><br><small style="color:var(--text-muted)">${esc(a.frequency)}</small></td>
                      <td>${fmtDate(a.due_date)}</td>
                      <td>${fmtMoney(a.total_amount)}</td>
                      <td style="color:var(--emerald)">${fmtMoney(a.paid_amount)}</td>
                      <td style="font-weight:700;color:${a.pending_amount > 0 ? 'var(--red)' : 'var(--emerald)'}">${fmtMoney(a.pending_amount)}</td>
                      <td>${statusBadge(a.status)}</td>
                    </tr>`
                        )
                        .join('')
                    : `<tr><td colspan="6" style="text-align:center;padding:24px;color:var(--text-muted)">No fee structures assigned to this student.</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Collect Fee Payment</h3>
          </div>
          ${
            fs.remaining_balance <= 0
              ? `<div class="empty-state" style="padding:28px">
                   <div style="color:var(--emerald)">${icon('checkCircle', 40)}</div>
                   <h3>All Fees Paid!</h3>
                   <p>${esc(st.name)} has zero pending dues.</p>
                   <button class="btn btn-outline btn-sm" id="fc-view-receipts">View Receipts</button>
                 </div>`
              : !canEdit('Accountant')
                ? `<div class="empty-state"><p>Viewer accounts cannot record payments.</p></div>`
                : `
              <form id="collect-form">
                <div class="form-group">
                  <label class="form-label">Fee Category / Allocation Mode *</label>
                  <select id="pay-assignment" class="form-control">
                    <option value="">Auto-allocate across pending fees (Oldest Due First) — Max ${fmtMoney(fs.remaining_balance)}</option>
                    ${unpaidItems
                      .map(
                        (a) => `<option value="${a.id}">${esc(a.category_name)} (Due ${fmtDate(a.due_date)}) — Pending ${fmtMoney(a.pending_amount)}</option>`
                      )
                      .join('')}
                  </select>
                </div>

                <div class="form-grid">
                  <div class="form-group">
                    <label class="form-label">Payment Amount *</label>
                    <input id="pay-amount" type="number" step="0.01" min="1" max="${fs.remaining_balance}" class="form-control" value="${fs.remaining_balance.toFixed(2)}" required />
                  </div>
                  <div class="form-group">
                    <label class="form-label">Payment Date *</label>
                    <input id="pay-date" type="date" class="form-control" value="${todayISO()}" required />
                  </div>
                </div>

                <div class="actions-row" style="margin-bottom:12px">
                  <button type="button" class="btn btn-outline btn-sm" id="btn-fill-full">Full Due (${fmtMoney(fs.remaining_balance)})</button>
                  <button type="button" class="btn btn-outline btn-sm" id="btn-fill-half">50% Installment</button>
                </div>

                <div class="form-grid">
                  <div class="form-group">
                    <label class="form-label">Payment Method *</label>
                    <select id="pay-method" class="form-control" required>
                      <option value="UPI">UPI</option>
                      <option value="Cash">Cash</option>
                      <option value="Card">Card</option>
                      <option value="Bank Transfer">Bank Transfer</option>
                    </select>
                  </div>
                  <div class="form-group">
                    <label class="form-label">Transaction Reference</label>
                    <input id="pay-ref" class="form-control" placeholder="UTR / Cheque / Auth Code" />
                  </div>
                </div>

                <div class="form-group">
                  <label class="form-label">Remarks</label>
                  <input id="pay-remarks" class="form-control" placeholder="Optional installment note" />
                </div>

                <div style="background:#f0f9ff;border:1px solid #bae6fd;border-radius:10px;padding:12px 14px;margin-bottom:14px;font-size:13px">
                  <div style="display:flex;justify-content:space-between">
                    <span>Current Pending Balance:</span>
                    <strong>${fmtMoney(fs.remaining_balance)}</strong>
                  </div>
                  <div style="display:flex;justify-content:space-between;margin-top:4px">
                    <span>Balance After This Payment:</span>
                    <strong id="live-remaining" style="color:var(--emerald)">${fmtMoney(0)}</strong>
                  </div>
                </div>

                <div id="pay-error" class="form-error" style="display:none;margin-bottom:10px"></div>

                <button type="submit" id="pay-submit-btn" class="btn btn-emerald" style="width:100%;padding:11px">
                  ${icon('receipt', 17)} Record Payment &amp; Generate Receipt
                </button>
              </form>
            `
          }
        </div>
      </div>
    `;

    document.getElementById('fc-view-receipts')?.addEventListener('click', () => navigate('receipts'));

    const assignEl = document.getElementById('pay-assignment');
    const amtEl = document.getElementById('pay-amount');
    const liveEl = document.getElementById('live-remaining');
    const errEl = document.getElementById('pay-error');

    const getMaxAllowed = () => {
      const aid = assignEl?.value;
      if (!aid) return fs.remaining_balance;
      const item = unpaidItems.find((x) => String(x.id) === String(aid));
      return item ? item.pending_amount : fs.remaining_balance;
    };

    const syncLiveCalc = () => {
      const val = Number(amtEl.value || 0);
      const after = Math.max(0, fs.remaining_balance - val);
      liveEl.textContent = fmtMoney(after);
      liveEl.style.color = after > 0 ? 'var(--amber)' : 'var(--emerald)';
    };

    assignEl?.addEventListener('change', () => {
      const m = getMaxAllowed();
      amtEl.max = String(m);
      amtEl.value = m.toFixed(2);
      syncLiveCalc();
    });

    amtEl?.addEventListener('input', syncLiveCalc);
    document.getElementById('btn-fill-full')?.addEventListener('click', () => {
      const m = getMaxAllowed();
      amtEl.value = m.toFixed(2);
      syncLiveCalc();
    });
    document.getElementById('btn-fill-half')?.addEventListener('click', () => {
      const m = getMaxAllowed();
      amtEl.value = (m / 2).toFixed(2);
      syncLiveCalc();
    });

    document.getElementById('collect-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      errEl.style.display = 'none';
      const val = Number(amtEl.value);
      const maxAllowed = getMaxAllowed();
      if (!val || val <= 0) {
        errEl.textContent = 'Please enter a valid payment amount greater than zero.';
        errEl.style.display = 'block';
        return;
      }
      if (val > maxAllowed + 0.001) {
        errEl.textContent = `Amount exceeds pending limit (${fmtMoney(maxAllowed)}).`;
        errEl.style.display = 'block';
        return;
      }

      const btn = document.getElementById('pay-submit-btn');
      btn.disabled = true;
      try {
        const res = await api.post('/api/payments', {
          student_id: st.id,
          student_fee_assignment_id: assignEl.value ? Number(assignEl.value) : null,
          amount: val.toFixed(2),
          payment_date: document.getElementById('pay-date').value,
          payment_method: document.getElementById('pay-method').value,
          transaction_reference: document.getElementById('pay-ref').value.trim(),
          remarks: document.getElementById('pay-remarks').value.trim(),
        });
        showToast(`Payment recorded! Receipt ${res.receipt.receipt_no} generated.`);
        navigate('receipts', { receiptId: res.receipt.id });
      } catch (err) {
        errEl.textContent = err.message;
        errEl.style.display = 'block';
        btn.disabled = false;
      }
    });
  }

  let t;
  document.getElementById('fc-search').addEventListener('input', () => {
    clearTimeout(t);
    t = setTimeout(searchStudents, 220);
  });
  document.getElementById('fc-search-btn').addEventListener('click', searchStudents);

  renderStudentChips(initialStudentsRes.items);
  if (params.studentId) {
    await loadStudentBilling(params.studentId);
  }
}
