import { api } from '../api.js';
import { icon } from '../icons.js';
import { esc, fmtMoney, loadingHtml, showToast } from '../utils.js';

const REPORT_TYPES = [
  { id: 'daily', label: 'Daily Collection' },
  { id: 'weekly', label: 'Weekly Collection' },
  { id: 'monthly', label: 'Monthly Collection' },
  { id: 'yearly', label: 'Yearly Collection' },
  { id: 'class_wise', label: 'Class-Wise Fee' },
  { id: 'student_wise', label: 'Student-Wise Fee' },
  { id: 'pending', label: 'Pending Fee Report' },
  { id: 'payment_method', label: 'Payment Method Report' },
];

export async function renderReportsPage(container) {
  container.innerHTML = loadingHtml('Loading reports...');
  const clsRes = await api.get('/api/classes');
  const classes = clsRes.items;

  let activeType = 'monthly';

  container.innerHTML = `
    <div class="page-header no-print">
      <div>
        <h1>Reports &amp; Analytics</h1>
        <p>Generate real-time database reports and export to PDF, Excel (.xlsx), CSV, or Print.</p>
      </div>
      <div class="actions-row">
        <button class="btn btn-outline" id="rep-print">${icon('printer', 16)} Print</button>
        <button class="btn btn-outline" id="rep-csv">${icon('download', 16)} Export CSV</button>
        <button class="btn btn-outline" id="rep-xlsx">${icon('download', 16)} Export Excel</button>
        <button class="btn btn-primary" id="rep-pdf">${icon('download', 16)} Export PDF</button>
      </div>
    </div>

    <div class="tabs no-print" id="rep-tabs">
      ${REPORT_TYPES.map(
        (rt) => `<button class="tab-btn ${rt.id === activeType ? 'active' : ''}" data-rtype="${rt.id}">${esc(rt.label)}</button>`
      ).join('')}
    </div>

    <div class="card no-print" style="margin-bottom:18px">
      <div class="filter-bar" style="margin-bottom:0">
        <div>
          <label class="form-label" style="font-size:11px;display:block;margin-bottom:3px">From Date</label>
          <input id="rep-from" type="date" class="form-control" />
        </div>
        <div>
          <label class="form-label" style="font-size:11px;display:block;margin-bottom:3px">To Date</label>
          <input id="rep-to" type="date" class="form-control" />
        </div>
        <div>
          <label class="form-label" style="font-size:11px;display:block;margin-bottom:3px">Filter by Class</label>
          <select id="rep-class" class="form-control">
            <option value="">All Classes</option>
            ${classes.map((c) => `<option value="${c.id}">${esc(c.class_name)}</option>`).join('')}
          </select>
        </div>
        <div style="align-self:flex-end">
          <button class="btn btn-sky" id="rep-run">Run Report</button>
          <button class="btn btn-outline" id="rep-clear">Reset Filters</button>
        </div>
      </div>
    </div>

    <div class="card" id="rep-output">${loadingHtml()}</div>
  `;

  function buildQuery(extra = {}) {
    const p = new URLSearchParams({
      type: activeType,
      date_from: document.getElementById('rep-from').value,
      date_to: document.getElementById('rep-to').value,
      class_id: document.getElementById('rep-class').value,
      ...extra,
    });
    return p.toString();
  }

  async function runReport() {
    const out = document.getElementById('rep-output');
    out.innerHTML = loadingHtml('Generating report from database...');
    const res = await api.get(`/api/reports?${buildQuery()}`);
    const moneyCols = new Set(['Amount', 'Total Collected', 'Total Billed', 'Pending Balance', 'Total Fees', 'Paid Amount', 'Pending Amount', 'Average Payment']);

    out.innerHTML = `
      <div class="card-header">
        <div>
          <h3 class="card-title">${esc(res.title)}</h3>
          <div style="font-size:12px;color:var(--text-muted)">Period: ${esc(res.date_from)} to ${esc(res.date_to)} &bull; ${res.record_count} record(s)</div>
        </div>
        <div style="text-align:right">
          <div style="font-size:11.5px;color:var(--text-muted)">Summary Total</div>
          <div style="font-size:20px;font-weight:800;color:var(--navy)">${fmtMoney(res.summary_total)}</div>
        </div>
      </div>

      ${
        res.rows.length
          ? `<div class="table-wrap">
               <table>
                 <thead>
                   <tr>${res.columns.map((c) => `<th>${esc(c)}</th>`).join('')}</tr>
                 </thead>
                 <tbody>
                   ${res.rows
                     .map(
                       (row) => `
                     <tr>
                       ${row
                         .map((cell, ci) => {
                           const colName = res.columns[ci];
                           if (moneyCols.has(colName)) return `<td><strong>${fmtMoney(cell)}</strong></td>`;
                           return `<td>${esc(cell)}</td>`;
                         })
                         .join('')}
                     </tr>
                   `
                     )
                     .join('')}
                 </tbody>
               </table>
             </div>`
          : `<div class="empty-state">${icon('barChart', 36)}<h3>No Data for Selected Filters</h3><p>Try widening the date range or selecting All Classes.</p></div>`
      }
    `;
  }

  document.getElementById('rep-tabs').querySelectorAll('[data-rtype]').forEach((btn) =>
    btn.addEventListener('click', () => {
      activeType = btn.dataset.rtype;
      document.getElementById('rep-tabs').querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      runReport();
    })
  );

  document.getElementById('rep-run').addEventListener('click', runReport);
  document.getElementById('rep-clear').addEventListener('click', () => {
    document.getElementById('rep-from').value = '';
    document.getElementById('rep-to').value = '';
    document.getElementById('rep-class').value = '';
    runReport();
  });

  document.getElementById('rep-print').addEventListener('click', () => window.print());
  document.getElementById('rep-csv').addEventListener('click', () =>
    api.download(`/api/reports/export?${buildQuery({ format: 'csv' })}`, `edupay_${activeType}.csv`).catch((e) => showToast(e.message, 'error'))
  );
  document.getElementById('rep-xlsx').addEventListener('click', () =>
    api.download(`/api/reports/export?${buildQuery({ format: 'xlsx' })}`, `edupay_${activeType}.xlsx`).catch((e) => showToast(e.message, 'error'))
  );
  document.getElementById('rep-pdf').addEventListener('click', () =>
    api.download(`/api/reports/export?${buildQuery({ format: 'pdf' })}`, `edupay_${activeType}.pdf`).catch((e) => showToast(e.message, 'error'))
  );

  await runReport();
}
