const DEFAULT_FORMATION_HOLD_SEC = 4;
const DEFAULT_TRANSITION_SEC = 2;
const DEFAULT_MAX_SPEED_FT_PER_SEC = 6;

const stageBlockingState = {
  workspaceName: "Plan your formations",
  stage: {
    widthFt: 40,
    depthFt: 30,
  },
  settings: {
    minSpacingFt: 3,
    maxSpeedFtPerSec: DEFAULT_MAX_SPEED_FT_PER_SEC,
    showGeometryWarnings: true,
  },
  dancers: [
    { id: "d01", name: "Maya", color: "var(--color-dancer-grey)" },
    { id: "d02", name: "Jo", color: "var(--color-dancer-red)" },
    { id: "d03", name: "Alex", color: "var(--color-dancer-orange)" },
    { id: "d04", name: "Avery", color: "var(--color-dancer-yellow)" },
    { id: "d05", name: "Casey", color: "var(--color-dancer-green)" },
    { id: "d06", name: "Dakota", color: "var(--color-dancer-teal)" },
    { id: "d07", name: "Eli", color: "var(--color-dancer-blue)" },
    { id: "d08", name: "Finley", color: "var(--color-dancer-purple)" },
    { id: "d09", name: "Harper", color: "var(--color-dancer-pink)" },
    { id: "d10", name: "Jordan", color: "var(--color-dancer-grey)" },
    { id: "d11", name: "Kai", color: "var(--color-dancer-red)" },
    { id: "d12", name: "Lee", color: "var(--color-dancer-orange)" },
    { id: "d13", name: "Morgan", color: "var(--color-dancer-yellow)" },
    { id: "d14", name: "Quinn", color: "var(--color-dancer-green)" },
    { id: "d15", name: "Riley", color: "var(--color-dancer-teal)" },
    { id: "d16", name: "Sam", color: "var(--color-dancer-blue)" },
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
const workspaceSummary = document.querySelector("#workspace-summary");
const workspaceStatus = document.querySelector("#workspace-status");
const dancerPanel = document.querySelector(".dancer-panel");
const workspaceNameArea = document.querySelector("#workspace-name-area");
const workspaceTitle = document.querySelector("#workspace-title");
const workspaceNameInput = document.querySelector("#workspace-name-input");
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
const transitionSpeedSummary = document.querySelector("#transition-speed-summary");
const geometrySummary = document.querySelector("#geometry-summary");
const geometryShowAllToggle = document.querySelector("#geometry-show-all");
const geometryWarningsToggle = document.querySelector("#geometry-warnings-toggle");
const geometryIssuesList = document.querySelector("#geometry-issues");
const aiEditForm = document.querySelector("#ai-edit-form");
const aiEditInstruction = document.querySelector("#ai-edit-instruction");
const aiEditSubmit = document.querySelector("#ai-edit-submit");
const aiChatStatus = document.querySelector("#ai-chat-status");
const aiPreviewPanel = document.querySelector("#ai-preview");
const aiPreviewExplanation = document.querySelector("#ai-preview-explanation");
const aiAcceptButton = document.querySelector("#ai-accept");
const aiRejectButton = document.querySelector("#ai-reject");
const aiUndoButton = document.querySelector("#ai-undo");
const saveJsonButton = document.querySelector("#save-json");
const loadJsonButton = document.querySelector("#load-json");
const newShowButton = document.querySelector("#new-show");
const loadJsonFile = document.querySelector("#load-json-file");
const editorError = document.querySelector("#editor-error");
const addDancerButton = document.querySelector("#add-dancer");
const removeDancerButton = document.querySelector("#remove-dancer");
const renameDancerInput = document.querySelector("#rename-dancer");
const colorPalette = document.querySelector("#color-palette");
const dancerColorVariables = [
  "--color-dancer-grey",
  "--color-dancer-red",
  "--color-dancer-orange",
  "--color-dancer-yellow",
  "--color-dancer-green",
  "--color-dancer-teal",
  "--color-dancer-blue",
  "--color-dancer-purple",
  "--color-dancer-pink",
];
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
  spacingFlag: getComputedStyle(document.documentElement)
    .getPropertyValue("--color-error")
    .trim(),
  sprintFlag: getComputedStyle(document.documentElement)
    .getPropertyValue("--color-dancer-orange")
    .trim(),
};

let selectedDancerId = null;
let selectedFormationIndex = 0;
let highlightedDancerIds = new Set();
let highlightedIssueKind = null;
let geometryIssues = [];
let geometryIssueListSignature = null;
let geometryIssueBadgeSignature = null;
let previewPositions = null;
let previewFormationIndex = null;
let previewGeometryIssues = [];
let previewState = null;
let previewExplanation = "";
let isAIRequestPending = false;
let lastAcceptedEdit = null;
let showAllGeometryIssues = false;
let isRenamingFormation = false;
let nextFormationNumber = stageBlockingState.formations.length + 1;
let nextDancerId = stageBlockingState.dancers.reduce(
  (nextId, dancer) => Math.max(nextId, Number(dancer.id.slice(1)) + 1),
  1,
);
let nextDancerNumber = stageBlockingState.dancers.length + 1;
let activePointerId = null;
let dragOffset = null;
let stageLayout = null;
let playbackTime = stageBlockingState.formations[0].startSec;
let isPlaying = false;
let animationFrameId = null;
let playbackStartTimestamp = 0;
let playbackStartTime = 0;
let autosaveTimer = null;
const AUTOSAVE_KEY = "blockr-current-show-v1";

function getColorValue(variableName) {
  return getComputedStyle(document.documentElement)
    .getPropertyValue(variableName)
    .trim();
}

const dancerColorValues = new Map(
  dancerColorVariables.map((variableName) => [variableName, getColorValue(variableName)]),
);

function getMaximumLabelRow() {
  const { depthFt } = stageBlockingState.stage;
  if (!stageLayout) return depthFt - 2;

  const gridSpacing = stageLayout.stageHeight / depthFt;
  const labelFootprint = getDancerDotRadius() + 14;
  return Math.max(1, depthFt - Math.ceil(labelFootprint / gridSpacing));
}

function snapNormalizedPosition(position) {
  const { widthFt, depthFt } = stageBlockingState.stage;
  const clampedPosition = clampToStage(position, stageBlockingState.stage);
  return {
    x: Math.max(1, Math.min(widthFt - 1, Math.round(clampedPosition.x * widthFt))) / widthFt,
    y:
      Math.max(1, Math.min(getMaximumLabelRow(), Math.round(clampedPosition.y * depthFt))) /
      depthFt,
  };
}

function getSnappedPoint(x, y) {
  const { widthFt, depthFt } = stageBlockingState.stage;
  const column = Math.max(
    1,
    Math.min(
      widthFt - 1,
      Math.round(((x - stageLayout.left) / stageLayout.stageWidth) * widthFt),
    ),
  );
  const row = Math.max(
    1,
    Math.min(
      getMaximumLabelRow(),
      Math.round(((y - stageLayout.top) / stageLayout.stageHeight) * depthFt),
    ),
  );

  return {
    x: stageLayout.left + (column / widthFt) * stageLayout.stageWidth,
    y: stageLayout.top + (row / depthFt) * stageLayout.stageHeight,
  };
}

function getDancerDotRadius() {
  const { widthFt, depthFt } = stageBlockingState.stage;
  return Math.min(
    5,
    (stageLayout.stageWidth / widthFt) * 0.35,
    (stageLayout.stageHeight / depthFt) * 0.35,
  );
}

function getStageLayout(width, height) {
  const stageWidthFt = stageBlockingState.stage.widthFt;
  const stageDepthFt = stageBlockingState.stage.depthFt;
  const labelGap = 8;
  const labelHeight = 16;
  const padding = 20;
  const labelsHeight = 2 * (labelGap + labelHeight);
  const availableStageHeight = Math.max(1, height - padding * 2 - labelsHeight);
  const stageWidth = Math.max(
    1,
    Math.min(
      width - padding * 2,
      availableStageHeight * (stageWidthFt / stageDepthFt),
    ),
  );
  const stageHeight = stageWidth * (stageDepthFt / stageWidthFt);
  const groupHeight = stageHeight + labelsHeight;
  const left = (width - stageWidth) / 2;
  const groupTop = (height - groupHeight) / 2;
  const top = groupTop + labelGap + labelHeight;

  return { width, stageWidth, stageHeight, left, top, groupTop, labelGap };
}

function findOpenPosition(formation) {
  const occupied = Object.values(formation.positions);
  let bestPosition = { x: 0.5, y: 0.5 };
  let bestDistance = -1;
  const { widthFt, depthFt } = stageBlockingState.stage;

  for (let row = 1; row <= getMaximumLabelRow(); row += 1) {
    for (let column = 1; column < widthFt; column += 1) {
      const candidate = { x: column / widthFt, y: row / depthFt };
      const nearestDistance = occupied.length
        ? Math.min(
            ...occupied.map((position) =>
              Math.hypot(
                (candidate.x - position.x) * stageBlockingState.stage.widthFt,
                (candidate.y - position.y) * stageBlockingState.stage.depthFt,
              ),
            ),
          )
        : Infinity;

      if (nearestDistance > bestDistance) {
        bestPosition = candidate;
        bestDistance = nearestDistance;
      }
    }
  }

  return bestPosition;
}

function synchronizeFormationPositions() {
  const dancerIds = new Set(stageBlockingState.dancers.map((dancer) => dancer.id));

  stageBlockingState.formations.forEach((formation) => {
    Object.keys(formation.positions).forEach((dancerId) => {
      if (!dancerIds.has(dancerId)) delete formation.positions[dancerId];
    });

    stageBlockingState.dancers.forEach((dancer) => {
      if (!formation.positions[dancer.id]) {
        formation.positions[dancer.id] = findOpenPosition(formation);
      } else {
        formation.positions[dancer.id] = snapNormalizedPosition(formation.positions[dancer.id]);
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
    const easedProgress = progress * progress * (3 - 2 * progress);
    return Object.fromEntries(
      stageBlockingState.dancers.map((dancer) => {
        const fromPosition = from.positions[dancer.id];
        const toPosition = to.positions[dancer.id];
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

  return formations[formations.length - 1].positions;
}

function isAtFormationStart() {
  return findFormationAtTime(playbackTime) >= 0;
}

function isEditingDisabled() {
  return isPlaying || isAIRequestPending || previewPositions !== null || !isAtFormationStart();
}

function setEditorError(message) {
  editorError.textContent = message;
  editorError.hidden = !message;
}

function renderGeometryIssues() {
  const issues = previewPositions === null ? geometryIssues : previewGeometryIssues;
  const warningsEnabled = stageBlockingState.settings.showGeometryWarnings;
  const selectedIssues = issues.filter((issue) =>
    issue.kind === "spacing"
      ? issue.formationIndex === selectedFormationIndex
      : issue.fromFormationIndex === selectedFormationIndex,
  );
  const issueCount = selectedIssues.length;
  geometrySummary.textContent =
    !warningsEnabled
      ? "Warnings off"
      : issueCount === 0
        ? "All clear"
        : `${issueCount} issue${issueCount === 1 ? "" : "s"}`;
  geometrySummary.classList.toggle("is-clear", warningsEnabled && issueCount === 0);
  geometrySummary.classList.toggle("has-issues", warningsEnabled && issueCount > 0);
  geometrySummary.classList.toggle("is-disabled", !warningsEnabled);

  const visibleIssues = !warningsEnabled
    ? []
    : showAllGeometryIssues
      ? issues
      : selectedIssues;
  const signature = JSON.stringify([
    selectedFormationIndex,
    showAllGeometryIssues,
    warningsEnabled,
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

  if (!warningsEnabled) {
    const hiddenMessage = document.createElement("p");
    hiddenMessage.className = "geometry-issue-empty";
    hiddenMessage.textContent = "Geometry warnings are hidden.";
    geometryIssuesList.append(hiddenMessage);
    return;
  }

  if (visibleIssues.length === 0) {
    const emptyMessage = document.createElement("p");
    emptyMessage.className = "geometry-issue-empty";
    emptyMessage.textContent = showAllGeometryIssues
      ? "No issues."
      : `No issues for ${stageBlockingState.formations[selectedFormationIndex].name}.`;
    geometryIssuesList.append(emptyMessage);
    return;
  }

  const appendIssueRow = (parent, issue) => {
    const item = document.createElement("li");
    item.className = "geometry-issue-entry";
    const row = document.createElement("button");
    row.type = "button";
    row.className = "geometry-issue-row";
    row.dataset.kind = issue.kind;
    row.title = issue.message;
    row.addEventListener("click", () => focusGeometryIssue(issue));

    const statusDot = document.createElement("span");
    statusDot.className = "geometry-issue-dot";
    statusDot.setAttribute("aria-hidden", "true");

    const dancerNames = document.createElement("span");
    dancerNames.className = "geometry-issue-dancers";
    dancerNames.textContent =
      issue.kind === "spacing" ? issue.dancerNames.join(" & ") : issue.dancerName;

    const separator = document.createElement("span");
    separator.className = "geometry-issue-separator";
    separator.setAttribute("aria-hidden", "true");
    separator.textContent = "·";

    const detail = document.createElement("span");
    detail.className = "geometry-issue-detail";
    if (issue.kind === "spacing") {
      detail.textContent =
        `${formatGeometryNumber(issue.distanceFt)} ft apart (min ${formatGeometryNumber(issue.limitFt)} ft)`;
    } else {
      const duration = getSuggestedTransitionDuration(issue);
      detail.textContent = issue.impossible
        ? `no transition time · needs at least ${duration === null ? "no finite duration" : formatDuration(duration)}`
        : `${formatGeometryNumber(issue.requiredSpeedFtPerSec)} ft/s · needs at least ${duration === null ? "no finite duration" : formatDuration(duration)}`;
    }

    row.append(statusDot, dancerNames, separator, detail);
    item.append(row);

    if (issue.kind === "sprint") {
      const duration = getSuggestedTransitionDuration(issue);
      const setTimeButton = document.createElement("button");
      setTimeButton.type = "button";
      setTimeButton.className = "geometry-set-time";
      setTimeButton.disabled = duration === null || isEditingDisabled();
      setTimeButton.textContent =
        duration === null ? "No finite time" : `Set time to ${formatDuration(duration)}`;
      setTimeButton.setAttribute(
        "aria-label",
        duration === null
          ? `No finite transition time can resolve ${issue.dancerName}'s speed issue`
          : `Set ${issue.fromFormationName} transition to ${formatDuration(duration)}`,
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

  if (!showAllGeometryIssues) {
    const spacingIssues = visibleIssues.filter((issue) => issue.kind === "spacing");
    const transitionIssues = visibleIssues.filter((issue) => issue.kind === "sprint");
    appendIssueGroup(
      `${stageBlockingState.formations[selectedFormationIndex].name} spacing`,
      spacingIssues,
    );
    if (transitionIssues.length > 0) {
      const { fromFormationName, toFormationName } = transitionIssues[0];
      appendIssueGroup(
        `Transition ${fromFormationName} to ${toFormationName}`,
        transitionIssues,
      );
    }
    return;
  }

  const spacingGroups = new Map();
  visibleIssues
    .filter((issue) => issue.kind === "spacing")
    .forEach((issue) => {
      if (!spacingGroups.has(issue.formationIndex)) {
        spacingGroups.set(issue.formationIndex, {
          name: issue.formationName,
          issues: [],
        });
      }
      spacingGroups.get(issue.formationIndex).issues.push(issue);
    });
  [...spacingGroups.values()].forEach((group) =>
    appendIssueGroup(`${group.name} spacing`, group.issues),
  );

  const transitionGroups = new Map();
  visibleIssues
    .filter((issue) => issue.kind === "sprint")
    .forEach((issue) => {
      const key = `${issue.fromFormationIndex}:${issue.toFormationIndex}`;
      if (!transitionGroups.has(key)) {
        transitionGroups.set(key, {
          fromFormationName: issue.fromFormationName,
          toFormationName: issue.toFormationName,
          issues: [],
        });
      }
      transitionGroups.get(key).issues.push(issue);
    });
  const sortedGroups = [...transitionGroups.values()]
    .map((group) => {
      group.issues.sort(
        (first, second) =>
          (second.impossible ? Infinity : second.requiredSpeedFtPerSec) -
          (first.impossible ? Infinity : first.requiredSpeedFtPerSec),
      );
      return {
        ...group,
        worstSpeed: group.issues[0].impossible
          ? Infinity
          : group.issues[0].requiredSpeedFtPerSec,
      };
    })
    .sort((first, second) => second.worstSpeed - first.worstSpeed);
  sortedGroups.forEach((group) =>
    appendIssueGroup(
      `Transition ${group.fromFormationName} to ${group.toFormationName}`,
      group.issues,
    ),
  );
}

function getSuggestedTransitionDuration(issue) {
  if (!Number.isFinite(issue.minimumDurationSec)) return null;
  const roundedUp = Math.max(
    0,
    Math.ceil((issue.minimumDurationSec - 1e-9) * 10) / 10,
  );
  return issue.impossible && roundedUp === 0 ? 0.1 : roundedUp;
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

function formatDuration(seconds) {
  return Number.isFinite(seconds) ? `${formatGeometryNumber(seconds)} s` : "no finite duration";
}

function formatSprintIssue(distance) {
  const transitionName =
    `Transition ${distance.fromFormationName} to ${distance.toFormationName}`;
  if (distance.impossible) {
    return `${transitionName}: ${distance.dancerName}: ${distance.impossibleReason} (${formatGeometryNumber(distance.distanceFt)} ft, max ${formatGeometryNumber(distance.maxSpeedFtPerSec)} ft/s). Needs at least ${formatDuration(distance.minimumDurationSec)}.`;
  }
  return `${transitionName}: ${distance.dancerName} needs ${formatGeometryNumber(distance.requiredSpeedFtPerSec)} ft/s (${formatGeometryNumber(distance.distanceFt)} ft in ${formatGeometryNumber(distance.transitionDurationSec)} s, max ${formatGeometryNumber(distance.maxSpeedFtPerSec)} ft/s). Needs at least ${formatDuration(distance.minimumDurationSec)}.`;
}

function refreshGeometryIssues() {
  geometryIssues = collectGeometryIssues(stageBlockingState);
  refreshFormationIssueBadges();

  renderGeometryIssues();
  updateTransitionSpeedSummary();
}

function refreshFormationIssueBadges() {
  const issues = previewPositions === null ? geometryIssues : previewGeometryIssues;
  const warningsEnabled = stageBlockingState.settings.showGeometryWarnings;
  const badgeSignature = JSON.stringify([
    warningsEnabled,
    stageBlockingState.formations.map((_, formationIndex) =>
      warningsEnabled
        ? issues.filter(
            (issue) =>
              (issue.kind === "spacing" && issue.formationIndex === formationIndex) ||
              (issue.kind === "sprint" && issue.fromFormationIndex === formationIndex),
          ).length
        : 0,
    ),
  ]);
  if (badgeSignature !== geometryIssueBadgeSignature) {
    geometryIssueBadgeSignature = badgeSignature;
    renderFormationStrip();
  }
}

function collectGeometryIssues(state) {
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
          message: `${formation.name}: ${violation.dancerNames[0]} and ${violation.dancerNames[1]} are ${violation.distanceFt.toFixed(1)} ft apart`,
        });
      },
    );
  });

  sprintDistances(formations, dancers, stage, settings.maxSpeedFtPerSec)
    .filter((distance) => distance.flagged)
    .forEach((distance) => {
      issues.push({
        kind: "sprint",
        fromFormationIndex: distance.fromFormationIndex,
        toFormationIndex: distance.toFormationIndex,
        fromFormationName: distance.fromFormationName,
        toFormationName: distance.toFormationName,
        dancerIds: [distance.dancerId],
        distanceFt: distance.distanceFt,
        transitionDurationSec: distance.transitionDurationSec,
        requiredSpeedFtPerSec: distance.requiredSpeedFtPerSec,
        minimumDurationSec: distance.minimumDurationSec,
        impossible: distance.impossible,
        impossibleReason: distance.impossibleReason,
        maxSpeedFtPerSec: distance.maxSpeedFtPerSec,
        message: formatSprintIssue(distance),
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

function setAIStatus(message, isError = false) {
  aiChatStatus.textContent = message;
  aiChatStatus.classList.toggle("has-error", isError);
}

function validateAIEditResponse(response) {
  if (
    !isRecord(response) ||
    Object.keys(response).length !== 2 ||
    !Object.prototype.hasOwnProperty.call(response, "positions") ||
    !Object.prototype.hasOwnProperty.call(response, "explanation") ||
    !isRecord(response.positions)
  ) {
    throw new Error("The AI response must contain only positions and explanation.");
  }
  if (typeof response.explanation !== "string" || !response.explanation.trim()) {
    throw new Error("The AI response did not include an explanation.");
  }

  const formation = stageBlockingState.formations[selectedFormationIndex];
  const dancerIds = new Set(stageBlockingState.dancers.map((dancer) => dancer.id));
  const positions = {};
  Object.entries(response.positions).forEach(([dancerId, position]) => {
    if (!dancerIds.has(dancerId)) return;
    if (
      !isRecord(position) ||
      typeof position.x !== "number" ||
      !Number.isFinite(position.x) ||
      typeof position.y !== "number" ||
      !Number.isFinite(position.y)
    ) {
      throw new Error(`The AI returned an invalid position for ${dancerId}.`);
    }

    const clampedPosition = clampToStage(position, stageBlockingState.stage);
    const currentPosition = formation.positions[dancerId];
    if (
      clampedPosition.x !== currentPosition.x ||
      clampedPosition.y !== currentPosition.y
    ) {
      positions[dancerId] = clampedPosition;
    }
  });
  if (Object.keys(positions).length === 0) {
    throw new Error("The AI returned no changed positions for known dancers.");
  }

  return {
    positions,
    explanation: response.explanation.replace(/\s+/g, " ").trim(),
  };
}

function resetAIPreview() {
  previewPositions = null;
  previewFormationIndex = null;
  previewGeometryIssues = [];
  previewState = null;
  previewExplanation = "";
  aiPreviewExplanation.textContent = "";
  aiPreviewPanel.hidden = true;
  geometryIssueListSignature = null;
}

async function handleAIEditSubmit(event) {
  event.preventDefault();
  const instruction = aiEditInstruction.value.trim();
  if (!instruction || isEditingDisabled()) return;

  isAIRequestPending = true;
  setAIStatus("Requesting a formation suggestion…");
  updateFormationControls();
  updateControls();

  try {
    const response = await fetch("/api/edit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        state: stageBlockingState,
        formationIndex: selectedFormationIndex,
        instruction,
      }),
    });
    let responseData;
    try {
      responseData = await response.json();
    } catch {
      throw new Error("The backend returned an invalid response.");
    }
    if (!response.ok) {
      throw new Error(
        isRecord(responseData) && typeof responseData.error === "string"
          ? responseData.error
          : `AI request failed (HTTP ${response.status}).`,
      );
    }

    const proposal = validateAIEditResponse(responseData);
    const proposedFormationIndex = selectedFormationIndex;
    const proposedState = JSON.parse(JSON.stringify(stageBlockingState));
    Object.assign(
      proposedState.formations[proposedFormationIndex].positions,
      proposal.positions,
    );
    const proposedIssues = collectGeometryIssues(proposedState);

    previewPositions = proposal.positions;
    previewFormationIndex = proposedFormationIndex;
    previewGeometryIssues = proposedIssues;
    previewState = proposedState;
    previewExplanation = proposal.explanation;
    aiPreviewExplanation.textContent = previewExplanation;
    aiPreviewPanel.hidden = false;
    setAIStatus("Preview ready. Review the ghost dancers and geometry checks.");
    refreshFormationIssueBadges();
    geometryIssueListSignature = null;
    updateFormationControls();
    updateControls();
    renderGeometryIssues();
    renderStage();
  } catch (error) {
    resetAIPreview();
    refreshFormationIssueBadges();
    renderGeometryIssues();
    renderStage();
    setAIStatus(
      error instanceof Error ? error.message : "Could not get an AI suggestion.",
      true,
    );
  } finally {
    isAIRequestPending = false;
    updateFormationControls();
    updateControls();
    renderGeometryIssues();
  }
}

function acceptAIPreview() {
  if (previewPositions === null || previewFormationIndex === null) return;
  const formation = stageBlockingState.formations[previewFormationIndex];
  const previousPositions = {};
  const acceptedPositions = {};
  Object.entries(previewPositions).forEach(([dancerId, position]) => {
    previousPositions[dancerId] = { ...formation.positions[dancerId] };
    acceptedPositions[dancerId] = { ...position };
    formation.positions[dancerId] = { ...position };
  });
  lastAcceptedEdit = { formation, previousPositions, acceptedPositions };
  selectedFormationIndex = previewFormationIndex;
  playbackTime = formation.startSec;
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  resetAIPreview();
  setAIStatus("Accepted. You can undo this edit.");
  updateFormationControls();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function rejectAIPreview() {
  if (previewPositions === null) return;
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
  const formationIndex = stageBlockingState.formations.indexOf(lastAcceptedEdit.formation);
  if (formationIndex < 0) {
    lastAcceptedEdit = null;
    setAIStatus("The edited formation no longer exists; there is nothing to undo.", true);
    updateAIControls();
    return;
  }

  if (isPlaying) stopPlayback();
  let restoredCount = 0;
  Object.entries(lastAcceptedEdit.previousPositions).forEach(([dancerId, position]) => {
    const current = lastAcceptedEdit.formation.positions[dancerId];
    const accepted = lastAcceptedEdit.acceptedPositions[dancerId];
    if (
      current &&
      current.x === accepted.x &&
      current.y === accepted.y &&
      stageBlockingState.dancers.some((dancer) => dancer.id === dancerId)
    ) {
      lastAcceptedEdit.formation.positions[dancerId] = { ...position };
      restoredCount += 1;
    }
  });
  lastAcceptedEdit = null;
  selectedFormationIndex = formationIndex;
  playbackTime = stageBlockingState.formations[formationIndex].startSec;
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  setAIStatus(
    restoredCount > 0
      ? "Undid the last accepted AI edit."
      : "Its suggested positions have changed; nothing was undone.",
  );
  updateFormationControls();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function updateTransitionSpeedSummary() {
  const { dancers, formations, settings, stage } =
    previewState === null ? stageBlockingState : previewState;
  const from = formations[selectedFormationIndex];
  const to = formations[selectedFormationIndex + 1];
  if (!to) {
    transitionSpeedSummary.textContent = "No next formation.";
    transitionSpeedSummary.title = transitionSpeedSummary.textContent;
    return;
  }

  const distances = sprintDistances([from, to], dancers, stage, settings.maxSpeedFtPerSec);
  const longestMoveFt = Math.max(...distances.map((distance) => distance.distanceFt));
  const minimumDurationSec = Math.max(
    ...distances.map((distance) => distance.minimumDurationSec),
  );
  const impossible = distances.some((distance) => distance.impossible);
  const longestSpeedFtPerSec = distances.reduce(
    (longest, distance) =>
      distance.requiredSpeedFtPerSec === null
        ? longest
        : Math.max(longest, distance.requiredSpeedFtPerSec),
    0,
  );

  if (impossible) {
    transitionSpeedSummary.textContent =
      `No transition time; longest move ${formatGeometryNumber(longestMoveFt)} ft; min ${formatDuration(minimumDurationSec)}`;
  } else {
    transitionSpeedSummary.textContent =
      `Longest ${formatGeometryNumber(longestSpeedFtPerSec)} ft/s; min ${formatDuration(minimumDurationSec)}`;
  }
  transitionSpeedSummary.title = transitionSpeedSummary.textContent;
}

function syncGeometrySettingsInputs() {
  minSpacingInput.value = String(stageBlockingState.settings.minSpacingFt);
  maxSpeedInput.value = String(stageBlockingState.settings.maxSpeedFtPerSec);
  geometryWarningsToggle.checked = stageBlockingState.settings.showGeometryWarnings;
}

function handleGeometrySettingsChange() {
  const minSpacingFt = Number(minSpacingInput.value);
  const maxSpeedFtPerSec = Number(maxSpeedInput.value);
  if (
    !minSpacingInput.value.trim() ||
    !Number.isFinite(minSpacingFt) ||
    minSpacingFt < 0 ||
    !maxSpeedInput.value.trim() ||
    !Number.isFinite(maxSpeedFtPerSec) ||
    maxSpeedFtPerSec < 0
  ) {
    setEditorError("Geometry thresholds must be finite nonnegative numbers.");
    syncGeometrySettingsInputs();
    return;
  }

  stageBlockingState.settings.minSpacingFt = minSpacingFt;
  stageBlockingState.settings.maxSpeedFtPerSec = maxSpeedFtPerSec;
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  setEditorError("");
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
    (issue) => `${issue.formationName}: ${issue.dancerNames.join(" and ")} are ${issue.distanceFt.toFixed(1)} ft apart`,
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
  workspaceNameInput.value = stageBlockingState.workspaceName;
  workspaceTitle.hidden = true;
  workspaceNameInput.hidden = false;
  workspaceNameInput.focus();
  workspaceNameInput.select();
}

function finishWorkspaceRename(commit) {
  if (workspaceNameInput.hidden) return;
  const name = workspaceNameInput.value.trim();
  workspaceNameInput.hidden = true;
  workspaceTitle.hidden = false;

  if (commit && !name) {
    setEditorError("Performance name cannot be empty.");
    return;
  }
  if (commit) {
    stageBlockingState.workspaceName = name;
    workspaceTitle.textContent = name;
    setEditorError("");
    scheduleAutosave();
  }
}

function handleWorkspaceNameKeydown(event) {
  if (event.key === "Enter") {
    event.preventDefault();
    finishWorkspaceRename(true);
  } else if (event.key === "Escape") {
    finishWorkspaceRename(false);
  }
}

function scheduleAutosave() {
  window.clearTimeout(autosaveTimer);
  autosaveTimer = window.setTimeout(saveAutosave, 250);
}

function saveAutosave() {
  try {
    window.localStorage.setItem(
      AUTOSAVE_KEY,
      JSON.stringify({ state: stageBlockingState, selectedFormationIndex }),
    );
    workspaceStatus.textContent = "Saved on this device";
  } catch (error) {
    const message = error instanceof Error ? error.message : "Storage is unavailable.";
    workspaceStatus.textContent = `Autosave unavailable: ${message}`;
  }
}

function restoreAutosave() {
  try {
    const serialized = window.localStorage.getItem(AUTOSAVE_KEY);
    if (!serialized) return "empty";

    const saved = JSON.parse(serialized);
    if (!isRecord(saved) || !isRecord(saved.state)) {
      throw new Error("Saved show has an invalid structure.");
    }
    const loadedState = validateLoadedState(saved.state);
    Object.assign(stageBlockingState, loadedState);
    selectedFormationIndex =
      Number.isInteger(saved.selectedFormationIndex) &&
      saved.selectedFormationIndex >= 0 &&
      saved.selectedFormationIndex < stageBlockingState.formations.length
        ? saved.selectedFormationIndex
        : 0;
    selectedDancerId = null;
    playbackTime = getCurrentFormation().startSec;
    updateSequenceNumbers();
    return "restored";
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown storage error.";
    setEditorError(`Could not restore saved show: ${message}`);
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

    const activeIssues =
      previewPositions === null ? geometryIssues : previewGeometryIssues;
    const issueCount = stageBlockingState.settings.showGeometryWarnings
      ? activeIssues.filter(
          (issue) =>
            (issue.kind === "spacing" && issue.formationIndex === index) ||
            (issue.kind === "sprint" && issue.fromFormationIndex === index),
        ).length
      : 0;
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
      ? "Select a formation to edit; click its name to rename; scrub to preview."
      : "Preview only — select a formation to resume editing.";
  if (timelineHelp.textContent !== helpText) timelineHelp.textContent = helpText;
  playPauseButton.textContent = isPlaying ? "Pause" : "Play";
  playPauseButton.disabled =
    formations.length < 2 || isAIRequestPending || previewPositions !== null;
}

function updateFormationControls() {
  const editingDisabled = isEditingDisabled();
  addFormationButton.disabled = editingDisabled;
  loadJsonButton.disabled =
    isPlaying || isAIRequestPending || previewPositions !== null;
  formationHoldDuration.disabled = editingDisabled;
  formationTransitionDuration.disabled = editingDisabled;
  formationHoldDuration.value = String(getCurrentFormation().holdSec);
  formationTransitionDuration.value = String(getCurrentFormation().transitionSec);
  renderFormationStrip();
  updateTimelineControls();
  updateTransitionSpeedSummary();
  updateAIControls();
}

function selectFormation(index) {
  if (isPlaying || isAIRequestPending || !stageBlockingState.formations[index]) return;
  if (isRenamingFormation) finishFormationRename(true);
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  selectedFormationIndex = index;
  isRenamingFormation = false;
  playbackTime = getCurrentFormation().startSec;
  updateFormationControls();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function updateWorkspaceSummary() {
  const { dancers, formations, stage } = stageBlockingState;
  workspaceSummary.textContent =
    `${dancers.length} dancers · ${formations.length} formations · ${stage.widthFt} × ${stage.depthFt} ft stage`;
}

function updateControls() {
  const selectedDancer = stageBlockingState.dancers.find(
    (dancer) => dancer.id === selectedDancerId,
  );
  const editingDisabled = isEditingDisabled();
  newShowButton.disabled = isAIRequestPending;
  addDancerButton.disabled = editingDisabled || stageBlockingState.dancers.length >= 30;
  removeDancerButton.disabled =
    editingDisabled || stageBlockingState.dancers.length <= 1;
  renameDancerInput.disabled = editingDisabled || !selectedDancer;
  renameDancerInput.value = selectedDancer ? selectedDancer.name : "";
  colorPalette.querySelectorAll("button").forEach((button) => {
    button.disabled = editingDisabled || !selectedDancer;
    button.setAttribute(
      "aria-pressed",
      String(selectedDancer?.color === button.dataset.color),
    );
  });
}

function renderAIPreviewOverlay(displayPositions) {
  if (previewPositions === null || previewFormationIndex !== selectedFormationIndex) return;
  const { stageWidth, stageHeight, left, top } = stageLayout;
  const proposedPositions = { ...displayPositions, ...previewPositions };
  const warningsEnabled = stageBlockingState.settings.showGeometryWarnings;
  const selectedIssues = warningsEnabled
    ? previewGeometryIssues.filter(
        (issue) =>
          (issue.kind === "spacing" && issue.formationIndex === selectedFormationIndex) ||
          (issue.kind === "sprint" && issue.fromFormationIndex === selectedFormationIndex),
      )
    : [];
  const spacingDancerIds = new Set();
  const sprintDancerIds = new Set();

  Object.entries(previewPositions).forEach(([dancerId, position]) => {
    const oldPosition = displayPositions[dancerId];
    if (!oldPosition) return;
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

  stageBlockingState.dancers.forEach((dancer) => {
    const position = previewPositions[dancer.id];
    if (!position) return;
    const centerX = left + position.x * stageWidth;
    const centerY = top + position.y * stageHeight;
    const radius = getDancerDotRadius();
    stageContext.globalAlpha = 0.4;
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
    stageContext.font = "600 10px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
    stageContext.textAlign = "center";
    stageContext.textBaseline = "top";
    stageContext.fillText(dancer.name, centerX, centerY + radius + 2);
  });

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
    if (warningsEnabled && highlightedDancerIds.has(dancerId)) {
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
  synchronizeFormationPositions();
  const { stageWidth, stageHeight, left, top, groupTop, labelGap } = stageLayout;
  const stageWidthFt = stageBlockingState.stage.widthFt;
  const stageDepthFt = stageBlockingState.stage.depthFt;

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

  const displayPositions = getPositionsAtTime(playbackTime);
  const warningsEnabled = stageBlockingState.settings.showGeometryWarnings;
  const usePreviewMarkers =
    previewPositions !== null && previewFormationIndex === selectedFormationIndex;
  const markerIssues = warningsEnabled
    ? previewPositions === null
      ? geometryIssues
      : previewGeometryIssues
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
          (issue) => issue.kind === "sprint" && issue.fromFormationIndex === selectedFormationIndex,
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
    stageContext.beginPath();
    stageContext.arc(centerX, centerY, dotRadius, 0, Math.PI * 2);
    stageContext.fill();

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

    if (warningsEnabled && !usePreviewMarkers && highlightedDancerIds.has(dancer.id)) {
      stageContext.strokeStyle =
        highlightedIssueKind === "spacing" ? stagePalette.spacingFlag : stagePalette.sprintFlag;
      stageContext.lineWidth = 3;
      stageContext.beginPath();
      stageContext.arc(centerX, centerY, dotRadius + 7, 0, Math.PI * 2);
      stageContext.stroke();
    }

    if (dancer.id === selectedDancerId) {
      stageContext.strokeStyle = stagePalette.crosshair;
      stageContext.lineWidth = 2;
      stageContext.beginPath();
      stageContext.arc(centerX, centerY, dotRadius + 3, 0, Math.PI * 2);
      stageContext.stroke();
    }

    stageContext.fillStyle = stagePalette.label;
    stageContext.font = "600 10px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
    stageContext.textAlign = "center";
    stageContext.textBaseline = "top";
    stageContext.fillText(dancer.name, centerX, centerY + dotRadius + 2);
  });
  renderAIPreviewOverlay(displayPositions);
}

stageBlockingState.dancers.forEach((dancer, index) => {
  if (!dancerColorValues.has(dancer.color)) {
    dancer.color = dancerColorVariables[index % dancerColorVariables.length];
  }
});
const autosaveResult = restoreAutosave();
workspaceTitle.textContent = stageBlockingState.workspaceName;
updateWorkspaceSummary();
updateFormationControls();
updateControls();
syncGeometrySettingsInputs();
refreshGeometryIssues();
renderStage();
if (autosaveResult !== "invalid") saveAutosave();

function addDancer() {
  if (isEditingDisabled() || stageBlockingState.dancers.length >= 30) return;

  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  const dancer = {
    id: `d${String(nextDancerId).padStart(2, "0")}`,
    name: String(nextDancerNumber),
    color: dancerColorVariables[0],
  };
  nextDancerId += 1;
  nextDancerNumber += 1;
  stageBlockingState.dancers.push(dancer);
  synchronizeFormationPositions();
  selectedDancerId = dancer.id;
  updateWorkspaceSummary();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function removeDancer() {
  if (isEditingDisabled() || stageBlockingState.dancers.length <= 1) return;

  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  const selectedIndex = stageBlockingState.dancers.findIndex(
    (dancer) => dancer.id === selectedDancerId,
  );
  const removeIndex = selectedIndex < 0 ? stageBlockingState.dancers.length - 1 : selectedIndex;
  stageBlockingState.dancers.splice(removeIndex, 1);
  synchronizeFormationPositions();
  selectedDancerId =
    stageBlockingState.dancers[Math.min(removeIndex, stageBlockingState.dancers.length - 1)].id;
  updateWorkspaceSummary();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function addFormation() {
  if (isEditingDisabled()) return;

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
  playbackTime = formation.startSec;
  isRenamingFormation = false;
  setEditorError("");
  updateWorkspaceSummary();
  updateFormationControls();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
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
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  isRenamingFormation = false;
  stageBlockingState.formations.splice(selectedFormationIndex, 1);
  selectedFormationIndex = Math.min(
    selectedFormationIndex,
    stageBlockingState.formations.length - 1,
  );
  playbackTime = getCurrentFormation().startSec;
  setEditorError("");
  updateWorkspaceSummary();
  updateFormationControls();
  updateControls();
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
}

function handleRename() {
  if (isEditingDisabled()) return;
  const dancer = stageBlockingState.dancers.find(
    (item) => item.id === selectedDancerId,
  );
  if (!dancer) return;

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
  const transitionSec = Number(formationTransitionDuration.value);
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

  const formation = getCurrentFormation();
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
  if (isAIRequestPending) return;
  if (!window.confirm("Start a new show? This replaces the show saved on this device.")) {
    return;
  }
  applyLoadedState(validateLoadedState(JSON.parse(JSON.stringify(defaultShowState))));
}

function stopPlayback() {
  if (animationFrameId !== null) cancelAnimationFrame(animationFrameId);
  animationFrameId = null;
  isPlaying = false;
  updateFormationControls();
  updateControls();
}

function animatePlayback(timestamp) {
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
  if (isAIRequestPending || previewPositions !== null) return;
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
  if (isPlaying) stopPlayback();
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

dancerColorVariables.forEach((variableName, index) => {
  const swatch = document.createElement("button");
  swatch.type = "button";
  swatch.className = "color-swatch";
  swatch.dataset.color = variableName;
  swatch.style.backgroundColor = dancerColorValues.get(variableName);
  const colorName = variableName.replace("--color-dancer-", "");
  swatch.setAttribute("aria-label", `Dancer color ${colorName}`);
  swatch.addEventListener("click", () => {
    if (isEditingDisabled()) return;
    const dancer = stageBlockingState.dancers.find(
      (item) => item.id === selectedDancerId,
    );
    if (!dancer) return;
    dancer.color = variableName;
    updateControls();
    refreshGeometryIssues();
    renderStage();
    scheduleAutosave();
  });
  colorPalette.append(swatch);
});
updateControls();

addDancerButton.addEventListener("click", addDancer);
removeDancerButton.addEventListener("click", removeDancer);
renameDancerInput.addEventListener("change", handleRename);
addFormationButton.addEventListener("click", addFormation);
playPauseButton.addEventListener("click", togglePlayback);
timelineScrubber.addEventListener("input", handleTimelineInput);
formationHoldDuration.addEventListener("change", updateFormationTiming);
formationTransitionDuration.addEventListener("change", updateFormationTiming);
minSpacingInput.addEventListener("change", handleGeometrySettingsChange);
maxSpeedInput.addEventListener("change", handleGeometrySettingsChange);
geometryWarningsToggle.addEventListener("change", () => {
  stageBlockingState.settings.showGeometryWarnings = geometryWarningsToggle.checked;
  geometryIssueListSignature = null;
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
});
geometryShowAllToggle.addEventListener("change", () => {
  showAllGeometryIssues = geometryShowAllToggle.checked;
  renderGeometryIssues();
});
aiEditForm.addEventListener("submit", handleAIEditSubmit);
aiEditInstruction.addEventListener("input", updateAIControls);
aiAcceptButton.addEventListener("click", acceptAIPreview);
aiRejectButton.addEventListener("click", rejectAIPreview);
aiUndoButton.addEventListener("click", undoLastAcceptedAIEdit);
dancerPanel.addEventListener("toggle", renderStage);
workspaceNameArea.addEventListener("dblclick", startWorkspaceRename);
workspaceTitle.addEventListener("keydown", (event) => {
  if (event.key === "Enter") startWorkspaceRename();
});
workspaceNameInput.addEventListener("keydown", handleWorkspaceNameKeydown);
workspaceNameInput.addEventListener("blur", () => finishWorkspaceRename(true));
newShowButton.addEventListener("click", startNewShow);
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
  let workspaceName = "Plan your formations";
  if (Object.prototype.hasOwnProperty.call(data, "workspaceName")) {
    if (typeof data.workspaceName !== "string" || !data.workspaceName.trim()) {
      throw new Error("workspaceName must be a non-empty string.");
    }
    workspaceName = data.workspaceName.trim();
  }
  if (!isRecord(data.stage)) throw new Error("stage must be an object.");
  if (!isRecord(data.settings)) throw new Error("settings must be an object.");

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
  const showGeometryWarnings = Object.prototype.hasOwnProperty.call(
    data.settings,
    "showGeometryWarnings",
  )
    ? data.settings.showGeometryWarnings
    : true;
  if (typeof showGeometryWarnings !== "boolean") {
    throw new Error("settings.showGeometryWarnings must be a boolean.");
  }
  if (!Array.isArray(data.dancers) || data.dancers.length < 1 || data.dancers.length > 30) {
    throw new Error("dancers must contain between 1 and 30 entries.");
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
    if (!dancerColorVariables.includes(dancer.color)) {
      throw new Error(`dancers[${index}].color is not one of the nine palette colors.`);
    }
    return { id: dancer.id, name: dancer.name.trim(), color: dancer.color };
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
    if (!isRecord(formation.positions)) {
      throw new Error(`formations[${index}].positions must be an object.`);
    }

    const positionIds = Object.keys(formation.positions);
    if (
      positionIds.length !== dancerIds.size ||
      dancers.some((dancer) => !Object.prototype.hasOwnProperty.call(formation.positions, dancer.id))
    ) {
      throw new Error(`formations[${index}] must have exactly one position for every dancer.`);
    }

    const positions = {};
    dancers.forEach((dancer) => {
      const position = formation.positions[dancer.id];
      if (!isRecord(position)) {
        throw new Error(`formations[${index}].positions.${dancer.id} must be an object.`);
      }
      ["x", "y"].forEach((axis) => {
        if (
          typeof position[axis] !== "number" ||
          !Number.isFinite(position[axis]) ||
          position[axis] < 0 ||
          position[axis] > 1
        ) {
          throw new Error(
            `formations[${index}].positions.${dancer.id}.${axis} must be between 0 and 1.`,
          );
        }
      });
      positions[dancer.id] = { x: position.x, y: position.y };
    });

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
    workspaceName,
    stage: { widthFt, depthFt },
    settings: {
      minSpacingFt: data.settings.minSpacingFt,
      maxSpeedFtPerSec,
      showGeometryWarnings,
    },
    dancers,
    formations,
  };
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
  selectedFormationIndex = Math.max(
    0,
    Math.min(formationIndex, stageBlockingState.formations.length - 1),
  );
  selectedDancerId = null;
  highlightedDancerIds.clear();
  highlightedIssueKind = null;
  playbackTime = getCurrentFormation().startSec;
  isRenamingFormation = false;
  workspaceTitle.textContent = stageBlockingState.workspaceName;
  workspaceTitle.hidden = false;
  workspaceNameInput.hidden = true;
  updateSequenceNumbers();
  updateWorkspaceSummary();
  updateFormationControls();
  updateControls();
  syncGeometrySettingsInputs();
  refreshGeometryIssues();
  renderStage();
  setEditorError("");
  scheduleAutosave();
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
      const loadedState = validateLoadedState(JSON.parse(String(reader.result)));
      applyLoadedState(loadedState);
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
  selectedDancerId = dancer?.id ?? null;
  activePointerId = event.pointerId;
  const snappedPosition = dancer
    ? snapNormalizedPosition(getCurrentFormation().positions[dancer.id])
    : null;
  dragOffset = dancer
    ? {
        x: point.x - (stageLayout.left + snappedPosition.x * stageLayout.stageWidth),
        y: point.y - (stageLayout.top + snappedPosition.y * stageLayout.stageHeight),
      }
    : null;
  stageCanvas.setPointerCapture(event.pointerId);
  updateControls();
  renderStage();
});

stageCanvas.addEventListener("pointermove", (event) => {
  if (event.pointerId !== activePointerId || !selectedDancerId || !dragOffset) return;
  const dancer = stageBlockingState.dancers.find(
    (item) => item.id === selectedDancerId,
  );
  if (!dancer) return;

  const point = getCanvasPoint(event);
  const center = getSnappedPoint(point.x - dragOffset.x, point.y - dragOffset.y);
  const position = getCurrentFormation().positions[dancer.id];
  const clampedPosition = clampToStage(
    {
      x: (center.x - stageLayout.left) / stageLayout.stageWidth,
      y: (center.y - stageLayout.top) / stageLayout.stageHeight,
    },
    stageBlockingState.stage,
  );
  position.x = clampedPosition.x;
  position.y = clampedPosition.y;
  refreshGeometryIssues();
  renderStage();
  scheduleAutosave();
});

function finishPointer(event) {
  if (event.pointerId !== activePointerId) return;
  activePointerId = null;
  dragOffset = null;
  refreshGeometryIssues();
  scheduleAutosave();
}

stageCanvas.addEventListener("pointerup", finishPointer);
stageCanvas.addEventListener("pointercancel", finishPointer);
stageCanvas.addEventListener("lostpointercapture", finishPointer);
window.addEventListener("resize", renderStage);
