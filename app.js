const DEFAULT_FORMATION_HOLD_SEC = 4;
const DEFAULT_TRANSITION_SEC = 2;
const DEFAULT_MAX_SPEED_FT_PER_SEC = 6;
const DEFAULT_PERFORMANCE_NAME = "Untitled performance";
const AI_FORMAT_ERROR = "The AI's reply wasn't in the expected format, try rephrasing";
const AI_MULTI_REQUEST_NOTE =
  "I applied one change. If you asked for more than one, send the rest as a separate message.";
const FORMATION_LAYOUT_OPS = new Set([
  "layout",
  "v",
  "x",
  "diamond",
  "triangle",
  "double_v",
  "rings",
  "diagonal_lines",
]);
const STAGE_PRESETS = {
  small: { widthFt: 24, depthFt: 18 },
  standard: { widthFt: 40, depthFt: 30 },
  large: { widthFt: 60, depthFt: 40 },
};
const SPACING_PRESETS = { tight: 2, normal: 3, roomy: 4 };
const PACE_PRESETS = { walk: 4, brisk: 6, run: 10 };

const stageBlockingState = {
  performanceName: DEFAULT_PERFORMANCE_NAME,
  stage: {
    widthFt: 40,
    depthFt: 30,
  },
  settings: {
    minSpacingFt: 3,
    maxSpeedFtPerSec: DEFAULT_MAX_SPEED_FT_PER_SEC,
    geometryChecksEnabled: true,
    showAllFormations: false,
    unit: "ft",
    boxFt: 5,
  },
  dancers: [
    { id: "d01", name: "Maya", color: "grey" },
    { id: "d02", name: "Jo", color: "red" },
    { id: "d03", name: "Alex", color: "orange" },
    { id: "d04", name: "Avery", color: "yellow" },
    { id: "d05", name: "Casey", color: "green" },
    { id: "d06", name: "Dakota", color: "teal" },
    { id: "d07", name: "Eli", color: "blue" },
    { id: "d08", name: "Finley", color: "purple" },
    { id: "d09", name: "Harper", color: "pink" },
    { id: "d10", name: "Jordan", color: "grey" },
    { id: "d11", name: "Kai", color: "red" },
    { id: "d12", name: "Lee", color: "orange" },
    { id: "d13", name: "Morgan", color: "yellow" },
    { id: "d14", name: "Quinn", color: "green" },
    { id: "d15", name: "Riley", color: "teal" },
    { id: "d16", name: "Sam", color: "blue" },
  ],
  formations: [
    {
      name: "Formation 1",
      startSec: 0,
      holdSec: DEFAULT_FORMATION_HOLD_SEC,
      transitionSec: DEFAULT_TRANSITION_SEC,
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
      startSec: 6,
      holdSec: DEFAULT_FORMATION_HOLD_SEC,
      transitionSec: DEFAULT_TRANSITION_SEC,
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

const defaultShowState = JSON.parse(JSON.stringify(stageBlockingState));
window.stageBlockingState = stageBlockingState;

const stageCanvas = document.querySelector("#stage-canvas");
const stageContext = stageCanvas.getContext("2d");
const workspaceStatus = document.querySelector("#workspace-status");
const dancerPanel = document.querySelector(".dancer-panel");
const aiChatPanel = document.querySelector(".ai-chat-panel");
const geometryPanel = document.querySelector(".geometry-panel");
const geometryPanelBadge = document.querySelector("#geometry-panel-badge");
const workspaceTitle = document.querySelector("#workspace-title");
const workspaceNameInput = document.querySelector("#workspace-name-input");
const editWorkspaceNameButton = document.querySelector("#edit-workspace-name");
const formationStrip = document.querySelector("#formation-strip");
const addFormationButton = document.querySelector("#add-formation");
const playPauseButton = document.querySelector("#play-pause");
const timelineScrubber = document.querySelector("#timeline-scrubber");
const timelineTimeLabel = document.querySelector("#timeline-time");
const timelineHelp = document.querySelector("#timeline-help");
const formationHoldDuration = document.querySelector("#formation-hold-duration");
const formationTransitionDuration = document.querySelector("#formation-transition-duration");
const minSpacingInput = document.querySelector("#min-spacing-ft");
const maxSpeedInput = document.querySelector("#max-speed-ft-per-sec");
const stageWidthInput = document.querySelector("#stage-width-ft");
const stageDepthInput = document.querySelector("#stage-depth-ft");
const stageSizeLimitNote = document.querySelector("#stage-size-limit-note");
const stagePresetInputs = Array.from(
  document.querySelectorAll('input[name="stage-preset"]'),
);
const spacingPresetInputs = Array.from(
  document.querySelectorAll('input[name="spacing-preset"]'),
);
const pacePresetInputs = Array.from(
  document.querySelectorAll('input[name="pace-preset"]'),
);
const customStageControls = document.querySelector("#custom-stage-controls");
const spacingCustomStatus = document.querySelector("#spacing-custom-status");
const paceCustomStatus = document.querySelector("#pace-custom-status");
const geometryUnitInputs = Array.from(
  document.querySelectorAll('input[name="geometry-unit"]'),
);
const boxSizeInput = document.querySelector("#box-size-ft");
const boxSizeSetting = document.querySelector("#box-size-setting");
const minSpacingUnitLabel = document.querySelector("#min-spacing-unit");
const maxSpeedUnitLabel = document.querySelector("#max-speed-unit");
const geometrySettingsError = document.querySelector("#geometry-settings-error");
const unitCaption = document.querySelector("#unit-caption");
const geometryChecksToggle = document.querySelector("#geometry-checks-toggle");
const geometryCheckOptions = document.querySelector("#geometry-check-options");
const geometrySummary = document.querySelector("#geometry-summary");
const allFormationsToggle = document.querySelector("#all-formations");
const geometryIssuesList = document.querySelector("#geometry-issues");
const aiEditForm = document.querySelector("#ai-edit-form");
const aiEditInstruction = document.querySelector("#ai-edit-instruction");
const aiEditSubmit = document.querySelector("#ai-edit-submit");
const aiChatStatus = document.querySelector("#ai-chat-status");
const aiPreviewPanel = document.querySelector("#ai-preview");
const aiPreviewExplanation = document.querySelector("#ai-preview-explanation");
const aiAcceptButton = document.querySelector("#ai-accept");
const aiRejectButton = document.querySelector("#ai-reject");
const spacingOverrideWarning = document.querySelector("#spacing-override-warning");
const spacingOverrideMessage = document.querySelector("#spacing-override-message");
const aiUndoButton = document.querySelector("#ai-undo");
const saveJsonButton = document.querySelector("#save-json");
const loadJsonButton = document.querySelector("#load-json");
const newShowButton = document.querySelector("#new-show");
const loadJsonFile = document.querySelector("#load-json-file");
const performanceLibraryToggle = document.querySelector("#performance-library-toggle");
const performanceLibraryPanel = document.querySelector("#performance-library-panel");
const performanceLibraryClose = document.querySelector("#performance-library-close");
const performanceLibraryList = document.querySelector("#performance-library-list");
const performanceStorageWarning = document.querySelector("#performance-storage-warning");
const copyCurrentRoster = document.querySelector("#copy-current-roster");
const createPerformanceButton = document.querySelector("#create-performance");
const editorError = document.querySelector("#editor-error");
const addDancerButton = document.querySelector("#add-dancer");
const removeDancerButton = document.querySelector("#remove-dancer");
const renameDancerInput = document.querySelector("#rename-dancer");
const colorPalette = document.querySelector("#color-palette");
const themeToggleButton = document.querySelector("#theme-toggle");
const themeColorMeta = document.querySelector('meta[name="theme-color"]');
const themeFavicon = document.querySelector("#theme-favicon");
const brandLogo = document.querySelector("#brand-logo");
const THEME_STORAGE_KEY = "blockr-theme-v1";
const dancerColorIds = [
  "grey",
  "red",
  "orange",
  "yellow",
  "green",
  "teal",
  "blue",
  "purple",
  "pink",
  "ink",
];
let initialTheme = window.matchMedia("(prefers-color-scheme: dark)").matches
  ? "dark"
  : "light";
try {
  const savedTheme = window.localStorage.getItem(THEME_STORAGE_KEY);
  if (savedTheme === "light" || savedTheme === "dark") initialTheme = savedTheme;
} catch (error) {
  console.warn("Could not read the saved theme preference.", error);
}
document.documentElement.dataset.theme = initialTheme;

let selectedDancerIds = new Set();
let selectedFormationIndex = 0;
let highlightedDancerIds = new Set();
let highlightedIssueKind = null;
let geometryIssues = [];
let geometryIssueListSignature = null;
let geometryIssueBadgeSignature = null;
let dismissedSpacingIssueKeys = new Set();
let previewPositions = null;
let previewFormationIndex = null;
let previewGeometryIssues = [];
let previewState = null;
let previewExplanation = "";
let isAIRequestPending = false;
let lastAcceptedEdit = null;
let isRenamingFormation = false;
let nextFormationNumber = stageBlockingState.formations.length + 1;
let nextDancerId = stageBlockingState.dancers.reduce(
  (nextId, dancer) => Math.max(nextId, Number(dancer.id.slice(1)) + 1),
  1,
);
let nextDancerNumber = stageBlockingState.dancers.length + 1;
let activePointerId = null;
let dragStartPoint = null;
let dragStartPositions = null;
let pointerDancerId = null;
let pointerWasSelected = false;
let pointerDidDrag = false;
let stageLayout = null;
let playbackTime = stageBlockingState.formations[0].startSec;
let isPlaying = false;
let animationFrameId = null;
let playbackStartTimestamp = 0;
let playbackStartTime = 0;
const FORMATION_GLIDE_DURATION_MS = 700;
let isGliding = false;
let glideStartPositions = null;
let glideStartTimestamp = 0;
let reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
let autosaveTimer = null;
let performanceLibraryIndex = null;
let currentPerformanceId = null;
let renamingPerformanceId = null;

function getColorValue(variableName) {
  return getComputedStyle(document.documentElement)
    .getPropertyValue(variableName)
    .trim();
}

function getStyleNumber(variableName) {
  return Number.parseFloat(getColorValue(variableName));
}

function normalizeDancerColor(color) {
  if (dancerColorIds.includes(color)) return color;
  if (typeof color !== "string") return null;
  const legacyColor = /^var\(--color-dancer-([a-z]+)\)$/.exec(color)?.[1];
  return legacyColor && dancerColorIds.includes(legacyColor) ? legacyColor : null;
}

const dancerColorVariable = (colorId) => `--color-dancer-${colorId}`;
const dancerColorValues = new Map();
const stagePalette = {};

function refreshThemeColors() {
  Object.assign(stagePalette, {
    stage: getColorValue("--color-stage"),
    gridFine: getColorValue("--color-grid-fine"),
    gridMajor: getColorValue("--color-grid-major"),
    crosshair: getColorValue("--color-crosshair"),
    selectionRing: getColorValue("--color-selection-ring"),
    border: getColorValue("--color-stage-border"),
    label: getColorValue("--color-label-text"),
    spacingFlag: getColorValue("--color-spacing-flag"),
    sprintFlag: getColorValue("--color-transition-flag"),
    dancerGlow: getColorValue("--color-dancer-glow"),
    stageGlow: getColorValue("--color-stage-glow"),
    shadowOff: getColorValue("--color-shadow-off"),
    accent: getColorValue("--color-accent"),
    dancerFont: `600 ${getColorValue("--stage-label-size")} ${getColorValue("--font-body")}`,
    directionFont: `600 ${getColorValue("--stage-label-size")} ${getColorValue("--font-body")}`,
    dancerDiameter: getStyleNumber("--stage-dancer-diameter"),
    dancerGlowBlur: getStyleNumber("--stage-dot-glow-blur"),
    bracketLength: getStyleNumber("--stage-frame-bracket-length"),
    frameLineWidth: getStyleNumber("--stage-frame-line-width"),
  });
  dancerColorIds.forEach((colorId) => {
    dancerColorValues.set(colorId, getColorValue(dancerColorVariable(colorId)));
  });
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  themeToggleButton.setAttribute("aria-checked", String(theme === "dark"));
  themeColorMeta.content = getColorValue("--color-theme-color");
  brandLogo.src = `assets/blockr-logo-${theme}.svg`;
  themeFavicon.href = `assets/blockr-mark-${theme}.svg`;
  refreshThemeColors();
  colorPalette.querySelectorAll("button").forEach((button) => {
    button.style.setProperty("--swatch-color", dancerColorValues.get(button.dataset.color));
  });
}

function saveThemePreference(theme) {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch (error) {
    console.warn("Could not save the theme preference.", error);
  }
}

applyTheme(initialTheme);

function getMaximumLabelRow() {
  const { depthFt } = stageBlockingState.stage;
  if (!stageLayout) return depthFt - 2;

  const gridSpacing = stageLayout.stageHeight / depthFt;
  const labelFootprint =
    Math.min(
      5,
      (stageLayout.stageWidth / stageBlockingState.stage.widthFt) * 0.35,
      (stageLayout.stageHeight / depthFt) * 0.35,
    ) + 14;
  return Math.max(1, depthFt - Math.ceil(labelFootprint / gridSpacing));
}

function snapNormalizedPosition(position) {
  const { widthFt, depthFt } = stageBlockingState.stage;
  const clampedPosition = clampToStage(position, stageBlockingState.stage);
  return {
    x:
      position.x < 0 || position.x > 1
        ? position.x
        : Math.max(1, Math.min(widthFt - 1, Math.round(clampedPosition.x * widthFt))) /
          widthFt,
    y:
      Math.max(1, Math.min(getMaximumLabelRow(), Math.round(clampedPosition.y * depthFt))) /
      depthFt,
  };
}

function getDancerDotRadius() {
  return stagePalette.dancerDiameter / 2;
}

function getStageLayout(width, height) {
  const stageWidthFt = stageBlockingState.stage.widthFt;
  const stageDepthFt = stageBlockingState.stage.depthFt;
  const labelGap = 8;
  const labelHeight = 16;
  const padding = 20;
  const labelsHeight = 2 * (labelGap + labelHeight);
  const availableStageHeight = Math.max(1, height - padding * 2 - labelsHeight);
  const wingWidthFt = FormationGeometry.wingWidthFt;
  const stageWidth = Math.max(
    1,
    Math.min(
      (width - padding * 2) / (1 + (2 * wingWidthFt) / stageWidthFt),
      availableStageHeight * (stageWidthFt / stageDepthFt),
    ),
  );
  const stageHeight = stageWidth * (stageDepthFt / stageWidthFt);
  const wingWidth = stageWidth * (wingWidthFt / stageWidthFt);
  const groupHeight = stageHeight + labelsHeight;
  const left = (width - stageWidth) / 2;
  const groupTop = (height - groupHeight) / 2;
  const top = groupTop + labelGap + labelHeight;

  return { width, stageWidth, stageHeight, wingWidth, left, top, groupTop, labelGap };
}

function findOpenPosition(formation) {
  return FormationGeometry.findOpenPosition(
    formation.positions,
    stageBlockingState.stage,
    getMaximumLabelRow(),
    2,
  );
}

function synchronizeFormationPositions() {
  stageBlockingState.formations.forEach((formation) => {
    formation.positions = FormationGeometry.sanitizePositions(
      formation.positions,
      stageBlockingState.dancers,
      stageBlockingState.stage,
    );

    stageBlockingState.dancers.forEach((dancer) => {
      if (!formation.positions[dancer.id]) {
        formation.positions[dancer.id] = findOpenPosition(formation);
      } else {
        formation.positions[dancer.id] = snapNormalizedPosition(formation.positions[dancer.id]);
      }
    });
  });
}

function resizeFormationsForStageChange(previousStage) {
  const nextStage = stageBlockingState.stage;
  const requestedScale = Math.sqrt(
    (nextStage.widthFt * nextStage.depthFt) /
      (previousStage.widthFt * previousStage.depthFt),
  );
  const marginFt = Math.min(2, nextStage.widthFt / 2, nextStage.depthFt / 2);
  const positions = [];
  let maximumScale = Number.POSITIVE_INFINITY;

  stageBlockingState.formations.forEach((formation) => {
    stageBlockingState.dancers.forEach((dancer) => {
      const position = formation.positions[dancer.id];
      if (
        !position ||
        !Number.isFinite(position.x) ||
        !Number.isFinite(position.y)
      ) {
        return;
      }
      const xFt = position.x * previousStage.widthFt;
      const yFt = position.y * previousStage.depthFt;
      const offsetXFt = xFt - previousStage.widthFt / 2;
      const offsetYFt = yFt - previousStage.depthFt / 2;
      const allowedHalfWidth =
        position.x < 0 || position.x > 1
          ? nextStage.widthFt / 2 + 4
          : Math.max(0, nextStage.widthFt / 2 - marginFt);
      const allowedHalfDepth = Math.max(
        0,
        nextStage.depthFt / 2 - marginFt,
      );
      const horizontalLimit =
        allowedHalfWidth > 0 ? allowedHalfWidth : nextStage.widthFt / 2;
      const verticalLimit =
        allowedHalfDepth > 0 ? allowedHalfDepth : nextStage.depthFt / 2;
      if (Math.abs(offsetXFt) > 0) {
        maximumScale = Math.min(
          maximumScale,
          horizontalLimit / Math.abs(offsetXFt),
        );
      }
      if (Math.abs(offsetYFt) > 0) {
        maximumScale = Math.min(
          maximumScale,
          verticalLimit / Math.abs(offsetYFt),
        );
      }
      positions.push({ position, offsetXFt, offsetYFt });
    });
  });

  const scale = Math.min(requestedScale, maximumScale);
  positions.forEach(({ position, offsetXFt, offsetYFt }) => {
    position.x = (nextStage.widthFt / 2 + offsetXFt * scale) / nextStage.widthFt;
    position.y = (nextStage.depthFt / 2 + offsetYFt * scale) / nextStage.depthFt;
  });
}

function ensureFormationPositions() {
  stageBlockingState.formations.forEach((formation) => {
    formation.positions = FormationGeometry.sanitizePositions(
      formation.positions,
      stageBlockingState.dancers,
      stageBlockingState.stage,
    );
    stageBlockingState.dancers.forEach((dancer) => {
      if (!formation.positions[dancer.id]) {
        formation.positions[dancer.id] = findOpenPosition(formation);
      }
    });
  });
}

function getCurrentFormation() {
  return stageBlockingState.formations[selectedFormationIndex];
}

function updateFormationStartTimes() {
  let startSec = 0;
  stageBlockingState.formations.forEach((formation, index) => {
    formation.startSec = startSec;
    if (index < stageBlockingState.formations.length - 1) {
      startSec += formation.holdSec + formation.transitionSec;
    }
  });
}

function easeInOutProgress(progress) {
  return progress * progress * (3 - 2 * progress);
}

function interpolatePositions(fromPositions, toPositions, progress) {
  const easedProgress = easeInOutProgress(Math.max(0, Math.min(1, progress)));
  return Object.fromEntries(
    stageBlockingState.dancers.map((dancer) => {
      const fromPosition = fromPositions[dancer.id];
      const toPosition = toPositions[dancer.id];
      return [
        dancer.id,
        {
          x: fromPosition.x + (toPosition.x - fromPosition.x) * easedProgress,
          y: fromPosition.y + (toPosition.y - fromPosition.y) * easedProgress,
        },
      ];
    }),
  );
}

function getTimelineEndSec() {
  const lastFormation =
    stageBlockingState.formations[stageBlockingState.formations.length - 1];
  return lastFormation.startSec + lastFormation.holdSec;
}

function findFormationAtTime(time) {
  return stageBlockingState.formations.findIndex(
    (formation) => Math.abs(formation.startSec - time) < 0.005,
  );
}

function getPositionsAtTime(time) {
  const formations = stageBlockingState.formations;
  if (time <= formations[0].startSec) return formations[0].positions;

  for (let index = 0; index < formations.length - 1; index += 1) {
    const from = formations[index];
    const to = formations[index + 1];
    const transitionStart = from.startSec + from.holdSec;
    if (time < transitionStart) return from.positions;
    if (from.transitionSec === 0) continue;
    if (time > to.startSec) continue;

    const progress = Math.max(
      0,
      Math.min(1, (time - transitionStart) / from.transitionSec),
    );
    return interpolatePositions(from.positions, to.positions, progress);
  }

  return formations[formations.length - 1].positions;
}

function getCurrentDisplayPositions(timestamp = performance.now()) {
  if (isGliding && glideStartPositions) {
    const progress = Math.min(
      1,
      (timestamp - glideStartTimestamp) / FORMATION_GLIDE_DURATION_MS,
    );
    return interpolatePositions(
      glideStartPositions,
      getCurrentFormation().positions,
      progress,
    );
  }
  return getPositionsAtTime(playbackTime);
}

function startFormationGlide(fromPositions) {
  if (animationFrameId !== null) cancelAnimationFrame(animationFrameId);
  animationFrameId = null;
  glideStartPositions = Object.fromEntries(
    stageBlockingState.dancers.map((dancer) => [
      dancer.id,
      { ...fromPositions[dancer.id] },
    ]),
  );
  glideStartTimestamp = performance.now();
  isGliding = !reducedMotionQuery.matches;
  playbackTime = getCurrentFormation().startSec;
  if (!isGliding) glideStartPositions = null;
  updateFormationControls();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  if (isGliding) animationFrameId = requestAnimationFrame(animatePlayback);
  else scheduleAutosave();
}

function isAtFormationStart() {
  return findFormationAtTime(playbackTime) >= 0;
}

function isEditingDisabled() {
  return (
    isPlaying ||
    isGliding ||
    isAIRequestPending ||
    previewPositions !== null ||
    !isAtFormationStart()
  );
}

function setEditorError(message) {
  editorError.textContent = message;
  editorError.hidden = !message;
}

function renderGeometryIssues() {
  if (!stageBlockingState.settings.geometryChecksEnabled) {
    geometryPanelBadge.hidden = true;
    geometryPanelBadge.textContent = "";
    geometryPanelBadge.setAttribute("aria-label", "");
    geometrySummary.textContent = "";
    geometryIssuesList.replaceChildren();
    geometryIssueListSignature = null;
    return;
  }

  const issueState =
    previewPositions === null || previewState === null
      ? stageBlockingState
      : previewState;
  const issues = GeometryIssueUI.withoutDismissed(
    previewPositions === null ? geometryIssues : previewGeometryIssues,
    issueState,
    currentPerformanceId,
    dismissedSpacingIssueKeys,
  );
  const showAllFormations = stageBlockingState.settings.showAllFormations;
  const selectedIssues = issues.filter((issue) =>
    issue.kind === "spacing"
      ? issue.formationIndex === selectedFormationIndex
      : issue.kind === "sprint"
        ? issue.toFormationIndex === selectedFormationIndex
        : issue.fromFormationIndex === selectedFormationIndex,
  );
  const visibleIssues = showAllFormations ? issues : selectedIssues;
  const issueCount = visibleIssues.length;
  geometryPanelBadge.hidden = issueCount === 0;
  geometryPanelBadge.textContent = "";
  geometryPanelBadge.setAttribute("aria-label", "Geometry issues present");
  geometrySummary.textContent =
    issueCount === 0 ? "ALL CLEAR" : `${issueCount} ISSUE${issueCount === 1 ? "" : "S"}`;
  geometrySummary.classList.toggle("is-clear", issueCount === 0);
  geometrySummary.classList.toggle("has-issues", issueCount > 0);

  const signature = JSON.stringify([
    selectedFormationIndex,
    showAllFormations,
    stageBlockingState.settings.unit,
    stageBlockingState.settings.boxFt,
    stageBlockingState.settings.maxSpeedFtPerSec,
    previewPositions !== null,
    isEditingDisabled(),
    visibleIssues.map((issue) => [
      issue.kind,
      issue.formationIndex,
      issue.fromFormationIndex,
      issue.toFormationIndex,
      issue.dancerIds,
      issue.distanceFt,
      issue.limitFt,
      issue.requiredSpeedFtPerSec,
      issue.minimumDurationSec,
      issue.transitionDurationSec,
      issue.impossibleReason,
      issue.message,
    ]),
  ]);
  if (signature === geometryIssueListSignature && geometryIssuesList.childElementCount > 0) return;
  geometryIssueListSignature = signature;
  geometryIssuesList.replaceChildren();

  if (visibleIssues.length === 0) {
    const emptyMessage = document.createElement("p");
    emptyMessage.className = "geometry-issue-empty";
    emptyMessage.textContent = showAllFormations
      ? "No issues in any formation."
      : `No issues in ${stageBlockingState.formations[selectedFormationIndex].name}.`;
    geometryIssuesList.append(emptyMessage);
    return;
  }

  const appendIssueRow = (parent, issue) => {
    const item = document.createElement("li");
    item.className = "geometry-issue-entry";
    if (issue.kind === "spacing") item.classList.add("has-dismiss");
    const row = document.createElement("button");
    row.type = "button";
    row.className = "geometry-issue-row";
    row.dataset.kind = issue.kind;
    row.title = issue.message;
    row.addEventListener("click", () => focusGeometryIssue(issue));

    const statusDot = document.createElement("span");
    statusDot.className = "geometry-issue-dot";
    statusDot.setAttribute("aria-hidden", "true");

    const dancerNames =
      issue.kind === "spacing"
        ? issue.dancerIds
            .map(
              (dancerId, index) =>
                issue.dancerNames?.[index] ||
                stageBlockingState.dancers.find((dancer) => dancer.id === dancerId)?.name ||
                `Dancer ${dancerId}`,
            )
            .join(" and ")
        : issue.dancerName ||
          stageBlockingState.dancers.find((dancer) => dancer.id === issue.dancerIds[0])?.name ||
          `Dancer ${issue.dancerIds[0]}`;

    const copy = document.createElement("span");
    copy.className = "geometry-issue-copy";
    const summary = document.createElement("span");
    summary.className = "geometry-issue-summary";
    const detail = document.createElement("span");
    detail.className = "geometry-issue-detail";
    if (issue.kind === "spacing") {
      summary.textContent = `${dancerNames} are very close`;
      detail.textContent =
        `About ${formatFeet(issue.distanceFt)} apart (minimum ${formatFeet(issue.limitFt)})`;
    } else if (issue.kind === "data") {
      summary.textContent = `${dancerNames} has a transition data error`;
      detail.textContent = "The distance is greater than the stage diagonal. Check the saved positions.";
    } else {
      const duration = getSuggestedTransitionDuration(issue);
      const requiredSpeed =
        issue.transitionDurationSec > 0
          ? issue.distanceFt / issue.transitionDurationSec
          : Infinity;
      const pace = paceNameForSpeed(requiredSpeed);
      const targetPace = paceNameForSpeed(issue.maxSpeedFtPerSec);
      const durationText =
        duration === null ? "no safe time" : `${formatGeometryNumber(duration)} secs`;
      summary.textContent =
        `Getting to ${issue.toFormationName}: ${dancerNames} covers ${formatFeet(issue.distanceFt)} in ${formatGeometryNumber(issue.transitionDurationSec)} secs`;
      detail.textContent =
        `This is a ${pace}. Give ${dancerNames} ${durationText} for a ${targetPace}.`;
    }

    copy.append(summary, detail);
    row.append(statusDot, copy);
    item.append(row);

    if (issue.kind === "spacing") {
      const dismissalButton = document.createElement("button");
      dismissalButton.type = "button";
      dismissalButton.className = "geometry-issue-dismiss";
      dismissalButton.textContent = "×";
      dismissalButton.setAttribute("aria-label", `Ignore spacing concern: ${dancerNames}`);
      dismissalButton.title = "Ignore this spacing concern until geometry changes";
      dismissalButton.addEventListener("click", () => {
        const key = GeometryIssueUI.spacingKey(issue, issueState, currentPerformanceId);
        if (key === null) return;
        dismissedSpacingIssueKeys.add(key);
        geometryIssueListSignature = null;
        refreshFormationIssueBadges();
        renderGeometryIssues();
        renderStage();
      });
      item.append(dismissalButton);
    }

    if (issue.kind === "sprint") {
      const duration = getSuggestedTransitionDuration(issue);
      const setTimeButton = document.createElement("button");
      setTimeButton.type = "button";
      setTimeButton.className = "geometry-set-time";
      setTimeButton.disabled = duration === null || isEditingDisabled();
      setTimeButton.textContent =
        duration === null ? "Unavailable" : `Give ${formatGeometryNumber(duration)} secs`;
      setTimeButton.setAttribute(
        "aria-label",
        duration === null
          ? `No safe transition time for ${dancerNames}`
          : `Give ${dancerNames} ${formatGeometryNumber(duration)} seconds for a ${paceNameForSpeed(issue.maxSpeedFtPerSec)}`,
      );
      setTimeButton.addEventListener("click", () => setTransitionToSuggestedTime(issue));
      item.append(setTimeButton);
    }

    parent.append(item);
  };

  const appendIssueGroup = (title, issues) => {
    if (issues.length === 0) return;
    const group = document.createElement("section");
    group.className = "geometry-issue-group";
    const heading = document.createElement("h4");
    heading.textContent = `${title} (${issues.length} issue${issues.length === 1 ? "" : "s"})`;
    const list = document.createElement("ul");
    list.className = "geometry-issue-items";
    issues.forEach((issue) => appendIssueRow(list, issue));
    group.append(heading, list);
    geometryIssuesList.append(group);
  };

  GeometryIssueUI.groupByFormation(visibleIssues, stageBlockingState.formations).forEach(
    (group) => appendIssueGroup(group.name, group.issues),
  );
}

function getSuggestedTransitionDuration(issue) {
  if (!Number.isFinite(issue.minimumDurationSec)) return null;
  return Math.min(
    30,
    Math.max(0, Math.ceil((issue.minimumDurationSec - 1e-9) * 2) / 2),
  );
}

function setTransitionToSuggestedTime(issue) {
  const duration = getSuggestedTransitionDuration(issue);
  const formation = stageBlockingState.formations[issue.fromFormationIndex];
  if (duration === null || !formation || isEditingDisabled()) return;

  formation.transitionSec = duration;
  selectedFormationIndex = issue.fromFormationIndex;
  updateFormationStartTimes();
  playbackTime = getCurrentFormation().startSec;
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  setEditorError("");
  updateFormationControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function formatGeometryNumber(value) {
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

function getDisplayUnitValue(valueFt) {
  const { unit, boxFt } = stageBlockingState.settings;
  return unit === "box" ? GeometryUnits.feetToBoxes(valueFt, boxFt) : valueFt;
}

function formatUnitQuantity(valueFt, isSpeed = false) {
  const settings = stageBlockingState.settings;
  const roundedValue = Number(getDisplayUnitValue(valueFt).toFixed(1));
  const unitName =
    settings.unit === "box"
      ? roundedValue === 1
        ? "box"
        : "boxes"
      : "ft";
  return `${formatGeometryNumber(roundedValue)} ${unitName}${isSpeed ? "/s" : ""}`;
}

function formatUnitInput(valueFt) {
  return String(Number(getDisplayUnitValue(valueFt).toFixed(2)));
}

function formatDuration(seconds) {
  return Number.isFinite(seconds) ? `${formatGeometryNumber(seconds)} s` : "no finite duration";
}

function formatFeet(distanceFt) {
  const roundedValue = Number(distanceFt.toFixed(1));
  return `${formatGeometryNumber(roundedValue)} ft`;
}

function paceNameForSpeed(speedFtPerSec) {
  if (speedFtPerSec < 4.5) return "walk";
  if (speedFtPerSec < 7) return "brisk walk";
  if (speedFtPerSec <= 11) return "run";
  return "sprint";
}

function formatSprintIssue(distance) {
  const requiredSpeed =
    distance.transitionDurationSec > 0
      ? distance.distanceFt / distance.transitionDurationSec
      : Infinity;
  const duration = getSuggestedTransitionDuration(distance);
  return `${distance.dancerName} covers ${formatFeet(distance.distanceFt)} in ${formatDuration(distance.transitionDurationSec)}, which is a ${paceNameForSpeed(requiredSpeed)}. Give ${distance.dancerName} ${duration === null ? "no safe time" : formatDuration(duration)} to make it a ${paceNameForSpeed(distance.maxSpeedFtPerSec)}.`;
}

function refreshGeometryIssues() {
  const checksEnabled = stageBlockingState.settings.geometryChecksEnabled;
  geometryIssues = checksEnabled ? collectGeometryIssues(stageBlockingState) : [];
  previewGeometryIssues =
    checksEnabled && previewState !== null
      ? collectGeometryIssues({
          ...previewState,
          settings: { ...previewState.settings, geometryChecksEnabled: true },
        })
      : [];
  const dismissalContexts = [{ issues: geometryIssues, state: stageBlockingState }];
  if (previewState !== null) {
    dismissalContexts.push({ issues: previewGeometryIssues, state: previewState });
  }
  GeometryIssueUI.pruneDismissed(
    dismissedSpacingIssueKeys,
    dismissalContexts,
    currentPerformanceId,
  );
  refreshFormationIssueBadges();

  renderGeometryIssues();
}

function refreshFormationIssueBadges() {
  const issueState =
    previewPositions === null || previewState === null
      ? stageBlockingState
      : previewState;
  const issues =
    stageBlockingState.settings.geometryChecksEnabled
      ? GeometryIssueUI.withoutDismissed(
          previewPositions === null ? geometryIssues : previewGeometryIssues,
          issueState,
          currentPerformanceId,
          dismissedSpacingIssueKeys,
        )
      : [];
  const badgeSignature = JSON.stringify([
    stageBlockingState.formations.map((_, formationIndex) =>
      issues.filter(
        (issue) =>
          (issue.kind === "spacing" && issue.formationIndex === formationIndex) ||
          (issue.kind === "sprint" && issue.toFormationIndex === formationIndex) ||
          (issue.kind === "data" && issue.fromFormationIndex === formationIndex),
      ).length,
    ),
  ]);
  if (badgeSignature !== geometryIssueBadgeSignature) {
    geometryIssueBadgeSignature = badgeSignature;
    renderFormationStrip();
  }
}

function collectGeometryIssues(state) {
  if (!state.settings.geometryChecksEnabled || state.dancers.length === 0) return [];
  const { dancers, formations, settings, stage } = state;
  const issues = [];
  formations.forEach((formation, formationIndex) => {
    minSpacingViolations(formation, dancers, stage, settings.minSpacingFt).forEach(
      (violation) => {
        issues.push({
          kind: "spacing",
          formationIndex,
          formationName: formation.name,
          dancerIds: violation.dancerIds,
          dancerNames: violation.dancerNames,
          distanceFt: violation.distanceFt,
          limitFt: violation.limitFt,
          message: `${violation.dancerNames[0]} and ${violation.dancerNames[1]} are very close (about ${formatFeet(violation.distanceFt)} apart).`,
        });
      },
    );
  });

  sprintDistances(formations, dancers, stage, settings.maxSpeedFtPerSec)
    .filter((distance) => distance.flagged || distance.dataError)
    .forEach((distance) => {
      const isDataError = distance.dataError;
      issues.push({
        kind: isDataError ? "data" : "sprint",
        fromFormationIndex: distance.fromFormationIndex,
        toFormationIndex: distance.toFormationIndex,
        fromFormationName: distance.fromFormationName,
        toFormationName: distance.toFormationName,
        dancerIds: [distance.dancerId],
        dancerName: distance.dancerName,
        distanceFt: distance.distanceFt,
        transitionDurationSec: distance.transitionDurationSec,
        requiredSpeedFtPerSec: distance.requiredSpeedFtPerSec,
        minimumDurationSec: distance.minimumDurationSec,
        impossible: distance.impossible,
        dataError: isDataError,
        impossibleReason: distance.impossibleReason,
        maxSpeedFtPerSec: distance.maxSpeedFtPerSec,
        message: isDataError
          ? `${distance.dancerName}'s transition distance is longer than the stage diagonal. Check the saved positions.`
          : formatSprintIssue(distance),
      });
    });

  return issues;
}

function updateAIControls() {
  const hasPreview = previewPositions !== null;
  aiEditInstruction.disabled = isAIRequestPending || hasPreview;
  aiEditSubmit.disabled = isEditingDisabled() || !aiEditInstruction.value.trim();
  aiAcceptButton.disabled = !hasPreview;
  aiRejectButton.disabled = !hasPreview;
  aiUndoButton.disabled = !lastAcceptedEdit || isAIRequestPending || hasPreview || isPlaying;
  aiPreviewPanel.hidden = !hasPreview;
}

function setSpacingOverrideConfirmation(active) {
  spacingOverrideWarning.hidden = !active;
  aiAcceptButton.textContent = active ? "Apply Anyway" : "Accept";
  aiRejectButton.textContent = active ? "Cancel" : "Reject";
}

function setAIStatus(message, isError = false) {
  aiChatStatus.textContent = message;
  aiChatStatus.classList.toggle("has-error", isError);
}

const AI_NO_VALID_CHANGE_MESSAGE =
  "No changes made. I couldn't find a valid change for that request.";

function aiRequestFailureMessage(instruction) {
  const requestText = (
    instruction.trim().replace(/\s+/g, " ").slice(0, 60).replace(/[ .!?]+$/, "") ||
    "this request"
  );
  return (
    `I can't do that yet: ${requestText}. I can: arrange layouts (grid, rows, columns, circle, ` +
    "V, X, diamond, triangle), swap dancers, move groups, rotate rings, add/remove dancers, " +
    "add formations, set colors. Try rephrasing, or do this one by hand."
  );
}

const WHOLE_FORMATION_LAYOUT_KINDS = new Set([
  "grid",
  "rows",
  "columns",
  "windows",
  "circle",
  "arc",
  "wedge",
  "v",
  "diamond",
  "x",
  "line",
]);
const WHOLE_FORMATION_LAYOUT_OPS = new Set([
  "diagonal_lines",
  "double_v",
  "rotate_ring",
  "triangle",
  "v",
]);

function requestTargetsSelectedDancers(instruction) {
  return /\b(?:selected|these|them)\b|\bthe\s+\w+\s+ones\b/i.test(instruction);
}

function scopeFormationLayoutOperations(operations, instruction) {
  const targetsSelectedDancers =
    selectedDancerIds.size > 0 && requestTargetsSelectedDancers(instruction);
  return operations.map((operation) => {
    const isWholeFormationLayout =
      (operation.op === "layout" &&
        WHOLE_FORMATION_LAYOUT_KINDS.has(operation.kind)) ||
      WHOLE_FORMATION_LAYOUT_OPS.has(operation.op);
    if (!isWholeFormationLayout) return operation;
    if (targetsSelectedDancers) {
      if (operation.dancers === "selected") return operation;
      return { ...operation, dancers: "selected" };
    }
    const target = "all";
    if (operation.dancers === target) return operation;
    if (operation.dancers === "selected") {
      return { ...operation, dancers: target };
    }
    return operation;
  });
}

function knownAIEditFailureMessage(error, instruction) {
  if (!(error instanceof Error)) return null;
  const gridMismatch = error.message.match(
    /(?:this )?grid has (\d+) slots but (\d+) dancers were selected/i,
  );
  if (gridMismatch) {
    const [, requiredDancers, availableDancers] = gridMismatch;
    const requestedRows = instruction.match(
      /\b(\d+)\s+(?:lines?|rows?)\s+of\b/i,
    )?.[1] ?? availableDancers;
    const selectedCount = selectedDancerIds.size;
    if (
      selectedCount > 0 &&
      selectedCount < stageBlockingState.dancers.length
    ) {
      const selectedVerb = selectedCount === 1 ? "is" : "are";
      return (
        `That layout needs ${requiredDancers} dancers but ${selectedCount} ${selectedVerb} selected. ` +
        `Click empty stage space to deselect, or ask for 'make ${requestedRows} lines'.`
      );
    }
    return (
      `That layout needs ${requiredDancers} dancers but there are ${availableDancers}. ` +
      `Add or remove dancers, or ask for 'make ${requestedRows} lines' to split everyone evenly.`
    );
  }
  if (error.name === "EditAssertionError") {
    if (/outside the .*stage margin/i.test(error.message)) {
      return "That change would put dancers outside the stage. Try a smaller or more centered layout.";
    }
    if (/shares a slot with/i.test(error.message)) {
      return "That layout puts two dancers in the same spot. Try another arrangement.";
    }
    if (/an unintended dancer moved/i.test(error.message)) {
      return "That change would move dancers outside the requested selection. Select the intended dancers and try again.";
    }
    return "That change does not satisfy a geometry rule. Try a different arrangement.";
  }
  return null;
}

function needsMultiRequestNote(instruction, operations) {
  const joinsActions = /\b(?:and|then|also)\b/i.test(instruction);
  const layoutCount = operations.filter(
    (operation) => FORMATION_LAYOUT_OPS.has(operation.op),
  ).length;
  return joinsActions && layoutCount === 1;
}

function validateAIEditResponse(response) {
  const allowedResponseKeys = ["ops", "explanation", "message", "usage", "source", "routing"];
  const hasExplanation = isRecord(response) &&
    Object.prototype.hasOwnProperty.call(response, "explanation");
  const hasMessage = isRecord(response) &&
    Object.prototype.hasOwnProperty.call(response, "message");
  if (
    !isRecord(response) ||
    Object.keys(response).some((key) => !allowedResponseKeys.includes(key)) ||
    !Object.prototype.hasOwnProperty.call(response, "ops") ||
    hasExplanation === hasMessage ||
    !Array.isArray(response.ops)
  ) {
    throw new Error(AI_FORMAT_ERROR);
  }
  const userMessage = hasMessage ? response.message : response.explanation;
  if (typeof userMessage !== "string") {
    throw new Error(AI_FORMAT_ERROR);
  }
  if (hasMessage && (response.ops.length > 0 || response.source !== "deterministic")) {
    throw new Error(AI_FORMAT_ERROR);
  }
  if ("source" in response && !["deterministic", "model"].includes(response.source)) {
    throw new Error(AI_FORMAT_ERROR);
  }
  if ("usage" in response) {
    const usageKeys = ["cost", "prompt_tokens", "completion_tokens", "total_tokens"];
    if (
      !isRecord(response.usage) ||
      Object.keys(response.usage).some((key) => !usageKeys.includes(key)) ||
      Object.values(response.usage).some(
        (value) => typeof value !== "number" || !Number.isFinite(value) || value < 0,
      )
    ) {
      throw new Error(AI_FORMAT_ERROR);
    }
  }
  if ("routing" in response) {
    const routing = response.routing;
    const routingKeys = [
      "initial_model",
      "model",
      "reason",
      "models_attempted",
      "fallback_used",
      "fallback_reason",
      "latency_ms",
      "success",
    ];
    const knownReasons = new Set([
      "abstract_request",
      "complex_formation",
      "deterministic_shortcut",
      "follow_up_request",
      "geometry_revision",
      "multi_step_request",
      "nested_formation",
      "routing_disabled",
      "straightforward_request",
    ]);
    const validModel = (model) =>
      model === null || (typeof model === "string" && model.length > 0 && model.length <= 200);
    if (
      !isRecord(routing) ||
      Object.keys(routing).length !== routingKeys.length ||
      Object.keys(routing).some((key) => !routingKeys.includes(key)) ||
      !validModel(routing.initial_model) ||
      !validModel(routing.model) ||
      !knownReasons.has(routing.reason) ||
      !Array.isArray(routing.models_attempted) ||
      routing.models_attempted.length > 2 ||
      routing.models_attempted.some((model) => !validModel(model) || model === null) ||
      typeof routing.fallback_used !== "boolean" ||
      (routing.fallback_reason !== null && routing.fallback_reason !== "invalid_response") ||
      typeof routing.latency_ms !== "number" ||
      !Number.isFinite(routing.latency_ms) ||
      routing.latency_ms < 0 ||
      typeof routing.success !== "boolean" ||
      (routing.fallback_used &&
        (routing.models_attempted.length !== 2 ||
          routing.fallback_reason !== "invalid_response" ||
          routing.model !== routing.models_attempted[1])) ||
      (!routing.fallback_used &&
        (routing.models_attempted.length > 1 || routing.fallback_reason !== null))
    ) {
      throw new Error(AI_FORMAT_ERROR);
    }
  }

  const dancerNames = new Set(stageBlockingState.dancers.map((dancer) => dancer.name));
  const selectors = new Set([
    "all",
    "selected",
    "front row",
    "back row",
    "left half",
    "right half",
    "inner ring",
    "outer ring",
  ]);
  response.ops.forEach((operation) => {
    if (!isRecord(operation) || typeof operation.op !== "string") {
      throw new Error(AI_FORMAT_ERROR);
    }
    if (operation.op === "add_formation" || operation.op === "add_dancers") return;
    let selector = null;
    if (operation.op === "swap") {
      if (
        typeof operation.a !== "string" ||
        typeof operation.b !== "string" ||
        !dancerNames.has(operation.a) ||
        !dancerNames.has(operation.b)
      ) {
        throw new Error(AI_FORMAT_ERROR);
      }
      return;
    }
    if ("dancers" in operation) selector = operation.dancers;
    if (typeof selector === "string" && !selectors.has(selector)) {
      throw new Error(AI_FORMAT_ERROR);
    }
    if (
      !Array.isArray(selector) &&
      typeof selector !== "string"
    ) {
      throw new Error(AI_FORMAT_ERROR);
    }
    if (
      Array.isArray(selector) &&
      (selector.length === 0 ||
        selector.some((name) => typeof name !== "string" || !dancerNames.has(name)))
    ) {
      throw new Error(AI_FORMAT_ERROR);
    }
    if ("adjacentPairs" in operation) {
      const pairs = operation.adjacentPairs;
      const pairedNames = new Set();
      if (!Array.isArray(pairs) || pairs.length === 0) {
        throw new Error(AI_FORMAT_ERROR);
      }
      pairs.forEach((pair) => {
        if (
          !isRecord(pair) ||
          !Array.isArray(pair.dancers) ||
          pair.dancers.length !== 2 ||
          pair.dancers.some((name) => typeof name !== "string" || !dancerNames.has(name)) ||
          pair.dancers[0] === pair.dancers[1] ||
          Object.keys(pair).some((key) => !["dancers", "row"].includes(key)) ||
          ("row" in pair && !["front", "back"].includes(pair.row)) ||
          pair.dancers.some((name) => pairedNames.has(name)) ||
          (Array.isArray(selector) && pair.dancers.some((name) => !selector.includes(name)))
        ) {
          throw new Error(AI_FORMAT_ERROR);
        }
        pair.dancers.forEach((name) => pairedNames.add(name));
      });
    }
  });
  const validatedResponse = {
    ops: response.ops,
    explanation: userMessage.replace(/\s+/g, " ").trim(),
    source: response.source ?? "unknown",
  };
  if ("usage" in response) validatedResponse.usage = response.usage;
  if ("routing" in response) validatedResponse.routing = response.routing;
  return validatedResponse;
}

function resetAIPreview() {
  setSpacingOverrideConfirmation(false);
  spacingOverrideMessage.textContent = "";
  previewPositions = null;
  previewFormationIndex = null;
  previewGeometryIssues = [];
  previewState = null;
  previewExplanation = "";
  aiPreviewExplanation.textContent = "";
  aiPreviewPanel.hidden = true;
  geometryIssueListSignature = null;
}

async function reportAIAudit(audit) {
  try {
    const response = await fetch("/api/edit/audit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(audit),
    });
    if (!response.ok) {
      throw new Error(`AI edit audit logging failed (HTTP ${response.status}).`);
    }
  } catch (error) {
    console.error("[AI edit audit logging failed]", error);
  }
}

async function requestAIEditProposal(payload) {
  const response = await fetch("/api/edit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  let responseData;
  try {
    responseData = await response.json();
  } catch {
    throw new Error("The backend returned an invalid response.");
  }
  if (!response.ok) {
    throw new Error(
      isRecord(responseData) && typeof responseData.message === "string"
        ? responseData.message
        : isRecord(responseData) && typeof responseData.error === "string"
          ? responseData.error
        : `AI request failed (HTTP ${response.status}).`,
    );
  }
  return validateAIEditResponse(responseData);
}

async function handleAIEditSubmit(event) {
  event.preventDefault();
  const instruction = aiEditInstruction.value.trim();
  if (!instruction || isEditingDisabled()) return;
  if (stageBlockingState.dancers.length === 0) {
    setAIStatus(
      "This performance has no dancers. Use Add Dancer to add dancers before asking for a formation.",
      true,
    );
    return;
  }

  const audit = {
    instruction,
    source: "unknown",
    ops: [],
    selectorResolutions: [],
    assertionFailure: null,
  };
  isAIRequestPending = true;
  setAIStatus("Requesting a formation suggestion…");
  updateFormationControls();
  updateControls();

  try {
    const layoutContext = FormationGeometry.layoutContext(
      getCurrentFormation(),
      stageBlockingState.dancers.map((dancer) => dancer.id),
      stageBlockingState.stage,
      stageBlockingState.settings,
    );
    const requestPayload = {
      state: stageBlockingState,
      formationIndex: selectedFormationIndex,
      instruction,
      layoutContext,
      selectedDancerIds: [...selectedDancerIds],
    };
    let proposal = await requestAIEditProposal(requestPayload);
    audit.source = proposal.source;
    audit.ops = proposal.ops;
    if (proposal.ops.length === 0) {
      await reportAIAudit(audit);
      resetAIPreview();
      refreshFormationIssueBadges();
      setAIStatus(
        proposal.source === "deterministic"
          ? proposal.explanation
          : AI_NO_VALID_CHANGE_MESSAGE,
      );
      return;
    }

    const applyProposal = (operations) =>
      FormationGeometry.applyStructuredOperations(
        stageBlockingState,
        scopeFormationLayoutOperations(operations, instruction),
        selectedFormationIndex,
        [...selectedDancerIds],
        {
          ...stageBlockingState.settings,
          defaultHoldSec: DEFAULT_FORMATION_HOLD_SEC,
          defaultTransitionSec: DEFAULT_TRANSITION_SEC,
          allowedColorIds: dancerColorIds,
          allowSpacingViolations: true,
        },
      );
    let operationResult;
    try {
      operationResult = applyProposal(proposal.ops);
    } catch (error) {
      if (error?.name !== "EditAssertionError") throw error;
      audit.assertionFailure = error.message;
      proposal = await requestAIEditProposal({
        ...requestPayload,
        revisionFeedback: {
          plan: proposal.ops,
          failure: error.message.slice(0, 500),
        },
      });
      if (proposal.ops.length === 0) {
        throw new Error(proposal.explanation || "The AI could not revise the formation plan.");
      }
      audit.source = proposal.source;
      audit.ops = proposal.ops;
      operationResult = applyProposal(proposal.ops);
    }
    audit.selectorResolutions = operationResult.selectorResolutions;
    const offStageMoveRequested =
      /\boff(?:\s+the)?[\s-]*stage\b/i.test(instruction) &&
      /\b\d+(?:\.\d+)?\s*(?:ft|feet|foot)\b/i.test(instruction);
    const blockedMoveReport = operationResult.reports.find((report) =>
      /^Move (?:partially )?blocked:/i.test(report),
    );
    if (
      offStageMoveRequested &&
      blockedMoveReport
    ) {
      const moveOperation = proposal.ops.find(
        (operation) => operation.op === "move",
      );
      const moveDistance = moveOperation?.distanceFt;
      const blockedMessage =
        blockedMoveReport.startsWith("Move partially blocked:") &&
        Number.isFinite(moveDistance)
          ? `Move blocked: the requested ${moveDistance.toFixed(1)} ft move would place dancers outside the stage margin; no positions changed.`
          : blockedMoveReport;
      await reportAIAudit(audit);
      resetAIPreview();
      refreshFormationIssueBadges();
      renderGeometryIssues();
      renderStage();
      setAIStatus(`${blockedMessage} Stage limits can't be overridden.`, true);
      return;
    }
    const proposedState = operationResult.state;
    const proposedFormationIndex = operationResult.formationIndex;
    const proposedFormation = proposedState.formations[proposedFormationIndex];
    const currentFormation = stageBlockingState.formations[selectedFormationIndex];
    const positions = {};
    proposedState.dancers.forEach((dancer) => {
      const currentPosition = currentFormation?.positions[dancer.id];
      const proposedPosition = proposedFormation.positions[dancer.id];
      if (
        !currentPosition ||
        currentPosition.x !== proposedPosition.x ||
        currentPosition.y !== proposedPosition.y
      ) {
        positions[dancer.id] = { ...proposedPosition };
      }
    });
    const proposedIssues = collectGeometryIssues(proposedState);
    const issueCounts = Object.fromEntries(
      ["spacing", "sprint", "data"].map((kind) => [
        kind,
        proposedIssues.filter((issue) => issue.kind === kind).length,
      ]),
    );
    const positionsInFeet = (state, formation) =>
      Object.fromEntries(
        state.dancers.map((dancer) => {
          const position = formation.positions[dancer.id];
          return [
            dancer.id,
            {
              xFt: position.x * state.stage.widthFt,
              yFt: position.y * state.stage.depthFt,
            },
          ];
        }),
      );
    audit.trace = {
      instruction,
      source: proposal.source,
      beforePositionsFt: positionsInFeet(
        stageBlockingState,
        currentFormation,
      ),
      afterPositionsFt: positionsInFeet(
        proposedState,
        proposedFormation,
      ),
      validation: {
        stageBoundsPassed: true,
        issueCounts,
        reports: operationResult.reports,
      },
    };
    if (JSON.stringify(proposedState) === JSON.stringify(stageBlockingState)) {
      await reportAIAudit(audit);
      resetAIPreview();
      refreshFormationIssueBadges();
      const noChangeMessage =
        proposal.source !== "deterministic" && operationResult.reports.length === 0
          ? AI_NO_VALID_CHANGE_MESSAGE
          : [...operationResult.reports, "No changes made."]
              .filter(Boolean)
              .join(" ");
      setAIStatus(noChangeMessage);
      return;
    }

    previewPositions = positions;
    previewFormationIndex = proposedFormationIndex;
    previewGeometryIssues = proposedIssues;
    previewState = proposedState;
    const previewMessages = [
      proposal.explanation,
      ...operationResult.reports,
    ].filter(Boolean);
    if (needsMultiRequestNote(instruction, proposal.ops)) {
      previewMessages.push(AI_MULTI_REQUEST_NOTE);
    }
    previewExplanation = previewMessages.join(" ");
    aiPreviewExplanation.textContent = previewExplanation;
    aiPreviewPanel.hidden = false;
    await reportAIAudit(audit);
    setAIStatus("");
    refreshFormationIssueBadges();
    geometryIssueListSignature = null;
    updateFormationControls();
    updateControls();
    renderGeometryIssues();
    renderStage();
  } catch (error) {
    if (Array.isArray(error?.selectorResolutions)) {
      audit.selectorResolutions = error.selectorResolutions;
    }
    if (error?.name === "EditAssertionError") {
      audit.assertionFailure = error.message;
    }
    await reportAIAudit(audit);
    resetAIPreview();
    refreshFormationIssueBadges();
    renderGeometryIssues();
    renderStage();
    setAIStatus(
      knownAIEditFailureMessage(error, instruction) ??
        aiRequestFailureMessage(instruction),
      true,
    );
  } finally {
    isAIRequestPending = false;
    updateFormationControls();
    updateControls();
    renderGeometryIssues();
  }
}

function showSpacingOverrideWarning(issues) {
  const minimumSpacingFt = stageBlockingState.settings.minSpacingFt;
  spacingOverrideMessage.textContent =
    `The preview has ${issues.length} dancer pair${issues.length === 1 ? "" : "s"} ` +
    `closer than the minimum spacing of ${formatFeet(minimumSpacingFt)}.`;
  setSpacingOverrideConfirmation(true);
}

function acceptAIPreview() {
  if (
    previewPositions === null ||
    previewFormationIndex === null ||
    previewState === null
  ) {
    return;
  }
  if (!spacingOverrideWarning.hidden) {
    applyAIPreview();
    return;
  }
  const spacingIssues = GeometryIssueUI.withoutDismissed(
    previewGeometryIssues.filter(
      (issue) =>
        issue.kind === "spacing" &&
        issue.formationIndex === previewFormationIndex,
    ),
    previewState,
    currentPerformanceId,
    dismissedSpacingIssueKeys,
  );
  if (spacingIssues.length > 0) {
    showSpacingOverrideWarning(spacingIssues);
    return;
  }
  applyAIPreview();
}

function applyAIPreview() {
  if (
    previewPositions === null ||
    previewFormationIndex === null ||
    previewState === null
  ) {
    return;
  }
  const previousState = JSON.parse(JSON.stringify(stageBlockingState));
  const previousSelectedDancerIds = [...selectedDancerIds];
  const acceptedState = JSON.parse(JSON.stringify(previewState));
  const addedDancerIds = acceptedState.dancers
    .filter((dancer) => !previousState.dancers.some((entry) => entry.id === dancer.id))
    .map((dancer) => dancer.id);
  FormationGeometry.replaceStateSnapshot(stageBlockingState, acceptedState);
  lastAcceptedEdit = {
    previousState,
    acceptedState: null,
    previousFormationIndex: selectedFormationIndex,
    previousSelectedDancerIds,
  };
  selectedFormationIndex = previewFormationIndex;
  if (addedDancerIds.length > 0) {
    selectedDancerIds = new Set(addedDancerIds);
  }
  updateSequenceNumbers();
  playbackTime = stageBlockingState.formations[selectedFormationIndex].startSec;
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  resetAIPreview();
  setAIStatus("Accepted. You can undo this edit.");
  updateFormationControls();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  lastAcceptedEdit.acceptedState = JSON.parse(JSON.stringify(stageBlockingState));
  scheduleAutosave();
}

function rejectAIPreview() {
  if (previewPositions === null) return;
  if (!spacingOverrideWarning.hidden) {
    setSpacingOverrideConfirmation(false);
    setAIStatus("");
    return;
  }
  resetAIPreview();
  setAIStatus("Preview rejected. The formation was not changed.");
  updateFormationControls();
  updateControls();
  refreshFormationIssueBadges();
  renderGeometryIssues();
  renderStage();
}

function undoLastAcceptedAIEdit() {
  if (!lastAcceptedEdit || isAIRequestPending || previewPositions !== null) return;
  if (isPlaying) stopPlayback();
  if (
    !lastAcceptedEdit.acceptedState ||
    JSON.stringify(stageBlockingState) !== JSON.stringify(lastAcceptedEdit.acceptedState)
  ) {
    lastAcceptedEdit = null;
    setAIStatus("The performance changed after this AI edit; nothing was undone.", true);
    updateAIControls();
    return;
  }
  FormationGeometry.replaceStateSnapshot(
    stageBlockingState,
    lastAcceptedEdit.previousState,
  );
  selectedFormationIndex = Math.max(
    0,
    Math.min(
      lastAcceptedEdit.previousFormationIndex,
      stageBlockingState.formations.length - 1,
    ),
  );
  selectedDancerIds = new Set(
    lastAcceptedEdit.previousSelectedDancerIds.filter((dancerId) =>
      stageBlockingState.dancers.some((dancer) => dancer.id === dancerId),
    ),
  );
  lastAcceptedEdit = null;
  updateSequenceNumbers();
  playbackTime = stageBlockingState.formations[selectedFormationIndex].startSec;
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  setAIStatus("Undid the last accepted AI edit.");
  updateFormationControls();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function syncGeometrySettingsInputs() {
  const settings = stageBlockingState.settings;
  const stage = stageBlockingState.stage;
  minSpacingInput.value = formatUnitInput(settings.minSpacingFt);
  maxSpeedInput.value = formatUnitInput(settings.maxSpeedFtPerSec);
  stageWidthInput.value = String(stage.widthFt);
  stageDepthInput.value = String(stage.depthFt);
  boxSizeInput.value = String(Number(settings.boxFt.toFixed(2)));
  const stagePreset =
    Object.entries(STAGE_PRESETS).find(
      ([, dimensions]) =>
        dimensions.widthFt === stage.widthFt && dimensions.depthFt === stage.depthFt,
    )?.[0] ?? "custom";
  stagePresetInputs.forEach((input) => {
    input.checked = input.value === stagePreset;
  });
  customStageControls.hidden = stagePreset !== "custom";
  const spacingPreset =
    Object.entries(SPACING_PRESETS).find(([, value]) => value === settings.minSpacingFt)?.[0] ??
    null;
  spacingPresetInputs.forEach((input) => {
    input.checked = input.value === spacingPreset;
  });
  spacingCustomStatus.hidden = spacingPreset !== null;
  const pacePreset =
    Object.entries(PACE_PRESETS).find(([, value]) => value === settings.maxSpeedFtPerSec)?.[0] ??
    null;
  pacePresetInputs.forEach((input) => {
    input.checked = input.value === pacePreset;
  });
  paceCustomStatus.hidden = pacePreset !== null;
  geometryUnitInputs.forEach((input) => {
    input.checked = input.value === settings.unit;
  });
  boxSizeSetting.hidden = settings.unit !== "box";
  minSpacingUnitLabel.textContent = settings.unit === "box" ? "boxes" : "ft";
  maxSpeedUnitLabel.textContent = settings.unit === "box" ? "boxes/s" : "ft/s";
  allFormationsToggle.checked = settings.showAllFormations;
  geometryChecksToggle.setAttribute(
    "aria-checked",
    String(settings.geometryChecksEnabled),
  );
  geometryCheckOptions.hidden = !settings.geometryChecksEnabled;
  unitCaption.hidden = settings.unit !== "box";
  unitCaption.textContent =
    settings.unit === "box"
      ? `1 box = ${Number(settings.boxFt.toFixed(1))} ft`
      : "";
  const stageUnit = settings.unit === "box" ? "boxes" : "ft";
  stageCanvas.setAttribute(
    "aria-label",
    `${formatGeometryNumber(getDisplayUnitValue(stageBlockingState.stage.widthFt))} by ${formatGeometryNumber(getDisplayUnitValue(stageBlockingState.stage.depthFt))} ${stageUnit} stage grid with draggable dancer dots snapped to grid intersections and side wings outside the left and right edges. Dancer names appear below each dot.`,
  );
}

function setGeometrySettingsError(message) {
  geometrySettingsError.textContent = message;
  geometrySettingsError.hidden = !message;
}

function parsePositiveInput(input, label) {
  const value = Number(input.value);
  if (!input.value.trim() || !Number.isFinite(value) || value <= 0) {
    setGeometrySettingsError(`${label} must be a positive number.`);
    return null;
  }
  return value;
}

function handleGeometrySettingsChange(event) {
  const settings = stageBlockingState.settings;
  const previousStage = { ...stageBlockingState.stage };
  let stageDimensionsChanged = false;
  let stageSizeWasLimited = false;
  if (event.target === stageWidthInput || event.target === stageDepthInput) {
    const input = event.target;
    const dimensionName = input === stageWidthInput ? "Stage width" : "Stage depth";
    const enteredDimension = Number(input.value);
    if (!input.value.trim() || !Number.isFinite(enteredDimension)) {
      setGeometrySettingsError(`${dimensionName} must be a number from 10 to 100 ft.`);
      return;
    }
    if (!Number.isInteger(enteredDimension)) {
      setGeometrySettingsError(`${dimensionName} must be a whole number from 10 to 100 ft.`);
      return;
    }
    const dimension = Math.max(10, Math.min(100, enteredDimension));
    stageSizeWasLimited = dimension !== enteredDimension;
    if (input === stageWidthInput) stageBlockingState.stage.widthFt = dimension;
    else stageBlockingState.stage.depthFt = dimension;
    stageDimensionsChanged = true;
  } else if (event.target === minSpacingInput) {
    const minSpacingValue = parsePositiveInput(minSpacingInput, "Min closeness");
    if (minSpacingValue === null) return;
    settings.minSpacingFt =
      settings.unit === "box"
        ? GeometryUnits.boxesToFeet(minSpacingValue, settings.boxFt)
        : minSpacingValue;
  } else if (event.target === maxSpeedInput) {
    const maxSpeedValue = parsePositiveInput(maxSpeedInput, "Max speed");
    if (maxSpeedValue === null) return;
    settings.maxSpeedFtPerSec =
      settings.unit === "box"
        ? GeometryUnits.boxesToFeet(maxSpeedValue, settings.boxFt)
        : maxSpeedValue;
  } else if (event.target === boxSizeInput) {
    const boxFt = parsePositiveInput(boxSizeInput, "Box size");
    if (boxFt === null) return;
    if (boxFt < 1 || boxFt > 20) {
      setGeometrySettingsError("Box size must be between 1 and 20 ft.");
      return;
    }
    settings.boxFt = boxFt;
  }
  if (stageDimensionsChanged) {
    stageLayout = null;
    resizeFormationsForStageChange(previousStage);
    ensureFormationPositions();
  } else {
    synchronizeFormationPositions();
  }
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  stageSizeLimitNote.hidden = !stageSizeWasLimited;
  setGeometrySettingsError("");
  syncGeometrySettingsInputs();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function handlePresetChange(event) {
  const input = event.target;
  if (!input.checked) return;
  let previousStage = null;
  if (input.name === "stage-preset") {
    if (input.value === "custom") {
      customStageControls.hidden = false;
      stageWidthInput.value = String(stageBlockingState.stage.widthFt);
      stageDepthInput.value = String(stageBlockingState.stage.depthFt);
      return;
    }
    previousStage = { ...stageBlockingState.stage };
    Object.assign(stageBlockingState.stage, STAGE_PRESETS[input.value]);
    if (input.value === "small") {
      stageBlockingState.settings.minSpacingFt = SPACING_PRESETS.tight;
    }
    stageLayout = null;
  } else if (input.name === "spacing-preset") {
    stageBlockingState.settings.minSpacingFt = SPACING_PRESETS[input.value];
  } else if (input.name === "pace-preset") {
    stageBlockingState.settings.maxSpeedFtPerSec = PACE_PRESETS[input.value];
  }
  if (previousStage) {
    resizeFormationsForStageChange(previousStage);
    ensureFormationPositions();
  } else {
    synchronizeFormationPositions();
  }
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  setGeometrySettingsError("");
  syncGeometrySettingsInputs();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function handleGeometryUnitChange() {
  if (!geometrySettingsError.hidden) {
    geometryUnitInputs.forEach((input) => {
      input.checked = input.value === stageBlockingState.settings.unit;
    });
    return;
  }
  stageBlockingState.settings.unit =
    geometryUnitInputs.find((input) => input.checked).value;
  setGeometrySettingsError("");
  geometryIssueListSignature = null;
  syncGeometrySettingsInputs();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function focusGeometryIssue(issue) {
  const formationIndex =
    issue.kind === "spacing" ? issue.formationIndex : issue.fromFormationIndex;
  if (isPlaying) stopPlayback();
  selectFormation(formationIndex);
  highlightedDancerIds = new Set(issue.dancerIds);
  highlightedIssueKind = issue.kind;
  renderStage();
}

window.runGeometryTest = () => {
  if (!stageBlockingState.settings.geometryChecksEnabled) return [];
  const dancers = [
    { id: "maya", name: "Maya" },
    { id: "jo", name: "Jo" },
    { id: "eli", name: "Eli" },
  ];
  const stage = { widthFt: 40, depthFt: 30 };
  const formations = [
    {
      name: "Formation 1",
      transitionSec: 0.5,
      positions: {
        maya: { x: 0.2, y: 0.2 },
        jo: { x: 0.2375, y: 0.2 },
        eli: { x: 0.2, y: 0.4 },
      },
    },
    {
      name: "Formation 2",
      positions: {
        maya: { x: 0.3, y: 0.2 },
        jo: { x: 0.4, y: 0.2 },
        eli: { x: 0.5475, y: 0.4 },
      },
    },
  ];
  const spacingIssues = minSpacingViolations(formations[0], dancers, stage, 3).map(
    (issue) => `${issue.formationName}: ${issue.dancerNames.join(" and ")} are ${formatUnitQuantity(issue.distanceFt)} apart`,
  );
  const sprintIssues = sprintDistances(formations, dancers, stage, 6)
    .filter((distance) => distance.flagged)
    .map(formatSprintIssue);
  const impossibleIssues = sprintDistances(
    [{ ...formations[0], transitionSec: 0 }, formations[1]],
    dancers,
    stage,
    6,
  )
    .filter((distance) => distance.flagged)
    .map(formatSprintIssue);
  const results = [...spacingIssues, ...sprintIssues, ...impossibleIssues];
  console.table(results.map((message) => ({ flagged: true, message })));
  return results;
};

function startWorkspaceRename() {
  if (isEditingDisabled() || !workspaceNameInput.hidden) return;
  workspaceNameInput.value = stageBlockingState.performanceName;
  workspaceTitle.hidden = true;
  workspaceNameInput.hidden = false;
  editWorkspaceNameButton.hidden = true;
  workspaceNameInput.focus();
  workspaceNameInput.select();
}

function finishWorkspaceRename(commit) {
  if (workspaceNameInput.hidden) return;
  workspaceNameInput.hidden = true;
  editWorkspaceNameButton.hidden = false;
  workspaceTitle.hidden = false;

  if (commit) {
    const name = workspaceNameInput.value.trim().slice(0, 60) || DEFAULT_PERFORMANCE_NAME;
    stageBlockingState.performanceName = name;
    updatePerformanceTitle();
    setEditorError("");
    scheduleAutosave();
  }
}

function updatePerformanceTitle() {
  const { performanceName } = stageBlockingState;
  workspaceTitle.textContent = performanceName;
  document.title = `${performanceName} · Blockr`;
}

function handleWorkspaceNameKeydown(event) {
  if (event.key === "Enter") {
    event.preventDefault();
    finishWorkspaceRename(true);
  } else if (event.key === "Escape") {
    finishWorkspaceRename(false);
  }
}

function updateStorageWarning() {
  try {
    const status = PerformanceLibrary.getStorageStatus(window.localStorage);
    performanceStorageWarning.hidden = !status.warning;
    performanceStorageWarning.textContent =
      "Storage is almost full. Download shows you want to keep and delete unused performances.";
  } catch (error) {
    performanceStorageWarning.hidden = false;
    performanceStorageWarning.textContent =
      `Browser storage status is unavailable: ${error instanceof Error ? error.message : "unknown error"}`;
  }
}

function renderPerformanceLibrary() {
  performanceLibraryList.replaceChildren();
  const performances = performanceLibraryIndex?.performances ?? [];
  if (performances.length === 0) {
    const emptyMessage = document.createElement("p");
    emptyMessage.textContent = "No performances yet.";
    performanceLibraryList.append(emptyMessage);
    updateStorageWarning();
    return;
  }

  performances.forEach((performance) => {
    const item = document.createElement("article");
    item.className = "performance-library-item";
    item.setAttribute("role", "listitem");
    item.tabIndex = 0;
    item.title = "Double-click to open; double-click the name to rename";
    item.addEventListener("keydown", (event) => {
      if (event.target !== item || (event.key !== "Enter" && event.key !== " ")) return;
      event.preventDefault();
      switchToPerformance(performance.id);
    });
    if (performance.id === currentPerformanceId) item.classList.add("is-current");
    item.addEventListener("dblclick", (event) => {
      const target = event.target;
      if (
        !(target instanceof Element) ||
        target.closest(".performance-library-actions, .performance-library-rename-input")
      ) {
        return;
      }
      if (target.closest(".performance-library-item-name")) {
        startPerformanceRename(performance.id);
        return;
      }
      switchToPerformance(performance.id);
    });

    const details = document.createElement("div");
    details.className = "performance-library-item-details";
    if (renamingPerformanceId === performance.id) {
      const input = document.createElement("input");
      input.className = "performance-library-rename-input";
      input.maxLength = 60;
      input.value = performance.performanceName;
      input.setAttribute("aria-label", `Rename ${performance.performanceName}`);
      input.addEventListener("keydown", (event) =>
        handlePerformanceRenameKeydown(event, performance.id, input),
      );
      input.addEventListener("blur", () => {
        window.setTimeout(() => finishPerformanceRename(performance.id, input, true), 0);
      });
      details.append(input);
      window.setTimeout(() => {
        input.focus();
        input.select();
      }, 0);
    } else {
      const name = document.createElement("span");
      name.className = "performance-library-item-name";
      name.setAttribute("role", "button");
      name.tabIndex = 0;
      name.textContent = performance.performanceName;
      name.title = "Double-click to rename";
      name.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        event.stopPropagation();
        startPerformanceRename(performance.id);
      });
      details.append(name);
    }

    const metadata = document.createElement("p");
    metadata.className = "performance-library-item-meta";
    const edited = new Date(performance.updatedAt);
    const editedText = Number.isNaN(edited.getTime())
      ? "Unknown"
      : edited.toLocaleString();
    metadata.textContent =
      `Last edited ${editedText} · ${performance.dancerCount} dancers · ` +
      `${performance.formationCount} formations`;
    details.append(metadata);
    item.append(details);

    const actions = document.createElement("div");
    actions.className = "performance-library-actions";
    [
      ["Duplicate", () => duplicatePerformance(performance.id), false],
      ["Delete", () => deletePerformance(performance.id), false],
    ].forEach(([label, action, disabled]) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "toolbar-button";
      button.textContent = label;
      button.disabled = disabled || renamingPerformanceId === performance.id;
      button.addEventListener("click", action);
      actions.append(button);
    });
    item.append(actions);
    performanceLibraryList.append(item);
  });
  updateStorageWarning();
}

function setPerformanceLibraryOpen(open) {
  performanceLibraryPanel.hidden = !open;
  performanceLibraryToggle.setAttribute("aria-expanded", String(open));
  if (open) renderPerformanceLibrary();
}

function startPerformanceRename(id) {
  renamingPerformanceId = id;
  renderPerformanceLibrary();
}

function finishPerformanceRename(id, input, commit) {
  if (renamingPerformanceId !== id) return;
  renamingPerformanceId = null;
  if (commit) {
    const name = input.value.trim().slice(0, 60) || DEFAULT_PERFORMANCE_NAME;
    try {
      const result = PerformanceLibrary.rename(
        window.localStorage,
        performanceLibraryIndex,
        id,
        name,
      );
      performanceLibraryIndex = result.index;
      if (id === currentPerformanceId) {
        stageBlockingState.performanceName = result.performance.performanceName;
        updatePerformanceTitle();
        workspaceStatus.textContent = "Saved";
      }
      setEditorError("");
    } catch (error) {
      setEditorError(`Could not rename performance: ${error instanceof Error ? error.message : "unknown error"}`);
    }
  }
  renderPerformanceLibrary();
}

function handlePerformanceRenameKeydown(event, id, input) {
  if (event.key === "Enter") {
    event.preventDefault();
    finishPerformanceRename(id, input, true);
  } else if (event.key === "Escape") {
    finishPerformanceRename(id, input, false);
  }
}

function confirmUnsavedLibraryAction() {
  return saveAutosave() ||
    window.confirm("The current performance could not be saved. Continue without saving it?");
}

function switchToPerformance(id) {
  if (id === currentPerformanceId) {
    setPerformanceLibraryOpen(false);
    return;
  }
  if (isPlaying || isAIRequestPending || previewPositions !== null) {
    setEditorError("Pause playback and finish the AI preview before switching performances.");
    return;
  }
  if (!confirmUnsavedLibraryAction()) return;

  try {
    const performance = PerformanceLibrary.load(window.localStorage, id);
    const loadedState = normalizeLoadedState(performance.state);
    loadedState.performanceName = performance.performanceName || loadedState.performanceName;
    performanceLibraryIndex = PerformanceLibrary.setCurrent(
      window.localStorage,
      performanceLibraryIndex,
      id,
    );
    currentPerformanceId = id;
    applyLoadedState(
      loadedState,
      Number.isInteger(performance.selectedFormationIndex)
        ? performance.selectedFormationIndex
        : 0,
    );
    setPerformanceLibraryOpen(false);
    setEditorError("");
  } catch (error) {
    setEditorError(`Could not open performance: ${error instanceof Error ? error.message : "unknown error"}`);
  }
}

function createNewPerformance(copyRoster = false) {
  if (isPlaying || isAIRequestPending || previewPositions !== null) {
    setEditorError("Pause playback and finish the AI preview before creating a performance.");
    return;
  }
  if (!confirmUnsavedLibraryAction()) return;

  try {
    const newState = normalizeLoadedState(
      PerformanceLibrary.createBlankState(defaultShowState),
    );
    if (copyRoster) {
      const dancers = JSON.parse(JSON.stringify(stageBlockingState.dancers));
      const sourcePositions = stageBlockingState.formations[0].positions;
      newState.dancers = dancers;
      newState.formations.forEach((formation, formationIndex) => {
        const fallback = defaultShowState.formations[
          formationIndex % defaultShowState.formations.length
        ].positions;
        formation.positions = Object.fromEntries(
          dancers.map((dancer, index) => {
            const defaultId = defaultShowState.dancers[
              index % defaultShowState.dancers.length
            ].id;
            return [
              dancer.id,
              sourcePositions[dancer.id] || fallback[defaultId] || { x: 0.5, y: 0.5 },
            ];
          }),
        );
      });
    }
    newState.performanceName = DEFAULT_PERFORMANCE_NAME;
    const created = PerformanceLibrary.create(
      window.localStorage,
      performanceLibraryIndex,
      { state: newState, selectedFormationIndex: 0 },
    );
    performanceLibraryIndex = created.index;
    currentPerformanceId = created.performance.id;
    applyLoadedState(newState, 0);
    copyCurrentRoster.checked = false;
    setPerformanceLibraryOpen(false);
    setEditorError("");
  } catch (error) {
    setEditorError(`Could not create performance: ${error instanceof Error ? error.message : "unknown error"}`);
  }
}

function duplicatePerformance(id) {
  if (isPlaying || isAIRequestPending || previewPositions !== null) {
    setEditorError("Pause playback and finish the AI preview before duplicating a performance.");
    return;
  }
  if (!confirmUnsavedLibraryAction()) return;
  try {
    const duplicated = PerformanceLibrary.duplicate(
      window.localStorage,
      performanceLibraryIndex,
      id,
    );
    performanceLibraryIndex = duplicated.index;
    currentPerformanceId = duplicated.performance.id;
    applyLoadedState(
      normalizeLoadedState(duplicated.performance.state),
      duplicated.performance.selectedFormationIndex,
    );
    setEditorError("");
  } catch (error) {
    setEditorError(`Could not duplicate performance: ${error instanceof Error ? error.message : "unknown error"}`);
  }
}

function deletePerformance(id) {
  if (isPlaying || isAIRequestPending || previewPositions !== null) {
    setEditorError("Pause playback and finish the AI preview before deleting a performance.");
    return;
  }
  const selected = performanceLibraryIndex?.performances.find(
    (performance) => performance.id === id,
  );
  if (!selected || !window.confirm(`Delete "${selected.performanceName}"? This cannot be undone.`)) {
    return;
  }
  if (id === currentPerformanceId && !confirmUnsavedLibraryAction()) return;

  try {
    let skippedPerformanceError = "";
    performanceLibraryIndex = PerformanceLibrary.remove(
      window.localStorage,
      performanceLibraryIndex,
      id,
    );
    if (id === currentPerformanceId) {
      let openedAnother = false;
      for (const candidate of performanceLibraryIndex.performances) {
        try {
          const nextPerformance = PerformanceLibrary.load(
            window.localStorage,
            candidate.id,
          );
          const nextState = normalizeLoadedState(nextPerformance.state);
          nextState.performanceName =
            nextPerformance.performanceName || nextState.performanceName;
          performanceLibraryIndex = PerformanceLibrary.setCurrent(
            window.localStorage,
            performanceLibraryIndex,
            candidate.id,
          );
          currentPerformanceId = candidate.id;
          applyLoadedState(nextState, nextPerformance.selectedFormationIndex);
          openedAnother = true;
          break;
        } catch (error) {
          skippedPerformanceError ||= `Could not open "${candidate.performanceName}": ${
            error instanceof Error ? error.message : "unknown error"
          }`;
        }
      }
      if (!openedAnother) {
        const blankState = normalizeLoadedState(
          PerformanceLibrary.createBlankState(defaultShowState),
        );
        const created = PerformanceLibrary.create(
          window.localStorage,
          performanceLibraryIndex,
          { state: blankState, selectedFormationIndex: 0 },
        );
        performanceLibraryIndex = created.index;
        currentPerformanceId = created.performance.id;
        applyLoadedState(blankState, 0);
        skippedPerformanceError =
          "The remaining performances could not be opened; a blank performance was created.";
      }
      if (skippedPerformanceError) setEditorError(skippedPerformanceError);
    } else {
      setEditorError("");
    }
    renderPerformanceLibrary();
  } catch (error) {
    setEditorError(`Could not delete performance: ${error instanceof Error ? error.message : "unknown error"}`);
  }
}

function scheduleAutosave() {
  window.clearTimeout(autosaveTimer);
  autosaveTimer = window.setTimeout(saveAutosave, 250);
}

function saveAutosave() {
  try {
    if (!performanceLibraryIndex || !currentPerformanceId) {
      throw new Error("No performance is open in the library.");
    }
    const result = PerformanceLibrary.save(
      window.localStorage,
      performanceLibraryIndex,
      currentPerformanceId,
      { state: stageBlockingState, selectedFormationIndex },
    );
    performanceLibraryIndex = result.index;
    workspaceStatus.textContent = "Saved";
    updateStorageWarning();
    if (!performanceLibraryPanel.hidden) renderPerformanceLibrary();
    return true;
  } catch (error) {
    const message = error instanceof Error ? error.message : "Storage is unavailable.";
    workspaceStatus.textContent = `Autosave unavailable: ${message}`;
    return false;
  }
}

function initializeCollapsiblePanel(panel, storageKey) {
  try {
    const savedState = window.localStorage.getItem(storageKey);
    if (savedState === "open" || savedState === "closed") {
      panel.open = savedState === "open";
    }
  } catch {
    // Panel preferences are optional when browser storage is unavailable.
  }

  const summary = panel.querySelector(":scope > summary");
  const content = panel.querySelector(":scope > .panel-content");
  summary.addEventListener("click", (event) => {
    event.preventDefault();
    if (panel.dataset.animating === "true") return;
    const nextOpen = !panel.open;
    const persist = () => {
      try {
        window.localStorage.setItem(storageKey, nextOpen ? "open" : "closed");
      } catch {
        // Panel preferences are optional when browser storage is unavailable.
      }
    };
    if (reducedMotionQuery.matches) {
      panel.open = nextOpen;
      persist();
      return;
    }

    panel.dataset.animating = "true";
    content.style.height = `${content.scrollHeight}px`;
    content.style.opacity = nextOpen ? "0" : "1";
    content.getBoundingClientRect();
    if (nextOpen) panel.open = true;
    window.requestAnimationFrame(() => {
      content.style.height = nextOpen ? `${content.scrollHeight}px` : "0px";
      content.style.opacity = nextOpen ? "1" : "0";
    });

    let finished = false;
    const finish = (event) => {
      if (event && event.propertyName !== "height") return;
      if (finished) return;
      finished = true;
      window.clearTimeout(timeoutId);
      content.removeEventListener("transitionend", finish);
      if (!nextOpen) panel.open = false;
      content.style.removeProperty("height");
      content.style.removeProperty("opacity");
      panel.dataset.animating = "false";
      persist();
    };
    const timeoutId = window.setTimeout(() => finish(), 250);
    content.addEventListener("transitionend", finish);
  });
}

function restorePerformanceLibrary() {
  try {
    performanceLibraryIndex = PerformanceLibrary.initialize(window.localStorage, {
      state: PerformanceLibrary.createBlankState(defaultShowState),
      selectedFormationIndex: 0,
    });
    if (!performanceLibraryIndex.currentPerformanceId) {
      const created = PerformanceLibrary.create(window.localStorage, performanceLibraryIndex, {
        state: PerformanceLibrary.createBlankState(defaultShowState),
        selectedFormationIndex: 0,
      });
      performanceLibraryIndex = created.index;
    }
    currentPerformanceId = performanceLibraryIndex.currentPerformanceId;
    const saved = PerformanceLibrary.load(window.localStorage, currentPerformanceId);
    const loadedState = normalizeLoadedState(saved.state);
    loadedState.performanceName = saved.performanceName || loadedState.performanceName;
    Object.assign(stageBlockingState, loadedState);
    stageLayout = null;
    ensureFormationPositions();
    selectedFormationIndex =
      Number.isInteger(saved.selectedFormationIndex) &&
      saved.selectedFormationIndex >= 0 &&
      saved.selectedFormationIndex < stageBlockingState.formations.length
        ? saved.selectedFormationIndex
        : 0;
    selectedDancerIds.clear();
    playbackTime = getCurrentFormation().startSec;
    updateSequenceNumbers();
    return "restored";
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown storage error.";
    setEditorError(`Could not restore performance library: ${message}`);
    return "invalid";
  }
}

function renderFormationStrip() {
  formationStrip.replaceChildren();
  let activeChip = null;
  stageBlockingState.formations.forEach((formation, index) => {
    const isActive = index === selectedFormationIndex;
    const chip = document.createElement("div");
    chip.className = "formation-chip";
    if (isActive) chip.classList.add("is-active");

    if (isActive && isRenamingFormation) {
      const input = document.createElement("input");
      input.className = "formation-inline-name";
      input.value = formation.name;
      input.setAttribute("aria-label", `Rename ${formation.name}`);
      input.addEventListener("keydown", handleFormationRenameKeydown);
      input.addEventListener("blur", () => {
        window.setTimeout(() => finishFormationRename(true), 0);
      });
      chip.append(input);
    } else {
      const selectButton = document.createElement("button");
      selectButton.type = "button";
      selectButton.className = "formation-select";
      selectButton.textContent = formation.name;
      selectButton.setAttribute("aria-pressed", String(isActive));
      selectButton.setAttribute(
        "aria-label",
        isActive ? `Rename ${formation.name} or resume editing` : `Select ${formation.name}`,
      );
      selectButton.disabled = isPlaying || isAIRequestPending;
      selectButton.title = isActive
        ? isEditingDisabled()
          ? "Select formation to resume editing"
          : "Click to rename formation"
        : "Select formation";
      selectButton.addEventListener("click", () => {
        if (!isActive || isEditingDisabled()) selectFormation(index);
        else startRenameFormation(index);
      });
      chip.append(selectButton);
    }

    const activeIssues = !stageBlockingState.settings.geometryChecksEnabled
      ? []
      : previewPositions === null
        ? geometryIssues
        : previewGeometryIssues;
    const issueCount = activeIssues.filter(
      (issue) =>
        (issue.kind === "spacing" && issue.formationIndex === index) ||
        (issue.kind === "sprint" && issue.toFormationIndex === index) ||
        (issue.kind === "data" && issue.fromFormationIndex === index),
    ).length;
    if (issueCount > 0) {
      const issueBadge = document.createElement("span");
      issueBadge.className = "formation-issue-count";
      issueBadge.textContent = String(issueCount);
      issueBadge.setAttribute(
        "aria-label",
        `${issueCount} geometry issue${issueCount === 1 ? "" : "s"}`,
      );
      issueBadge.title = issueBadge.getAttribute("aria-label");
      chip.append(issueBadge);
    }

    if (isActive) {
      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "formation-action-button";
      deleteButton.textContent = "×";
      deleteButton.title = "Delete formation";
      deleteButton.setAttribute("aria-label", "Delete formation");
      deleteButton.disabled = isPlaying || isEditingDisabled() || stageBlockingState.formations.length <= 1;
      deleteButton.addEventListener("click", deleteFormation);
      chip.append(deleteButton);
    }
    formationStrip.append(chip);
    if (isActive) activeChip = chip;
  });
  if (activeChip) {
    const chipBounds = activeChip.getBoundingClientRect();
    const stripBounds = formationStrip.getBoundingClientRect();
    if (chipBounds.left < stripBounds.left) {
      formationStrip.scrollTo({
        left: formationStrip.scrollLeft + chipBounds.left - stripBounds.left,
        behavior: "smooth",
      });
    } else if (chipBounds.right > stripBounds.right) {
      formationStrip.scrollTo({
        left: formationStrip.scrollLeft + chipBounds.right - stripBounds.right,
        behavior: "smooth",
      });
    }
  }
}

function updateTimelineControls() {
  const formations = stageBlockingState.formations;
  const startSec = formations[0].startSec;
  const endSec = getTimelineEndSec();
  timelineScrubber.min = String(startSec);
  timelineScrubber.max = String(Math.max(endSec, startSec + 0.01));
  timelineScrubber.value = String(playbackTime);
  timelineScrubber.disabled =
    formations.length < 2 || isAIRequestPending || previewPositions !== null;
  timelineTimeLabel.value = `${playbackTime.toFixed(2)} s`;
  timelineTimeLabel.textContent = `${playbackTime.toFixed(2)} s`;
  const helpText = isAIRequestPending
    ? "AI suggestion in progress — editing is paused."
    : previewPositions !== null
      ? "AI proposal preview — accept or reject before editing."
      : isPlaying
        ? "Playback preview — editing is paused."
    : isAtFormationStart()
        ? "Click a formation to edit. Double-click its name to rename."
      : "Preview only — select a formation to resume editing.";
  if (timelineHelp.textContent !== helpText) timelineHelp.textContent = helpText;
  playPauseButton.textContent = isPlaying ? "Pause" : "Play";
  playPauseButton.disabled =
    formations.length < 2 ||
    isGliding ||
    isAIRequestPending ||
    previewPositions !== null;
}

function updateFormationControls() {
  const editingDisabled = isEditingDisabled();
  addFormationButton.disabled = editingDisabled;
  loadJsonButton.disabled =
    isPlaying || isAIRequestPending || previewPositions !== null;
  formationHoldDuration.disabled = editingDisabled;
  const hasNextFormation = selectedFormationIndex < stageBlockingState.formations.length - 1;
  formationTransitionDuration.disabled = editingDisabled || !hasNextFormation;
  formationTransitionDuration.placeholder = hasNextFormation ? "" : "LAST FORMATION";
  formationHoldDuration.value = String(getCurrentFormation().holdSec);
  formationTransitionDuration.value = hasNextFormation
    ? String(getCurrentFormation().transitionSec)
    : "";
  renderFormationStrip();
  updateTimelineControls();
  updateAIControls();
}

function selectFormation(index) {
  if (isPlaying || isAIRequestPending || !stageBlockingState.formations[index]) return;
  if (isRenamingFormation) finishFormationRename(true);
  const fromPositions = getCurrentDisplayPositions(performance.now());
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  selectedFormationIndex = index;
  isRenamingFormation = false;
  startFormationGlide(fromPositions);
}

function updateControls() {
  const selectedDancers = stageBlockingState.dancers.filter((dancer) =>
    selectedDancerIds.has(dancer.id),
  );
  const editingDisabled = isEditingDisabled();
  newShowButton.disabled = isAIRequestPending;
  addDancerButton.disabled = editingDisabled || stageBlockingState.dancers.length >= 30;
  removeDancerButton.disabled =
    editingDisabled ||
    selectedDancers.length === 0 ||
    selectedDancers.length >= stageBlockingState.dancers.length;
  renameDancerInput.disabled = editingDisabled || selectedDancers.length !== 1;
  renameDancerInput.value =
    selectedDancers.length === 1 ? selectedDancers[0].name : "";
  colorPalette.querySelectorAll("button").forEach((button) => {
    button.disabled = editingDisabled || selectedDancers.length === 0;
    button.setAttribute(
      "aria-pressed",
      String(
        selectedDancers.length > 0 &&
          selectedDancers.every((dancer) => dancer.color === button.dataset.color),
      ),
    );
  });
}

function renderAIPreviewOverlay(displayPositions) {
  if (previewPositions === null || previewState === null) return;
  const { stageWidth, stageHeight, left, top } = stageLayout;
  const proposedFormation = previewState.formations[previewFormationIndex];
  if (!proposedFormation) return;
  const isNewFormation =
    previewState.formations.length > stageBlockingState.formations.length;
  const proposedPositions = proposedFormation.positions;
  const selectedIssues = stageBlockingState.settings.geometryChecksEnabled
    ? previewGeometryIssues.filter(
        (issue) =>
          (issue.kind === "spacing" && issue.formationIndex === previewFormationIndex) ||
          ((issue.kind === "sprint" || issue.kind === "data") &&
            issue.fromFormationIndex === previewFormationIndex),
      )
    : [];
  const spacingDancerIds = new Set();
  const sprintDancerIds = new Set();

  const dancersById = new Map(
    stageBlockingState.dancers.map((dancer) => [dancer.id, dancer]),
  );
  previewState.dancers.forEach((dancer) => {
    const position = proposedPositions[dancer.id];
    if (!position) return;
    const previousDancer = dancersById.get(dancer.id);
    const oldPosition = displayPositions[dancer.id];
    const moved =
      !oldPosition ||
      oldPosition.x !== position.x ||
      oldPosition.y !== position.y;
    const recolored = previousDancer && previousDancer.color !== dancer.color;
    if (!isNewFormation && previousDancer && !moved && !recolored) return;

    if (oldPosition && moved) {
      const startX = left + oldPosition.x * stageWidth;
      const startY = top + oldPosition.y * stageHeight;
      const endX = left + position.x * stageWidth;
      const endY = top + position.y * stageHeight;
      const angle = Math.atan2(endY - startY, endX - startX);
      stageContext.strokeStyle = stagePalette.crosshair;
      stageContext.lineWidth = 2;
      stageContext.setLineDash([6, 4]);
      stageContext.beginPath();
      stageContext.moveTo(startX, startY);
      stageContext.lineTo(endX, endY);
      stageContext.stroke();
      stageContext.setLineDash([]);
      stageContext.beginPath();
      stageContext.moveTo(endX, endY);
      stageContext.lineTo(
        endX - 9 * Math.cos(angle - Math.PI / 6),
        endY - 9 * Math.sin(angle - Math.PI / 6),
      );
      stageContext.moveTo(endX, endY);
      stageContext.lineTo(
        endX - 9 * Math.cos(angle + Math.PI / 6),
        endY - 9 * Math.sin(angle + Math.PI / 6),
      );
      stageContext.stroke();
    }

    const centerX = left + position.x * stageWidth;
    const centerY = top + position.y * stageHeight;
    const radius = getDancerDotRadius();
    stageContext.globalAlpha = 0.45;
    stageContext.fillStyle = dancerColorValues.get(dancer.color);
    stageContext.beginPath();
    stageContext.arc(centerX, centerY, radius, 0, Math.PI * 2);
    stageContext.fill();
    stageContext.globalAlpha = 1;
    stageContext.strokeStyle = stagePalette.crosshair;
    stageContext.lineWidth = 2;
    stageContext.beginPath();
    stageContext.arc(centerX, centerY, radius + 3, 0, Math.PI * 2);
    stageContext.stroke();
    stageContext.fillStyle = stagePalette.label;
    stageContext.font = stagePalette.dancerFont;
    stageContext.textAlign = "center";
    stageContext.textBaseline = "top";
    stageContext.fillText(dancer.name, centerX, centerY + radius + 2);
  });

  selectedIssues
    .filter((issue) => issue.kind === "spacing")
    .forEach((issue) => {
      issue.dancerIds.forEach((dancerId) => spacingDancerIds.add(dancerId));
      const [firstId, secondId] = issue.dancerIds;
      const first = proposedPositions[firstId];
      const second = proposedPositions[secondId];
      if (!first || !second) return;
      stageContext.strokeStyle = stagePalette.spacingFlag;
      stageContext.lineWidth = 2;
      stageContext.setLineDash([6, 4]);
      stageContext.beginPath();
      stageContext.moveTo(left + first.x * stageWidth, top + first.y * stageHeight);
      stageContext.lineTo(left + second.x * stageWidth, top + second.y * stageHeight);
      stageContext.stroke();
    });
  stageContext.setLineDash([]);
  selectedIssues
    .filter((issue) => issue.kind === "sprint")
    .forEach((issue) =>
      issue.dancerIds.forEach((dancerId) => sprintDancerIds.add(dancerId)),
    );

  const flaggedIds = new Set([...spacingDancerIds, ...sprintDancerIds]);
  flaggedIds.forEach((dancerId) => {
    const position = proposedPositions[dancerId];
    if (!position) return;
    const centerX = left + position.x * stageWidth;
    const centerY = top + position.y * stageHeight;
    const radius = getDancerDotRadius();
    if (spacingDancerIds.has(dancerId)) {
      stageContext.strokeStyle = stagePalette.spacingFlag;
      stageContext.lineWidth = 2;
      stageContext.beginPath();
      stageContext.arc(centerX, centerY, radius + 6, 0, Math.PI * 2);
      stageContext.stroke();
    }
    if (sprintDancerIds.has(dancerId)) {
      stageContext.strokeStyle = stagePalette.sprintFlag;
      stageContext.lineWidth = 2;
      stageContext.beginPath();
      stageContext.arc(centerX, centerY, radius + 9, 0, Math.PI * 2);
      stageContext.stroke();
    }
    if (highlightedDancerIds.has(dancerId)) {
      stageContext.strokeStyle =
        highlightedIssueKind === "spacing" ? stagePalette.spacingFlag : stagePalette.sprintFlag;
      stageContext.lineWidth = 3;
      stageContext.beginPath();
      stageContext.arc(centerX, centerY, radius + 12, 0, Math.PI * 2);
      stageContext.stroke();
    }
  });
}

function renderStage() {
  const { width, height } = stageCanvas.getBoundingClientRect();
  const pixelRatio = window.devicePixelRatio || 1;
  stageCanvas.width = Math.round(width * pixelRatio);
  stageCanvas.height = Math.round(height * pixelRatio);
  stageContext.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
  stageContext.clearRect(0, 0, width, height);

  stageLayout = getStageLayout(width, height);
  const { stageWidth, stageHeight, wingWidth, left, top, groupTop, labelGap } = stageLayout;
  const stageWidthFt = stageBlockingState.stage.widthFt;
  const stageDepthFt = stageBlockingState.stage.depthFt;

  stageContext.fillStyle = stagePalette.gridFine;
  stageContext.fillRect(left - wingWidth, top, wingWidth, stageHeight);
  stageContext.fillRect(left + stageWidth, top, wingWidth, stageHeight);
  stageContext.strokeStyle = stagePalette.border;
  stageContext.lineWidth = 1;
  stageContext.strokeRect(left - wingWidth, top, wingWidth, stageHeight);
  stageContext.strokeRect(left + stageWidth, top, wingWidth, stageHeight);

  stageContext.fillStyle = stagePalette.stage;
  stageContext.fillRect(left, top, stageWidth, stageHeight);

  stageContext.strokeStyle = stagePalette.gridFine;
  stageContext.lineWidth = 1;
  stageContext.beginPath();
  const boxFt = stageBlockingState.settings.boxFt;
  const fineGridFt = boxFt === 5 ? 1 : boxFt / 5;
  const isBoxLine = (distanceFt) =>
    Math.abs(distanceFt / boxFt - Math.round(distanceFt / boxFt)) < 1e-8;
  for (let column = fineGridFt; column < stageWidthFt; column += fineGridFt) {
    if (isBoxLine(column)) continue;
    const x = left + (stageWidth * column) / stageWidthFt;
    stageContext.moveTo(x, top);
    stageContext.lineTo(x, top + stageHeight);
  }
  for (let row = fineGridFt; row < stageDepthFt; row += fineGridFt) {
    if (isBoxLine(row)) continue;
    const y = top + (stageHeight * row) / stageDepthFt;
    stageContext.moveTo(left, y);
    stageContext.lineTo(left + stageWidth, y);
  }
  stageContext.stroke();

  stageContext.strokeStyle = stagePalette.gridMajor;
  stageContext.lineWidth = 1;
  stageContext.beginPath();
  for (let column = boxFt; column < stageWidthFt; column += boxFt) {
    const x = left + (stageWidth * column) / stageWidthFt;
    stageContext.moveTo(x, top);
    stageContext.lineTo(x, top + stageHeight);
  }
  for (let row = boxFt; row < stageDepthFt; row += boxFt) {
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
  const bracketLength = stagePalette.bracketLength;
  stageContext.strokeStyle = stagePalette.accent;
  stageContext.lineWidth = stagePalette.frameLineWidth;
  stageContext.shadowColor = stagePalette.stageGlow;
  stageContext.shadowBlur = stagePalette.dancerGlowBlur;
  stageContext.beginPath();
  stageContext.moveTo(left, top + bracketLength);
  stageContext.lineTo(left, top);
  stageContext.lineTo(left + bracketLength, top);
  stageContext.moveTo(left + stageWidth - bracketLength, top);
  stageContext.lineTo(left + stageWidth, top);
  stageContext.lineTo(left + stageWidth, top + bracketLength);
  stageContext.moveTo(left, top + stageHeight - bracketLength);
  stageContext.lineTo(left, top + stageHeight);
  stageContext.lineTo(left + bracketLength, top + stageHeight);
  stageContext.moveTo(left + stageWidth - bracketLength, top + stageHeight);
  stageContext.lineTo(left + stageWidth, top + stageHeight);
  stageContext.lineTo(left + stageWidth, top + stageHeight - bracketLength);
  stageContext.stroke();
  stageContext.shadowBlur = 0;
  stageContext.shadowColor = stagePalette.shadowOff;

  stageContext.fillStyle = stagePalette.label;
  stageContext.font = stagePalette.directionFont;
  stageContext.textAlign = "center";
  stageContext.textBaseline = "top";
  stageContext.fillText("WING", left - wingWidth / 2, top + 4);
  stageContext.fillText("WING", left + stageWidth + wingWidth / 2, top + 4);
  stageContext.fillText("BACK / BACKSTAGE", width / 2, groupTop);
  stageContext.fillText("FRONT / AUDIENCE", width / 2, top + stageHeight + labelGap);

  const displayPositions = getCurrentDisplayPositions();
  const usePreviewMarkers =
    previewPositions !== null && previewFormationIndex === selectedFormationIndex;
  const markerState =
    previewPositions === null || previewState === null
      ? stageBlockingState
      : previewState;
  const markerIssues = stageBlockingState.settings.geometryChecksEnabled
    ? GeometryIssueUI.withoutDismissed(
        previewPositions === null ? geometryIssues : previewGeometryIssues,
        markerState,
        currentPerformanceId,
        dismissedSpacingIssueKeys,
      )
    : [];
  const selectedSpacingIssues =
    usePreviewMarkers
      ? []
      : markerIssues.filter(
          (issue) => issue.kind === "spacing" && issue.formationIndex === selectedFormationIndex,
        );
  const selectedSprintIssues =
    usePreviewMarkers
      ? []
      : markerIssues.filter(
          (issue) => issue.kind === "sprint" && issue.toFormationIndex === selectedFormationIndex,
        );
  const spacingDancerIds = new Set();
  const sprintDancerIds = new Set();
  selectedSpacingIssues.forEach((issue) => {
    issue.dancerIds.forEach((dancerId) => spacingDancerIds.add(dancerId));
    const [firstId, secondId] = issue.dancerIds;
    const first = displayPositions[firstId];
    const second = displayPositions[secondId];
    if (!first || !second) return;
    stageContext.strokeStyle = stagePalette.spacingFlag;
    stageContext.lineWidth = 2;
    stageContext.setLineDash([6, 4]);
    stageContext.beginPath();
    stageContext.moveTo(left + first.x * stageWidth, top + first.y * stageHeight);
    stageContext.lineTo(left + second.x * stageWidth, top + second.y * stageHeight);
    stageContext.stroke();
  });
  stageContext.setLineDash([]);
  selectedSprintIssues.forEach((issue) =>
    issue.dancerIds.forEach((dancerId) => sprintDancerIds.add(dancerId)),
  );

  stageBlockingState.dancers.forEach((dancer) => {
    const position = displayPositions[dancer.id];
    const centerX = left + position.x * stageWidth;
    const centerY = top + position.y * stageHeight;
    const dotRadius = getDancerDotRadius();

    stageContext.fillStyle = dancerColorValues.get(dancer.color);
    stageContext.shadowColor = stagePalette.dancerGlow;
    stageContext.shadowBlur =
      stagePalette.dancerGlow === "transparent" ? 0 : stagePalette.dancerGlowBlur;
    stageContext.beginPath();
    stageContext.arc(centerX, centerY, dotRadius, 0, Math.PI * 2);
    stageContext.fill();
    stageContext.shadowBlur = 0;
    stageContext.shadowColor = "transparent";

    if (spacingDancerIds.has(dancer.id)) {
      stageContext.strokeStyle = stagePalette.spacingFlag;
      stageContext.lineWidth = 2;
      stageContext.beginPath();
      stageContext.arc(centerX, centerY, dotRadius + 6, 0, Math.PI * 2);
      stageContext.stroke();
    }

    if (sprintDancerIds.has(dancer.id)) {
      stageContext.strokeStyle = stagePalette.sprintFlag;
      stageContext.lineWidth = 2;
      stageContext.beginPath();
      stageContext.arc(centerX, centerY, dotRadius + 9, 0, Math.PI * 2);
      stageContext.stroke();
    }

    if (!usePreviewMarkers && highlightedDancerIds.has(dancer.id)) {
      stageContext.strokeStyle =
        highlightedIssueKind === "spacing" ? stagePalette.spacingFlag : stagePalette.sprintFlag;
      stageContext.lineWidth = 3;
      stageContext.beginPath();
      stageContext.arc(centerX, centerY, dotRadius + 7, 0, Math.PI * 2);
      stageContext.stroke();
    }

    if (selectedDancerIds.has(dancer.id)) {
      stageContext.strokeStyle = stagePalette.selectionRing;
      stageContext.lineWidth = 2;
      stageContext.beginPath();
      stageContext.arc(centerX, centerY, dotRadius + 3, 0, Math.PI * 2);
      stageContext.stroke();
    }

    stageContext.fillStyle = stagePalette.label;
    stageContext.font = stagePalette.dancerFont;
    stageContext.textAlign = "center";
    stageContext.textBaseline = "top";
    stageContext.fillText(dancer.name, centerX, centerY + dotRadius + 2);
  });
  renderAIPreviewOverlay(displayPositions);
}

initializeCollapsiblePanel(dancerPanel, "blockr-panel-dancers");
initializeCollapsiblePanel(aiChatPanel, "blockr-panel-ai-chat");
initializeCollapsiblePanel(geometryPanel, "blockr-panel-geometry");

stageBlockingState.dancers.forEach((dancer, index) => {
  dancer.color =
    normalizeDancerColor(dancer.color) ??
    dancerColorIds[index % dancerColorIds.length];
});
const autosaveResult = restorePerformanceLibrary();
updatePerformanceTitle();
updateFormationControls();
updateControls();
syncGeometrySettingsInputs();
refreshGeometryIssues();
renderStage();
if (autosaveResult !== "invalid") workspaceStatus.textContent = "Saved";
renderPerformanceLibrary();

function addDancer() {
  if (isEditingDisabled() || stageBlockingState.dancers.length >= 30) return;

  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  const dancer = {
    id: `d${String(nextDancerId).padStart(2, "0")}`,
    name: String(nextDancerNumber),
    color: dancerColorIds[0],
  };
  nextDancerId += 1;
  nextDancerNumber += 1;
  stageBlockingState.dancers.push(dancer);
  synchronizeFormationPositions();
  selectedDancerIds = new Set([dancer.id]);
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function removeDancer() {
  const dancersToRemove = stageBlockingState.dancers.filter((dancer) =>
    selectedDancerIds.has(dancer.id),
  );
  if (
    isEditingDisabled() ||
    dancersToRemove.length === 0 ||
    dancersToRemove.length >= stageBlockingState.dancers.length
  ) {
    return;
  }
  if (
    dancersToRemove.length > 1 &&
    !window.confirm(`Remove all ${dancersToRemove.length} selected dancers?`)
  ) {
    return;
  }

  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  const removedIds = new Set(dancersToRemove.map((dancer) => dancer.id));
  stageBlockingState.dancers = stageBlockingState.dancers.filter(
    (dancer) => !removedIds.has(dancer.id),
  );
  selectedDancerIds.clear();
  synchronizeFormationPositions();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function addFormation() {
  if (isEditingDisabled()) return;

  const fromPositions = getCurrentDisplayPositions(performance.now());
  const lastFormation =
    stageBlockingState.formations[stageBlockingState.formations.length - 1];
  const formation = {
    name: `Formation ${nextFormationNumber}`,
    startSec: lastFormation.startSec + lastFormation.holdSec + lastFormation.transitionSec,
    holdSec: DEFAULT_FORMATION_HOLD_SEC,
    transitionSec: DEFAULT_TRANSITION_SEC,
    positions: Object.fromEntries(
      Object.entries(getCurrentFormation().positions).map(([dancerId, position]) => [
        dancerId,
        { ...position },
      ]),
    ),
  };
  nextFormationNumber += 1;
  stageBlockingState.formations.push(formation);
  updateFormationStartTimes();
  selectedFormationIndex = stageBlockingState.formations.length - 1;
  isRenamingFormation = false;
  setEditorError("");
  startFormationGlide(fromPositions);
}

function startRenameFormation(index = selectedFormationIndex) {
  if (isEditingDisabled()) return;
  if (index !== selectedFormationIndex) selectFormation(index);
  isRenamingFormation = true;
  renderFormationStrip();
  const input = formationStrip.querySelector(".formation-inline-name");
  input.focus();
  input.select();
}

function finishFormationRename(commit) {
  if (!isRenamingFormation) return;
  const input = formationStrip.querySelector(".formation-inline-name");
  const name = input?.value.trim();
  isRenamingFormation = false;

  if (commit && name) {
    getCurrentFormation().name = name;
    setEditorError("");
    scheduleAutosave();
  } else if (commit) {
    setEditorError("Formation name cannot be empty.");
  }
  updateFormationControls();
  refreshGeometryIssues();
}

function handleFormationRenameKeydown(event) {
  if (event.key === "Enter") {
    event.preventDefault();
    finishFormationRename(true);
  } else if (event.key === "Escape") {
    finishFormationRename(false);
  }
}

function deleteFormation() {
  if (isEditingDisabled() || stageBlockingState.formations.length <= 1) return;

  if (isRenamingFormation) finishFormationRename(true);
  const fromPositions = getCurrentDisplayPositions(performance.now());
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  isRenamingFormation = false;
  stageBlockingState.formations.splice(selectedFormationIndex, 1);
  selectedFormationIndex = Math.min(
    selectedFormationIndex,
    stageBlockingState.formations.length - 1,
  );
  setEditorError("");
  startFormationGlide(fromPositions);
}

function handleRename() {
  if (isEditingDisabled()) return;
  const selectedDancers = stageBlockingState.dancers.filter((dancer) =>
    selectedDancerIds.has(dancer.id),
  );
  if (selectedDancers.length !== 1) return;
  const [dancer] = selectedDancers;

  const name = renameDancerInput.value.trim();
  if (!name) {
    renameDancerInput.value = dancer.name;
    return;
  }
  dancer.name = name;
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function updateFormationTiming() {
  if (isEditingDisabled()) return;
  const holdSec = Number(formationHoldDuration.value);
  const formation = getCurrentFormation();
  const hasNextFormation = selectedFormationIndex < stageBlockingState.formations.length - 1;
  const transitionSec = hasNextFormation
    ? Number(formationTransitionDuration.value)
    : formation.transitionSec;
  if (!Number.isFinite(holdSec) || holdSec < 0.1) {
    setEditorError("Formation stay duration must be at least 0.1 seconds.");
    updateFormationControls();
    return;
  }
  if (!Number.isFinite(transitionSec) || transitionSec < 0) {
    setEditorError("Transition duration must be 0 seconds or more.");
    updateFormationControls();
    return;
  }

  formation.holdSec = holdSec;
  formation.transitionSec = transitionSec;
  updateFormationStartTimes();
  playbackTime = formation.startSec;
  setEditorError("");
  updateFormationControls();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function startNewShow() {
  createNewPerformance(copyCurrentRoster.checked);
}

function stopPlayback() {
  if (animationFrameId !== null) cancelAnimationFrame(animationFrameId);
  animationFrameId = null;
  isPlaying = false;
  isGliding = false;
  glideStartPositions = null;
  updateFormationControls();
  updateControls();
}

function animatePlayback(timestamp) {
  if (isGliding) {
    const progress = Math.min(
      1,
      (timestamp - glideStartTimestamp) / FORMATION_GLIDE_DURATION_MS,
    );
    if (progress >= 1) {
      isGliding = false;
      glideStartPositions = null;
      animationFrameId = null;
      playbackTime = getCurrentFormation().startSec;
      updateFormationControls();
      updateControls();
      refreshGeometryIssues();
      renderStage();
      scheduleAutosave();
      return;
    }
    renderStage();
    animationFrameId = requestAnimationFrame(animatePlayback);
    return;
  }
  if (!isPlaying) return;

  playbackTime = Math.min(
    getTimelineEndSec(),
    playbackStartTime + (timestamp - playbackStartTimestamp) / 1000,
  );
  updateTimelineControls();
  renderStage();

  if (playbackTime >= getTimelineEndSec()) {
    selectedFormationIndex = stageBlockingState.formations.length - 1;
    stopPlayback();
    refreshGeometryIssues();
    renderStage();
    scheduleAutosave();
    return;
  }
  animationFrameId = requestAnimationFrame(animatePlayback);
}

function togglePlayback() {
  if (isGliding || isAIRequestPending || previewPositions !== null) return;
  if (isPlaying) {
    stopPlayback();
    refreshGeometryIssues();
    return;
  }
  if (stageBlockingState.formations.length < 2) return;

  const firstFormation = stageBlockingState.formations[0];
  if (playbackTime >= getTimelineEndSec()) {
    selectedFormationIndex = 0;
    playbackTime = firstFormation.startSec;
  }

  isPlaying = true;
  playbackStartTime = playbackTime;
  playbackStartTimestamp = performance.now();
  updateFormationControls();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  animationFrameId = requestAnimationFrame(animatePlayback);
}

function handleTimelineInput() {
  if (isAIRequestPending || previewPositions !== null) return;
  const scrubTime = Number(timelineScrubber.value);
  if (isPlaying || isGliding) stopPlayback();
  playbackTime = scrubTime;
  const formationIndex = findFormationAtTime(playbackTime);
  if (formationIndex >= 0) {
    selectedFormationIndex = formationIndex;
  }
  updateFormationControls();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

dancerColorIds.forEach((colorId, index) => {
  const swatch = document.createElement("button");
  swatch.type = "button";
  swatch.className = "color-swatch";
  swatch.dataset.color = colorId;
  swatch.style.setProperty("--swatch-color", dancerColorValues.get(colorId));
  swatch.setAttribute("aria-label", `Dancer color ${colorId}`);
  swatch.addEventListener("click", () => {
    if (isEditingDisabled()) return;
    const selectedDancers = stageBlockingState.dancers.filter((dancer) =>
      selectedDancerIds.has(dancer.id),
    );
    if (selectedDancers.length === 0) return;
    selectedDancers.forEach((dancer) => {
      dancer.color = colorId;
    });
    updateControls();
    refreshGeometryIssues();
    renderStage();
    scheduleAutosave();
  });
  colorPalette.append(swatch);
});
updateControls();

themeToggleButton.addEventListener("click", () => {
  const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applyTheme(theme);
  saveThemePreference(theme);
  renderStage();
});

addDancerButton.addEventListener("click", addDancer);
removeDancerButton.addEventListener("click", removeDancer);
renameDancerInput.addEventListener("change", handleRename);
addFormationButton.addEventListener("click", addFormation);
playPauseButton.addEventListener("click", togglePlayback);
timelineScrubber.addEventListener("input", handleTimelineInput);
formationHoldDuration.addEventListener("change", updateFormationTiming);
formationTransitionDuration.addEventListener("change", updateFormationTiming);
stagePresetInputs.forEach((input) =>
  input.addEventListener("change", handlePresetChange),
);
spacingPresetInputs.forEach((input) =>
  input.addEventListener("change", handlePresetChange),
);
pacePresetInputs.forEach((input) =>
  input.addEventListener("change", handlePresetChange),
);
stageWidthInput.addEventListener("change", handleGeometrySettingsChange);
stageDepthInput.addEventListener("change", handleGeometrySettingsChange);
minSpacingInput.addEventListener("change", handleGeometrySettingsChange);
maxSpeedInput.addEventListener("change", handleGeometrySettingsChange);
boxSizeInput.addEventListener("change", handleGeometrySettingsChange);
geometryUnitInputs.forEach((input) =>
  input.addEventListener("change", handleGeometryUnitChange),
);
allFormationsToggle.addEventListener("change", () => {
  stageBlockingState.settings.showAllFormations = allFormationsToggle.checked;
  geometryIssueListSignature = null;
  renderGeometryIssues();
  scheduleAutosave();
});
geometryChecksToggle.addEventListener("click", () => {
  stageBlockingState.settings.geometryChecksEnabled =
    !stageBlockingState.settings.geometryChecksEnabled;
  geometryIssueListSignature = null;
  geometryIssueBadgeSignature = null;
  syncGeometrySettingsInputs();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
});
aiEditForm.addEventListener("submit", handleAIEditSubmit);
aiEditInstruction.addEventListener("input", updateAIControls);
aiEditInstruction.addEventListener("keydown", (event) => {
  if (
    event.key !== "Enter" ||
    event.shiftKey ||
    event.isComposing ||
    event.keyCode === 229
  ) {
    return;
  }
  event.preventDefault();
  aiEditForm.requestSubmit();
});
aiAcceptButton.addEventListener("click", acceptAIPreview);
aiRejectButton.addEventListener("click", rejectAIPreview);
aiUndoButton.addEventListener("click", undoLastAcceptedAIEdit);
dancerPanel.addEventListener("toggle", renderStage);
workspaceTitle.addEventListener("dblclick", startWorkspaceRename);
workspaceTitle.addEventListener("keydown", (event) => {
  if (event.key === "Enter") startWorkspaceRename();
});
editWorkspaceNameButton.addEventListener("click", startWorkspaceRename);
workspaceNameInput.addEventListener("keydown", handleWorkspaceNameKeydown);
workspaceNameInput.addEventListener("blur", () => finishWorkspaceRename(true));
newShowButton.addEventListener("click", startNewShow);
performanceLibraryToggle.addEventListener("click", (event) => {
  if (event.detail > 1) return;
  setPerformanceLibraryOpen(performanceLibraryPanel.hidden);
});
performanceLibraryClose.addEventListener("click", () => setPerformanceLibraryOpen(false));
createPerformanceButton.addEventListener("click", () =>
  createNewPerformance(copyCurrentRoster.checked),
);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !performanceLibraryPanel.hidden) {
    setPerformanceLibraryOpen(false);
  }
});
window.addEventListener("pagehide", saveAutosave);

function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function requireFiniteNumber(value, path, minimum = 0) {
  if (typeof value !== "number" || !Number.isFinite(value) || value < minimum) {
    throw new Error(`${path} must be a finite number no less than ${minimum}.`);
  }
}

function validateLoadedState(data) {
  if (!isRecord(data)) throw new Error("The JSON root must be an object.");
  let performanceName = DEFAULT_PERFORMANCE_NAME;
  if (Object.prototype.hasOwnProperty.call(data, "performanceName")) {
    if (typeof data.performanceName !== "string") {
      throw new Error("performanceName must be a string.");
    }
    performanceName = data.performanceName.trim().slice(0, 60) || DEFAULT_PERFORMANCE_NAME;
  }
  if (!isRecord(data.stage)) throw new Error("stage must be an object.");
  if (!isRecord(data.settings)) throw new Error("settings must be an object.");
  const unitSettings = GeometryUnits.normalizeSettings(data.settings);

  const { widthFt, depthFt } = data.stage;
  if (!Number.isInteger(widthFt) || widthFt < 2) {
    throw new Error("stage.widthFt must be a whole number of at least 2.");
  }
  if (!Number.isInteger(depthFt) || depthFt < 3) {
    throw new Error("stage.depthFt must be a whole number of at least 3.");
  }
  requireFiniteNumber(data.settings.minSpacingFt, "settings.minSpacingFt");
  const maxSpeedFtPerSec = Object.prototype.hasOwnProperty.call(
    data.settings,
    "maxSpeedFtPerSec",
  )
    ? data.settings.maxSpeedFtPerSec
    : DEFAULT_MAX_SPEED_FT_PER_SEC;
  requireFiniteNumber(maxSpeedFtPerSec, "settings.maxSpeedFtPerSec");
  const showAllFormations = Object.prototype.hasOwnProperty.call(
    data.settings,
    "showAllFormations",
  )
    ? data.settings.showAllFormations
    : false;
  if (typeof showAllFormations !== "boolean") {
    throw new Error("settings.showAllFormations must be a boolean.");
  }
  const geometryChecksEnabled = Object.prototype.hasOwnProperty.call(
    data.settings,
    "geometryChecksEnabled",
  )
    ? data.settings.geometryChecksEnabled
    : true;
  if (typeof geometryChecksEnabled !== "boolean") {
    throw new Error("settings.geometryChecksEnabled must be a boolean.");
  }
  if (!Array.isArray(data.dancers) || data.dancers.length > 30) {
    throw new Error("dancers must contain between 0 and 30 entries.");
  }
  if (!Array.isArray(data.formations) || data.formations.length < 1) {
    throw new Error("formations must contain at least one entry.");
  }

  const dancerIds = new Set();
  const dancers = data.dancers.map((dancer, index) => {
    if (!isRecord(dancer)) throw new Error(`dancers[${index}] must be an object.`);
    if (typeof dancer.id !== "string" || !/^d\d+$/.test(dancer.id)) {
      throw new Error(`dancers[${index}].id must look like d01.`);
    }
    if (dancerIds.has(dancer.id)) throw new Error(`Duplicate dancer id: ${dancer.id}.`);
    dancerIds.add(dancer.id);
    if (typeof dancer.name !== "string" || !dancer.name.trim()) {
      throw new Error(`dancers[${index}].name must be a non-empty string.`);
    }
    const colorId = normalizeDancerColor(dancer.color);
    if (!colorId) {
      throw new Error(`dancers[${index}].color is not one of the nine palette colors.`);
    }
    return { id: dancer.id, name: dancer.name.trim(), color: colorId };
  });

  let previousStartSec = -1;
  let nextStartSec = 0;
  const formations = data.formations.map((formation, index) => {
    if (!isRecord(formation)) throw new Error(`formations[${index}] must be an object.`);
    if (typeof formation.name !== "string" || !formation.name.trim()) {
      throw new Error(`formations[${index}].name must be a non-empty string.`);
    }
    requireFiniteNumber(formation.startSec, `formations[${index}].startSec`);
    if (formation.startSec <= previousStartSec) {
      throw new Error("formation startSec values must be strictly increasing.");
    }
    previousStartSec = formation.startSec;
    const holdSec = Object.prototype.hasOwnProperty.call(formation, "holdSec")
      ? formation.holdSec
      : DEFAULT_FORMATION_HOLD_SEC;
    const transitionSec = Object.prototype.hasOwnProperty.call(formation, "transitionSec")
      ? formation.transitionSec
      : DEFAULT_TRANSITION_SEC;
    requireFiniteNumber(holdSec, `formations[${index}].holdSec`, 0.1);
    requireFiniteNumber(transitionSec, `formations[${index}].transitionSec`);
    const positions = FormationGeometry.sanitizePositions(
      isRecord(formation.positions) ? formation.positions : {},
      dancers,
      { widthFt, depthFt },
    );

    const startSec = nextStartSec;
    nextStartSec += holdSec + transitionSec;
    return {
      name: formation.name.trim(),
      startSec,
      holdSec,
      transitionSec,
      positions,
    };
  });

  return {
    performanceName,
    stage: { widthFt, depthFt },
    settings: {
      minSpacingFt: data.settings.minSpacingFt,
      maxSpeedFtPerSec,
      geometryChecksEnabled,
      showAllFormations,
      ...unitSettings,
    },
    dancers,
    formations,
  };
}

function normalizeLoadedState(data) {
  if (!isRecord(data)) throw new Error("The show data must be an object.");
  const defaults = JSON.parse(JSON.stringify(defaultShowState));
  const name =
    typeof data.performanceName === "string"
      ? data.performanceName.trim().slice(0, 60) || DEFAULT_PERFORMANCE_NAME
      : DEFAULT_PERFORMANCE_NAME;
  const inputStage = isRecord(data.stage) ? data.stage : {};
  const inputSettings = isRecord(data.settings) ? data.settings : {};
  const widthFt =
    Number.isInteger(inputStage.widthFt) && inputStage.widthFt >= 2
      ? inputStage.widthFt
      : defaults.stage.widthFt;
  const depthFt =
    Number.isInteger(inputStage.depthFt) && inputStage.depthFt >= 3
      ? inputStage.depthFt
      : defaults.stage.depthFt;
  const settings = {
    ...defaults.settings,
    minSpacingFt:
      typeof inputSettings.minSpacingFt === "number" &&
      Number.isFinite(inputSettings.minSpacingFt) &&
      inputSettings.minSpacingFt >= 0
        ? inputSettings.minSpacingFt
        : defaults.settings.minSpacingFt,
    maxSpeedFtPerSec:
      typeof inputSettings.maxSpeedFtPerSec === "number" &&
      Number.isFinite(inputSettings.maxSpeedFtPerSec) &&
      inputSettings.maxSpeedFtPerSec >= 0
        ? inputSettings.maxSpeedFtPerSec
        : defaults.settings.maxSpeedFtPerSec,
    geometryChecksEnabled:
      typeof inputSettings.geometryChecksEnabled === "boolean"
        ? inputSettings.geometryChecksEnabled
        : defaults.settings.geometryChecksEnabled,
    showAllFormations:
      typeof inputSettings.showAllFormations === "boolean"
        ? inputSettings.showAllFormations
        : defaults.settings.showAllFormations,
    unit:
      inputSettings.unit === "ft" || inputSettings.unit === "boxes"
        ? inputSettings.unit
        : defaults.settings.unit,
    boxFt:
      typeof inputSettings.boxFt === "number" &&
      Number.isFinite(inputSettings.boxFt) &&
      inputSettings.boxFt > 0
        ? inputSettings.boxFt
        : defaults.settings.boxFt,
  };

  const inputDancers = Array.isArray(data.dancers) ? data.dancers : defaults.dancers;
  const dancerIds = new Set();
  const dancers = inputDancers
    .slice(0, 30)
    .filter((dancer) => {
      if (!isRecord(dancer) || typeof dancer.id !== "string" || !/^d\d+$/.test(dancer.id)) {
        return false;
      }
      if (dancerIds.has(dancer.id)) return false;
      const validName =
        dancer.name === undefined ||
        (typeof dancer.name === "string" && dancer.name.trim().length > 0);
      const validColor =
        dancer.color === undefined || normalizeDancerColor(dancer.color) !== null;
      if (!validName || !validColor) return false;
      dancerIds.add(dancer.id);
      return true;
    })
    .map((dancer, index) => {
      const fallback = defaults.dancers[index % defaults.dancers.length];
      return {
        id: dancer.id,
        name:
          typeof dancer.name === "string"
            ? dancer.name.trim()
            : fallback.name,
        color:
          normalizeDancerColor(dancer.color) ||
          fallback.color,
      };
    });
  const inputFormations = Array.isArray(data.formations)
    ? data.formations
    : defaults.formations;
  let nextStartSec = 0;
  const formations = inputFormations
    .map((formation, index) => {
      if (!isRecord(formation)) return null;
      const fallback = defaults.formations[index % defaults.formations.length];
      if (
        formation.name !== undefined &&
        (typeof formation.name !== "string" || !formation.name.trim())
      ) {
        return null;
      }
      const holdSec =
        typeof formation.holdSec === "number" &&
        Number.isFinite(formation.holdSec) &&
        formation.holdSec >= 0.1
          ? formation.holdSec
          : fallback.holdSec;
      const transitionSec =
        typeof formation.transitionSec === "number" &&
        Number.isFinite(formation.transitionSec) &&
        formation.transitionSec >= 0
          ? formation.transitionSec
          : fallback.transitionSec;
      const normalized = {
        name:
          typeof formation.name === "string"
            ? formation.name.trim()
            : fallback.name,
        startSec: nextStartSec,
        holdSec,
        transitionSec,
        positions: isRecord(formation.positions)
          ? formation.positions
          : fallback.positions,
      };
      nextStartSec += holdSec + transitionSec;
      return normalized;
    })
    .filter(Boolean);
  if (formations.length === 0) formations.push(...defaults.formations);

  return validateLoadedState({
    performanceName: name,
    stage: { widthFt, depthFt },
    settings,
    dancers,
    formations,
  });
}

function updateSequenceNumbers() {
  nextDancerId = stageBlockingState.dancers.reduce(
    (nextId, dancer) => Math.max(nextId, Number(dancer.id.slice(1)) + 1),
    1,
  );
  nextDancerNumber = Math.max(
    stageBlockingState.dancers.length + 1,
    ...stageBlockingState.dancers.map((dancer) => {
      const match = dancer.name.match(/^(?:Dancer )?(\d+)$/i);
      return match ? Number(match[1]) + 1 : 1;
    }),
  );
  nextFormationNumber = Math.max(
    stageBlockingState.formations.length + 1,
    ...stageBlockingState.formations.map((formation) => {
      const match = formation.name.match(/^Formation (\d+)$/);
      return match ? Number(match[1]) + 1 : 1;
    }),
  );
}

function applyLoadedState(loadedState, formationIndex = 0) {
  stopPlayback();
  resetAIPreview();
  isAIRequestPending = false;
  lastAcceptedEdit = null;
  setAIStatus("");
  Object.assign(stageBlockingState, loadedState);
  stageLayout = null;
  ensureFormationPositions();
  selectedFormationIndex = Math.max(
    0,
    Math.min(formationIndex, stageBlockingState.formations.length - 1),
  );
  selectedDancerIds.clear();
  dismissedSpacingIssueKeys.clear();
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  playbackTime = getCurrentFormation().startSec;
  isRenamingFormation = false;
  updatePerformanceTitle();
  workspaceTitle.hidden = false;
  workspaceNameInput.hidden = true;
  updateSequenceNumbers();
  updateFormationControls();
  updateControls();
  syncGeometrySettingsInputs();
  refreshGeometryIssues();
  renderStage();
  setEditorError("");
  workspaceStatus.textContent = "Saved";
  updateStorageWarning();
}

function saveJson() {
  try {
    if (isRenamingFormation) finishFormationRename(true);
    const blob = new Blob([JSON.stringify(stageBlockingState, null, 2)], {
      type: "application/json",
    });
    const downloadLink = document.createElement("a");
    const objectUrl = URL.createObjectURL(blob);
    downloadLink.href = objectUrl;
    downloadLink.download = "blockr-show.json";
    downloadLink.click();
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
    setEditorError("");
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown download error.";
    setEditorError(`Could not save JSON: ${message}`);
  }
}

function handleJsonFile() {
  const [file] = loadJsonFile.files;
  if (!file) return;
  if (isPlaying || isAIRequestPending || previewPositions !== null) {
    setEditorError("Pause playback and finish the AI preview before loading a file.");
    loadJsonFile.value = "";
    return;
  }

  const reader = new FileReader();
  reader.onload = () => {
    try {
      const loadedState = normalizeLoadedState(JSON.parse(String(reader.result)));
      if (!confirmUnsavedLibraryAction()) return;
      const created = PerformanceLibrary.create(
        window.localStorage,
        performanceLibraryIndex,
        { state: loadedState, selectedFormationIndex: 0 },
      );
      performanceLibraryIndex = created.index;
      currentPerformanceId = created.performance.id;
      applyLoadedState(loadedState, 0);
      setPerformanceLibraryOpen(false);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unknown validation error.";
      setEditorError(`Could not load JSON: ${message}`);
    } finally {
      loadJsonFile.value = "";
    }
  };
  reader.onerror = () => {
    setEditorError("Could not read the selected JSON file.");
    loadJsonFile.value = "";
  };
  reader.readAsText(file);
}

saveJsonButton.addEventListener("click", saveJson);
loadJsonButton.addEventListener("click", () => loadJsonFile.click());
loadJsonFile.addEventListener("change", handleJsonFile);

function getCanvasPoint(event) {
  const bounds = stageCanvas.getBoundingClientRect();
  return { x: event.clientX - bounds.left, y: event.clientY - bounds.top };
}

function findDancerAt(point) {
  const positions = getPositionsAtTime(playbackTime);
  let closestDancer = null;
  let closestDistance = Infinity;

  stageBlockingState.dancers.forEach((dancer) => {
    const position = positions[dancer.id];
    const snappedPosition = snapNormalizedPosition(position);
    const center = {
      x: stageLayout.left + snappedPosition.x * stageLayout.stageWidth,
      y: stageLayout.top + snappedPosition.y * stageLayout.stageHeight,
    };
    const dx = point.x - center.x;
    const dy = point.y - center.y;
    if (
      Math.abs(dx) <= 22 &&
      dy >= -22 &&
      dy <= 32 &&
      dx * dx + dy * dy < closestDistance
    ) {
      closestDancer = dancer;
      closestDistance = dx * dx + dy * dy;
    }
  });
  return closestDancer;
}

stageCanvas.addEventListener("pointerdown", (event) => {
  if (activePointerId !== null || isEditingDisabled()) return;
  event.preventDefault();
  const point = getCanvasPoint(event);
  const dancer = findDancerAt(point);
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  if (!dancer) {
    selectedDancerIds.clear();
    updateControls();
    renderStage();
    return;
  }
  pointerWasSelected = selectedDancerIds.has(dancer.id);
  if (!pointerWasSelected) selectedDancerIds.add(dancer.id);
  pointerDancerId = dancer.id;
  activePointerId = event.pointerId;
  dragStartPoint = point;
  dragStartPositions = new Map(
    [...selectedDancerIds].map((dancerId) => [
      dancerId,
      snapNormalizedPosition(getCurrentFormation().positions[dancerId]),
    ]),
  );
  pointerDidDrag = false;
  stageCanvas.setPointerCapture(event.pointerId);
  updateControls();
  renderStage();
});

stageCanvas.addEventListener("pointermove", (event) => {
  if (
    event.pointerId !== activePointerId ||
    !dragStartPoint ||
    !dragStartPositions
  ) {
    return;
  }
  const point = getCanvasPoint(event);
  if (
    !pointerDidDrag &&
    Math.hypot(point.x - dragStartPoint.x, point.y - dragStartPoint.y) < 4
  ) {
    return;
  }
  pointerDidDrag = true;
  const { widthFt, depthFt } = stageBlockingState.stage;
  const requestedDxFt = Math.round(
    ((point.x - dragStartPoint.x) / stageLayout.stageWidth) * widthFt,
  );
  const requestedDyFt = Math.round(
    ((point.y - dragStartPoint.y) / stageLayout.stageHeight) * depthFt,
  );
  const startPositions = [...dragStartPositions.values()];
  const minXFt = Math.min(...startPositions.map((position) => position.x * widthFt));
  const maxXFt = Math.max(...startPositions.map((position) => position.x * widthFt));
  const minYFt = Math.min(...startPositions.map((position) => position.y * depthFt));
  const maxYFt = Math.max(...startPositions.map((position) => position.y * depthFt));
  const wingWidthFt = FormationGeometry.wingWidthFt;
  const dxFt = Math.max(
    -wingWidthFt - minXFt,
    Math.min(widthFt + wingWidthFt - maxXFt, requestedDxFt),
  );
  const dyFt = Math.max(
    1 - minYFt,
    Math.min(getMaximumLabelRow() - maxYFt, requestedDyFt),
  );
  const formation = getCurrentFormation();
  dragStartPositions.forEach((startPosition, dancerId) => {
    formation.positions[dancerId] = {
      x: (startPosition.x * widthFt + dxFt) / widthFt,
      y: (startPosition.y * depthFt + dyFt) / depthFt,
    };
  });
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
});

function finishPointer(event) {
  if (event.pointerId !== activePointerId) return;
  if (!pointerDidDrag && pointerWasSelected && pointerDancerId) {
    selectedDancerIds.delete(pointerDancerId);
  }
  activePointerId = null;
  dragStartPoint = null;
  dragStartPositions = null;
  pointerDancerId = null;
  pointerWasSelected = false;
  pointerDidDrag = false;
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

stageCanvas.addEventListener("pointerup", finishPointer);
stageCanvas.addEventListener("pointercancel", finishPointer);
stageCanvas.addEventListener("lostpointercapture", finishPointer);
document.addEventListener("pointerdown", (event) => {
  const target = event.target;
  if (!(target instanceof Element)) return;
  if (
    target.closest(
      "button, input, textarea, select, summary, label, a, .file-menu, .dancer-panel, .ai-chat-panel, .geometry-panel, .formation-tools, .formation-duration-controls, .stage-placeholder",
    )
  ) {
    return;
  }
  if (selectedDancerIds.size === 0) return;
  selectedDancerIds.clear();
  updateControls();
  renderStage();
});
window.addEventListener("resize", renderStage);
