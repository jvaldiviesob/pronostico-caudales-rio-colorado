const number = (value, digits = 1) => new Intl.NumberFormat("es-CL", { maximumFractionDigits: digits }).format(value);
const localDate = (value, options = {}) => new Intl.DateTimeFormat("es-CL", { timeZone: "America/Santiago", ...options }).format(new Date(value));

function drawChart(rows) {
  const canvas = document.querySelector("#hydro-chart");
  const empty = document.querySelector("#chart-empty");
  if (!rows?.length) {
    canvas.hidden = true;
    empty.hidden = false;
    return;
  }
  canvas.hidden = false;
  empty.hidden = true;
  const bounds = canvas.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(bounds.width * dpr);
  canvas.height = Math.round(bounds.height * dpr);
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  const w = bounds.width, h = bounds.height;
  const margin = { top: 12, right: 42, bottom: 33, left: 43 };
  const x0 = margin.left, x1 = w - margin.right, y0 = margin.top, y1 = h - margin.bottom;
  const q = rows.map(row => Number(row.discharge_m3s) || 0);
  const p = rows.map(row => Number(row.precipitation_mm) || 0);
  const qLo = Math.min(...q), qHi = Math.max(...q), qSpan = Math.max(qHi - qLo, 0.5), qMin = Math.max(0, qLo - qSpan * 0.25), qMax = qHi + qSpan * 0.25;
  const pMax = Math.max(1, ...p) * 1.2;
  const x = i => x0 + (rows.length < 2 ? 0 : i / (rows.length - 1)) * (x1 - x0);
  const yq = value => y1 - ((value - qMin) / (qMax - qMin)) * (y1 - y0);
  const yp = value => y0 + (value / pMax) * (y1 - y0) * 0.46;

  ctx.clearRect(0, 0, w, h);
  ctx.font = "10px 'DM Mono', monospace";
  ctx.textBaseline = "middle";
  for (let tick = 0; tick <= 4; tick++) {
    const yy = y0 + (tick / 4) * (y1 - y0);
    ctx.strokeStyle = "#e9eee8"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(x0, yy); ctx.lineTo(x1, yy); ctx.stroke();
    ctx.fillStyle = "#78877f"; ctx.textAlign = "right";
    ctx.fillText(number(qMax - tick / 4 * (qMax - qMin), 1), x0 - 9, yy);
  }
  ctx.fillStyle = "#91a29a"; ctx.textAlign = "left";
  for (let tick = 0; tick <= 2; tick++) {
    const value = pMax * tick / 2;
    ctx.fillText(number(value, 1), x1 + 8, y0 + tick * (y1 - y0) * .23);
  }

  const barWidth = Math.max(3, Math.min(13, (x1 - x0) / rows.length * .62));
  rows.forEach((row, i) => {
    if (!p[i]) return;
    const barHeight = Math.max(1, (p[i] / pMax) * (y1 - y0) * .46);
    ctx.fillStyle = "rgba(139, 190, 197, .62)";
    ctx.beginPath(); ctx.roundRect(x(i) - barWidth / 2, y0, barWidth, barHeight, 2); ctx.fill();
  });

  const gradient = ctx.createLinearGradient(0, y0, 0, y1);
  gradient.addColorStop(0, "rgba(43, 112, 90, .15)"); gradient.addColorStop(1, "rgba(43, 112, 90, 0)");
  ctx.beginPath(); q.forEach((value, i) => i ? ctx.lineTo(x(i), yq(value)) : ctx.moveTo(x(i), yq(value)));
  ctx.lineTo(x(rows.length - 1), y1); ctx.lineTo(x(0), y1); ctx.closePath(); ctx.fillStyle = gradient; ctx.fill();
  ctx.beginPath(); q.forEach((value, i) => i ? ctx.lineTo(x(i), yq(value)) : ctx.moveTo(x(i), yq(value)));
  ctx.strokeStyle = "#28715c"; ctx.lineWidth = 2.7; ctx.lineJoin = "round"; ctx.lineCap = "round"; ctx.stroke();
  const peakIndex = q.indexOf(Math.max(...q));
  ctx.beginPath(); ctx.arc(x(peakIndex), yq(q[peakIndex]), 4.5, 0, Math.PI * 2); ctx.fillStyle = "#e08752"; ctx.fill();
  ctx.strokeStyle = "white"; ctx.lineWidth = 2; ctx.stroke();

  const labelIndexes = [...new Set([0, Math.floor((rows.length - 1) / 3), Math.floor(2 * (rows.length - 1) / 3), rows.length - 1])];
  ctx.fillStyle = "#78877f"; ctx.textAlign = "center"; ctx.textBaseline = "top";
  labelIndexes.forEach(i => ctx.fillText(localDate(rows[i].time_utc, { hour: "2-digit", minute: "2-digit", hour12: false }), x(i), y1 + 11));
}

async function loadForecast() {
  try {
    const response = await fetch(`data/forecast.json?v=${Date.now()}`, { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    const rows = data.forecast || [];
    document.querySelector("#top-status").textContent = data.status === "preliminar" ? "PRONÓSTICO DISPONIBLE" : "ESPERANDO PRIMER PRONÓSTICO";
    if (!rows.length) { drawChart(rows); return; }
    const peak = data.peak_discharge_m3s ?? Math.max(...rows.map(row => row.discharge_m3s));
    const peakRow = rows.find(row => Number(row.discharge_m3s) === Number(peak)) || rows.at(-1);
    document.querySelector("#peak-q").textContent = number(peak, 1);
    document.querySelector("#peak-time").textContent = `Pico estimado · ${localDate(peakRow.time_utc, { weekday: "short", hour: "2-digit", minute: "2-digit", hour12: false })}`;
    document.querySelector("#rain-total").textContent = number(data.total_rainfall_24h_mm ?? rows.reduce((sum, row) => sum + Number(row.precipitation_mm || 0), 0), 1);
    document.querySelector("#updated-at").textContent = localDate(data.generated_at_utc, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false });
    document.querySelector("#valid-period").textContent = `${localDate(rows[0].time_utc, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false })} — ${localDate(rows.at(-1).time_utc, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false })}`;
    drawChart(rows);
  } catch (error) {
    document.querySelector("#top-status").textContent = "DATOS NO DISPONIBLES";
    document.querySelector("#chart-empty").textContent = "No se pudo cargar el último pronóstico. Revisa la ejecución de GitHub Actions.";
    drawChart([]);
    console.error("Error cargando forecast.json", error);
  }
}

loadForecast();
window.addEventListener("resize", () => fetch("data/forecast.json", { cache: "no-store" }).then(r => r.json()).then(data => drawChart(data.forecast || [])).catch(() => {}));
