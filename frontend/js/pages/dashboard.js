import { api } from '../api.js';
import { drawBarChart, drawDonutChart, drawGroupedBarChart, drawLineChart } from '../charts.js';
import { icon } from '../icons.js';
import { esc, fmtDate, fmtMoney, loadingHtml, statusBadge } from '../utils.js';

export async function renderDashboardPage(container, { navigate, canEdit }) {
  container.innerHTML = loadingHtml('Loading dashboard analytics...');
  const data = await api.get('/api/dashboard');
  const { stats, charts, recent_transactions, recent_students, upcoming_dues } = data;

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Admin Dashboard</h1>
        <p>Live overview of school fee collections, pending balances, and student billing.</p>
      </div>
      <div class="actions-row">
        <button class="btn btn-outline" id="qa-pending">${icon('alertCircle', 16)} Pending Fees</button>
        <button class="btn btn-outline" id="qa-add-student">${icon('plus', 16)} Add Student</button>
        <button class="btn btn-sky" id="qa-collect">${icon('creditCard', 16)} Collect Fee</button>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Total Active Students</div>
          <div class="kpi-value">${stats.total_students}</div>
          <div class="kpi-sub">${stats.students_with_pending} with pending fees</div>
        </div>
        <div class="kpi-icon blue">${icon('users', 24)}</div>
      </div>
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Total Fees Collected</div>
          <div class="kpi-value" style="color:var(--emerald)">${fmtMoney(stats.total_collected)}</div>
          <div class="kpi-sub">Out of ${fmtMoney(stats.total_billed)} billed</div>
        </div>
        <div class="kpi-icon green">${icon('wallet', 24)}</div>
      </div>
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Total Pending Fees</div>
          <div class="kpi-value" style="color:var(--red)">${fmtMoney(stats.total_pending)}</div>
          <div class="kpi-sub">${stats.overdue_students} overdue student(s)</div>
        </div>
        <div class="kpi-icon red">${icon('alertCircle', 24)}</div>
      </div>
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Total Transactions</div>
          <div class="kpi-value">${stats.total_transactions}</div>
          <div class="kpi-sub">Completed fee receipts</div>
        </div>
        <div class="kpi-icon navy">${icon('receipt', 24)}</div>
      </div>
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Students with Pending Dues</div>
          <div class="kpi-value">${stats.students_with_pending}</div>
          <div class="kpi-sub">Unpaid, partial or overdue</div>
        </div>
        <div class="kpi-icon amber">${icon('calendar', 24)}</div>
      </div>
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Today's Collection</div>
          <div class="kpi-value" style="color:var(--sky)">${fmtMoney(stats.todays_collection)}</div>
          <div class="kpi-sub">Collected on ${fmtDate(new Date().toISOString().slice(0, 10))}</div>
        </div>
        <div class="kpi-icon blue">${icon('trendingUp', 24)}</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Monthly Fee Collection</h3>
          <span class="badge badge-blue">Last 8 Months</span>
        </div>
        <div class="chart-box"><canvas id="chart-monthly"></canvas></div>
      </div>
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Paid vs Unpaid Students</h3>
          <span class="badge badge-slate">Student Breakdown</span>
        </div>
        <div class="chart-box"><canvas id="chart-donut"></canvas></div>
      </div>
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Class-Wise Fee Collection</h3>
          <span class="badge badge-blue">Collected vs Pending</span>
        </div>
        <div class="chart-box"><canvas id="chart-classwise"></canvas></div>
      </div>
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Monthly Revenue Trends</h3>
          <span class="badge badge-green">Collection Trajectory</span>
        </div>
        <div class="chart-box"><canvas id="chart-trends"></canvas></div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Recent Payment Transactions</h3>
          <button class="btn btn-outline btn-sm" id="dash-view-payments">View All</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Receipt</th><th>Student</th><th>Date</th><th>Method</th><th>Amount</th></tr>
            </thead>
            <tbody>
              ${
                recent_transactions.length
                  ? recent_transactions
                      .map(
                        (tx) => `
                  <tr>
                    <td><strong>${esc(tx.receipt_no)}</strong></td>
                    <td>${esc(tx.student_name)}<br><small style="color:var(--text-muted)">${esc(tx.class_name)}</small></td>
                    <td>${fmtDate(tx.payment_date)}</td>
                    <td>${esc(tx.payment_method)}</td>
                    <td style="font-weight:700;color:${tx.status === 'Reversed' ? 'var(--red)' : 'var(--emerald)'}">${fmtMoney(tx.total_amount)}</td>
                  </tr>
                `
                      )
                      .join('')
                  : `<tr><td colspan="5" style="text-align:center;padding:24px;color:var(--text-muted)">No transactions recorded yet.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Upcoming &amp; Overdue Fee Due Dates</h3>
          <button class="btn btn-outline btn-sm" id="dash-view-pending">Collect</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Student</th><th>Category</th><th>Due Date</th><th>Pending</th><th>Status</th></tr>
            </thead>
            <tbody>
              ${
                upcoming_dues.length
                  ? upcoming_dues
                      .map(
                        (du) => `
                  <tr>
                    <td><strong>${esc(du.student_name)}</strong><br><small style="color:var(--text-muted)">${esc(du.class_name)}</small></td>
                    <td>${esc(du.category_name)}</td>
                    <td>${fmtDate(du.due_date)}</td>
                    <td><strong>${fmtMoney(du.pending_amount)}</strong></td>
                    <td>${statusBadge(du.status)}</td>
                  </tr>
                `
                      )
                      .join('')
                  : `<tr><td colspan="5" style="text-align:center;padding:24px;color:var(--text-muted)">All student fees are settled!</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">Recently Registered Students</h3>
        <button class="btn btn-outline btn-sm" id="dash-view-students">Manage Students</button>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>Admission No</th><th>Student Name</th><th>Class &amp; Section</th><th>Admission Date</th><th>Status</th></tr>
          </thead>
          <tbody>
            ${recent_students
              .map(
                (st) => `
                <tr>
                  <td><code>${esc(st.admission_no)}</code></td>
                  <td><strong>${esc(st.name)}</strong></td>
                  <td>${esc(st.class_name)} - ${esc(st.section_name)}</td>
                  <td>${fmtDate(st.admission_date)}</td>
                  <td>${statusBadge(st.status)}</td>
                </tr>
              `
              )
              .join('')}
          </tbody>
        </table>
      </div>
    </div>
  `;

  // Render charts
  const renderAllCharts = () => {
    drawBarChart(
      document.getElementById('chart-monthly'),
      charts.monthly_collection.map((x) => x.label),
      charts.monthly_collection.map((x) => x.amount)
    );
    const pvu = charts.paid_vs_unpaid;
    drawDonutChart(document.getElementById('chart-donut'), [
      { label: 'Paid', value: pvu.paid, color: '#16a34a' },
      { label: 'Partially Paid', value: pvu.partially_paid, color: '#f59e0b' },
      { label: 'Unpaid', value: pvu.unpaid, color: '#0284c7' },
      { label: 'Overdue', value: pvu.overdue, color: '#dc2626' },
    ]);
    drawGroupedBarChart(
      document.getElementById('chart-classwise'),
      charts.class_wise_collection.map((x) => x.class_name),
      charts.class_wise_collection.map((x) => x.collected),
      charts.class_wise_collection.map((x) => x.pending)
    );
    drawLineChart(
      document.getElementById('chart-trends'),
      charts.revenue_trends.map((x) => x.label),
      charts.revenue_trends.map((x) => x.amount)
    );
  };

  requestAnimationFrame(renderAllCharts);
  window.addEventListener('resize', renderAllCharts, { once: false });

  document.getElementById('qa-collect').addEventListener('click', () => navigate('fee-collection'));
  document.getElementById('qa-pending').addEventListener('click', () => navigate('pending-fees'));
  document.getElementById('qa-add-student').addEventListener('click', () => navigate('students', { openNew: canEdit('Admin') }));
  document.getElementById('dash-view-payments').addEventListener('click', () => navigate('payment-history'));
  document.getElementById('dash-view-pending').addEventListener('click', () => navigate('pending-fees'));
  document.getElementById('dash-view-students').addEventListener('click', () => navigate('students'));
}
