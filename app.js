const stageBlockingState = {
  stage: {
    widthFt: 40,
    depthFt: 30,
  },
  settings: {
    minSpacingFt: 3,
    maxSprintFt: 18,
  },
  dancers: [
    { id: "d01", name: "Maya", color: "var(--color-dancer-1)" },
    { id: "d02", name: "Jo", color: "var(--color-dancer-2)" },
    { id: "d03", name: "Alex", color: "var(--color-dancer-3)" },
    { id: "d04", name: "Avery", color: "var(--color-dancer-4)" },
    { id: "d05", name: "Casey", color: "var(--color-dancer-5)" },
    { id: "d06", name: "Dakota", color: "var(--color-dancer-6)" },
    { id: "d07", name: "Eli", color: "var(--color-dancer-1)" },
    { id: "d08", name: "Finley", color: "var(--color-dancer-2)" },
    { id: "d09", name: "Harper", color: "var(--color-dancer-3)" },
    { id: "d10", name: "Jordan", color: "var(--color-dancer-4)" },
    { id: "d11", name: "Kai", color: "var(--color-dancer-5)" },
    { id: "d12", name: "Lee", color: "var(--color-dancer-6)" },
    { id: "d13", name: "Morgan", color: "var(--color-dancer-1)" },
    { id: "d14", name: "Quinn", color: "var(--color-dancer-2)" },
    { id: "d15", name: "Riley", color: "var(--color-dancer-3)" },
    { id: "d16", name: "Sam", color: "var(--color-dancer-4)" },
  ],
  formations: [
    {
      name: "Formation 1",
      startSec: null,
      positions: {
        d01: { x: 0.2, y: 0.2 },
        d02: { x: 0.4, y: 0.2 },
        d03: { x: 0.6, y: 0.2 },
        d04: { x: 0.8, y: 0.2 },
        d05: { x: 0.2, y: 0.4 },
        d06: { x: 0.4, y: 0.4 },
        d07: { x: 0.6, y: 0.4 },
        d08: { x: 0.8, y: 0.4 },
        d09: { x: 0.2, y: 0.6 },
        d10: { x: 0.4, y: 0.6 },
        d11: { x: 0.6, y: 0.6 },
        d12: { x: 0.8, y: 0.6 },
        d13: { x: 0.2, y: 0.8 },
        d14: { x: 0.4, y: 0.8 },
        d15: { x: 0.6, y: 0.8 },
        d16: { x: 0.8, y: 0.8 },
      },
    },
    {
      name: "Formation 2",
      startSec: null,
      positions: {
        d01: { x: 0.3, y: 0.2 },
        d02: { x: 0.5, y: 0.2 },
        d03: { x: 0.7, y: 0.2 },
        d04: { x: 0.8, y: 0.35 },
        d05: { x: 0.2, y: 0.4 },
        d06: { x: 0.4, y: 0.4 },
        d07: { x: 0.6, y: 0.4 },
        d08: { x: 0.8, y: 0.5 },
        d09: { x: 0.2, y: 0.6 },
        d10: { x: 0.4, y: 0.6 },
        d11: { x: 0.6, y: 0.6 },
        d12: { x: 0.8, y: 0.6 },
        d13: { x: 0.3, y: 0.8 },
        d14: { x: 0.5, y: 0.8 },
        d15: { x: 0.7, y: 0.8 },
        d16: { x: 0.9, y: 0.75 },
      },
    },
  ],
};

window.stageBlockingState = stageBlockingState;

const dancerCount = stageBlockingState.dancers.length;
const formationCount = stageBlockingState.formations.length;
const widthFt = stageBlockingState.stage.widthFt;
const depthFt = stageBlockingState.stage.depthFt;

document.querySelector("#workspace-status").textContent = "Workspace ready";
document.querySelector("#workspace-summary").textContent =
  `${dancerCount} dancers · ${formationCount} formations · ${widthFt} × ${depthFt} ft stage`;

const stageCanvas = document.querySelector("#stage-canvas");
const stageContext = stageCanvas.getContext("2d");
const stagePalette = {
  stage: getComputedStyle(document.documentElement)
    .getPropertyValue("--color-stage")
    .trim(),
  gridFine: getComputedStyle(document.documentElement)
    .getPropertyValue("--color-grid-fine")
    .trim(),
  gridMajor: getComputedStyle(document.documentElement)
    .getPropertyValue("--color-grid-major")
    .trim(),
  crosshair: getComputedStyle(document.documentElement)
    .getPropertyValue("--color-crosshair")
    .trim(),
  border: getComputedStyle(document.documentElement)
    .getPropertyValue("--color-stage-border")
    .trim(),
  label: getComputedStyle(document.documentElement)
    .getPropertyValue("--color-label-text")
    .trim(),
};

