// Pure ES6 HiDPI Canvas Charts (zero external CDN dependency)
function getThemeColors() {
  const dark = document.documentElement.getAttribute("data-theme") === "dark";
  return {
    text: dark ? "#cbd5e1" : "#475569",
    muted: dark ? "#94a3b8" : "#64748b",
    grid: dark ? "rgba(148,163,184,0.16)" : "rgba(15,23,42,0.08)",
    surface: dark ? "#11182c" : "#ffffff",
  };
}

function setupCanvas(canvas, height = 240) {
  const dpr = window.devicePixelRatio || 1;
  const width = Math.max(260, canvas.parentElement.clientWidth || 420);
  canvas.style.width = `${width}px`;
  canvas.style.height = `${height}px`;
  canvas.width = width * dpr;
  canvas.height = height * dpr;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  return { ctx, width, height };
}

export function drawLineTrendChart(canvas, seriesData) {
  if (!canvas || !seriesData?.length) return;
  const { ctx, width, height } = setupCanvas(canvas, 240);
  const colors = getThemeColors();
  const pad = { top: 18, right: 18, bottom: 32, left: 36 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const maxVal = Math.max(3, ...seriesData.flatMap((d) => [d.created || 0, d.completed || 0]));
  const stepX = seriesData.length > 1 ? plotW / (seriesData.length - 1) : plotW;

  ctx.clearRect(0, 0, width, height);
  ctx.font = "11px Inter, sans-serif";

  // Grid lines
  for (let i = 0; i <= 4; i++) {
    const y = pad.top + (plotH * i) / 4;
    const val = Math.round(maxVal - (maxVal * i) / 4);
    ctx.strokeStyle = colors.grid;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();
    ctx.fillStyle = colors.muted;
    ctx.textAlign = "right";
    ctx.fillText(String(val), pad.left - 8, y + 4);
  }

  // X Labels
  const stride = Math.ceil(seriesData.length / 7);
  ctx.textAlign = "center";
  seriesData.forEach((d, i) => {
    if (i % stride === 0 || i === seriesData.length - 1) {
      const x = pad.left + i * stepX;
      ctx.fillStyle = colors.muted;
      ctx.fillText(d.label, x, height - 10);
    }
  });

  const drawSeries = (key, stroke, fill) => {
    ctx.beginPath();
    seriesData.forEach((d, i) => {
      const x = pad.left + i * stepX;
      const y = pad.top + plotH - ((d[key] || 0) / maxVal) * plotH;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = stroke;
    ctx.lineWidth = 2.5;
    ctx.stroke();

    // Area fill
    ctx.lineTo(pad.left + (seriesData.length - 1) * stepX, pad.top + plotH);
    ctx.lineTo(pad.left, pad.top + plotH);
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();

    // Points
    seriesData.forEach((d, i) => {
      const x = pad.left + i * stepX;
      const y = pad.top + plotH - ((d[key] || 0) / maxVal) * plotH;
      ctx.beginPath();
      ctx.arc(x, y, 3, 0, Math.PI * 2);
      ctx.fillStyle = stroke;
      ctx.fill();
    });
  };

  drawSeries("created", "#6366f1", "rgba(99,102,241,0.12)");
  drawSeries("completed", "#10b981", "rgba(16,185,129,0.14)");
}

export function drawDonutChart(canvas, items) {
  if (!canvas) return;
  const { ctx, width, height } = setupCanvas(canvas, 220);
  const colors = getThemeColors();
  const cx = width / 2;
  const cy = height / 2;
  const r = Math.min(width, height) * 0.36;
  const total = items.reduce((s, it) => s + (it.value || 0), 0);

  ctx.clearRect(0, 0, width, height);
  if (total === 0) {
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.strokeStyle = colors.grid;
    ctx.lineWidth = 22;
    ctx.stroke();
    ctx.fillStyle = colors.muted;
    ctx.font = "600 13px Inter, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("No data", cx, cy + 5);
    return;
  }

  let angle = -Math.PI / 2;
  items.forEach((it) => {
    if (!it.value) return;
    const slice = (it.value / total) * Math.PI * 2;
    ctx.beginPath();
    ctx.arc(cx, cy, r, angle, angle + slice);
    ctx.strokeStyle = it.color;
    ctx.lineWidth = 24;
    ctx.lineCap = "butt";
    ctx.stroke();
    angle += slice;
  });

  ctx.fillStyle = colors.text;
  ctx.font = "800 24px Inter, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(String(total), cx, cy + 4);
  ctx.fillStyle = colors.muted;
  ctx.font = "600 11px Inter, sans-serif";
  ctx.fillText("TASKS", cx, cy + 20);
}

export function drawWorkloadBarChart(canvas, members) {
  if (!canvas) return;
  const rows = (members || []).slice(0, 7);
  const h = Math.max(200, rows.length * 36 + 34);
  const { ctx, width, height } = setupCanvas(canvas, h);
  const colors = getThemeColors();
  const leftPad = 118;
  const rightPad = 26;
  const topPad = 14;
  const plotW = Math.max(80, width - leftPad - rightPad);
  const maxVal = Math.max(1, ...rows.map((m) => m.assigned || 0));

  ctx.clearRect(0, 0, width, height);
  if (!rows.length) {
    ctx.fillStyle = colors.muted;
    ctx.font = "13px Inter, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("No assigned tasks yet.", width / 2, height / 2);
    return;
  }

  rows.forEach((m, i) => {
    const y = topPad + i * 36;
    ctx.fillStyle = colors.text;
    ctx.font = "600 12px Inter, sans-serif";
    ctx.textAlign = "right";
    const name = m.display_name.length > 15 ? m.display_name.slice(0, 14) + "…" : m.display_name;
    ctx.fillText(name, leftPad - 10, y + 15);

    const barH = 18;
    const compW = ((m.completed || 0) / maxVal) * plotW;
    const openPending = Math.max(0, (m.pending || 0) - (m.overdue || 0));
    const pendW = (openPending / maxVal) * plotW;
    const overW = ((m.overdue || 0) / maxVal) * plotW;

    ctx.fillStyle = colors.grid;
    ctx.fillRect(leftPad, y + 3, plotW, barH);

    let x = leftPad;
    if (compW > 0) {
      ctx.fillStyle = "#10b981";
      ctx.fillRect(x, y + 3, compW, barH);
      x += compW;
    }
    if (pendW > 0) {
      ctx.fillStyle = "#6366f1";
      ctx.fillRect(x, y + 3, pendW, barH);
      x += pendW;
    }
    if (overW > 0) {
      ctx.fillStyle = "#ef4444";
      ctx.fillRect(x, y + 3, overW, barH);
      x += overW;
    }
    ctx.fillStyle = colors.muted;
    ctx.font = "700 11px Inter, sans-serif";
    ctx.textAlign = "left";
    ctx.fillText(String(m.assigned), Math.min(x + 6, width - 18), y + 16);
  });
}
