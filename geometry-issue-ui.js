(function (root) {
  "use strict";

  function groupByFormation(issues, formations) {
    const groups = formations.map((formation, formationIndex) => ({
      formationIndex,
      name: formation.name,
      issues: [],
    }));
    issues.forEach((issue) => {
      const formationIndex =
        issue.kind === "spacing"
          ? issue.formationIndex
          : issue.kind === "sprint"
            ? issue.toFormationIndex
            : issue.fromFormationIndex;
      groups[formationIndex]?.issues.push(issue);
    });
    return groups.filter((group) => group.issues.length > 0);
  }

  function spacingKey(issue, state, performanceId) {
    if (issue.kind !== "spacing") return null;
    const formation = state.formations[issue.formationIndex];
    if (!formation) return null;
    const dancerPositions = [...issue.dancerIds]
      .sort()
      .map((dancerId) => [dancerId, formation.positions[dancerId] ?? null]);
    return JSON.stringify([
      performanceId,
      issue.formationIndex,
      state.stage.widthFt,
      state.stage.depthFt,
      issue.limitFt,
      dancerPositions,
    ]);
  }

  function withoutDismissed(issues, state, performanceId, dismissedKeys) {
    return issues.filter((issue) => {
      const key = spacingKey(issue, state, performanceId);
      return key === null || !dismissedKeys.has(key);
    });
  }

  function pruneDismissed(dismissedKeys, contexts, performanceId) {
    const activeKeys = new Set();
    contexts.forEach(({ issues, state }) => {
      issues.forEach((issue) => {
        const key = spacingKey(issue, state, performanceId);
        if (key !== null) activeKeys.add(key);
      });
    });
    dismissedKeys.forEach((key) => {
      if (!activeKeys.has(key)) dismissedKeys.delete(key);
    });
  }

  root.GeometryIssueUI = {
    groupByFormation,
    pruneDismissed,
    spacingKey,
    withoutDismissed,
  };
})(typeof globalThis !== "undefined" ? globalThis : this);
