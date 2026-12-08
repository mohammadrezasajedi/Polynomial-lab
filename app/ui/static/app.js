"use strict";

function setupCopyButtons() {
  document.querySelectorAll("[data-copy-text]").forEach((button) => {
    button.addEventListener("click", async () => {
      const text = button.dataset.copyText || "";
      try {
        await navigator.clipboard.writeText(text);
      } catch {
        const area = document.createElement("textarea");
        area.value = text;
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        document.execCommand("copy");
        area.remove();
      }
      const original = button.textContent;
      button.textContent = "Copied";
      button.classList.add("copied");
      window.setTimeout(() => {
        button.textContent = original;
        button.classList.remove("copied");
      }, 1600);
    });
  });
}

function setupPasswordToggles() {
  document.querySelectorAll("[data-password-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = button.parentElement.querySelector("input");
      if (!input) return;
      const reveal = input.type === "password";
      input.type = reveal ? "text" : "password";
      button.classList.toggle("is-visible", reveal);
      button.setAttribute("aria-label", reveal ? "Hide password" : "Show password");
    });
  });
}

function setupHistoryBackLinks() {
  document.querySelectorAll("[data-history-back]").forEach((link) => {
    link.addEventListener("click", (event) => {
      try {
        const previous = new URL(document.referrer);
        const fallback = new URL(link.href);
        if (previous.origin === window.location.origin && previous.pathname === fallback.pathname) {
          event.preventDefault();
          window.history.back();
        }
      } catch {
        // The normal link remains a safe fallback for direct visits.
      }
    });
  });
}

function setupInterpolation() {
  const root = document.querySelector("[data-interpolation]");
  if (!root) return;
  const form = root.querySelector("[data-interpolation-form]");
  const hidden = root.querySelector("[data-points-json]");
  const xInput = root.querySelector("[data-point-x]");
  const yInput = root.querySelector("[data-point-y]");
  const position = root.querySelector("[data-point-position]");
  const summary = root.querySelector("[data-point-summary]");
  const previous = root.querySelector("[data-point-previous]");
  const next = root.querySelector("[data-point-next]");

  let points;
  try {
    points = JSON.parse(hidden.value || "[]");
  } catch {
    points = [];
  }
  if (!Array.isArray(points) || !points.length) points = [{ x: "", y: "" }];
  let index = 0;

  function saveCurrent() {
    points[index] = { x: xInput.value.trim(), y: yInput.value.trim() };
  }

  function completedCount() {
    return points.filter((point) => point.x !== "" && point.y !== "").length;
  }

  function render() {
    const point = points[index] || { x: "", y: "" };
    xInput.value = point.x ?? "";
    yInput.value = point.y ?? "";
    position.textContent = `${index + 1} / ${points.length}`;
    previous.disabled = index === 0;
    const count = completedCount();
    summary.textContent = count ? `${count} complete point${count === 1 ? "" : "s"} ready.` : "No complete points yet.";
  }

  previous.addEventListener("click", () => {
    saveCurrent();
    if (index > 0) index -= 1;
    render();
  });

  next.addEventListener("click", () => {
    saveCurrent();
    if (index === points.length - 1) points.push({ x: "", y: "" });
    index += 1;
    render();
    xInput.focus();
  });

  form.addEventListener("submit", () => {
    saveCurrent();
    const submitted = points.filter((point) => point.x !== "" || point.y !== "");
    hidden.value = JSON.stringify(submitted);
  });

  xInput.addEventListener("input", () => { saveCurrent(); render(); });
  yInput.addEventListener("input", () => { saveCurrent(); render(); });
  render();
}

function percentile(sorted, fraction) {
  if (!sorted.length) return 0;
  return sorted[Math.min(sorted.length - 1, Math.max(0, Math.floor((sorted.length - 1) * fraction)))];
}

function formatAxisValue(value) {
  if (!Number.isFinite(value)) return "—";
  const absolute = Math.abs(value);
  if (absolute !== 0 && (absolute >= 10000 || absolute < 0.001)) return value.toExponential(2);
  return Number(value.toPrecision(4)).toString();
}

