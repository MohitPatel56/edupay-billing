// Lightweight HiDPI HTML5 Canvas charts (Bar, Grouped Bar, Donut, Line/Area)
import { getCurrencySymbol } from './utils.js';

function prepCanvas(canvas) {
  const rect = canvas.parentElement.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  const w = Math.max(280, Math.floor(rect.width));
  const h = Math.max(220, Math.floor(rect.height || 260));
  canvas.width = w * dpr;
  canvas.height = h * dpr;
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  return { ctx, w, h };
}

function fmtShort(val) {
  const sym = getCurrencySymbol();
  if (val >= 100000) return `${sym}${(val / 100000).toFixed(1)}L`;
  if (val >= 1000) return `${sym}${(val / 1000).toFixed(0)}k`;
  return `${sym}${val}`;
}

export function drawBarChart(canvas, labels, values, color = '#0284c7') {
  if (!canvas) return;
  const { ctx, w, h } = prepCanvas(canvas);
  const pad = { top: 20, right: 16, bottom: 38, left: 56 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;
  const maxVal = Math.max(100, ...values) * 1.15;

  ctx.font = '11px Inter, Segoe UI, sans-serif';
  ctx.strokeStyle = '#e2e8f0';
  ctx.fillStyle = '#64748b';
  ctx.lineWidth = 1;

  for (let i = 0; i <= 4; i++) {
    const y = pad.top + (plotH * i) / 4;
    const val = Math.round(maxVal * (1 - i / 4));
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(w - pad.right, y);
    ctx.stroke();
    ctx.textAlign = 'right';
    ctx.fillText(fmtShort(val), pad.left - 8, y + 4);
  }

  const count = Math.max(1, labels.length);
  const slotW = plotW / count;
  const barW = Math.min(34, slotW * 0.55);

  labels.forEach((lbl, idx) => {
    const val = values[idx] || 0;
    const barH = (val / maxVal) * plotH;
    const x = pad.left + idx * slotW + (slotW - barW) / 2;
    const y = pad.top + plotH - barH;

    const grad = ctx.createLinearGradient(0, y, 0, y + barH);
    grad.addColorStop(0, color);
    grad.addColorStop(1, '#0f294a');
    ctx.fillStyle = grad;

    const r = Math.min(6, barH / 2, barW / 2);
    ctx.beginPath();
    ctx.moveTo(x, y + barH);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.lineTo(x + barW - r, y);
    ctx.quadraticCurveTo(x + barW, y, x + barW, y + r);
    ctx.lineTo(x + barW, y + barH);
    ctx.closePath();
    ctx.fill();

    ctx.fillStyle = '#475569';
    ctx.textAlign = 'center';
    ctx.fillText(String(lbl).slice(0, 8), x + barW / 2, h - 14);
  });
}

export function drawGroupedBarChart(canvas, labels, seriesA, seriesB, labelA = 'Collected', labelB = 'Pending') {
  if (!canvas) return;
  const { ctx, w, h } = prepCanvas(canvas);
  const pad = { top: 30, right: 16, bottom: 40, left: 56 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;
  const maxVal = Math.max(100, ...seriesA, ...seriesB) * 1.15;

  // Legend
  ctx.font = '11px Inter, Segoe UI, sans-serif';
  ctx.fillStyle = '#0284c7';
  ctx.fillRect(pad.left, 6, 10, 10);
  ctx.fillStyle = '#0f172a';
  ctx.textAlign = 'left';
  ctx.fillText(labelA, pad.left + 15, 15);
  ctx.fillStyle = '#f59e0b';
  ctx.fillRect(pad.left + 95, 6, 10, 10);
  ctx.fillStyle = '#0f172a';
  ctx.fillText(labelB, pad.left + 110, 15);

  ctx.strokeStyle = '#e2e8f0';
  ctx.fillStyle = '#64748b';
  for (let i = 0; i <= 4; i++) {
    const y = pad.top + (plotH * i) / 4;
    const val = Math.round(maxVal * (1 - i / 4));
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(w - pad.right, y);
    ctx.stroke();
    ctx.textAlign = 'right';
    ctx.fillText(fmtShort(val), pad.left - 8, y + 4);
  }

  const count = Math.max(1, labels.length);
  const slotW = plotW / count;
  const barW = Math.min(16, slotW * 0.32);

  labels.forEach((lbl, idx) => {
    const a = seriesA[idx] || 0;
    const b = seriesB[idx] || 0;
    const hA = (a / maxVal) * plotH;
    const hB = (b / maxVal) * plotH;
    const cx = pad.left + idx * slotW + slotW / 2;

    ctx.fillStyle = '#0284c7';
    ctx.fillRect(cx - barW - 2, pad.top + plotH - hA, barW, hA);
    ctx.fillStyle = '#f59e0b';
    ctx.fillRect(cx + 2, pad.top + plotH - hB, barW, hB);

    ctx.fillStyle = '#475569';
    ctx.textAlign = 'center';
    ctx.fillText(String(lbl).replace('Class ', 'C'), cx, h - 14);
  });
}

export function drawLineChart(canvas, labels, values) {
  if (!canvas) return;
  const { ctx, w, h } = prepCanvas(canvas);
  const pad = { top: 20, right: 20, bottom: 38, left: 56 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;
  const maxVal = Math.max(100, ...values) * 1.15;

  ctx.font = '11px Inter, Segoe UI, sans-serif';
  ctx.strokeStyle = '#e2e8f0';
  ctx.fillStyle = '#64748b';
  for (let i = 0; i <= 4; i++) {
    const y = pad.top + (plotH * i) / 4;
    const val = Math.round(maxVal * (1 - i / 4));
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(w - pad.right, y);
    ctx.stroke();
    ctx.textAlign = 'right';
    ctx.fillText(fmtShort(val), pad.left - 8, y + 4);
  }

  const pts = labels.map((_, idx) => {
    const x = pad.left + (labels.length <= 1 ? plotW / 2 : (idx * plotW) / (labels.length - 1));
    const y = pad.top + plotH - ((values[idx] || 0) / maxVal) * plotH;
    return { x, y };
  });

  if (pts.length > 1) {
    const areaGrad = ctx.createLinearGradient(0, pad.top, 0, pad.top + plotH);
    areaGrad.addColorStop(0, 'rgba(2, 132, 199, 0.28)');
    areaGrad.addColorStop(1, 'rgba(2, 132, 199, 0.01)');
    ctx.fillStyle = areaGrad;
    ctx.beginPath();
    ctx.moveTo(pts[0].x, pad.top + plotH);
    pts.forEach((p) => ctx.lineTo(p.x, p.y));
    ctx.lineTo(pts[pts.length - 1].x, pad.top + plotH);
    ctx.closePath();
    ctx.fill();

    ctx.strokeStyle = '#0284c7';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    pts.forEach((p, idx) => (idx === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
    ctx.stroke();
  }

  pts.forEach((p, idx) => {
    ctx.fillStyle = '#ffffff';
    ctx.strokeStyle = '#0f294a';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(p.x, p.y, 4, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#475569';
    ctx.textAlign = 'center';
    ctx.fillText(String(labels[idx]).slice(0, 8), p.x, h - 14);
  });
}

export function drawDonutChart(canvas, segments) {
  if (!canvas) return;
  const { ctx, w, h } = prepCanvas(canvas);
  const total = segments.reduce((s, x) => s + (x.value || 0), 0);
  const cx = Math.min(w * 0.34, h * 0.5);
  const cy = h / 2;
  const radius = Math.min(cx - 18, cy - 18, 92);
  const inner = radius * 0.58;

  if (total <= 0) {
    ctx.fillStyle = '#94a3b8';
    ctx.font = '13px Inter, Segoe UI, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('No data yet', w / 2, h / 2);
    return;
  }

  let angle = -Math.PI / 2;
  segments.forEach((seg) => {
    const slice = ((seg.value || 0) / total) * Math.PI * 2;
    if (slice <= 0) return;
    ctx.beginPath();
    ctx.arc(cx, cy, radius, angle, angle + slice);
    ctx.arc(cx, cy, inner, angle + slice, angle, true);
    ctx.closePath();
    ctx.fillStyle = seg.color;
    ctx.fill();
    angle += slice;
  });

  // Center label
  ctx.fillStyle = '#0f294a';
  ctx.font = 'bold 20px Inter, Segoe UI, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText(String(total), cx, cy + 4);
  ctx.fillStyle = '#64748b';
  ctx.font = '11px Inter, Segoe UI, sans-serif';
  ctx.fillText('Students', cx, cy + 20);

  // Legend on right
  const legX = cx + radius + 28;
  let legY = Math.max(28, cy - segments.length * 16);
  ctx.textAlign = 'left';
  segments.forEach((seg) => {
    ctx.fillStyle = seg.color;
    ctx.fillRect(legX, legY, 12, 12);
    ctx.fillStyle = '#0f172a';
    ctx.font = '600 12.5px Inter, Segoe UI, sans-serif';
    ctx.fillText(`${seg.label}: ${seg.value}`, legX + 20, legY + 10);
    legY += 30;
  });
}
