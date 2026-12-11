import { api } from '../api.js';
import { icon } from '../icons.js';
import { closeModal, confirmDialog, esc, fmtMoney, loadingHtml, openModal, showToast } from '../utils.js';

export async function renderClassesPage(container, { canEdit }) {
  container.innerHTML = loadingHtml('Loading classes and sections...');

  async function refresh() {
    const [clsRes, stuRes] = await Promise.all([
      api.get('/api/classes'),
      api.get('/api/students?limit=100&status=Active'),
    ]);
    const classes = clsRes.items;
    const students = stuRes.items;

    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1>Classes &amp; Sections</h1>
          <p>Manage academic classes, sections, and class-wise student rosters.</p>
        </div>
        ${canEdit('Admin') ? `<button class="btn btn-primary" id="btn-add-class">${icon('plus', 16)} Add Class</button>` : ''}
      </div>

      <div class="grid-3">
        ${classes
          .map(
            (c) => `
          <div class="card" style="display:flex;flex-direction:column;justify-content:space-between;gap:14px">
            <div>
              <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px">
                <h3 style="margin:0;color:var(--navy);font-size:17px">${esc(c.class_name)}</h3>
                <span class="badge badge-blue">${c.student_count} Students</span>
              </div>
              <div style="font-size:12.5px;color:var(--text-muted);margin-bottom:10px">
                Configured Fee Total: <strong style="color:var(--navy)">${fmtMoney(c.total_fee)}</strong>
              </div>
              <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">
                ${c.sections
                  .map(
                    (s) => `
                  <span class="badge badge-slate" style="gap:6px">
                    Sec ${esc(s.section_name)} (${s.student_count})
                    ${
                      canEdit('Admin') && s.student_count === 0
                        ? `<button type="button" data-del-sec="${s.id}" style="background:none;border:none;cursor:pointer;padding:0;color:var(--red);font-weight:700" title="Remove section">&times;</button>`
                        : ''
                    }
                  </span>
                `
                  )
                  .join('')}
                ${
                  canEdit('Admin')
                    ? `<button class="btn btn-outline btn-sm" data-add-sec="${c.id}" data-cname="${esc(c.class_name)}" style="padding:2px 8px;font-size:11.5px">+ Section</button>`
                    : ''
                }
              </div>
            </div>

            <div class="actions-row" style="border-top:1px solid var(--border);padding-top:10px;justify-content:space-between">
              <button class="btn btn-outline btn-sm" data-view-cls="${c.id}" data-cname="${esc(c.class_name)}">${icon('users', 14)} View Students</button>
              ${
                canEdit('Admin')
                  ? `<div class="actions-row" style="gap:6px">
                       <button class="btn btn-outline btn-icon" data-assign-stu="${c.id}" title="Assign Student">${icon('plus', 14)}</button>
                       <button class="btn btn-outline btn-icon" data-edit-cls="${c.id}" data-cname="${esc(c.class_name)}" data-order="${c.sort_order}" title="Edit Class">${icon('edit', 14)}</button>
                       <button class="btn btn-outline btn-icon" data-del-cls="${c.id}" data-cname="${esc(c.class_name)}" title="Delete Class" style="color:var(--red)">${icon('trash', 14)}</button>
                     </div>`
                  : ''
              }
            </div>
          </div>
        `
          )
          .join('')}
      </div>
    `;

    document.getElementById('btn-add-class')?.addEventListener('click', () => {
      openModal({
        title: 'Add New Class',
        size: 'modal-sm',
        bodyHtml: `
          <form id="cls-form">
            <div class="form-group">
              <label class="form-label">Class Name *</label>
              <input name="class_name" class="form-control" required placeholder="e.g. Class 2" />
            </div>
            <div class="form-group">
              <label class="form-label">Initial Sections (comma-separated)</label>
              <input name="sections" class="form-control" value="A, B" />
            </div>
            <div class="form-group">
              <label class="form-label">Display Order</label>
              <input name="sort_order" type="number" class="form-control" value="${classes.length + 1}" />
            </div>
          </form>
        `,
        footerHtml: `<button class="btn btn-outline" id="c-cancel">Cancel</button><button class="btn btn-primary" id="c-save">Create Class</button>`,
      });
      document.getElementById('c-cancel').onclick = closeModal;
      document.getElementById('c-save').onclick = async () => {
        const fd = new FormData(document.getElementById('cls-form'));
        try {
          await api.post('/api/classes', Object.fromEntries(fd.entries()));
          showToast('Class created successfully.');
          closeModal();
          refresh();
        } catch (err) {
          showToast(err.message, 'error');
        }
      };
    });

    container.querySelectorAll('[data-edit-cls]').forEach((btn) =>
      btn.addEventListener('click', () => {
        openModal({
          title: `Edit Class: ${btn.dataset.cname}`,
          size: 'modal-sm',
          bodyHtml: `
            <form id="cls-edit-form">
              <div class="form-group">
                <label class="form-label">Class Name *</label>
                <input name="class_name" class="form-control" value="${esc(btn.dataset.cname)}" required />
              </div>
              <div class="form-group">
                <label class="form-label">Display Order</label>
                <input name="sort_order" type="number" class="form-control" value="${esc(btn.dataset.order)}" />
              </div>
            </form>
          `,
          footerHtml: `<button class="btn btn-outline" id="ce-cancel">Cancel</button><button class="btn btn-primary" id="ce-save">Update</button>`,
        });
        document.getElementById('ce-cancel').onclick = closeModal;
        document.getElementById('ce-save').onclick = async () => {
          const fd = new FormData(document.getElementById('cls-edit-form'));
          try {
            await api.put(`/api/classes/${btn.dataset.editCls}`, Object.fromEntries(fd.entries()));
            showToast('Class updated.');
            closeModal();
            refresh();
          } catch (err) {
            showToast(err.message, 'error');
          }
        };
      })
    );

    container.querySelectorAll('[data-del-cls]').forEach((btn) =>
      btn.addEventListener('click', () => {
        confirmDialog({
          title: 'Delete Class',
          message: `Delete ${btn.dataset.cname}? Classes with enrolled students or fee structures cannot be deleted.`,
          confirmText: 'Delete',
          onConfirm: async () => {
            await api.del(`/api/classes/${btn.dataset.delCls}`);
            showToast('Class deleted.');
            refresh();
          },
        });
      })
    );

    container.querySelectorAll('[data-add-sec]').forEach((btn) =>
      btn.addEventListener('click', () => {
        openModal({
          title: `Add Section to ${btn.dataset.cname}`,
          size: 'modal-sm',
          bodyHtml: `
            <div class="form-group">
              <label class="form-label">Section Name *</label>
              <input id="new-sec-name" class="form-control" placeholder="e.g. C" maxlength="10" />
            </div>
          `,
          footerHtml: `<button class="btn btn-outline" id="ns-cancel">Cancel</button><button class="btn btn-primary" id="ns-save">Add Section</button>`,
        });
        document.getElementById('ns-cancel').onclick = closeModal;
        document.getElementById('ns-save').onclick = async () => {
          try {
            await api.post(`/api/classes/${btn.dataset.addSec}/sections`, {
              section_name: document.getElementById('new-sec-name').value,
            });
            showToast('Section added.');
            closeModal();
            refresh();
          } catch (err) {
            showToast(err.message, 'error');
          }
        };
      })
    );

    container.querySelectorAll('[data-del-sec]').forEach((btn) =>
      btn.addEventListener('click', async () => {
        try {
          await api.del(`/api/sections/${btn.dataset.delSec}`);
          showToast('Section removed.');
          refresh();
        } catch (err) {
          showToast(err.message, 'error');
        }
      })
    );

    container.querySelectorAll('[data-view-cls]').forEach((btn) =>
      btn.addEventListener('click', async () => {
        const cid = Number(btn.dataset.viewCls);
        const listRes = await api.get(`/api/students?class_id=${cid}&limit=100`);
        openModal({
          title: `Students in ${btn.dataset.cname}`,
          size: 'modal-lg',
          bodyHtml: listRes.items.length
            ? `<div class="table-wrap"><table><thead><tr><th>Admission No</th><th>Name</th><th>Section</th><th>Phone</th><th>Pending</th></tr></thead><tbody>
                ${listRes.items
                  .map(
                    (s) => `<tr><td><code>${esc(s.admission_no)}</code></td><td><strong>${esc(s.name)}</strong></td><td>${esc(s.section_name)}</td><td>${esc(s.phone)}</td><td>${fmtMoney(s.pending_balance)}</td></tr>`
                  )
                  .join('')}
               </tbody></table></div>`
            : `<div class="empty-state"><h3>No students enrolled in ${esc(btn.dataset.cname)}</h3></div>`,
          footerHtml: `<button class="btn btn-primary" id="vc-close">Close</button>`,
        });
        document.getElementById('vc-close').onclick = closeModal;
      })
    );

    container.querySelectorAll('[data-assign-stu]').forEach((btn) =>
      btn.addEventListener('click', () => {
        const cid = Number(btn.dataset.assignStu);
        const cls = classes.find((c) => c.id === cid);
        openModal({
          title: `Assign Student to ${cls.class_name}`,
          size: 'modal-sm',
          bodyHtml: `
            <div class="form-group">
              <label class="form-label">Select Student</label>
              <select id="as-stu" class="form-control">
                ${students.map((s) => `<option value="${s.id}">${esc(s.name)} (${esc(s.admission_no)}) - ${esc(s.class_name)}</option>`).join('')}
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Target Section</label>
              <select id="as-sec" class="form-control">
                ${cls.sections.map((s) => `<option value="${s.id}">Section ${esc(s.section_name)}</option>`).join('')}
              </select>
            </div>
          `,
          footerHtml: `<button class="btn btn-outline" id="as-cancel">Cancel</button><button class="btn btn-primary" id="as-save">Assign</button>`,
        });
        document.getElementById('as-cancel').onclick = closeModal;
        document.getElementById('as-save').onclick = async () => {
          try {
            await api.post(`/api/classes/${cid}/assign-student`, {
              student_id: Number(document.getElementById('as-stu').value),
              section_id: Number(document.getElementById('as-sec').value),
            });
            showToast('Student assigned to class & section.');
            closeModal();
            refresh();
          } catch (err) {
            showToast(err.message, 'error');
          }
        };
      })
    );
  }

  await refresh();
}
