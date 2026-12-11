import { api, setToken } from '../api.js';
import { icon } from '../icons.js';
import { esc, openModal, closeModal, showToast } from '../utils.js';

export function renderLoginPage(root, { onLoginSuccess }) {
  root.innerHTML = `
    <div class="login-shell">
      <div class="login-hero">
        <div class="brand-lockup">
          <div class="brand-badge">${icon('graduationCap', 26)}</div>
          <div>
            <div class="brand-title">EduPay Billing</div>
            <div class="brand-sub">School Fees &amp; Billing Management System</div>
          </div>
        </div>

        <div class="hero-copy">
          <h1>Smart, Transparent School Fee &amp; Billing Operations.</h1>
          <p>
            Manage student enrollment, class-wise fee structures, installment billing,
            instant PDF receipts, overdue tracking, and financial audit trails in one unified platform.
          </p>
          <div class="hero-features">
            <div class="hero-feat">
              ${icon('creditCard', 18)}
              <div><strong>Installment Billing</strong><br />Full, partial &amp; category-wise payments</div>
            </div>
            <div class="hero-feat">
              ${icon('receipt', 18)}
              <div><strong>Instant PDF Receipts</strong><br />Auto-numbered printable fee receipts</div>
            </div>
            <div class="hero-feat">
              ${icon('barChart', 18)}
              <div><strong>Live Analytics</strong><br />Class-wise, monthly &amp; pending reports</div>
            </div>
            <div class="hero-feat">
              ${icon('shield', 18)}
              <div><strong>ACID &amp; Audit Safe</strong><br />Immutable ledger with reversal trail</div>
            </div>
          </div>
        </div>

        <div style="font-size:12.5px;opacity:0.75;display:flex;align-items:center;justify-content:space-between;gap:12px;">
          <span>EduPay DBMS Academic Project &bull; Hosted by Mohit Patel</span>
          <button type="button" id="replay-intro-btn" style="background:rgba(255,255,255,0.12);border:1px solid rgba(255,255,255,0.22);color:#e0f2fe;border-radius:999px;padding:5px 12px;font-size:12px;cursor:pointer;">
            &#9654; Replay Intro
          </button>
        </div>
      </div>

      <div class="login-form-pane">
        <div class="login-card">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:18px">
            <div class="brand-badge" style="width:40px;height:40px">${icon('graduationCap', 22)}</div>
            <div>
              <div style="font-weight:800;font-size:17px;color:var(--navy)">EduPay Admin Portal</div>
              <div style="font-size:12px;color:var(--text-muted)">Authorized School Staff Sign-In</div>
            </div>
          </div>

          <h2>Welcome Back</h2>
          <p class="subtitle">Sign in with your administrator or accountant credentials.</p>

          <form id="login-form" novalidate>
            <div class="form-group">
              <label class="form-label" for="login-email">Email Address</label>
              <input id="login-email" type="email" class="form-control" placeholder="admin@edupay.edu" required autocomplete="username" />
            </div>

            <div class="form-group">
              <label class="form-label" for="login-password">Password</label>
              <div class="input-with-btn">
                <input id="login-password" type="password" class="form-control" placeholder="Enter your password" required autocomplete="current-password" />
                <button type="button" id="toggle-pw-btn" class="input-icon-btn" aria-label="Show password">
                  ${icon('eye', 18)}
                </button>
              </div>
            </div>

            <div style="display:flex;align-items:center;justify-content:space-between;margin:10px 0 18px;font-size:13px">
              <label style="display:flex;align-items:center;gap:7px;cursor:pointer;color:var(--text-muted)">
                <input type="checkbox" id="login-remember" checked />
                <span>Remember me</span>
              </label>
              <button type="button" id="forgot-pw-btn" style="background:none;border:none;color:var(--sky);font-weight:600;cursor:pointer;padding:0">
                Forgot password?
              </button>
            </div>

            <div id="login-error" class="form-error" style="display:none;margin-bottom:12px"></div>

            <button type="submit" id="login-submit-btn" class="btn btn-primary" style="width:100%;padding:11px 16px;font-size:14.5px">
              <span id="login-btn-text">Sign In to Dashboard</span>
            </button>
          </form>

          <div class="demo-box">
            <div class="demo-box-header">
              <span>Demo Admin Credentials</span>
              <button type="button" id="fill-demo-btn" class="btn btn-outline btn-sm" style="padding:3px 9px;font-size:11.5px">Auto-fill</button>
            </div>
            <div>Email: <code>admin@edupay.edu</code> &nbsp;|&nbsp; Password: <code>Admin@123</code></div>
            <div style="margin-top:4px;color:var(--text-muted);font-size:11.5px">
              Accountant: <code>accounts@edupay.edu</code> / <code>Accounts@123</code>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;

  const emailEl = document.getElementById('login-email');
  const pwEl = document.getElementById('login-password');
  const toggleBtn = document.getElementById('toggle-pw-btn');
  const errEl = document.getElementById('login-error');
  const submitBtn = document.getElementById('login-submit-btn');
  const btnText = document.getElementById('login-btn-text');

  toggleBtn.addEventListener('click', () => {
    const isPw = pwEl.type === 'password';
    pwEl.type = isPw ? 'text' : 'password';
    toggleBtn.innerHTML = icon(isPw ? 'eyeOff' : 'eye', 18);
  });

  document.getElementById('fill-demo-btn').addEventListener('click', () => {
    emailEl.value = 'admin@edupay.edu';
    pwEl.value = 'Admin@123';
    errEl.style.display = 'none';
  });

  document.getElementById('replay-intro-btn')?.addEventListener('click', () => {
    if (window.replayEduPayIntro) window.replayEduPayIntro();
  });

  document.getElementById('forgot-pw-btn').addEventListener('click', () => {
    openModal({
      title: 'Password Recovery Policy',
      size: 'modal-sm',
      bodyHtml: `
        <p style="margin-top:0;color:var(--text-muted)">
          For financial security, EduPay administrator and accountant passwords are stored as salted cryptographic hashes and cannot be recovered in plain text.
        </p>
        <p style="margin-bottom:0">
          Please contact your Super Admin (<strong>Mohit Patel</strong>) to reset your password under <strong>User Management</strong>, or use the seeded demo account <code>admin@edupay.edu</code> / <code>Admin@123</code> for project demonstration.
        </p>
      `,
      footerHtml: `<button class="btn btn-primary" id="fp-close">Got It</button>`,
    });
    document.getElementById('fp-close')?.addEventListener('click', closeModal);
  });

  document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    errEl.style.display = 'none';
    const email = emailEl.value.trim();
    const password = pwEl.value;
    const remember = document.getElementById('login-remember').checked;

    if (!email || !email.includes('@')) {
      errEl.textContent = 'Please enter a valid email address.';
      errEl.style.display = 'block';
      return;
    }
    if (!password) {
      errEl.textContent = 'Please enter your password.';
      errEl.style.display = 'block';
      return;
    }

    submitBtn.disabled = true;
    btnText.innerHTML = `<span class="spinner spinner-sm" style="display:inline-block;vertical-align:middle;margin-right:8px;border-top-color:#fff"></span>Signing in...`;

    try {
      const res = await api.post('/api/auth/login', { email, password, remember });
      setToken(res.token, remember);
      showToast(`Welcome back, ${res.user.name}!`);
      onLoginSuccess(res);
    } catch (err) {
      errEl.textContent = err.message || 'Invalid credentials.';
      errEl.style.display = 'block';
      submitBtn.disabled = false;
      btnText.textContent = 'Sign In to Dashboard';
    }
  });
}
