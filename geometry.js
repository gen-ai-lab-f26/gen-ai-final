function validateStage(stage) {
  if (
    !stage ||
    !Number.isFinite(stage.widthFt) ||
    stage.widthFt <= 0 ||
    !Number.isFinite(stage.depthFt) ||
    stage.depthFt <= 0
  ) {
    throw new Error("Stage widthFt and depthFt must be finite positive numbers.");
  }
}

function validateNormalizedPosition(position) {
  if (
    !position ||
    !Number.isFinite(position.x) ||
    !Number.isFinite(position.y)
  ) {
    throw new Error("Dancer positions must have finite normalized x and y values.");
  }
}

function clampToStage(position, stage) {
  validateStage(stage);
  validateNormalizedPosition(position);
  return {
    x: Math.max(0, Math.min(stage.widthFt, position.x * stage.widthFt)) / stage.widthFt,
    y: Math.max(0, Math.min(stage.depthFt, position.y * stage.depthFt)) / stage.depthFt,
  };
}

function getPosition(formation, dancer, stage) {
  const position = formation.positions[dancer.id];
  if (!position) {
    throw new Error(`${formation.name} is missing position for ${dancer.name}.`);
  }
  return clampToStage(position, stage);
}

function distanceInFeet(first, second, stage) {
  return Math.hypot(
    (first.x - second.x) * stage.widthFt,
    (first.y - second.y) * stage.depthFt,
  );
}

function validateDistanceLimit(limitFt, name) {
  if (!Number.isFinite(limitFt) || limitFt < 0) {
    throw new Error(`${name} must be a finite nonnegative number.`);
  }
}

function minSpacingViolations(formation, dancers, stage, minSpacingFt) {
  validateStage(stage);
  validateDistanceLimit(minSpacingFt, "minSpacingFt");
  if (!Array.isArray(dancers) || dancers.length < 1 || dancers.length > 30) {
    throw new Error("Geometry checks require between 1 and 30 dancers.");
  }

  const violations = [];
  for (let firstIndex = 0; firstIndex < dancers.length; firstIndex += 1) {
    const firstDancer = dancers[firstIndex];
    const firstPosition = getPosition(formation, firstDancer, stage);
    for (let secondIndex = firstIndex + 1; secondIndex < dancers.length; secondIndex += 1) {
      const secondDancer = dancers[secondIndex];
      const secondPosition = getPosition(formation, secondDancer, stage);
      const distanceFt = distanceInFeet(firstPosition, secondPosition, stage);
      if (distanceFt < minSpacingFt) {
        violations.push({
          formationName: formation.name,
          dancerIds: [firstDancer.id, secondDancer.id],
          dancerNames: [firstDancer.name, secondDancer.name],
          distanceFt,
          limitFt: minSpacingFt,
        });
      }
    }
  }
  return violations;
}

function sprintDistances(formations, dancers, stage, maxSpeedFtPerSec) {
  validateStage(stage);
  validateDistanceLimit(maxSpeedFtPerSec, "maxSpeedFtPerSec");
  if (!Array.isArray(formations) || !Array.isArray(dancers) || dancers.length < 1 || dancers.length > 30) {
    throw new Error("Geometry checks require formations and between 1 and 30 dancers.");
  }

  const distances = [];
  for (let formationIndex = 0; formationIndex < formations.length - 1; formationIndex += 1) {
    const from = formations[formationIndex];
    const to = formations[formationIndex + 1];
    const rawTransitionDurationSec = from.transitionSec;
    if (
      rawTransitionDurationSec !== undefined &&
      rawTransitionDurationSec !== null &&
      (!Number.isFinite(rawTransitionDurationSec) || rawTransitionDurationSec < 0)
    ) {
      throw new Error(`${from.name}.transitionSec must be a finite nonnegative number.`);
    }
    const transitionDurationSec = rawTransitionDurationSec ?? null;
    const hasTransitionTime = transitionDurationSec !== null && transitionDurationSec > 0;

    dancers.forEach((dancer) => {
      const fromPosition = getPosition(from, dancer, stage);
      const toPosition = getPosition(to, dancer, stage);
      const distanceFt = distanceInFeet(fromPosition, toPosition, stage);
      const requiredSpeedFtPerSec = hasTransitionTime
        ? distanceFt / transitionDurationSec
        : null;
      const minimumDurationSec =
        maxSpeedFtPerSec > 0
          ? distanceFt / maxSpeedFtPerSec
          : distanceFt === 0
            ? 0
            : Infinity;
      distances.push({
        fromFormationIndex: formationIndex,
        toFormationIndex: formationIndex + 1,
        fromFormationName: from.name,
        toFormationName: to.name,
        dancerId: dancer.id,
        dancerName: dancer.name,
        distanceFt,
        transitionDurationSec,
        requiredSpeedFtPerSec,
        minimumDurationSec,
        impossible: !hasTransitionTime,
        impossibleReason: hasTransitionTime ? null : "impossible: no transition time",
        flagged:
          !hasTransitionTime || requiredSpeedFtPerSec > maxSpeedFtPerSec,
        maxSpeedFtPerSec,
      });
    });
  }
  return distances;
}