function renderStage() {
  const { width, height } = stageCanvas.getBoundingClientRect();
  const pixelRatio = window.devicePixelRatio || 1;
  stageCanvas.width = Math.round(width * pixelRatio);
  stageCanvas.height = Math.round(height * pixelRatio);
  stageContext.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
  stageContext.clearRect(0, 0, width, height);

  const stageWidthFt = stageBlockingState.stage.widthFt;
  const stageDepthFt = stageBlockingState.stage.depthFt;
  const labelGap = 8;
  const labelHeight = 16;
  const padding = 20;
  const labelsHeight = 2 * (labelGap + labelHeight);
  const availableStageHeight = height - padding * 2 - labelsHeight;
  const stageWidth = Math.min(
    width - padding * 2,
    availableStageHeight * (stageWidthFt / stageDepthFt),
  );
  const stageHeight = stageWidth * (stageDepthFt / stageWidthFt);
  const groupHeight = stageHeight + labelsHeight;
  const left = (width - stageWidth) / 2;
  const groupTop = (height - groupHeight) / 2;
  const top = groupTop + labelGap + labelHeight;

  stageContext.fillStyle = stagePalette.stage;
  stageContext.fillRect(left, top, stageWidth, stageHeight);

  stageContext.strokeStyle = stagePalette.gridFine;
  stageContext.lineWidth = 1;
  stageContext.beginPath();
  for (let column = 1; column < stageWidthFt; column += 1) {
    if (column % 5 === 0) continue;
    const x = left + (stageWidth * column) / stageWidthFt;
    stageContext.moveTo(x, top);
    stageContext.lineTo(x, top + stageHeight);
  }
  for (let row = 1; row < stageDepthFt; row += 1) {
    if (row % 5 === 0) continue;
    const y = top + (stageHeight * row) / stageDepthFt;
    stageContext.moveTo(left, y);
    stageContext.lineTo(left + stageWidth, y);
  }
  stageContext.stroke();

  stageContext.strokeStyle = stagePalette.gridMajor;
  stageContext.lineWidth = 1;
  stageContext.beginPath();
  for (let column = 5; column < stageWidthFt; column += 5) {
    const x = left + (stageWidth * column) / stageWidthFt;
    stageContext.moveTo(x, top);
    stageContext.lineTo(x, top + stageHeight);
  }
  for (let row = 5; row < stageDepthFt; row += 5) {
    const y = top + (stageHeight * row) / stageDepthFt;
    stageContext.moveTo(left, y);
    stageContext.lineTo(left + stageWidth, y);
  }
  stageContext.stroke();

  const centerX = left + stageWidth / 2;
  const centerY = top + stageHeight / 2;
  const crosshairRadius = 14;
  stageContext.strokeStyle = stagePalette.crosshair;
  stageContext.lineWidth = 1.5;
  stageContext.beginPath();
  stageContext.moveTo(centerX - crosshairRadius, centerY);
  stageContext.lineTo(centerX + crosshairRadius, centerY);
  stageContext.moveTo(centerX, centerY - crosshairRadius);
  stageContext.lineTo(centerX, centerY + crosshairRadius);
  stageContext.stroke();
  stageContext.fillStyle = stagePalette.crosshair;
  stageContext.beginPath();
  stageContext.arc(centerX, centerY, 2, 0, Math.PI * 2);
  stageContext.fill();

  stageContext.strokeStyle = stagePalette.border;
  stageContext.lineWidth = 2;
  stageContext.strokeRect(left, top, stageWidth, stageHeight);

  stageContext.fillStyle = stagePalette.label;
  stageContext.font = "700 12px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
  stageContext.textAlign = "center";
  stageContext.textBaseline = "top";
  stageContext.fillText("BACK / BACKSTAGE", width / 2, groupTop);
  stageContext.fillText("FRONT / AUDIENCE", width / 2, top + stageHeight + labelGap);
}

renderStage();
window.addEventListener("resize", renderStage);