function drawPlot(canvas) {
  let points;
  try {
    points = JSON.parse(canvas.dataset.plot || "[]");
  } catch {
    return;
  }
  if (!Array.isArray(points) || points.length < 2) return;

  const rect = canvas.getBoundingClientRect();
  const width = Math.max(320, rect.width);
  const height = 310;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  canvas.style.height = `${height}px`;
  const context = canvas.getContext("2d");
  context.scale(ratio, ratio);

  const allXs = points.map((point) => Number(point[0]));
  const fullXMin = Math.min(...allXs);
  const fullXMax = Math.max(...allXs);
  const zoom = Math.max(1, Math.min(16, Number(canvas.dataset.zoom || 1)));
  const centerX = (fullXMin + fullXMax) / 2;
  const halfRange = (fullXMax - fullXMin) / (2 * zoom);
  const xMin = centerX - halfRange;
  const xMax = centerX + halfRange;
  const visiblePoints = points.filter(([x]) => Number(x) >= xMin && Number(x) <= xMax);
  const plottedPoints = visiblePoints.length >= 2 ? visiblePoints : points;
  const rawYs = plottedPoints.map((point) => Number(point[1])).filter(Number.isFinite).sort((a, b) => a - b);
  let yMin = percentile(rawYs, 0.03);
  let yMax = percentile(rawYs, 0.97);
  if (Math.abs(yMax - yMin) < 1e-9) { yMin -= 1; yMax += 1; }
  const yPadding = (yMax - yMin) * 0.13;
  yMin -= yPadding;
  yMax += yPadding;

  const pad = 42;
  const mapX = (x) => pad + ((x - xMin) / (xMax - xMin)) * (width - 2 * pad);
  const mapY = (y) => height - pad - ((Math.max(yMin, Math.min(yMax, y)) - yMin) / (yMax - yMin)) * (height - 2 * pad);

  context.clearRect(0, 0, width, height);
  context.strokeStyle = "rgba(194,220,255,.09)";
  context.lineWidth = 1;
  for (let i = 0; i <= 8; i += 1) {
    const x = pad + ((width - 2 * pad) * i / 8);
    const y = pad + ((height - 2 * pad) * i / 8);
    context.beginPath(); context.moveTo(x, pad); context.lineTo(x, height - pad); context.stroke();
    context.beginPath(); context.moveTo(pad, y); context.lineTo(width - pad, y); context.stroke();
  }

  context.strokeStyle = "rgba(226,240,255,.38)";
  context.lineWidth = 1.2;
  if (xMin <= 0 && xMax >= 0) {
    const axisX = mapX(0); context.beginPath(); context.moveTo(axisX, pad); context.lineTo(axisX, height - pad); context.stroke();
  }
  if (yMin <= 0 && yMax >= 0) {
    const axisY = mapY(0); context.beginPath(); context.moveTo(pad, axisY); context.lineTo(width - pad, axisY); context.stroke();
  }

  const gradient = context.createLinearGradient(pad, 0, width - pad, 0);
  gradient.addColorStop(0, "#a982ff");
  gradient.addColorStop(0.5, "#58e3ff");
  gradient.addColorStop(1, "#b8f36b");
  context.strokeStyle = gradient;
  context.lineWidth = 2.6;
  context.shadowColor = "rgba(88,227,255,.32)";
  context.shadowBlur = 8;
  context.save();
  context.beginPath();
  context.rect(pad, pad, width - 2 * pad, height - 2 * pad);
  context.clip();
  context.beginPath();
  plottedPoints.forEach(([x, y], pointIndex) => {
    const px = mapX(Number(x));
    const py = mapY(Number(y));
    if (pointIndex === 0) context.moveTo(px, py);
    else context.lineTo(px, py);
  });
  context.stroke();
  context.restore();
  context.shadowBlur = 0;

  context.fillStyle = "#7f94ac";
  context.font = "11px Inter, sans-serif";
  context.fillText(formatAxisValue(xMin), pad, height - 12);
  const xMaxLabel = formatAxisValue(xMax);
  context.fillText(xMaxLabel, width - pad - context.measureText(xMaxLabel).width, height - 12);
  context.fillText(formatAxisValue(yMax), 6, pad + 4);
  context.fillText(formatAxisValue(yMin), 6, height - pad);
}

function setupPlots() {
  const plots = [...document.querySelectorAll(".polynomial-plot")];
  const draw = () => plots.forEach(drawPlot);
  plots.forEach((canvas) => {
    canvas.dataset.zoom = "1";
    const card = canvas.closest(".graph-card");
    const redraw = (zoom) => {
      canvas.dataset.zoom = String(Math.max(1, Math.min(16, zoom)));
      drawPlot(canvas);
    };
    card?.querySelector("[data-plot-zoom-in]")?.addEventListener("click", () => redraw(Number(canvas.dataset.zoom) * 2));
    card?.querySelector("[data-plot-zoom-out]")?.addEventListener("click", () => redraw(Number(canvas.dataset.zoom) / 2));
    card?.querySelector("[data-plot-reset]")?.addEventListener("click", () => redraw(1));
  });
  draw();
  let timer;
  window.addEventListener("resize", () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(draw, 100);
  });
}

document.addEventListener("DOMContentLoaded", () => {
  setupCopyButtons();
  setupPasswordToggles();
  setupHistoryBackLinks();
  setupInterpolation();
  setupPlots();
});
