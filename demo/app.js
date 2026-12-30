"use strict";

const canvas = document.getElementById("tacticalCanvas");
const context = canvas.getContext("2d");
const slider = document.getElementById("frameSlider");
const frameOutput = document.getElementById("frameOutput");
const playButton = document.getElementById("playButton");
const jammerToggle = document.getElementById("jammerToggle");
const ellipseToggle = document.getElementById("ellipseToggle");
const auditLog = document.getElementById("auditLog");
const metrics = document.getElementById("metrics");

let scenario = null;
let playing = false;
let timer = null;

function scaleX(value) {
  return value / 10000 * canvas.width;
}

function scaleY(value) {
  return canvas.height - value / 10000 * canvas.height;
}

function drawEllipse(track) {
  if (!ellipseToggle.checked) return;
  const ellipse = track.ellipse;
  context.save();
  context.translate(scaleX(track.x), scaleY(track.y));
  context.rotate(-ellipse[2] * Math.PI / 180);
  context.beginPath();
  context.ellipse(0, 0, ellipse[0] / 10000 * canvas.width,
                  ellipse[1] / 10000 * canvas.height, 0, 0, Math.PI * 2);
  context.strokeStyle = "rgba(255, 180, 80, 0.8)";
  context.lineWidth = 1.5;
  context.stroke();
  context.restore();
}

function drawFrame() {
  if (!scenario) return;
  const frameIndex = Number(slider.value);
  const frame = scenario.frames[frameIndex];
  context.clearRect(0, 0, canvas.width, canvas.height);
  context.fillStyle = "#07101e";
  context.fillRect(0, 0, canvas.width, canvas.height);

  context.strokeStyle = "rgba(89, 144, 180, 0.18)";
  context.lineWidth = 1;
  for (let index = 0; index <= 10; index += 1) {
    const position = index / 10 * canvas.width;
    context.beginPath();
    context.moveTo(position, 0);
    context.lineTo(position, canvas.height);
    context.stroke();
  }

  for (const zone of scenario.world.clutter_zones) {
    context.fillStyle = `rgba(220, 150, 50, ${0.05 + zone.intensity * 0.04})`;
    context.fillRect(
      scaleX(zone.x0),
      scaleY(zone.y1),
      scaleX(zone.x1) - scaleX(zone.x0),
      scaleY(zone.y0) - scaleY(zone.y1),
    );
  }

  if (jammerToggle.checked && frame.jammed) {
    const gradient = context.createRadialGradient(
      canvas.width * 0.62, canvas.height * 0.38, 20,
      canvas.width * 0.62, canvas.height * 0.38, 230,
    );
    gradient.addColorStop(0, "rgba(255, 70, 80, 0.28)");
    gradient.addColorStop(1, "rgba(255, 70, 80, 0)");
    context.fillStyle = gradient;
    context.fillRect(0, 0, canvas.width, canvas.height);
  }

  for (const track of frame.tracks) {
    drawEllipse(track);
    context.beginPath();
    context.arc(scaleX(track.x), scaleY(track.y), 7, 0, Math.PI * 2);
    context.fillStyle = track.misses > 1 ? "#ffb650" : "#64d8ff";
    context.fill();
    context.fillStyle = "#d7edf7";
    context.font = "12px ui-monospace, monospace";
    context.fillText(track.id, scaleX(track.x) + 10, scaleY(track.y) - 10);
  }

  frameOutput.textContent = `Frame ${frame.frame} / ${scenario.frames.length - 1}`;
  renderAudit(frameIndex);
}

function renderAudit(frameIndex) {
  const active = scenario.engagement.filter((item) => item.frame <= frameIndex);
  auditLog.innerHTML = active.length
    ? active.map((item) => `
      <article class="decision ${item.action.toLowerCase()}">
        <strong>${item.action}</strong>
        <span>F${item.frame} ${item.asset} to ${item.track}</span>
        <small>${item.reason}</small>
      </article>`).join("")
    : '<p class="empty">No decisions at this frame.</p>';
  auditLog.scrollTop = auditLog.scrollHeight;
}

function togglePlayback() {
  playing = !playing;
  playButton.textContent = playing ? "Pause" : "Play";
  if (playing) {
    timer = window.setInterval(() => {
      const next = Number(slider.value) + 1;
      slider.value = next >= scenario.frames.length ? 0 : next;
      drawFrame();
    }, 120);
  } else {
    window.clearInterval(timer);
  }
}

async function initialize() {
  const response = await fetch("./data/scenario_summary.json", {cache: "no-store"});
  if (!response.ok) throw new Error(`Unable to load demo data: ${response.status}`);
  scenario = await response.json();
  slider.max = String(scenario.frames.length - 1);
  metrics.innerHTML = `
    <span><b>${scenario.seed}</b> Seed</span>
    <span><b>${scenario.track_purity.toFixed(2)}</b> Track purity</span>
    <span><b>${scenario.blackout_recovery_frames}</b> Recovery frames</span>`;
  slider.addEventListener("input", drawFrame);
  playButton.addEventListener("click", togglePlayback);
  jammerToggle.addEventListener("change", drawFrame);
  ellipseToggle.addEventListener("change", drawFrame);
  drawFrame();
}

initialize().catch((error) => {
  document.getElementById("metrics").textContent = error.message;
  console.error(error);
});
