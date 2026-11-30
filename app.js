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
    { id: "d01", name: "Maya", color: "#6C5CE7" },
    { id: "d02", name: "Jo", color: "#0984E3" },
    { id: "d03", name: "Alex", color: "#00B894" },
    { id: "d04", name: "Avery", color: "#FDCB6E" },
    { id: "d05", name: "Casey", color: "#E17055" },
    { id: "d06", name: "Dakota", color: "#D63031" },
    { id: "d07", name: "Eli", color: "#6C5CE7" },
    { id: "d08", name: "Finley", color: "#0984E3" },
    { id: "d09", name: "Harper", color: "#00B894" },
    { id: "d10", name: "Jordan", color: "#FDCB6E" },
    { id: "d11", name: "Kai", color: "#E17055" },
    { id: "d12", name: "Lee", color: "#D63031" },
    { id: "d13", name: "Morgan", color: "#6C5CE7" },
    { id: "d14", name: "Quinn", color: "#0984E3" },
    { id: "d15", name: "Riley", color: "#00B894" },
    { id: "d16", name: "Sam", color: "#FDCB6E" },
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
