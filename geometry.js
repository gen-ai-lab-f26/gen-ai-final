const WING_WIDTH_FT = 4;
const EDIT_COLOR_IDS = [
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

function sanitizePositions(positions, dancers, stage) {
  validateStage(stage);
  if (!positions || typeof positions !== "object" || Array.isArray(positions)) {
    return {};
  }

  const minimumX = -WING_WIDTH_FT / stage.widthFt;
  const maximumX = 1 + WING_WIDTH_FT / stage.widthFt;
  const sanitized = {};
  dancers.forEach((dancer) => {
    const position = positions[dancer.id];
    if (
      !position ||
      typeof position !== "object" ||
      Array.isArray(position) ||
      !Number.isFinite(position.x) ||
      !Number.isFinite(position.y)
    ) {
      return;
    }
    sanitized[dancer.id] = {
      x: Math.max(minimumX, Math.min(maximumX, position.x)),
      y: Math.max(0, Math.min(1, position.y)),
    };
  });
  return sanitized;
}

function getPosition(formation, dancer, stage) {
  const position = formation.positions[dancer.id];
  if (!position) {
    throw new Error(`${formation.name} is missing position for ${dancer.name}.`);
  }
  validateNormalizedPosition(position);
  return { x: position.x, y: position.y };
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
      const dataError = distanceFt > Math.hypot(stage.widthFt, stage.depthFt);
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
        dataError,
        flagged:
          !dataError &&
          distanceFt > 0 &&
          (!hasTransitionTime || requiredSpeedFtPerSec > maxSpeedFtPerSec),
        maxSpeedFtPerSec,
      });
    });
  }
  return distances;
}

function assertFiniteNumber(value, name) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(`${name} must be a finite number.`);
  }
}

function copyFeetPositions(positions) {
  if (!positions || typeof positions !== "object" || Array.isArray(positions)) {
    throw new Error("Positions must be an object keyed by dancer id.");
  }
  return Object.fromEntries(
    Object.entries(positions).map(([dancerId, position]) => {
      if (!position || typeof position !== "object") {
        throw new Error(`Missing position for ${dancerId}.`);
      }
      assertFiniteNumber(position.x, `${dancerId}.x`);
      assertFiniteNumber(position.y, `${dancerId}.y`);
      return [dancerId, { x: position.x, y: position.y }];
    }),
  );
}

function getOperationDancers(positions, dancers) {
  if (!Array.isArray(dancers) || dancers.length === 0) {
    throw new Error("An operation must include at least one dancer.");
  }
  const seen = new Set();
  dancers.forEach((dancerId) => {
    if (typeof dancerId !== "string" || !Object.hasOwn(positions, dancerId)) {
      throw new Error(`Unknown dancer id: ${dancerId}.`);
    }
    if (seen.has(dancerId)) throw new Error(`Dancer ${dancerId} is repeated.`);
    seen.add(dancerId);
  });
  return dancers;
}

function interpolatePoint(fromPoint, toPoint, progress) {
  return {
    x: fromPoint.x + (toPoint.x - fromPoint.x) * progress,
    y: fromPoint.y + (toPoint.y - fromPoint.y) * progress,
  };
}

function getBounds(positions, dancers) {
  const firstPosition = positions[dancers[0]];
  return dancers.slice(1).reduce(
    (bounds, dancerId) => {
      const position = positions[dancerId];
      return {
        minX: Math.min(bounds.minX, position.x),
        maxX: Math.max(bounds.maxX, position.x),
        minY: Math.min(bounds.minY, position.y),
        maxY: Math.max(bounds.maxY, position.y),
      };
    },
    {
      minX: firstPosition.x,
      maxX: firstPosition.x,
      minY: firstPosition.y,
      maxY: firstPosition.y,
    },
  );
}

function getSafeMargin(stage, marginFt) {
  validateStage(stage);
  assertFiniteNumber(marginFt, "marginFt");
  if (marginFt < 0) throw new Error("marginFt must be nonnegative.");
  return Math.min(marginFt, stage.widthFt / 2, stage.depthFt / 2);
}

function translateGroup(positions, dancers, dxFt, dyFt, stage, marginFt = 2) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, dancers);
  validateStage(stage);
  assertFiniteNumber(dxFt, "dxFt");
  assertFiniteNumber(dyFt, "dyFt");
  const requestedMargin = getSafeMargin(stage, marginFt);
  const bounds = getBounds(result, dancers);
  const marginX = Math.min(
    requestedMargin,
    Math.max(0, (stage.widthFt - (bounds.maxX - bounds.minX)) / 2),
  );
  const marginY = Math.min(
    requestedMargin,
    Math.max(0, (stage.depthFt - (bounds.maxY - bounds.minY)) / 2),
  );
  const minDx = marginX - bounds.minX;
  const maxDx = stage.widthFt - marginX - bounds.maxX;
  const minDy = marginY - bounds.minY;
  const maxDy = stage.depthFt - marginY - bounds.maxY;
  if (minDx > maxDx || minDy > maxDy) {
    return {
      positions: result,
      adjustment: "Move blocked: the requested move would place dancers outside the stage; no positions changed.",
    };
  }
  const actualDxFt = Math.max(minDx, Math.min(maxDx, dxFt));
  const actualDyFt = Math.max(minDy, Math.min(maxDy, dyFt));
  dancers.forEach((dancerId) => {
    result[dancerId].x += actualDxFt;
    result[dancerId].y += actualDyFt;
  });
  const wasLimited =
    Math.abs(actualDxFt - dxFt) > 1e-9 ||
    Math.abs(actualDyFt - dyFt) > 1e-9 ||
    marginX < requestedMargin ||
    marginY < requestedMargin;
  if (wasLimited) {
    const requestedDistance = Math.hypot(dxFt, dyFt);
    if (Math.abs(actualDxFt) < 1e-9 && Math.abs(actualDyFt) < 1e-9) {
      return {
        positions: result,
        adjustment:
          `Move blocked: the requested ${requestedDistance.toFixed(1)} ft move would place dancers outside the stage margin; no positions changed.`,
      };
    }
    return {
      positions: result,
      adjustment:
        `Move partially blocked: the requested move would go outside the stage margin; the formation moved ${Math.hypot(actualDxFt, actualDyFt).toFixed(1)} ft and stopped at the margin.`,
    };
  }
  return { positions: result, adjustment: null };
}

function swap(positions, firstDancer, secondDancer) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, [firstDancer, secondDancer]);
  [result[firstDancer], result[secondDancer]] = [
    result[secondDancer],
    result[firstDancer],
  ];
  return result;
}

function moveDancers(positions, dancers, dxFt, dyFt, stage, marginFt = 2) {
  return translateGroup(positions, dancers, dxFt, dyFt, stage, marginFt).positions;
}

function shiftAllWithAdjustment(positions, direction, distanceFt, stage, marginFt = 2) {
  assertFiniteNumber(distanceFt, "distanceFt");
  const offsets = {
    left: [-distanceFt, 0],
    right: [distanceFt, 0],
    front: [0, distanceFt],
    back: [0, -distanceFt],
  };
  if (!Object.hasOwn(offsets, direction)) {
    throw new Error("direction must be left, right, front, or back.");
  }
  const [dxFt, dyFt] = offsets[direction];
  return translateGroup(
    positions,
    Object.keys(positions),
    dxFt,
    dyFt,
    stage,
    marginFt,
  );
}

function shiftAll(positions, direction, distanceFt, stage, marginFt = 2) {
  return shiftAllWithAdjustment(
    positions,
    direction,
    distanceFt,
    stage,
    marginFt,
  ).positions;
}

function moveGroupTo(positions, dancers, region, stage, marginFt = 2) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, dancers);
  const margin = getSafeMargin(stage, marginFt);
  const bounds = getBounds(result, dancers);
  let dxFt = 0;
  let dyFt = 0;
  if (region === "stage_left") {
    dxFt = stage.widthFt - margin - bounds.maxX;
  } else if (region === "stage_right") {
    dxFt = margin - bounds.minX;
  } else if (region === "upstage") {
    dyFt = margin - bounds.minY;
  } else if (region === "downstage") {
    dyFt = stage.depthFt - margin - bounds.maxY;
  } else if (region === "center") {
    dxFt = stage.widthFt / 2 - (bounds.minX + bounds.maxX) / 2;
    dyFt = stage.depthFt / 2 - (bounds.minY + bounds.maxY) / 2;
  } else {
    throw new Error("region must be stage_left, stage_right, upstage, downstage, or center.");
  }
  return translateGroup(result, dancers, dxFt, dyFt, stage, margin);
}

function exitDancers(positions, dancers, stage, marginFt = 2) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, dancers);
  validateStage(stage);
  const margin = getSafeMargin(stage, marginFt);
  const wings = { left: [], right: [] };
  dancers.forEach((dancerId) => {
    const x = result[dancerId].x;
    const leftDistance = Math.abs(x);
    const rightDistance = Math.abs(stage.widthFt - x);
    let side;
    if (Math.abs(leftDistance - rightDistance) <= 1e-9) {
      side = wings.left.length <= wings.right.length ? "left" : "right";
    } else {
      side = leftDistance < rightDistance ? "left" : "right";
    }
    wings[side].push(dancerId);
  });
  Object.entries(wings).forEach(([side, sideDancers]) => {
    sideDancers.sort((first, second) => result[first].y - result[second].y);
    sideDancers.forEach((dancerId, index) => {
      const progress =
        sideDancers.length === 1 ? 0.5 : index / (sideDancers.length - 1);
      result[dancerId] = {
        x:
          side === "left"
            ? -WING_WIDTH_FT / 2
            : stage.widthFt + WING_WIDTH_FT / 2,
        y: margin + (stage.depthFt - 2 * margin) * progress,
      };
    });
  });
  return result;
}

function line(positions, dancers, fromPoint, toPoint) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, dancers);
  [fromPoint, toPoint].forEach((point, index) => {
    if (!point || typeof point !== "object") throw new Error("Line points must be objects.");
    assertFiniteNumber(point.x, `line point ${index + 1} x`);
    assertFiniteNumber(point.y, `line point ${index + 1} y`);
  });
  dancers.forEach((dancerId, index) => {
    const progress = dancers.length === 1 ? 0.5 : index / (dancers.length - 1);
    result[dancerId] = interpolatePoint(fromPoint, toPoint, progress);
  });
  return result;
}

function distribute(positions, dancers, axis) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, dancers);
  if (axis !== "x" && axis !== "y") throw new Error("axis must be x or y.");
  const orderedDancers = [...dancers].sort(
    (first, second) => result[first][axis] - result[second][axis],
  );
  const firstPosition = result[orderedDancers[0]];
  const lastPosition = result[orderedDancers[orderedDancers.length - 1]];
  orderedDancers.forEach((dancerId, index) => {
    const progress =
      orderedDancers.length === 1 ? 0.5 : index / (orderedDancers.length - 1);
    result[dancerId] = interpolatePoint(firstPosition, lastPosition, progress);
  });
  return result;
}

function clusterByCoordinate(positions, dancers, axis, toleranceFt) {
  assertFiniteNumber(toleranceFt, "toleranceFt");
  if (toleranceFt < 0) throw new Error("toleranceFt must be nonnegative.");
  const orderedDancers = [...dancers].sort(
    (first, second) => positions[first][axis] - positions[second][axis],
  );
  const clusters = [];
  orderedDancers.forEach((dancerId) => {
    const coordinate = positions[dancerId][axis];
    let cluster = clusters[clusters.length - 1];
    if (!cluster || coordinate - cluster.anchor > toleranceFt) {
      cluster = { anchor: coordinate, dancers: [] };
      clusters.push(cluster);
    }
    cluster.dancers.push(dancerId);
  });
  return clusters;
}

function gapRange(values) {
  if (values.length === 0) return { min: 0, max: 0, average: 0 };
  return {
    min: Math.min(...values),
    max: Math.max(...values),
    average: values.reduce((sum, value) => sum + value, 0) / values.length,
  };
}

function rowGroups(positions, dancers, toleranceFt) {
  return clusterByCoordinate(positions, dancers, "y", toleranceFt)
    .map((cluster) => {
      const ordered = [...cluster.dancers].sort(
        (first, second) =>
          positions[first].x - positions[second].x ||
          positions[first].y - positions[second].y,
      );
      return {
        dancers: ordered,
        centerY:
          ordered.reduce((total, dancerId) => total + positions[dancerId].y, 0) /
          ordered.length,
        gaps: ordered.slice(1).map(
          (dancerId, index) =>
            positions[dancerId].x - positions[ordered[index]].x,
        ),
      };
    })
    .sort((first, second) => first.centerY - second.centerY);
}

function staggerRows(positions, dancers, offsetFt, direction, toleranceFt = 2) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, dancers);
  assertFiniteNumber(offsetFt, "offsetFt");
  if (offsetFt <= 0) throw new Error("offsetFt must be positive.");
  if (direction !== "stage_left" && direction !== "stage_right") {
    throw new Error("direction must be stage_left or stage_right.");
  }
  const directionSign = direction === "stage_left" ? 1 : -1;
  rowGroups(result, dancers, toleranceFt).forEach((row, rowIndex) => {
    if (rowIndex % 2 === 1) {
      row.dancers.forEach((dancerId) => {
        result[dancerId].x += directionSign * offsetFt;
      });
    }
  });
  return result;
}

function columnGroups(positions, dancers, toleranceFt) {
  return clusterByCoordinate(positions, dancers, "x", toleranceFt)
    .map((cluster) => {
      const ordered = [...cluster.dancers].sort(
        (first, second) =>
          positions[first].y - positions[second].y ||
          positions[first].x - positions[second].x,
      );
      return {
        dancers: ordered,
        centerX:
          ordered.reduce((total, dancerId) => total + positions[dancerId].x, 0) /
          ordered.length,
        gaps: ordered.slice(1).map(
          (dancerId, index) =>
            positions[dancerId].y - positions[ordered[index]].y,
        ),
      };
    })
    .sort((first, second) => first.centerX - second.centerX);
}

function distributeRows(positions, dancers, toleranceFt = 2) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, dancers);
  const rows = rowGroups(result, dancers, toleranceFt);
  const rowGaps = rows.slice(1).map(
    (row, index) => row.centerY - rows[index].centerY,
  );
  const rowGapRange = gapRange(rowGaps);
  const rowSpacingIsUneven =
    rowGaps.length > 1 && rowGapRange.max - rowGapRange.min > 0.1;
  const rowSpacing = rowGaps.length
    ? rowSpacingIsUneven
      ? (rows[rows.length - 1].centerY - rows[0].centerY) / rowGaps.length
      : rowGapRange.average
    : 0;

  rows.forEach((row, rowIndex) => {
    const rowDancers = row.dancers;
    const leftX = result[rowDancers[0]].x;
    const rightX = result[rowDancers[rowDancers.length - 1]].x;
    const range = gapRange(row.gaps);
    const gapsAreUneven = row.gaps.length > 1 && range.max - range.min > 0.1;
    const equalGap = rowDancers.length > 1
      ? (rightX - leftX) / (rowDancers.length - 1)
      : 0;
    const centerY = rowSpacingIsUneven
      ? rows[0].centerY + rowSpacing * rowIndex
      : row.centerY;
    rowDancers.forEach((dancerId, index) => {
      result[dancerId] = {
        x: gapsAreUneven ? leftX + equalGap * index : result[dancerId].x,
        y: centerY,
      };
    });
  });
  return result;
}

function distributeColumns(positions, dancers, toleranceFt = 2) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, dancers);
  const columns = columnGroups(result, dancers, toleranceFt);
  const columnGaps = columns.slice(1).map(
    (column, index) => column.centerX - columns[index].centerX,
  );
  const columnGapRange = gapRange(columnGaps);
  const columnSpacingIsUneven =
    columnGaps.length > 1 && columnGapRange.max - columnGapRange.min > 0.1;
  const columnSpacing = columnGaps.length
    ? columnSpacingIsUneven
      ? (columns[columns.length - 1].centerX - columns[0].centerX) /
        columnGaps.length
      : columnGapRange.average
    : 0;

  columns.forEach((column, columnIndex) => {
    const columnDancers = column.dancers;
    const upstageY = result[columnDancers[0]].y;
    const downstageY = result[columnDancers[columnDancers.length - 1]].y;
    const range = gapRange(column.gaps);
    const gapsAreUneven =
      column.gaps.length > 1 && range.max - range.min > 0.1;
    const equalGap = columnDancers.length > 1
      ? (downstageY - upstageY) / (columnDancers.length - 1)
      : 0;
    const centerX = columnSpacingIsUneven
      ? columns[0].centerX + columnSpacing * columnIndex
      : column.centerX;
    columnDancers.forEach((dancerId, index) => {
      result[dancerId] = {
        x: centerX,
        y: gapsAreUneven
          ? upstageY + equalGap * index
          : result[dancerId].y,
      };
    });
  });
  return result;
}

function spacingReport(positions, dancers, orientation, toleranceFt = 2) {
  const isRows = orientation === "rows";
  const reportToleranceFt = Math.min(toleranceFt, 0.5);
  const groups = isRows
    ? rowGroups(positions, dancers, reportToleranceFt)
    : columnGroups(positions, dancers, reportToleranceFt);
  const withinGaps = groups.flatMap((group) => group.gaps);
  const centers = groups.map((group) =>
    isRows ? group.centerY : group.centerX,
  );
  const betweenGaps = centers.slice(1).map(
    (center, index) => center - centers[index],
  );
  const withinLabel = isRows ? "Spacing within rows" : "Spacing within columns";
  const betweenLabel = isRows ? "Between-row spacing" : "Between-column spacing";
  const formatRange = (range) =>
    range.length === 0
      ? "not measurable"
      : Math.max(...range) - Math.min(...range) <= 0.1
      ? `${(range.reduce((sum, value) => sum + value, 0) / range.length).toFixed(1)} ft`
      : `${Math.min(...range).toFixed(1)} to ${Math.max(...range).toFixed(1)} ft`;
  return `${withinLabel} ${formatRange(withinGaps)}; ${betweenLabel} ${formatRange(betweenGaps)}.`;
}

function typicalAxisSpacing(positions, dancers, axis, toleranceFt) {
  const groups =
    axis === "x"
      ? rowGroups(positions, dancers, toleranceFt)
      : columnGroups(positions, dancers, toleranceFt);
  const adjacentGaps = groups
    .flatMap((group) => group.gaps)
    .filter((gap) => gap > 0);
  if (adjacentGaps.length > 0) return median(adjacentGaps);
  const nearestDistances = dancers
    .map((dancerId) => {
      let nearest = Infinity;
      dancers.forEach((otherId) => {
        if (otherId === dancerId) return;
        nearest = Math.min(
          nearest,
          Math.hypot(
            positions[dancerId].x - positions[otherId].x,
            positions[dancerId].y - positions[otherId].y,
          ),
        );
      });
      return nearest;
    })
    .filter(Number.isFinite);
  return nearestDistances.length > 0 ? median(nearestDistances) : 0;
}

function samplePolyline(points, count, closed = false) {
  const path = closed ? [...points, points[0]] : points;
  const segments = [];
  let totalLength = 0;
  for (let index = 0; index < path.length - 1; index += 1) {
    const length = Math.hypot(
      path[index + 1].x - path[index].x,
      path[index + 1].y - path[index].y,
    );
    segments.push({ from: path[index], to: path[index + 1], length });
    totalLength += length;
  }
  if (totalLength === 0) return Array.from({ length: count }, () => ({ ...path[0] }));
  return Array.from({ length: count }, (_, index) => {
    const targetDistance = closed
      ? (totalLength * index) / count
      : count === 1
        ? totalLength / 2
        : (totalLength * index) / (count - 1);
    let remaining = targetDistance;
    for (const segment of segments) {
      if (remaining <= segment.length) {
        return interpolatePoint(
          segment.from,
          segment.to,
          segment.length === 0 ? 0 : remaining / segment.length,
        );
      }
      remaining -= segment.length;
    }
    return { ...path[path.length - 1] };
  });
}

function createShapeSlots(name, count, center, sizeFt) {
  const half = sizeFt / 2;
  if (name === "x") {
    if (count === 1) return [{ ...center }];
    const firstCount = Math.ceil(count / 2);
    const secondCount = count - firstCount;
    const firstStroke = samplePolyline(
      [
        { x: center.x - half, y: center.y - half },
        { x: center.x + half, y: center.y + half },
      ],
      firstCount,
    );
    const secondStroke = samplePolyline(
      [
        { x: center.x - half, y: center.y + half },
        { x: center.x + half, y: center.y - half },
      ],
      secondCount,
    );
    return [...firstStroke, ...secondStroke];
  }
  if (name === "v") {
    const leftCount = Math.ceil(count / 2);
    const rightCount = count - leftCount;
    const leftStroke = samplePolyline(
      [
        { ...center },
        { x: center.x - half, y: center.y + half },
      ],
      leftCount,
    );
    const rightStroke =
      rightCount > 0
        ? samplePolyline(
            [
              { ...center },
              { x: center.x + half, y: center.y + half },
            ],
            rightCount,
          )
        : [];
    return [...leftStroke, ...rightStroke];
  }
  if (name === "circle") {
    const circle = Array.from({ length: 128 }, (_, index) => {
      const angle = (2 * Math.PI * index) / 128;
      return {
        x: center.x + half * Math.cos(angle),
        y: center.y + half * Math.sin(angle),
      };
    });
    return samplePolyline(circle, count, true);
  }
  if (name === "diamond") {
    return samplePolyline(
      [
        { x: center.x, y: center.y - half },
        { x: center.x + half, y: center.y },
        { x: center.x, y: center.y + half },
        { x: center.x - half, y: center.y },
      ],
      count,
      true,
    );
  }
  if (name === "line") {
    return samplePolyline(
      [
        { x: center.x - half, y: center.y },
        { x: center.x + half, y: center.y },
      ],
      count,
    );
  }
  if (name === "grid") {
    const columns = Math.ceil(Math.sqrt(count));
    const rows = Math.ceil(count / columns);
    const slots = [];
    for (let row = 0; row < rows; row += 1) {
      const rowCount = Math.min(columns, count - slots.length);
      const y =
        rows === 1
          ? center.y
          : center.y - half + (sizeFt * row) / (rows - 1);
      slots.push(
        ...samplePolyline(
          [
            { x: center.x - half, y },
            { x: center.x + half, y },
          ],
          rowCount,
        ),
      );
    }
    return slots;
  }
  throw new Error("shape name must be x, v, circle, diamond, line, or grid.");
}

function assignShapeSlots(positions, dancers, slots) {
  const pairs = [];
  dancers.forEach((dancerId) => {
    slots.forEach((slot, slotIndex) => {
      const position = positions[dancerId];
      pairs.push({
        dancerId,
        slotIndex,
        distance: Math.hypot(slot.x - position.x, slot.y - position.y),
      });
    });
  });
  pairs.sort((first, second) => first.distance - second.distance);
  const assignedDancers = new Set();
  const assignedSlots = new Set();
  const result = {};
  pairs.forEach(({ dancerId, slotIndex }) => {
    if (assignedDancers.has(dancerId) || assignedSlots.has(slotIndex)) return;
    result[dancerId] = { ...slots[slotIndex] };
    assignedDancers.add(dancerId);
    assignedSlots.add(slotIndex);
  });
  return result;
}

function hasMinimumSpacing(positions, dancers, minSpacingFt) {
  for (let first = 0; first < dancers.length; first += 1) {
    for (let second = first + 1; second < dancers.length; second += 1) {
      const firstPosition = positions[dancers[first]];
      const secondPosition = positions[dancers[second]];
      if (
        Math.hypot(
          firstPosition.x - secondPosition.x,
          firstPosition.y - secondPosition.y,
        ) < minSpacingFt - 1e-9
      ) {
        return false;
      }
    }
  }
  return true;
}

function shapeWithAdjustment(
  positions,
  dancers,
  name,
  center,
  sizeFt,
  stage,
  minSpacingFt = 3,
  marginFt = 2,
) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, dancers);
  validateStage(stage);
  validateDistanceLimit(minSpacingFt, "minSpacingFt");
  const margin = getSafeMargin(stage, marginFt);
  const allowedSize = Math.min(
    stage.widthFt - 2 * margin,
    stage.depthFt - 2 * margin,
    stage.widthFt * 0.6,
    stage.depthFt * 0.6,
  );
  if (allowedSize <= 0) throw new Error("The stage is too small for a shape inside its margin.");

  const bounds = getBounds(result, dancers);
  const defaultCenter = dancers.reduce(
    (total, dancerId) => ({
      x: total.x + result[dancerId].x / dancers.length,
      y: total.y + result[dancerId].y / dancers.length,
    }),
    { x: 0, y: 0 },
  );
  const targetCenter = center === undefined ? defaultCenter : center;
  if (!targetCenter || typeof targetCenter !== "object") {
    throw new Error("center must be a point.");
  }
  assertFiniteNumber(targetCenter.x, "center.x");
  assertFiniteNumber(targetCenter.y, "center.y");
  const defaultSize = Math.max(
    bounds.maxX - bounds.minX,
    bounds.maxY - bounds.minY,
    minSpacingFt * 2,
    1,
  );
  const requestedSize = sizeFt === undefined ? defaultSize : sizeFt;
  assertFiniteNumber(requestedSize, "sizeFt");
  if (requestedSize <= 0) throw new Error("sizeFt must be positive.");
  let currentSize = Math.min(requestedSize, allowedSize);
  let adjusted = currentSize !== requestedSize;
  const adjustments = [];
  if (adjusted) {
    adjustments.push(
      `Shape size limited to ${currentSize.toFixed(1)} ft by the stage margin.`,
    );
  }
  let currentCenter;
  const placeCenter = (candidateSize) => {
    const half = candidateSize / 2;
    return {
      x: Math.max(
        margin + half,
        Math.min(stage.widthFt - margin - half, targetCenter.x),
      ),
      y: Math.max(
        margin + half,
        Math.min(stage.depthFt - margin - half, targetCenter.y),
      ),
    };
  };
  currentCenter = placeCenter(currentSize);
  if (
    Math.abs(currentCenter.x - targetCenter.x) > 1e-9 ||
    Math.abs(currentCenter.y - targetCenter.y) > 1e-9
  ) {
    adjusted = true;
    adjustments.push("Shape center moved to stay inside the stage margin.");
  }
  const initialSize = currentSize;
  let shapedPositions = assignShapeSlots(
    result,
    dancers,
    createShapeSlots(name, dancers.length, currentCenter, currentSize),
  );
  const spacingStep = Math.max(0.5, allowedSize / 30);
  while (
    !hasMinimumSpacing(shapedPositions, dancers, minSpacingFt) &&
    currentSize < allowedSize - 1e-9
  ) {
    currentSize = Math.min(allowedSize, currentSize + spacingStep);
    currentCenter = placeCenter(currentSize);
    shapedPositions = assignShapeSlots(
      result,
      dancers,
      createShapeSlots(name, dancers.length, currentCenter, currentSize),
    );
  }
  if (currentSize > initialSize + 1e-9) {
    adjusted = true;
    adjustments.push(
      `Shape scaled to ${currentSize.toFixed(1)} ft to meet minimum spacing.`,
    );
  }
  if (!hasMinimumSpacing(shapedPositions, dancers, minSpacingFt)) {
    adjusted = true;
    adjustments.push("Warning: minimum spacing could not be met within the stage margin.");
  }
  dancers.forEach((dancerId) => {
    result[dancerId] = shapedPositions[dancerId];
  });
  return { positions: result, adjustments, adjusted };
}

function shape(
  positions,
  dancers,
  name,
  center,
  sizeFt,
  stage,
  minSpacingFt = 3,
  marginFt = 2,
) {
  return shapeWithAdjustment(
    positions,
    dancers,
    name,
    center,
    sizeFt,
    stage,
    minSpacingFt,
    marginFt,
  ).positions;
}

function median(values) {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((first, second) => first - second);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 0
    ? (sorted[middle - 1] + sorted[middle]) / 2
    : sorted[middle];
}

function clusterCount(positions, dancers, axis, toleranceFt) {
  const coordinates = dancers
    .map((dancerId) => positions[dancerId][axis])
    .sort((first, second) => first - second);
  let count = 0;
  let anchor;
  coordinates.forEach((coordinate) => {
    if (anchor === undefined || coordinate - anchor > toleranceFt) {
      count += 1;
      anchor = coordinate;
    }
  });
  return count;
}

function createLayoutContext(positions, dancers, stage, settings = {}) {
  validateStage(stage);
  getOperationDancers(positions, dancers);
  const bounds = getBounds(positions, dancers);
  const centroid = dancers.reduce(
    (total, dancerId) => ({
      xFt: total.xFt + positions[dancerId].x / dancers.length,
      yFt: total.yFt + positions[dancerId].y / dancers.length,
    }),
    { xFt: 0, yFt: 0 },
  );
  const nearestDistances = dancers.map((dancerId) => {
    let nearest = Infinity;
    dancers.forEach((otherId) => {
      if (otherId === dancerId) return;
      nearest = Math.min(
        nearest,
        Math.hypot(
          positions[dancerId].x - positions[otherId].x,
          positions[dancerId].y - positions[otherId].y,
        ),
      );
    });
    return Number.isFinite(nearest) ? nearest : 0;
  });
  const marginFt = getSafeMargin(stage, settings.marginFt ?? 2);
  const toleranceFt = settings.layoutToleranceFt ?? 2;
  assertFiniteNumber(toleranceFt, "layoutToleranceFt");
  if (toleranceFt < 0) throw new Error("layoutToleranceFt must be nonnegative.");
  return {
    centroid,
    boundingBox: {
      minXFt: bounds.minX,
      maxXFt: bounds.maxX,
      minYFt: bounds.minY,
      maxYFt: bounds.maxY,
      widthFt: bounds.maxX - bounds.minX,
      heightFt: bounds.maxY - bounds.minY,
    },
    medianNearestNeighborFt: median(nearestDistances),
    rowCount: clusterCount(positions, dancers, "y", toleranceFt),
    columnCount: clusterCount(positions, dancers, "x", toleranceFt),
    allowedArea: {
      minXFt: marginFt,
      maxXFt: stage.widthFt - marginFt,
      minYFt: marginFt,
      maxYFt: stage.depthFt - marginFt,
      widthFt: stage.widthFt - 2 * marginFt,
      heightFt: stage.depthFt - 2 * marginFt,
    },
  };
}

function layoutContext(formation, dancerIds, stage, settings = {}) {
  validateStage(stage);
  if (!formation || typeof formation !== "object" || !formation.positions) {
    throw new Error("formation must contain normalized positions.");
  }
  const positionsFt = {};
  dancerIds.forEach((dancerId) => {
    const position = formation.positions[dancerId];
    validateNormalizedPosition(position);
    positionsFt[dancerId] = {
      x: position.x * stage.widthFt,
      y: position.y * stage.depthFt,
    };
  });
  return createLayoutContext(positionsFt, dancerIds, stage, settings);
}

function getArrayBounds(points) {
  if (points.length === 0) throw new Error("A layout must contain at least one slot.");
  return points.reduce(
    (bounds, point) => ({
      minX: Math.min(bounds.minX, point.x),
      maxX: Math.max(bounds.maxX, point.x),
      minY: Math.min(bounds.minY, point.y),
      maxY: Math.max(bounds.maxY, point.y),
    }),
    {
      minX: points[0].x,
      maxX: points[0].x,
      minY: points[0].y,
      maxY: points[0].y,
    },
  );
}

function addLayoutPath(pattern, points, count, closed = false, checkUniformity = true) {
  const firstIndex = pattern.slots.length;
  pattern.slots.push(...samplePolyline(points, count, closed));
  pattern.spacingGroups.push({
    indices: Array.from({ length: count }, (_, index) => firstIndex + index),
    points,
    closed,
    checkUniformity,
  });
  return Array.from({ length: count }, (_, index) => firstIndex + index);
}

function buildLayoutPattern(kind, count, parameters) {
  const pattern = {
    slots: [],
    spacingGroups: [],
    frontSlotIndexes: null,
    backSlotIndexes: null,
    leaderSlotIndexes: null,
  };
  const center = { x: 0, y: 0 };
  const addCenteredLine = (rowY, rowCount) =>
    addLayoutPath(
      pattern,
      [
        { x: -((rowCount - 1) / 2), y: rowY },
        { x: (rowCount - 1) / 2, y: rowY },
      ],
      rowCount,
    );

  if (kind === "grid") {
    const { rows, cols } = parameters;
    if (rows * cols !== count) {
      throw new Error("A grid layout must have exactly rows × cols dancers.");
    }
    const rowIndices = [];
    for (let row = 0; row < rows; row += 1) {
      rowIndices.push(
        addCenteredLine(row - (rows - 1) / 2, cols),
      );
    }
    pattern.backSlotIndexes = rowIndices[0];
    pattern.frontSlotIndexes = rowIndices[rows - 1];
    if (rows > 1) {
      for (let column = 0; column < cols; column += 1) {
        pattern.spacingGroups.push({
          indices: rowIndices.map((indices) => indices[column]),
          points: [
            pattern.slots[rowIndices[0][column]],
            pattern.slots[rowIndices[rows - 1][column]],
          ],
          closed: false,
        });
      }
    }
  } else if (kind === "rows" || kind === "windows") {
    const perRow = parameters.perRow;
    const rowCount =
      parameters.rows ?? Math.ceil(count / (perRow ?? Math.ceil(Math.sqrt(count))));
    if (!Number.isInteger(rowCount) || rowCount < 1 || rowCount > count) {
      throw new Error("The requested row count must fit the selected dancers.");
    }
    if (kind === "windows" && rowCount < 2) {
      throw new Error("A windows layout needs at least two rows.");
    }
    const rowSizes = [];
    let remaining = count;
    for (let row = 0; row < rowCount; row += 1) {
      const rowsLeft = rowCount - row;
      const rowSize = Math.ceil(remaining / rowsLeft);
      if (perRow !== undefined && rowSize > perRow) {
        throw new Error("rows/perRow would leave too many dancers in a line.");
      }
      rowSizes.push(rowSize);
      remaining -= rowSize;
    }
    if (remaining !== 0) throw new Error("The requested row count cannot fit the dancers.");
    const windowRowOffsets = kind === "windows"
      ? rowSizes.map((rowSize, row) => {
          const baseStart = -((rowSize - 1) / 2);
          const basePhase = ((baseStart % 1) + 1) % 1;
          let offset = (row % 2 === 1 ? 0.5 : 0) - basePhase;
          if (offset > 0.5) offset -= 1;
          if (offset < -0.5) offset += 1;
          return offset;
        })
      : rowSizes.map(() => 0);
    const meanWindowOffset = rowSizes.reduce(
      (total, rowSize, row) => total + rowSize * windowRowOffsets[row],
      0,
    ) / count;
    const rowIndices = rowSizes.map((rowSize, row) =>
      addLayoutPath(
        pattern,
        [
          {
            x: -((rowSize - 1) / 2)
              + windowRowOffsets[row] - meanWindowOffset,
            y: row - (rowCount - 1) / 2,
          },
          {
            x: ((rowSize - 1) / 2)
              + windowRowOffsets[row] - meanWindowOffset,
            y: row - (rowCount - 1) / 2,
          },
        ],
        rowSize,
      ),
    );
    pattern.backSlotIndexes = rowIndices[0];
    pattern.frontSlotIndexes = rowIndices[rowCount - 1];
    pattern.leaderSlotIndexes = rowIndices.map(
      (indices) => indices[Math.floor((indices.length - 1) / 2)],
    );
    if (
      kind === "rows" &&
      rowSizes.every((rowSize) => rowSize === rowSizes[0]) &&
      rowCount > 1
    ) {
      for (let column = 0; column < rowSizes[0]; column += 1) {
        pattern.spacingGroups.push({
          indices: rowIndices.map((indices) => indices[column]),
          points: [
            pattern.slots[rowIndices[0][column]],
            pattern.slots[rowIndices[rowCount - 1][column]],
          ],
          closed: false,
        });
      }
    }
  } else if (kind === "triangle_rows") {
    const apex = parameters.apex ?? "downstage";
    if (apex !== "downstage" && apex !== "upstage") {
      throw new Error("Triangle apex must be downstage or upstage.");
    }
    const rowCount =
      count === 1
        ? 1
        : Math.max(2, Math.floor((Math.sqrt(8 * count + 1) - 1) / 2));
    const rowSizes = Array.from({ length: rowCount }, (_, row) => row + 1);
    rowSizes[rowCount - 1] = count - (rowCount * (rowCount - 1)) / 2;
    const rowIndices = rowSizes.map((rowSize, row) =>
      addCenteredLine(
        apex === "downstage"
          ? (rowCount - 1) / 2 - row
          : row - (rowCount - 1) / 2,
        rowSize,
      ),
    );
    pattern.frontSlotIndexes =
      apex === "downstage" ? rowIndices[0] : rowIndices[rowCount - 1];
    pattern.backSlotIndexes =
      apex === "downstage" ? rowIndices[rowCount - 1] : rowIndices[0];
    pattern.leaderSlotIndexes = [rowIndices[0][0]];
  } else if (kind === "columns") {
    const columnCount = parameters.cols;
    if (
      !Number.isInteger(columnCount) ||
      columnCount < 1 ||
      columnCount > count
    ) {
      throw new Error("A columns layout needs a positive column count no larger than the dancer count.");
    }
    const columnSizes = [];
    let remaining = count;
    for (let column = 0; column < columnCount; column += 1) {
      const columnsLeft = columnCount - column;
      const columnSize = Math.ceil(remaining / columnsLeft);
      columnSizes.push(columnSize);
      remaining -= columnSize;
    }
    const columnIndices = columnSizes.map((columnSize, column) =>
      addLayoutPath(
        pattern,
        [
          { x: column - (columnCount - 1) / 2, y: -((columnSize - 1) / 2) },
          { x: column - (columnCount - 1) / 2, y: (columnSize - 1) / 2 },
        ],
        columnSize,
      ),
    );
    pattern.backSlotIndexes = columnIndices.map((indices) => indices[0]);
    pattern.frontSlotIndexes = columnIndices.map(
      (indices) => indices[indices.length - 1],
    );
    pattern.leaderSlotIndexes = columnIndices.map(
      (indices) => indices[indices.length - 1],
    );
    if (columnSizes.every((columnSize) => columnSize === columnSizes[0]) && columnCount > 1) {
      for (let row = 0; row < columnSizes[0]; row += 1) {
        pattern.spacingGroups.push({
          indices: columnIndices.map((indices) => indices[row]),
          points: [
            pattern.slots[columnIndices[0][row]],
            pattern.slots[columnIndices[columnCount - 1][row]],
          ],
          closed: false,
        });
      }
    }
  } else if (kind === "diagonal_lines") {
    const lineCount = parameters.lines ?? 1;
    if (
      !Number.isInteger(lineCount) ||
      lineCount < 1 ||
      lineCount * 2 > count
    ) {
      throw new Error("Diagonal lines need between one and half the selected dancer count.");
    }
    const direction = parameters.direction ?? "downstage_right";
    if (!["downstage_right", "downstage_left"].includes(direction)) {
      throw new Error("Diagonal direction must be downstage_right or downstage_left.");
    }
    const sign = direction === "downstage_right" ? 1 : -1;
    const rootTwo = Math.sqrt(2);
    const tangent = { x: sign / rootTwo, y: 1 / rootTwo };
    const normal = { x: -tangent.y, y: tangent.x };
    const lineSizes = [];
    let remaining = count;
    for (let line = 0; line < lineCount; line += 1) {
      const linesLeft = lineCount - line;
      const lineSize = Math.ceil(remaining / linesLeft);
      lineSizes.push(lineSize);
      remaining -= lineSize;
    }
    const meanOffset = lineSizes.reduce(
      (total, lineSize, line) =>
        total + lineSize * (line - (lineCount - 1) / 2),
      0,
    ) / count;
    lineSizes.forEach((lineSize, line) => {
      const offset = line - (lineCount - 1) / 2 - meanOffset;
      const centerPoint = {
        x: normal.x * offset,
        y: normal.y * offset,
      };
      addLayoutPath(
        pattern,
        [
          {
            x: centerPoint.x - tangent.x * (lineSize - 1) / 2,
            y: centerPoint.y - tangent.y * (lineSize - 1) / 2,
          },
          {
            x: centerPoint.x + tangent.x * (lineSize - 1) / 2,
            y: centerPoint.y + tangent.y * (lineSize - 1) / 2,
          },
        ],
        lineSize,
      );
    });
  } else if (kind === "line") {
    addCenteredLine(0, count);
  } else if (kind === "circle") {
    const radius = count < 2 ? 0 : 1 / (2 * Math.sin(Math.PI / count));
    const points = Array.from({ length: 128 }, (_, index) => {
      const angle = (2 * Math.PI * index) / 128;
      return {
        x: center.x + radius * Math.cos(angle),
        y: center.y + radius * Math.sin(angle),
      };
    });
    addLayoutPath(pattern, points, count, true);
  } else if (kind === "triangle") {
    if (count < 3) {
      throw new Error("A triangle formation needs at least three dancers.");
    }
    const side = count / 3;
    const height = (Math.sqrt(3) * side) / 2;
    const indexes = addLayoutPath(
      pattern,
      [
        { x: -side / 2, y: -height / 3 },
        { x: side / 2, y: -height / 3 },
        { x: 0, y: (2 * height) / 3 },
      ],
      count,
      true,
    );
    const topY = Math.max(...indexes.map((index) => pattern.slots[index].y));
    const bottomY = Math.min(...indexes.map((index) => pattern.slots[index].y));
    pattern.frontSlotIndexes = indexes.filter(
      (index) => Math.abs(pattern.slots[index].y - topY) <= 1e-9,
    );
    pattern.backSlotIndexes = indexes.filter(
      (index) => Math.abs(pattern.slots[index].y - bottomY) <= 1e-9,
    );
  } else if (kind === "arc") {
    const radius =
      count < 2 ? 0 : 1 / (2 * Math.sin(Math.PI / (2 * (count - 1))));
    const points = Array.from({ length: 129 }, (_, index) => {
      const angle = Math.PI - (Math.PI * index) / 128;
      return {
        x: center.x + radius * Math.cos(angle),
        y: center.y - radius * Math.sin(angle),
      };
    });
    addLayoutPath(pattern, points, count);
  } else if (kind === "wedge" || kind === "v") {
    const tipIndex = pattern.slots.length;
    pattern.slots.push(center);
    const leftCount = Math.floor((count - 1) / 2);
    const rightCount = count - 1 - leftCount;
    const leftIndices = [tipIndex];
    const rightIndices = [tipIndex];
    for (let distance = 1; distance <= leftCount; distance += 1) {
      leftIndices.push(pattern.slots.length);
      pattern.slots.push({
        x: -distance / Math.SQRT2,
        y: -distance / Math.SQRT2,
      });
    }
    for (let distance = 1; distance <= rightCount; distance += 1) {
      rightIndices.push(pattern.slots.length);
      pattern.slots.push({
        x: distance / Math.SQRT2,
        y: -distance / Math.SQRT2,
      });
    }
    pattern.spacingGroups.push(
      { indices: leftIndices, closed: false },
      { indices: rightIndices, closed: false },
    );
  } else if (kind === "diamond") {
    const half = count / (4 * Math.SQRT2);
    addLayoutPath(
      pattern,
      [
        { x: 0, y: -half },
        { x: half, y: 0 },
        { x: 0, y: half },
        { x: -half, y: 0 },
      ],
      count,
      true,
      false,
    );
  } else if (kind === "x") {
    if (count === 1) {
      addLayoutPath(pattern, [center, center], 1);
      return pattern;
    }
    const firstCount = Math.ceil(count / 2);
    const secondCount = count - firstCount;
    const addArm = (armCount, signX, signY) => {
      if (armCount === 0) return;
      const firstRadius = 1 / Math.SQRT2;
      const lastRadius = firstRadius + armCount - 1;
      addLayoutPath(pattern, [
        {
          x: (signX * firstRadius) / Math.SQRT2,
          y: (signY * firstRadius) / Math.SQRT2,
        },
        {
          x: (signX * lastRadius) / Math.SQRT2,
          y: (signY * lastRadius) / Math.SQRT2,
        },
      ], armCount);
    };
    addArm(Math.floor(firstCount / 2), -1, -1);
    addArm(firstCount - Math.floor(firstCount / 2), 1, 1);
    addArm(Math.floor(secondCount / 2), -1, 1);
    addArm(secondCount - Math.floor(secondCount / 2), 1, -1);
  } else {
    throw new Error("kind must be grid, rows, circle, arc, wedge, diamond, x, or line.");
  }
  return pattern;
}

function scaleLayoutPattern(pattern, spacingFt) {
  return {
    slots: pattern.slots.map((point) => ({
      x: point.x * spacingFt,
      y: point.y * spacingFt,
    })),
    spacingGroups: pattern.spacingGroups.map((group) => ({
      ...group,
      points: group.points.map((point) => ({
        x: point.x * spacingFt,
        y: point.y * spacingFt,
      })),
    })),
  };
}

function footprintMeasure(bounds, minSpacingFt) {
  const widthFt = bounds.widthFt ?? bounds.maxX - bounds.minX;
  const heightFt = bounds.heightFt ?? bounds.maxY - bounds.minY;
  return Math.max(
    widthFt * heightFt,
    widthFt * minSpacingFt,
    heightFt * minSpacingFt,
    minSpacingFt * minSpacingFt,
  );
}

function respacingLayoutSlots(slots, spacingGroups) {
  const result = slots.map((slot) => ({ ...slot }));
  spacingGroups.forEach((group) => {
    if (group.indices.length < 2) return;
    const points = group.closed
      ? group.points
      : [result[group.indices[0]], result[group.indices[group.indices.length - 1]]];
    const respaced = samplePolyline(points, group.indices.length, group.closed);
    group.indices.forEach((slotIndex, index) => {
      result[slotIndex] = respaced[index];
    });
  });
  return result;
}

function assignmentCost(positions, dancers, slots, assignment) {
  return dancers.reduce(
    (total, dancerId, index) =>
      total +
      Math.hypot(
        positions[dancerId].x - slots[assignment[index]].x,
        positions[dancerId].y - slots[assignment[index]].y,
      ),
    0,
  );
}

function minimumTravelAssignment(positions, dancers, slots) {
  const count = dancers.length;
  const dancerOrder = [...dancers]
    .sort(
      (first, second) =>
        positions[first].y - positions[second].y ||
        positions[first].x - positions[second].x,
    )
    .map((dancerId, index) => [dancerId, index]);
  const dancerRanks = new Map(dancerOrder);
  const slotRanks = Array(count);
  [...slots.keys()]
    .sort(
      (first, second) =>
        slots[first].y - slots[second].y || slots[first].x - slots[second].x,
    )
    .forEach((slotIndex, rank) => {
      slotRanks[slotIndex] = rank;
    });
  const costs = dancers.map((dancerId) =>
    slots.map((slot, slotIndex) =>
      Math.hypot(
        positions[dancerId].x - slot.x,
        positions[dancerId].y - slot.y,
      ) +
      Math.abs(dancerRanks.get(dancerId) - slotRanks[slotIndex]) * 1e-12,
    ),
  );
  const rowPotential = Array(count + 1).fill(0);
  const columnPotential = Array(count + 1).fill(0);
  const matchedRow = Array(count + 1).fill(0);
  const previousColumn = Array(count + 1).fill(0);
  for (let row = 1; row <= count; row += 1) {
    matchedRow[0] = row;
    let currentColumn = 0;
    const minimumCost = Array(count + 1).fill(Infinity);
    const usedColumns = Array(count + 1).fill(false);
    do {
      usedColumns[currentColumn] = true;
      const currentRow = matchedRow[currentColumn];
      let delta = Infinity;
      let nextColumn = 0;
      for (let column = 1; column <= count; column += 1) {
        if (usedColumns[column]) continue;
        const reducedCost =
          costs[currentRow - 1][column - 1] -
          rowPotential[currentRow] -
          columnPotential[column];
        if (reducedCost < minimumCost[column]) {
          minimumCost[column] = reducedCost;
          previousColumn[column] = currentColumn;
        }
        if (minimumCost[column] < delta) {
          delta = minimumCost[column];
          nextColumn = column;
        }
      }
      for (let column = 0; column <= count; column += 1) {
        if (usedColumns[column]) {
          rowPotential[matchedRow[column]] += delta;
          columnPotential[column] -= delta;
        } else {
          minimumCost[column] -= delta;
        }
      }
      currentColumn = nextColumn;
    } while (matchedRow[currentColumn] !== 0);
    do {
      const nextColumn = previousColumn[currentColumn];
      matchedRow[currentColumn] = matchedRow[nextColumn];
      currentColumn = nextColumn;
    } while (currentColumn !== 0);
  }
  const assignment = Array(count);
  for (let column = 1; column <= count; column += 1) {
    assignment[matchedRow[column] - 1] = column - 1;
  }
  return assignment;
}

function assignNamedSlots(
  positions,
  dancers,
  slots,
  namedSlots = [],
  frontSlotIndexes,
  backSlotIndexes,
  assignment = Array(dancers.length),
  assignedDancers = new Set(),
  assignedSlots = new Set(),
) {
  const dancerIndexes = new Map(
    dancers.map((dancerId, index) => [dancerId, index]),
  );
  const choices = [];
  const constrainedDancers = new Set();
  namedSlots.forEach((placement) => {
    if (
      !placement ||
      !dancerIndexes.has(placement.dancer) ||
      (placement.position !== "front" && placement.position !== "back") ||
      assignedDancers.has(placement.dancer) ||
      constrainedDancers.has(placement.dancer)
    ) {
      throw new Error("Named slot constraints must reference distinct selected dancers.");
    }
    constrainedDancers.add(placement.dancer);
    const candidates =
      placement.position === "front" ? frontSlotIndexes : backSlotIndexes;
    if (!Array.isArray(candidates) || candidates.length === 0) {
      throw new Error(`The requested ${placement.position} position is unavailable.`);
    }
    candidates.forEach((slotIndex) => {
      choices.push({
        dancerId: placement.dancer,
        dancerIndex: dancerIndexes.get(placement.dancer),
        slotIndex,
        distance: Math.hypot(
          positions[placement.dancer].x - slots[slotIndex].x,
          positions[placement.dancer].y - slots[slotIndex].y,
        ),
      });
    });
  });
  choices.sort(
    (first, second) =>
      first.distance - second.distance ||
      first.dancerIndex - second.dancerIndex ||
      first.slotIndex - second.slotIndex,
  );
  const placedNames = new Set(namedSlots.map((placement) => placement.dancer));
  choices.forEach(({ dancerId, dancerIndex, slotIndex }) => {
    if (!assignedDancers.has(dancerId) && !assignedSlots.has(slotIndex)) {
      assignment[dancerIndex] = slotIndex;
      assignedDancers.add(dancerId);
      assignedSlots.add(slotIndex);
    }
  });
  if ([...placedNames].some((dancerId) => !assignedDancers.has(dancerId))) {
    throw new Error("The requested named dancers cannot fit in distinct front/back slots.");
  }
  return { assignment, assignedDancers, assignedSlots };
}

function assignLeaders(
  dancers,
  leaders,
  leaderSlotIndexes,
  assignment,
  assignedDancers,
  assignedSlots,
) {
  if (leaders === undefined) return;
  if (
    !Array.isArray(leaders) ||
    leaders.length === 0 ||
    !Array.isArray(leaderSlotIndexes) ||
    leaders.length > leaderSlotIndexes.length
  ) {
    throw new Error("Leaders must fit the rows or columns in the layout.");
  }
  const dancerIndexes = new Map(
    dancers.map((dancerId, index) => [dancerId, index]),
  );
  leaders.forEach((dancerId, index) => {
    const dancerIndex = dancerIndexes.get(dancerId);
    const slotIndex = leaderSlotIndexes[index];
    if (
      dancerIndex === undefined ||
      assignedDancers.has(dancerId) ||
      assignedSlots.has(slotIndex)
    ) {
      throw new Error("Each layout leader must be a distinct selected dancer.");
    }
    assignment[dancerIndex] = slotIndex;
    assignedDancers.add(dancerId);
    assignedSlots.add(slotIndex);
  });
}

function minimumTravelGridAssignment(
  positions,
  dancers,
  slots,
  rows,
  columns,
  adjacentPairs = [],
  namedSlots = [],
) {
  const dancerIndexes = new Map(
    dancers.map((dancerId, index) => [dancerId, index]),
  );
  const assignment = Array(dancers.length);
  const assignedDancers = new Set();
  const assignedSlots = new Set();
  assignNamedSlots(
    positions,
    dancers,
    slots,
    namedSlots,
    Array.from({ length: columns }, (_, column) => (rows - 1) * columns + column),
    Array.from({ length: columns }, (_, column) => column),
    assignment,
    assignedDancers,
    assignedSlots,
  );

  adjacentPairs.forEach((pair) => {
    if (
      !pair ||
      !Array.isArray(pair.dancers) ||
      pair.dancers.length !== 2 ||
      pair.dancers[0] === pair.dancers[1] ||
      !dancerIndexes.has(pair.dancers[0]) ||
      !dancerIndexes.has(pair.dancers[1]) ||
      pair.dancers.some((dancerId) => assignedDancers.has(dancerId))
    ) {
      throw new Error("Grid adjacency constraints must reference distinct selected dancers.");
    }
    if (pair.row !== undefined && pair.row !== "front" && pair.row !== "back") {
      throw new Error("Grid adjacency row must be front or back.");
    }

    const [first, second] = pair.dancers;
    const firstIndex = dancerIndexes.get(first);
    const secondIndex = dancerIndexes.get(second);
    const rowIndexes = pair.row === "front"
      ? [rows - 1]
      : pair.row === "back"
        ? [0]
        : Array.from({ length: rows }, (_, index) => index);
    let bestPlacement = null;
    rowIndexes.forEach((row) => {
      for (let column = 0; column < columns - 1; column += 1) {
        const leftSlot = row * columns + column;
        const rightSlot = leftSlot + 1;
        if (assignedSlots.has(leftSlot) || assignedSlots.has(rightSlot)) continue;
        const directCost =
          Math.hypot(
            positions[first].x - slots[leftSlot].x,
            positions[first].y - slots[leftSlot].y,
          ) +
          Math.hypot(
            positions[second].x - slots[rightSlot].x,
            positions[second].y - slots[rightSlot].y,
          );
        const reverseCost =
          Math.hypot(
            positions[first].x - slots[rightSlot].x,
            positions[first].y - slots[rightSlot].y,
          ) +
          Math.hypot(
            positions[second].x - slots[leftSlot].x,
            positions[second].y - slots[leftSlot].y,
          );
        const candidate = {
          leftSlot,
          rightSlot,
          reverse: reverseCost < directCost,
          cost: Math.min(directCost, reverseCost),
        };
        if (!bestPlacement || candidate.cost < bestPlacement.cost) {
          bestPlacement = candidate;
        }
      }
    });
    if (!bestPlacement) {
      throw new Error("The requested dancers cannot fit in adjacent grid slots.");
    }
    assignment[firstIndex] = bestPlacement.reverse
      ? bestPlacement.rightSlot
      : bestPlacement.leftSlot;
    assignment[secondIndex] = bestPlacement.reverse
      ? bestPlacement.leftSlot
      : bestPlacement.rightSlot;
    assignedDancers.add(first);
    assignedDancers.add(second);
    assignedSlots.add(bestPlacement.leftSlot);
    assignedSlots.add(bestPlacement.rightSlot);
  });

  const remainingDancers = dancers.filter(
    (dancerId) => !assignedDancers.has(dancerId),
  );
  const remainingSlotIndexes = slots
    .map((_slot, index) => index)
    .filter((index) => !assignedSlots.has(index));
  const remainingAssignment = minimumTravelAssignment(
    positions,
    remainingDancers,
    remainingSlotIndexes.map((index) => slots[index]),
  );
  remainingAssignment.forEach((slotIndex, index) => {
    assignment[dancerIndexes.get(remainingDancers[index])] =
      remainingSlotIndexes[slotIndex];
  });
  return assignment;
}

function alignLayoutSlots(slots, anchor, context) {
  const bounds = getArrayBounds(slots);
  const area = context.allowedArea;
  const widthFt = bounds.maxX - bounds.minX;
  const heightFt = bounds.maxY - bounds.minY;
  let dxFt = context.centroid.xFt - (bounds.minX + bounds.maxX) / 2;
  let dyFt = context.centroid.yFt - (bounds.minY + bounds.maxY) / 2;
  if (anchor === "center") {
    dxFt = (area.minXFt + area.maxXFt) / 2 - (bounds.minX + bounds.maxX) / 2;
    dyFt = (area.minYFt + area.maxYFt) / 2 - (bounds.minY + bounds.maxY) / 2;
  } else if (anchor === "stage_left") {
    dxFt = area.maxXFt - bounds.maxX;
  } else if (anchor === "stage_right") {
    dxFt = area.minXFt - bounds.minX;
  } else if (anchor === "upstage") {
    dyFt = area.minYFt - bounds.minY;
  } else if (anchor === "downstage") {
    dyFt = area.maxYFt - bounds.maxY;
  } else if (anchor !== "current") {
    throw new Error("anchor must be current, center, upstage, downstage, stage_left, or stage_right.");
  }
  const minDx = area.minXFt - bounds.minX;
  const maxDx = area.maxXFt - bounds.maxX;
  const minDy = area.minYFt - bounds.minY;
  const maxDy = area.maxYFt - bounds.maxY;
  const fitsX = widthFt <= area.widthFt + 1e-9;
  const fitsY = heightFt <= area.heightFt + 1e-9;
  if (fitsX) dxFt = Math.max(minDx, Math.min(maxDx, dxFt));
  else dxFt = (area.minXFt + area.maxXFt - bounds.minX - bounds.maxX) / 2;
  if (fitsY) dyFt = Math.max(minDy, Math.min(maxDy, dyFt));
  else dyFt = (area.minYFt + area.maxYFt - bounds.minY - bounds.maxY) / 2;
  return {
    slots: slots.map((point) => ({ x: point.x + dxFt, y: point.y + dyFt })),
    spacingGroups: null,
    fits: fitsX && fitsY,
    dxFt,
    dyFt,
  };
}

function gridSpacingIsUniform(slots, rows, columns, toleranceFt = 0.1) {
  const horizontalGaps = [];
  const rowCenters = [];
  for (let row = 0; row < rows; row += 1) {
    const rowSlots = slots.slice(row * columns, (row + 1) * columns);
    rowCenters.push(
      rowSlots.reduce((total, slot) => total + slot.y, 0) / columns,
    );
    for (let column = 1; column < columns; column += 1) {
      horizontalGaps.push(rowSlots[column].x - rowSlots[column - 1].x);
    }
  }
  const verticalGaps = rowCenters.slice(1).map(
    (center, index) => center - rowCenters[index],
  );
  const uniform = (gaps) =>
    gaps.length < 2 || Math.max(...gaps) - Math.min(...gaps) <= toleranceFt;
  return uniform(horizontalGaps) && uniform(verticalGaps);
}

function createGridSlots(rows, columns, dxFt, dyFt) {
  return Array.from({ length: rows }, (_, row) =>
    Array.from({ length: columns }, (_, column) => ({
      x: (column - (columns - 1) / 2) * dxFt,
      y: (row - (rows - 1) / 2) * dyFt,
    })),
  ).flat();
}

function layoutGrid(positions, dancers, parameters, stage, settings, minSpacingFt) {
  const rows = parameters.rows;
  const columns = parameters.cols;
  if (
    !Number.isInteger(rows) ||
    !Number.isInteger(columns) ||
    rows < 1 ||
    columns < 1
  ) {
    throw new Error("A grid needs positive integer row and column counts.");
  }
  const slotCount = rows * columns;
  if (slotCount !== dancers.length) {
    throw new Error(
      `This grid has ${slotCount} slots but ${dancers.length} dancers were selected; include fewer dancers or add slots.`,
    );
  }
  const context = createLayoutContext(positions, dancers, stage, settings);
  const area = context.allowedArea;
  const toleranceFt = settings.layoutToleranceFt ?? 2;
  const extent = parameters.extent ?? "current";
  if (!["current", "wide", "tight"].includes(extent)) {
    throw new Error("extent must be current, wide, or tight.");
  }
  const maxDxFt = columns > 1 ? area.widthFt / (columns - 1) : 0;
  const maxDyFt = rows > 1 ? area.heightFt / (rows - 1) : 0;
  const typicalDxFt = typicalAxisSpacing(positions, dancers, "x", toleranceFt);
  const typicalDyFt = typicalAxisSpacing(positions, dancers, "y", toleranceFt);
  const chooseSpacing = (typicalFt, maximumFt, count) => {
    if (count === 1) return 0;
    const preferredFt =
      extent === "tight"
        ? minSpacingFt * 1.5
        : Math.max(minSpacingFt, typicalFt || minSpacingFt * 2);
    return Math.min(preferredFt, maximumFt);
  };
  let dxFt = chooseSpacing(typicalDxFt, maxDxFt, columns);
  let dyFt = chooseSpacing(typicalDyFt, maxDyFt, rows);
  if (extent === "wide") {
    dxFt = maxDxFt;
    dyFt = maxDyFt;
  }
  const warnings = [];
  if (
    (columns > 1 && dxFt < minSpacingFt - 1e-9) ||
    (rows > 1 && dyFt < minSpacingFt - 1e-9)
  ) {
    warnings.push("Warning: grid spacing is below the minimum dancer spacing to fit the stage.");
  }
  if (
    (columns > 1 && typicalDxFt > maxDxFt + 1e-9) ||
    (rows > 1 && typicalDyFt > maxDyFt + 1e-9)
  ) {
    warnings.push("Grid spacing reduced to fit the stage margin.");
  }

  const anchor = parameters.anchor ?? "center";
  const centerGrid = (slots) => alignLayoutSlots(slots, anchor, context);
  let aligned = centerGrid(createGridSlots(rows, columns, dxFt, dyFt));
  let slots = aligned.slots;
  if (!gridSpacingIsUniform(slots, rows, columns)) {
    aligned = centerGrid(createGridSlots(rows, columns, dxFt, dyFt));
    slots = aligned.slots;
  }
  if (!gridSpacingIsUniform(slots, rows, columns)) {
    throw new Error("Grid slots could not be snapped to equal spacing.");
  }
  const spacingGroups = [];
  for (let row = 0; row < rows; row += 1) {
    spacingGroups.push({
      indices: Array.from(
        { length: columns },
        (_, column) => row * columns + column,
      ),
      checkUniformity: true,
    });
  }
  for (let column = 0; column < columns; column += 1) {
    spacingGroups.push({
      indices: Array.from(
        { length: rows },
        (_, row) => row * columns + column,
      ),
      checkUniformity: true,
    });
  }
  const assignment = minimumTravelGridAssignment(
    positions,
    dancers,
    slots,
    rows,
    columns,
    parameters.adjacentPairs,
    parameters.namedSlots,
  );
  const assignedSlots = new Set(assignment);
  if (
    assignment.length !== dancers.length ||
    assignedSlots.size !== slots.length ||
    [...Array(slots.length).keys()].some((slotIndex) => !assignedSlots.has(slotIndex))
  ) {
    throw new Error("Grid slot assignment must place each selected dancer in one unique slot.");
  }
  const assignedPositions = copyFeetPositions(positions);
  const slotAssignments = dancers.map((dancerId, index) => {
    const slotIndex = assignment[index];
    assignedPositions[dancerId] = { ...slots[slotIndex] };
    return { dancerId, slotIndex };
  });
  let assignedGridSlots = Array(slots.length);
  assignment.forEach((slotIndex, dancerIndex) => {
    assignedGridSlots[slotIndex] = { ...assignedPositions[dancers[dancerIndex]] };
  });
  if (!gridSpacingIsUniform(assignedGridSlots, rows, columns)) {
    dancers.forEach((dancerId, index) => {
      assignedPositions[dancerId] = { ...slots[assignment[index]] };
    });
    assignedGridSlots = Array(slots.length);
    assignment.forEach((slotIndex, dancerIndex) => {
      assignedGridSlots[slotIndex] = {
        ...assignedPositions[dancers[dancerIndex]],
      };
    });
  }
  if (!gridSpacingIsUniform(assignedGridSlots, rows, columns)) {
    throw new Error("Assigned grid positions could not be snapped to equal spacing.");
  }
  const quality = qualityCheck({
    positions: assignedPositions,
    dancers,
    slots,
    spacingGroups,
    context,
    extent,
    minSpacingFt,
  });
  warnings.push(...quality.warnings);
  const nonzeroSpacing = [dxFt, dyFt].filter((spacing) => spacing > 0);
  return {
    positions: assignedPositions,
    warnings: [...new Set(warnings)],
    quality,
    spacingFt: nonzeroSpacing.length ? Math.min(...nonzeroSpacing) : 0,
    spacingXFt: dxFt,
    spacingYFt: dyFt,
    travelFt: assignmentCost(positions, dancers, slots, assignment),
    naiveTravelFt: assignmentCost(
      positions,
      dancers,
      slots,
      dancers.map((_, index) => index),
    ),
    dancers: [...dancers],
    slots,
    spacingGroups,
    context,
    extent,
    minSpacingFt,
    assignment,
    slotAssignments,
  };
}

function transformSpacingGroups(groups, dxFt, dyFt) {
  return groups.map((group) => ({
    ...group,
    points: group.points.map((point) => ({
      x: point.x + dxFt,
      y: point.y + dyFt,
    })),
  }));
}

function qualityCheck(result) {
  const {
    positions,
    dancers,
    slots,
    spacingGroups,
    context,
    extent,
    minSpacingFt,
  } = result;
  const warnings = [];
  let uniformityPassed = true;
  spacingGroups.forEach((group) => {
    if (!group.checkUniformity || group.indices.length < 3) return;
    const distances = [];
    for (let index = 0; index < group.indices.length - 1; index += 1) {
      const first = slots[group.indices[index]];
      const second = slots[group.indices[index + 1]];
      distances.push(Math.hypot(second.x - first.x, second.y - first.y));
    }
    if (group.closed) {
      const first = slots[group.indices[0]];
      const last = slots[group.indices[group.indices.length - 1]];
      distances.push(Math.hypot(first.x - last.x, first.y - last.y));
    }
    const average = distances.reduce((total, value) => total + value, 0) / distances.length;
    if (
      average > 0 &&
      (Math.max(...distances) - Math.min(...distances)) / average > 0.05 + 1e-9
    ) {
      uniformityPassed = false;
    }
  });
  if (!uniformityPassed) warnings.push("Warning: layout spacing is not uniform.");

  const bounds = getBounds(positions, dancers);
  const footprintRatio =
    footprintMeasure(bounds, minSpacingFt) /
    footprintMeasure(context.boundingBox, minSpacingFt);
  if (extent !== "wide" && footprintRatio > 1.5 + 1e-9) {
    warnings.push("Warning: layout footprint exceeds 1.5× the starting formation.");
  }
  let closestPairFt = Infinity;
  for (let first = 0; first < dancers.length; first += 1) {
    for (let second = first + 1; second < dancers.length; second += 1) {
      closestPairFt = Math.min(
        closestPairFt,
        Math.hypot(
          positions[dancers[first]].x - positions[dancers[second]].x,
          positions[dancers[first]].y - positions[dancers[second]].y,
        ),
      );
    }
  }
  if (closestPairFt < minSpacingFt - 1e-9) {
    warnings.push("Warning: minimum dancer spacing could not be met.");
  }
  const area = context.allowedArea;
  const boundsPassed =
    bounds.minX >= area.minXFt - 1e-9 &&
    bounds.maxX <= area.maxXFt + 1e-9 &&
    bounds.minY >= area.minYFt - 1e-9 &&
    bounds.maxY <= area.maxYFt + 1e-9;
  if (!boundsPassed) warnings.push("Warning: layout extends beyond the stage margin.");
  return {
    uniformityPassed,
    footprintRatio,
    closestPairFt,
    boundsPassed,
    warnings,
  };
}

function layout(positions, dancers, parameters, stage, settings = {}) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, dancers);
  if (!parameters || typeof parameters !== "object") {
    throw new Error("layout parameters must be an object.");
  }
  validateStage(stage);
  const kind = parameters.kind;
  const extent = parameters.extent ?? "current";
  const minSpacingFt = settings.minSpacingFt ?? 3;
  validateDistanceLimit(minSpacingFt, "minSpacingFt");
  if (minSpacingFt <= 0) throw new Error("minSpacingFt must be positive.");
  if (!["current", "wide", "tight"].includes(extent)) {
    throw new Error("extent must be current, wide, or tight.");
  }
  if (kind === "grid") {
    return layoutGrid(
      result,
      dancers,
      parameters,
      stage,
      settings,
      minSpacingFt,
    );
  }
  const context = createLayoutContext(result, dancers, stage, settings);
  const pattern = buildLayoutPattern(kind, dancers.length, parameters);
  const unitBounds = getArrayBounds(pattern.slots);
  const unitWidth = unitBounds.maxX - unitBounds.minX;
  const unitHeight = unitBounds.maxY - unitBounds.minY;
  const patternCenter = pattern.slots.reduce(
    (center, point) => ({
      x: center.x + point.x / pattern.slots.length,
      y: center.y + point.y / pattern.slots.length,
    }),
    { x: 0, y: 0 },
  );
  const centerOnCentroid = kind === "windows" || kind === "diagonal_lines";
  const unitFitWidth = centerOnCentroid
    ? 2 * Math.max(
        Math.abs(unitBounds.minX - patternCenter.x),
        Math.abs(unitBounds.maxX - patternCenter.x),
      )
    : unitWidth;
  const unitFitHeight = centerOnCentroid
    ? 2 * Math.max(
        Math.abs(unitBounds.minY - patternCenter.y),
        Math.abs(unitBounds.maxY - patternCenter.y),
      )
    : unitHeight;
  const requestedSpacing = parameters.spacingFt ?? context.medianNearestNeighborFt;
  assertFiniteNumber(requestedSpacing, "spacingFt");
  if (parameters.spacingFt !== undefined && requestedSpacing <= 0) {
    throw new Error("spacingFt must be positive.");
  }
  let spacingFt = Math.max(2 * minSpacingFt, Math.min(8, requestedSpacing || 2 * minSpacingFt));
  const warnings = [];
  if (extent === "tight") spacingFt = 1.5 * minSpacingFt;
  if (extent === "current" && parameters.spacingFt === undefined) {
    const maximumFootprint = 1.5 * footprintMeasure(context.boundingBox, minSpacingFt);
    let low = 0;
    let high = spacingFt;
    for (let iteration = 0; iteration < 40; iteration += 1) {
      const candidate = (low + high) / 2;
      const candidateBounds = {
        minX: unitBounds.minX * candidate,
        maxX: unitBounds.maxX * candidate,
        minY: unitBounds.minY * candidate,
        maxY: unitBounds.maxY * candidate,
      };
      if (footprintMeasure(candidateBounds, minSpacingFt) <= maximumFootprint) {
        low = candidate;
      } else {
        high = candidate;
      }
    }
    if (low < spacingFt - 1e-6) {
      spacingFt = Math.max(minSpacingFt, low);
      warnings.push("Layout spacing reduced to preserve the current footprint.");
    }
  }
  if (extent === "wide" && parameters.spacingFt === undefined) {
    const area = context.allowedArea;
    const widthLimit = unitFitWidth > 1e-9 ? area.widthFt / unitFitWidth : Infinity;
    const heightLimit = unitFitHeight > 1e-9 ? area.heightFt / unitFitHeight : Infinity;
    const wideSpacing = Math.min(widthLimit, heightLimit);
    if (Number.isFinite(wideSpacing)) spacingFt = Math.max(spacingFt, wideSpacing);
  }
  const area = context.allowedArea;
  const widthLimit = unitFitWidth > 1e-9 ? area.widthFt / unitFitWidth : Infinity;
  const heightLimit = unitFitHeight > 1e-9 ? area.heightFt / unitFitHeight : Infinity;
  const fitSpacing = Math.min(widthLimit, heightLimit);
  if (fitSpacing < spacingFt - 1e-9) {
    if (fitSpacing > 0 && (
      fitSpacing >= minSpacingFt ||
      settings.allowSpacingViolations === true
    )) {
      spacingFt = fitSpacing;
      warnings.push(
        fitSpacing < minSpacingFt
          ? "Warning: layout spacing is below the minimum dancer spacing."
          : "Layout spacing reduced to fit the stage margin.",
      );
    } else {
      spacingFt = minSpacingFt;
      warnings.push("Warning: layout cannot fit within the stage margin at minimum spacing.");
    }
  }

  let scaledPattern = scaleLayoutPattern(pattern, spacingFt);
  const anchor = parameters.anchor ?? (
    kind === "circle" || centerOnCentroid ? "center" : "current"
  );
  const aligned = alignLayoutSlots(
    scaledPattern.slots,
    anchor,
    context,
  );
  const alignedSlots = aligned.slots;
  let centerCorrectionX = 0;
  let centerCorrectionY = 0;
  if (centerOnCentroid && anchor === "center") {
    const center = alignedSlots.reduce(
      (total, point) => ({
        x: total.x + point.x / alignedSlots.length,
        y: total.y + point.y / alignedSlots.length,
      }),
      { x: 0, y: 0 },
    );
    centerCorrectionX = (area.minXFt + area.maxXFt) / 2 - center.x;
    centerCorrectionY = (area.minYFt + area.maxYFt) / 2 - center.y;
  }
  scaledPattern = {
    slots: alignedSlots.map((point) => ({
      x: point.x + centerCorrectionX,
      y: point.y + centerCorrectionY,
    })),
    spacingGroups: transformSpacingGroups(
      scaledPattern.spacingGroups,
      aligned.dxFt + centerCorrectionX,
      aligned.dyFt + centerCorrectionY,
    ),
  };
  if (!aligned.fits) warnings.push("Warning: layout is larger than the allowed stage area.");
  let slots = scaledPattern.slots;
  let spacingGroups = scaledPattern.spacingGroups;
  const assign = (selectedSlots) => {
    const frontSlotIndexes = pattern.frontSlotIndexes ?? selectedSlots
      .map((slot, index) => ({ slot, index }))
      .filter(({ slot }) => slot.y === Math.max(...selectedSlots.map((point) => point.y)))
      .map(({ index }) => index);
    const backSlotIndexes = pattern.backSlotIndexes ?? selectedSlots
      .map((slot, index) => ({ slot, index }))
      .filter(({ slot }) => slot.y === Math.min(...selectedSlots.map((point) => point.y)))
      .map(({ index }) => index);
    const assignment = Array(dancers.length);
    const assignedDancers = new Set();
    const assignedSlots = new Set();
    assignLeaders(
      dancers,
      parameters.leaders,
      pattern.leaderSlotIndexes,
      assignment,
      assignedDancers,
      assignedSlots,
    );
    assignNamedSlots(
      result,
      dancers,
      selectedSlots,
      parameters.namedSlots ?? [],
      frontSlotIndexes,
      backSlotIndexes,
      assignment,
      assignedDancers,
      assignedSlots,
    );
    const remainingDancers = dancers.filter(
      (dancerId) => !assignedDancers.has(dancerId),
    );
    const remainingSlotIndexes = selectedSlots
      .map((_slot, index) => index)
      .filter((index) => !assignedSlots.has(index));
    const remainingAssignment = minimumTravelAssignment(
      result,
      remainingDancers,
      remainingSlotIndexes.map((index) => selectedSlots[index]),
    );
    remainingAssignment.forEach((slotIndex, index) => {
      assignment[dancers.indexOf(remainingDancers[index])] =
        remainingSlotIndexes[slotIndex];
    });
    const positionsResult = copyFeetPositions(result);
    dancers.forEach((dancerId, index) => {
      positionsResult[dancerId] = { ...selectedSlots[assignment[index]] };
    });
    return {
      positions: positionsResult,
      assignment,
      travelFt: assignmentCost(result, dancers, selectedSlots, assignment),
    };
  };
  let assigned = assign(slots);
  let naiveAssignment = dancers.map((_, index) => index);
  let naiveTravelFt = assignmentCost(result, dancers, slots, naiveAssignment);
  let checkInput = {
    positions: assigned.positions,
    dancers,
    slots,
    spacingGroups,
    context,
    extent,
    minSpacingFt,
  };
  let quality = qualityCheck(checkInput);
  if (!quality.uniformityPassed) {
    slots = respacingLayoutSlots(slots, spacingGroups);
    assigned = assign(slots);
    naiveAssignment = dancers.map((_, index) => index);
    naiveTravelFt = assignmentCost(result, dancers, slots, naiveAssignment);
    checkInput = {
      positions: assigned.positions,
      dancers,
      slots,
      spacingGroups,
      context,
      extent,
      minSpacingFt,
    };
    quality = qualityCheck(checkInput);
  }
  warnings.push(...quality.warnings);
  const measuredGaps = spacingGroups.flatMap((group) => {
    const adjacent = group.indices.slice(1).map((slotIndex, index) =>
      Math.hypot(
        slots[slotIndex].x - slots[group.indices[index]].x,
        slots[slotIndex].y - slots[group.indices[index]].y,
      ),
    );
    if (group.closed && group.indices.length > 1) {
      const first = slots[group.indices[0]];
      const last = slots[group.indices[group.indices.length - 1]];
      adjacent.push(Math.hypot(first.x - last.x, first.y - last.y));
    }
    return adjacent;
  }).filter((gap) => gap > 0);
  return {
    positions: assigned.positions,
    warnings: [...new Set(warnings)],
    quality,
    spacingFt: median(measuredGaps),
    travelFt: assigned.travelFt,
    naiveTravelFt,
    dancers: [...dancers],
    slots,
    spacingGroups,
    context,
    extent,
    minSpacingFt,
    assignment: assigned.assignment,
  };
}

function mirror(positions, axis, stage) {
  const result = copyFeetPositions(positions);
  validateStage(stage);
  if (axis !== "x" && axis !== "y") throw new Error("axis must be x or y.");
  Object.values(result).forEach((position) => {
    if (axis === "x") position.x = stage.widthFt - position.x;
    else position.y = stage.depthFt - position.y;
  });
  return result;
}

function rotate(
  positions,
  degrees,
  stage,
  center = { x: stage.widthFt / 2, y: stage.depthFt / 2 },
) {
  const result = copyFeetPositions(positions);
  validateStage(stage);
  assertFiniteNumber(degrees, "degrees");
  const radians = (degrees * Math.PI) / 180;
  Object.values(result).forEach((position) => {
    const dx = position.x - center.x;
    const dy = position.y - center.y;
    position.x = center.x + dx * Math.cos(radians) - dy * Math.sin(radians);
    position.y = center.y + dx * Math.sin(radians) + dy * Math.cos(radians);
  });
  return result;
}

function rotateBySlots(positions, dancers, steps, direction) {
  const result = copyFeetPositions(positions);
  getOperationDancers(result, dancers);
  if (!Number.isInteger(steps) || steps < 1) {
    throw new Error("Slot rotation steps must be a positive integer.");
  }
  if (direction !== "clockwise" && direction !== "counterclockwise") {
    throw new Error("Slot rotation direction must be clockwise or counterclockwise.");
  }
  if (dancers.length < 3) {
    throw new Error("Slot-based rotation requires at least three dancers in a ring.");
  }
  const center = meanPoint(result, dancers);
  const ordered = [...dancers].sort((first, second) => {
    const firstAngle = Math.atan2(
      result[first].y - center.y,
      result[first].x - center.x,
    );
    const secondAngle = Math.atan2(
      result[second].y - center.y,
      result[second].x - center.x,
    );
    return firstAngle - secondAngle;
  });
  const radii = ordered.map((dancerId) =>
    Math.hypot(result[dancerId].x - center.x, result[dancerId].y - center.y),
  );
  const radiusRange = Math.max(...radii) - Math.min(...radii);
  if (
    median(radii) <= 1e-6 ||
    radiusRange > Math.max(0.75, median(radii) * 0.25)
  ) {
    throw new Error("Slot-based rotation requires dancers arranged in a ring.");
  }
  const offset = (direction === "clockwise" ? 1 : -1) * (steps % ordered.length);
  ordered.forEach((dancerId, index) => {
    const destinationIndex =
      (index + offset + ordered.length) % ordered.length;
    result[dancerId] = { ...positions[ordered[destinationIndex]] };
  });
  return result;
}

function cloneEditState(state) {
  return JSON.parse(JSON.stringify(state));
}

function replaceStateSnapshot(target, snapshot) {
  const restored = cloneEditState(snapshot);
  Object.keys(target).forEach((key) => delete target[key]);
  Object.assign(target, restored);
  return target;
}

function positionsInFeet(formation, dancers, stage) {
  return Object.fromEntries(
    dancers.map((dancer) => {
      const position = formation.positions[dancer.id];
      validateNormalizedPosition(position);
      return [
        dancer.id,
        { x: position.x * stage.widthFt, y: position.y * stage.depthFt },
      ];
    }),
  );
}

function positionsNormalized(positions, dancers, stage) {
  return Object.fromEntries(
    dancers.map((dancer) => [
      dancer.id,
      {
        x: positions[dancer.id].x / stage.widthFt,
        y: positions[dancer.id].y / stage.depthFt,
      },
    ]),
  );
}

function pointsForDancers(formation, dancers, stage) {
  return dancers.map((dancer) => {
    const position = formation.positions[dancer.id];
    validateNormalizedPosition(position);
    return {
      id: dancer.id,
      name: dancer.name,
      x: position.x * stage.widthFt,
      y: position.y * stage.depthFt,
    };
  });
}

function clusterPointsByCoordinate(points, axis, toleranceFt) {
  const sorted = [...points].sort((first, second) => first[axis] - second[axis]);
  const groups = [];
  sorted.forEach((point) => {
    const group = groups[groups.length - 1];
    if (!group || point[axis] - group[group.length - 1][axis] > toleranceFt) {
      groups.push([point]);
    } else {
      group.push(point);
    }
  });
  return groups;
}

function resolveDancerSelector(
  selector,
  state,
  formation,
  stage,
  selectedDancerIds,
  ringAssignments,
  settings,
) {
  const dancers = state.dancers;
  const idsByName = new Map(dancers.map((dancer) => [dancer.name, dancer.id]));
  if (Array.isArray(selector)) {
    if (!selector.length || selector.some((name) => typeof name !== "string")) {
      throw new Error("An explicit dancer selector must contain one or more names.");
    }
    const ids = selector.map((name) => {
      const id = idsByName.get(name);
      if (!id) throw new Error(`Unknown dancer name: ${name}.`);
      return id;
    });
    if (new Set(ids).size !== ids.length) {
      throw new Error("A dancer selector must not repeat names.");
    }
    return ids;
  }
  if (typeof selector !== "string") {
    throw new Error("Every operation must use a supported dancer selector.");
  }
  if (selector === "all") return dancers.map((dancer) => dancer.id);
  if (selector === "selected") {
    const selected = dancers
      .filter((dancer) => selectedDancerIds.has(dancer.id))
      .map((dancer) => dancer.id);
    if (!selected.length) throw new Error("There are no selected dancers.");
    return selected;
  }

  const points = pointsForDancers(formation, dancers, stage);
  const toleranceFt = settings.layoutToleranceFt ?? 2;
  if (selector === "front row" || selector === "back row") {
    const rows = clusterPointsByCoordinate(points, "y", toleranceFt);
    return (selector === "front row" ? rows[rows.length - 1] : rows[0]).map(
      (point) => point.id,
    );
  }
  if (selector === "left half" || selector === "right half") {
    const centerX = points.reduce((sum, point) => sum + point.x, 0) / points.length;
    return points
      .filter((point) =>
        selector === "left half" ? point.x <= centerX : point.x > centerX,
      )
      .map((point) => point.id);
  }
  if (selector === "inner ring" || selector === "outer ring") {
    const assigned = points.filter((point) => ringAssignments.has(point.id));
    if (assigned.length > 0) {
      return points
        .filter((point) =>
          ringAssignments.has(point.id) &&
          (selector === "inner ring"
            ? ringAssignments.get(point.id) === 0
            : ringAssignments.get(point.id) > 0),
        )
        .map((point) => point.id);
    }
    const center = points.reduce(
      (total, point) => ({ x: total.x + point.x / points.length, y: total.y + point.y / points.length }),
      { x: 0, y: 0 },
    );
    const radial = points
      .map((point) => ({
        ...point,
        radius: Math.hypot(point.x - center.x, point.y - center.y),
      }))
      .sort((first, second) => first.radius - second.radius);
    let splitAt = Math.floor(radial.length / 2);
    let largestGap = -1;
    for (let index = 1; index < radial.length; index += 1) {
      const gap = radial[index].radius - radial[index - 1].radius;
      if (gap > largestGap) {
        largestGap = gap;
        splitAt = index;
      }
    }
    splitAt = Math.max(1, Math.min(radial.length - 1, splitAt));
    return (selector === "inner ring"
      ? radial.slice(0, splitAt)
      : radial.slice(splitAt)
    ).map((point) => point.id);
  }
  throw new Error(`Unsupported dancer selector: ${selector}.`);
}

function meanPoint(positions, dancerIds) {
  return dancerIds.reduce(
    (mean, dancerId) => ({
      x: mean.x + positions[dancerId].x / dancerIds.length,
      y: mean.y + positions[dancerId].y / dancerIds.length,
    }),
    { x: 0, y: 0 },
  );
}

function normalizeVector(vector) {
  const length = Math.hypot(vector.x, vector.y);
  if (length <= 1e-9) throw new Error("Cannot infer a direction from overlapping positions.");
  return { x: vector.x / length, y: vector.y / length };
}

function typicalDancerSpacing(positions, dancerIds, settings) {
  const nearest = dancerIds
    .map((dancerId) => {
      let minimum = Infinity;
      dancerIds.forEach((otherId) => {
        if (otherId === dancerId) return;
        minimum = Math.min(
          minimum,
          Math.hypot(
            positions[dancerId].x - positions[otherId].x,
            positions[dancerId].y - positions[otherId].y,
          ),
        );
      });
      return minimum;
    })
    .filter(Number.isFinite);
  const floor = Number.isFinite(settings.minSpacingFt) ? settings.minSpacingFt : 0;
  return Math.max(floor, nearest.length ? median(nearest) : floor, 0.5);
}

function fitPointSetToMargin(points, stage, marginFt, minSpacingFt = 3) {
  const entries = Object.entries(points);
  const bounds = entries.reduce(
    (current, [, point]) => ({
      minX: Math.min(current.minX, point.x),
      maxX: Math.max(current.maxX, point.x),
      minY: Math.min(current.minY, point.y),
      maxY: Math.max(current.maxY, point.y),
    }),
    { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity },
  );
  const allowedWidth = stage.widthFt - 2 * marginFt;
  const allowedDepth = stage.depthFt - 2 * marginFt;
  const width = bounds.maxX - bounds.minX;
  const depth = bounds.maxY - bounds.minY;
  let scale = Math.min(
    1,
    allowedWidth / Math.max(width, 1e-9),
    allowedDepth / Math.max(depth, 1e-9),
  );
  if (!Number.isFinite(scale) || scale <= 0) {
    throw new Error("The stage is too small for a V inside its margins.");
  }
  let nearestSpacing = Infinity;
  entries.forEach(([firstId, firstPoint], firstIndex) => {
    entries.slice(firstIndex + 1).forEach(([, secondPoint]) => {
      nearestSpacing = Math.min(
        nearestSpacing,
        Math.hypot(firstPoint.x - secondPoint.x, firstPoint.y - secondPoint.y),
      );
    });
  });
  if (Number.isFinite(nearestSpacing) && nearestSpacing > 0) {
    const minimumScale = minSpacingFt / nearestSpacing;
    if (minimumScale > scale + 1e-8) {
      throw new Error("The dancers cannot be spaced evenly within the stage margin.");
    }
  }
  const center = entries.reduce(
    (total, [, point]) => ({
      x: total.x + point.x / entries.length,
      y: total.y + point.y / entries.length,
    }),
    { x: 0, y: 0 },
  );
  entries.forEach(([dancerId, point]) => {
    points[dancerId] = {
      x: center.x + (point.x - center.x) * scale,
      y: center.y + (point.y - center.y) * scale,
    };
  });
  const fittedBounds = entries.reduce(
    (current, [dancerId]) => ({
      minX: Math.min(current.minX, points[dancerId].x),
      maxX: Math.max(current.maxX, points[dancerId].x),
      minY: Math.min(current.minY, points[dancerId].y),
      maxY: Math.max(current.maxY, points[dancerId].y),
    }),
    { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity },
  );
  const dx = Math.max(
    marginFt - fittedBounds.minX,
    Math.min(0, stage.widthFt - marginFt - fittedBounds.maxX),
  );
  const dy = Math.max(
    marginFt - fittedBounds.minY,
    Math.min(0, stage.depthFt - marginFt - fittedBounds.maxY),
  );
  entries.forEach(([dancerId]) => {
    points[dancerId] = {
      x: points[dancerId].x + dx,
      y: points[dancerId].y + dy,
    };
  });
  return points;
}

function createVPositions(
  positions,
  dancerIds,
  tipId,
  leftIds,
  rightIds,
  centerline,
  openingAngleDeg,
  spacingFt,
  stage,
  marginFt,
  minSpacingFt = 3,
  allowSpacingViolations = false,
) {
  const center = meanPoint(positions, dancerIds);
  const axis = normalizeVector(centerline);
  let leftNormal = normalizeVector({ x: -axis.y, y: axis.x });
  if (leftNormal.x > 0) {
    leftNormal = { x: -leftNormal.x, y: -leftNormal.y };
  }
  const halfAngle = (openingAngleDeg * Math.PI) / 360;
  const along = Math.cos(halfAngle);
  const outward = Math.sin(halfAngle);
  const leftDirection = normalizeVector({
    x: axis.x * along + leftNormal.x * outward,
    y: axis.y * along + leftNormal.y * outward,
  });
  const rightDirection = normalizeVector({
    x: axis.x * along - leftNormal.x * outward,
    y: axis.y * along - leftNormal.y * outward,
  });
  const fittedSpacing = Math.max(spacingFt, minSpacingFt);
  let stepX = Math.max(
    1,
    Math.round(
      fittedSpacing * (Math.abs(leftDirection.x) + Math.abs(rightDirection.x)) / 2,
    ),
  );
  let stepY = Math.max(
    1,
    Math.round(
      fittedSpacing * (Math.abs(leftDirection.y) + Math.abs(rightDirection.y)) / 2,
    ),
  );
  while (Math.hypot(stepX, stepY) < minSpacingFt) stepY += 1;
  const horizontalSign = (direction) => direction.x < 0 ? -1 : 1;
  const verticalSign = (direction) => direction.y < 0 ? -1 : 1;
  const leftStep = {
    x: horizontalSign(leftDirection) * stepX,
    y: verticalSign(leftDirection) * stepY,
  };
  const rightStep = {
    x: horizontalSign(rightDirection) * stepX,
    y: verticalSign(rightDirection) * stepY,
  };
  const offsetsForStep = () => {
    const offsets = { [tipId]: { x: 0, y: 0 } };
    [leftIds, rightIds].forEach((armIds, armIndex) => {
      const step = armIndex === 0 ? leftStep : rightStep;
      armIds.forEach((dancerId, index) => {
        offsets[dancerId] = {
          x: step.x * (index + 1),
          y: step.y * (index + 1),
        };
      });
    });
    return offsets;
  };
  let offsets = offsetsForStep();
  let meanOffset = meanPoint(offsets, dancerIds);
  let tipPosition = {
    x: Math.round(center.x - meanOffset.x),
    y: Math.round(center.y - meanOffset.y),
  };
  const createGenerated = () => Object.fromEntries(
    dancerIds.map((dancerId) => [
      dancerId,
      {
        x: tipPosition.x + offsets[dancerId].x,
        y: tipPosition.y + offsets[dancerId].y,
      },
    ]),
  );
  let generated = createGenerated();
  const availableWidth = stage.widthFt - 2 * marginFt;
  const availableDepth = stage.depthFt - 2 * marginFt;
  const generatedBounds = getBounds(generated, dancerIds);
  const fitScale = Math.min(
    1,
    availableWidth / (generatedBounds.maxX - generatedBounds.minX),
    availableDepth / (generatedBounds.maxY - generatedBounds.minY),
  );
  if (fitScale < 1) {
    const fittedX = Math.max(1, Math.floor(stepX * fitScale));
    const fittedY = Math.max(1, Math.floor(stepY * fitScale));
    if (Math.hypot(fittedX, fittedY) < minSpacingFt) {
      if (fittedSpacing > minSpacingFt + 1e-8) {
        return createVPositions(
          positions,
          dancerIds,
          tipId,
          leftIds,
          rightIds,
          centerline,
          openingAngleDeg,
          minSpacingFt,
          stage,
          marginFt,
          minSpacingFt,
          allowSpacingViolations,
        );
      }
      if (!allowSpacingViolations) {
        throw new Error("The V cannot fit inside the stage while preserving minimum spacing.");
      }
    }
    stepX = fittedX;
    stepY = fittedY;
    leftStep.x = horizontalSign(leftDirection) * stepX;
    leftStep.y = verticalSign(leftDirection) * stepY;
    rightStep.x = horizontalSign(rightDirection) * stepX;
    rightStep.y = verticalSign(rightDirection) * stepY;
    offsets = offsetsForStep();
    meanOffset = meanPoint(offsets, dancerIds);
    tipPosition = {
      x: Math.round(center.x - meanOffset.x),
      y: Math.round(center.y - meanOffset.y),
    };
    generated = createGenerated();
  }
  const bounds = getBounds(generated, dancerIds);
  const minShiftX = Math.ceil(marginFt - bounds.minX);
  const maxShiftX = Math.floor(stage.widthFt - marginFt - bounds.maxX);
  const minShiftY = Math.ceil(marginFt - bounds.minY);
  const maxShiftY = Math.floor(stage.depthFt - marginFt - bounds.maxY);
  const unselectedIds = Object.keys(positions).filter(
    (dancerId) => !dancerIds.includes(dancerId),
  );
  const findBestShift = (collisionLimit) => {
    let bestShift = null;
    for (let shiftX = minShiftX; shiftX <= maxShiftX; shiftX += 1) {
      for (let shiftY = minShiftY; shiftY <= maxShiftY; shiftY += 1) {
        const collides = dancerIds.some((dancerId) =>
          unselectedIds.some((otherId) =>
            Math.hypot(
              generated[dancerId].x + shiftX - positions[otherId].x,
              generated[dancerId].y + shiftY - positions[otherId].y,
            ) < collisionLimit,
          ),
        );
        if (collides) continue;
        const score = shiftX * shiftX + shiftY * shiftY;
        if (!bestShift || score < bestShift.score) {
          bestShift = { x: shiftX, y: shiftY, score };
        }
      }
    }
    return bestShift;
  };
  let bestShift = findBestShift(minSpacingFt - 1e-8);
  if (!bestShift && allowSpacingViolations) {
    bestShift = findBestShift(1e-8);
  }
  if (!bestShift) {
    throw new Error("The V cannot fit without crowding dancers outside the selection.");
  }
  dancerIds.forEach((dancerId) => {
    generated[dancerId].x += bestShift.x;
    generated[dancerId].y += bestShift.y;
  });
  return generated;
}

function splitVArms(positions, dancerIds, tipId) {
  const tipX = positions[tipId].x;
  const arms = dancerIds.filter((dancerId) => dancerId !== tipId);
  let leftIds = arms.filter((dancerId) => positions[dancerId].x < tipX);
  let rightIds = arms.filter((dancerId) => positions[dancerId].x > tipX);
  const onCenterline = arms.filter((dancerId) => positions[dancerId].x === tipX);
  onCenterline.forEach((dancerId) => {
    (leftIds.length <= rightIds.length ? leftIds : rightIds).push(dancerId);
  });
  if (!leftIds.length || !rightIds.length) {
    const ordered = [...arms].sort((firstId, secondId) =>
      positions[firstId].x - positions[secondId].x ||
      positions[firstId].y - positions[secondId].y,
    );
    const leftCount = Math.floor(ordered.length / 2);
    leftIds = ordered.slice(0, leftCount);
    rightIds = ordered.slice(leftCount);
  }
  return { leftIds, rightIds };
}

function principalDirection(positions, dancerIds) {
  const center = meanPoint(positions, dancerIds);
  let xx = 0;
  let yy = 0;
  let xy = 0;
  dancerIds.forEach((dancerId) => {
    const dx = positions[dancerId].x - center.x;
    const dy = positions[dancerId].y - center.y;
    xx += dx * dx;
    yy += dy * dy;
    xy += dx * dy;
  });
  const angle = 0.5 * Math.atan2(2 * xy, xx - yy);
  return { center, direction: { x: Math.cos(angle), y: Math.sin(angle) } };
}

function intersectLines(first, second) {
  const cross = (a, b) => a.x * b.y - a.y * b.x;
  const denominator = cross(first.direction, second.direction);
  if (Math.abs(denominator) < 1e-6) {
    throw new Error("The current V arms are too parallel to infer a tip.");
  }
  const between = {
    x: second.center.x - first.center.x,
    y: second.center.y - first.center.y,
  };
  const distance = cross(between, second.direction) / denominator;
  return {
    x: first.center.x + distance * first.direction.x,
    y: first.center.y + distance * first.direction.y,
  };
}

function makeV(positions, dancerIds, operation, stage, settings) {
  if (dancerIds.length < 2) throw new Error("A V requires at least two dancers.");
  const tip = operation.tip ?? "downstage";
  const centerX = meanPoint(positions, dancerIds).x;
  const tipId = operation.tipDancer ?? [...dancerIds].sort((firstId, secondId) => {
    const yDifference = positions[secondId].y - positions[firstId].y;
    const directedYDifference = tip === "downstage" ? yDifference : -yDifference;
    return directedYDifference ||
      Math.abs(positions[firstId].x - centerX) -
        Math.abs(positions[secondId].x - centerX);
  })[0];
  if (!dancerIds.includes(tipId)) {
    throw new Error("The named V tip dancer must be included in the selected dancers.");
  }
  let { leftIds, rightIds } = splitVArms(positions, dancerIds, tipId);
  const perSide = operation.perSide;
  if (perSide !== undefined) {
    if (!Number.isInteger(perSide) || perSide < 1) {
      throw new Error("perSide must be a positive integer.");
    }
    const nearestFirst = (firstId, secondId) =>
      Math.hypot(
        positions[firstId].x - positions[tipId].x,
        positions[firstId].y - positions[tipId].y,
      ) -
      Math.hypot(
        positions[secondId].x - positions[tipId].x,
        positions[secondId].y - positions[tipId].y,
      );
    leftIds = [...leftIds].sort(nearestFirst).slice(0, perSide);
    rightIds = [...rightIds].sort(nearestFirst).slice(0, perSide);
    if (leftIds.length !== perSide || rightIds.length !== perSide) {
      throw new Error("perSide requires enough dancers on both sides of the tip.");
    }
  }
  const activeDancerIds = [tipId, ...leftIds, ...rightIds];
  const centerline = { x: 0, y: tip === "downstage" ? -1 : 1 };
  const openingAngleDeg = operation.openingAngleDeg ?? 90;
  if (!Number.isFinite(openingAngleDeg) || openingAngleDeg <= 0 || openingAngleDeg >= 180) {
    throw new Error("openingAngleDeg must be between 0 and 180.");
  }
  return createVPositions(
    positions,
    activeDancerIds,
    tipId,
    leftIds,
    rightIds,
    centerline,
    openingAngleDeg,
    typicalDancerSpacing(positions, dancerIds, settings),
    stage,
    settings.marginFt ?? 2,
    settings.minSpacingFt ?? 3,
    settings.allowSpacingViolations === true,
  );
}

function makeDoubleV(positions, dancerIds, operation, stage, settings) {
  if (dancerIds.length < 6) {
    throw new Error("A double V requires at least six dancers.");
  }
  const openingAngleDeg = operation.openingAngleDeg ?? 90;
  if (
    !Number.isFinite(openingAngleDeg) ||
    openingAngleDeg <= 0 ||
    openingAngleDeg >= 180
  ) {
    throw new Error("openingAngleDeg must be between 0 and 180.");
  }
  const tip = operation.tip ?? "downstage";
  if (tip !== "downstage" && tip !== "upstage") {
    throw new Error("tip must be downstage or upstage.");
  }

  const halfAngle = (openingAngleDeg * Math.PI) / 360;
  const horizontalRatio = Math.sin(halfAngle);
  const verticalRatio = Math.cos(halfAngle);
  const spacingFt = Math.max(settings.minSpacingFt ?? 3, 0.5);
  const armCounts = Array(4).fill(Math.floor((dancerIds.length - 2) / 4));
  const extraArmSlots = (dancerIds.length - 2) % 4;
  for (let index = 0; index < extraArmSlots; index += 1) {
    armCounts[index] += 1;
  }
  const innerTipOffsetFt = spacingFt / horizontalRatio;
  const outerSpacingFt = Math.max(
    spacingFt,
    ...[
      [armCounts[0], armCounts[2]],
      [armCounts[1], armCounts[3]],
    ].map(([outerCount, innerCount]) =>
      outerCount > 0
        ? (innerTipOffsetFt / verticalRatio + innerCount * spacingFt) / outerCount
        : spacingFt,
    ),
  );
  const upstageSign = tip === "downstage" ? -1 : 1;
  const slots = [{ x: 0, y: 0 }, { x: 0, y: upstageSign * innerTipOffsetFt }];
  const arms = [
    { count: armCounts[0], side: -1, spacingFt: outerSpacingFt, offsetYFt: 0 },
    { count: armCounts[1], side: 1, spacingFt: outerSpacingFt, offsetYFt: 0 },
    {
      count: armCounts[2],
      side: -1,
      spacingFt,
      offsetYFt: innerTipOffsetFt,
    },
    {
      count: armCounts[3],
      side: 1,
      spacingFt,
      offsetYFt: innerTipOffsetFt,
    },
  ];
  const maxArmCount = Math.max(...armCounts);
  for (let level = 1; level <= maxArmCount; level += 1) {
    arms.forEach((arm) => {
      if (arm.count < level) return;
      slots.push({
        x: arm.side * horizontalRatio * arm.spacingFt * level,
        y:
          upstageSign *
          (arm.offsetYFt + verticalRatio * arm.spacingFt * level),
      });
    });
  }

  const center = slots.reduce(
    (total, point) => ({
      x: total.x + point.x / slots.length,
      y: total.y + point.y / slots.length,
    }),
    { x: 0, y: 0 },
  );
  const maxOffsetX = Math.max(...slots.map((point) => Math.abs(point.x - center.x)));
  const maxOffsetY = Math.max(...slots.map((point) => Math.abs(point.y - center.y)));
  const marginFt = settings.marginFt ?? 2;
  const availableWidth = stage.widthFt - 2 * marginFt;
  const availableDepth = stage.depthFt - 2 * marginFt;
  const scale = Math.min(
    1,
    availableWidth / Math.max(2 * maxOffsetX, 1e-9),
    availableDepth / Math.max(2 * maxOffsetY, 1e-9),
  );
  if (!Number.isFinite(scale) || scale <= 0) {
    throw new Error("The double V cannot fit inside the stage margins.");
  }

  return Object.fromEntries(
    dancerIds.map((dancerId, index) => [
      dancerId,
      {
        x: stage.widthFt / 2 + (slots[index].x - center.x) * scale,
        y: stage.depthFt / 2 + (slots[index].y - center.y) * scale,
      },
    ]),
  );
}

function inferVShape(positions, dancerIds, stage, settings) {
  if (dancerIds.length < 3) {
    throw new Error("Tidy a V requires at least three dancers.");
  }
  const center = meanPoint(positions, dancerIds);
  const tipId = [...dancerIds].sort((firstId, secondId) =>
    Math.abs(positions[secondId].y - center.y) -
    Math.abs(positions[firstId].y - center.y),
  )[0];
  const tipPosition = positions[tipId];
  const arms = splitVArms(positions, dancerIds, tipId);
  if (!arms.leftIds.length || !arms.rightIds.length) {
    throw new Error("The current V must have dancers on both arms.");
  }
  const tipIsDownstage = tipPosition.y >= center.y;
  const directionFor = (armIds) => {
    const farthestId = armIds.reduce((farthest, dancerId) =>
      Math.hypot(
        positions[dancerId].x - tipPosition.x,
        positions[dancerId].y - tipPosition.y,
      ) >
      Math.hypot(
        positions[farthest].x - tipPosition.x,
        positions[farthest].y - tipPosition.y,
      )
        ? dancerId
        : farthest,
    );
    return normalizeVector({
      x: positions[farthestId].x - tipPosition.x,
      y: positions[farthestId].y - tipPosition.y,
    });
  };
  const leftDirection = directionFor(arms.leftIds);
  const rightDirection = directionFor(arms.rightIds);
  const centerline = normalizeVector({
    x: leftDirection.x + rightDirection.x,
    y: leftDirection.y + rightDirection.y,
  });
  if ((tipIsDownstage && centerline.y >= 0) || (!tipIsDownstage && centerline.y <= 0)) {
    throw new Error("The V arms do not point away from the tip.");
  }
  const dot = Math.max(-1, Math.min(1,
    leftDirection.x * rightDirection.x + leftDirection.y * rightDirection.y,
  ));
  const openingAngleDeg = (Math.acos(dot) * 180) / Math.PI;
  const armGap = (armIds, direction) => {
    const projections = armIds
      .map((dancerId) => ({
        distance: (positions[dancerId].x - tipPosition.x) * direction.x +
          (positions[dancerId].y - tipPosition.y) * direction.y,
      }))
      .sort((first, second) => first.distance - second.distance)
      .map((point) => point.distance);
    return projections.slice(1).map((value, index) => value - projections[index]);
  };
  const gaps = [
    ...armGap(arms.leftIds, leftDirection),
    ...armGap(arms.rightIds, rightDirection),
  ].filter((gap) => gap > 0);
  const spacingFt = gaps.length
    ? median(gaps)
    : typicalDancerSpacing(positions, dancerIds, settings);
  const project = (armIds, direction) =>
    [...armIds].sort((firstId, secondId) => {
      const firstDistance =
        (positions[firstId].x - tipPosition.x) * direction.x +
        (positions[firstId].y - tipPosition.y) * direction.y;
      const secondDistance =
        (positions[secondId].x - tipPosition.x) * direction.x +
        (positions[secondId].y - tipPosition.y) * direction.y;
      return firstDistance - secondDistance;
    });
  return {
    tipId,
    leftIds: project(arms.leftIds, leftDirection),
    rightIds: project(arms.rightIds, rightDirection),
    centerline,
    openingAngleDeg,
    spacingFt,
    tipIsDownstage,
  };
}

function minimumCostSlotAssignment(positions, dancerIds, slots) {
  const count = dancerIds.length;
  if (count !== slots.length) throw new Error("Shape slots must match the selected dancers.");
  const costs = dancerIds.map((dancerId) =>
    slots.map((slot) =>
      Math.hypot(
        positions[dancerId].x - slot.x,
        positions[dancerId].y - slot.y,
      ),
    ),
  );
  const rowPotential = Array(count + 1).fill(0);
  const columnPotential = Array(count + 1).fill(0);
  const matching = Array(count + 1).fill(0);
  const previousColumn = Array(count + 1).fill(0);
  for (let row = 1; row <= count; row += 1) {
    matching[0] = row;
    let currentColumn = 0;
    const minimumCost = Array(count + 1).fill(Infinity);
    const used = Array(count + 1).fill(false);
    do {
      used[currentColumn] = true;
      const currentRow = matching[currentColumn];
      let delta = Infinity;
      let nextColumn = 0;
      for (let column = 1; column <= count; column += 1) {
        if (used[column]) continue;
        const reducedCost =
          costs[currentRow - 1][column - 1] -
          rowPotential[currentRow] -
          columnPotential[column];
        if (reducedCost < minimumCost[column]) {
          minimumCost[column] = reducedCost;
          previousColumn[column] = currentColumn;
        }
        if (minimumCost[column] < delta) {
          delta = minimumCost[column];
          nextColumn = column;
        }
      }
      for (let column = 0; column <= count; column += 1) {
        if (used[column]) {
          rowPotential[matching[column]] += delta;
          columnPotential[column] -= delta;
        } else {
          minimumCost[column] -= delta;
        }
      }
      currentColumn = nextColumn;
    } while (matching[currentColumn] !== 0);
    do {
      const nextColumn = previousColumn[currentColumn];
      matching[currentColumn] = matching[nextColumn];
      currentColumn = nextColumn;
    } while (currentColumn !== 0);
  }
  const assignedSlots = Array(count);
  for (let column = 1; column <= count; column += 1) {
    assignedSlots[matching[column] - 1] = slots[column - 1];
  }
  return Object.fromEntries(
    dancerIds.map((dancerId, index) => [dancerId, { ...assignedSlots[index] }]),
  );
}

function scaleGroup(
  positions,
  dancerIds,
  factor,
  about,
  stage,
  marginFt,
  axis = "both",
) {
  if (!Number.isFinite(factor) || factor <= 0) {
    throw new Error("scale factor must be a finite positive number.");
  }
  if (about !== "centroid" && about !== "stage center") {
    throw new Error("scale about must be centroid or stage center.");
  }
  if (!["both", "x", "y"].includes(axis)) {
    throw new Error("scale axis must be x or y.");
  }
  const pivot = about === "stage center"
    ? { x: stage.widthFt / 2, y: stage.depthFt / 2 }
    : meanPoint(positions, dancerIds);
  let maximumFactor = Infinity;
  dancerIds.forEach((dancerId) => {
    const position = positions[dancerId];
    const dx = position.x - pivot.x;
    const dy = position.y - pivot.y;
    if (axis !== "y" && dx > 0) {
      maximumFactor = Math.min(
        maximumFactor,
        (stage.widthFt - marginFt - pivot.x) / dx,
      );
    }
    if (axis !== "y" && dx < 0) {
      maximumFactor = Math.min(maximumFactor, (marginFt - pivot.x) / dx);
    }
    if (axis !== "x" && dy > 0) {
      maximumFactor = Math.min(
        maximumFactor,
        (stage.depthFt - marginFt - pivot.y) / dy,
      );
    }
    if (axis !== "x" && dy < 0) {
      maximumFactor = Math.min(maximumFactor, (marginFt - pivot.y) / dy);
    }
  });
  const appliedFactor = Math.min(factor, maximumFactor);
  if (!Number.isFinite(appliedFactor) || appliedFactor <= 0) {
    throw new Error("The dancers cannot be scaled within the stage margin.");
  }
  const result = copyFeetPositions(positions);
  dancerIds.forEach((dancerId) => {
    result[dancerId] = {
      x: axis === "y"
        ? positions[dancerId].x
        : pivot.x + (positions[dancerId].x - pivot.x) * appliedFactor,
      y: axis === "x"
        ? positions[dancerId].y
        : pivot.y + (positions[dancerId].y - pivot.y) * appliedFactor,
    };
  });
  const adjustments =
    factor > 1 && appliedFactor < factor - 1e-8
      ? ["Expansion limited to the largest scale that fits within the stage margins."]
      : [];
  return { positions: result, adjustments, reports: [] };
}

function tidyShape(positions, dancerIds, shape, stage, settings) {
  if (shape === "v") {
    const inferred = inferVShape(positions, dancerIds, stage, settings);
    const generated = createVPositions(
      positions,
      dancerIds,
      inferred.tipId,
      inferred.leftIds,
      inferred.rightIds,
      inferred.centerline,
      inferred.openingAngleDeg,
      inferred.spacingFt,
      stage,
      settings.marginFt ?? 2,
      settings.minSpacingFt ?? 3,
      settings.allowSpacingViolations === true,
    );
    return generated;
  }
  if (!["line", "circle", "x", "diamond", "grid"].includes(shape)) {
    throw new Error(`Unsupported tidy shape: ${shape}.`);
  }
  const center = meanPoint(positions, dancerIds);
  const bounds = getBounds(positions, dancerIds);
  const spacing = typicalDancerSpacing(positions, dancerIds, settings);
  const sizeFt = Math.max(bounds.maxX - bounds.minX, bounds.maxY - bounds.minY, spacing * 2);
  const slots = createShapeSlots(shape, dancerIds.length, center, sizeFt);
  return fitPointSetToMargin(
    minimumCostSlotAssignment(positions, dancerIds, slots),
    stage,
    settings.marginFt ?? 2,
  );
}

function allocateRingCounts(dancerCount, ringCount) {
  if (ringCount < 2 || dancerCount < ringCount * 3) {
    throw new Error("Concentric rings need at least three dancers per ring.");
  }
  const counts = Array(ringCount).fill(3);
  const remaining = dancerCount - ringCount * 3;
  const weights = counts.map((_, index) => index + 1);
  const totalWeight = weights.reduce((sum, weight) => sum + weight, 0);
  const shares = weights.map((weight) => (remaining * weight) / totalWeight);
  shares.forEach((share, index) => {
    counts[index] += Math.floor(share);
  });
  let remainder = dancerCount - counts.reduce((sum, count) => sum + count, 0);
  const byLargestRemainder = shares
    .map((share, index) => ({ index, fraction: share - Math.floor(share) }))
    .sort((first, second) => second.fraction - first.fraction);
  for (let index = 0; index < remainder; index += 1) {
    counts[byLargestRemainder[index].index] += 1;
  }
  return counts;
}

function makeConcentricRings(positions, dancerIds, ringCount, stage, settings) {
  if (!Number.isInteger(ringCount) || ringCount < 2 || ringCount > 10) {
    throw new Error("Ring count must be between 2 and 10.");
  }
  const counts = allocateRingCounts(dancerIds.length, ringCount);
  const center = meanPoint(positions, dancerIds);
  const desiredSpacingFt = Math.max(
    settings.minSpacingFt ?? 0,
    typicalDancerSpacing(positions, dancerIds, settings),
  );
  const unitRadii = [];
  counts.forEach((count, index) => {
    const radiusForUnitSpacing = 1 / (2 * Math.sin(Math.PI / count));
    unitRadii.push(
      index === 0
        ? radiusForUnitSpacing
        : Math.max(radiusForUnitSpacing, unitRadii[index - 1] + 1.5),
    );
  });
  const marginFt = settings.marginFt ?? 2;
  const minSpacingFt = settings.minSpacingFt ?? 0;
  const maxRadius = Math.min(
    center.x - marginFt,
    stage.widthFt - marginFt - center.x,
    center.y - marginFt,
    stage.depthFt - marginFt - center.y,
  );
  const spacingFt = Math.min(
    desiredSpacingFt,
    maxRadius / unitRadii[unitRadii.length - 1],
  );
  if (
    !Number.isFinite(spacingFt) ||
    spacingFt <= 0 ||
    (
      settings.allowSpacingViolations !== true &&
      spacingFt < minSpacingFt - 1e-8
    )
  ) {
    throw new Error("Concentric rings cannot fit with the minimum dancer spacing.");
  }
  const radii = unitRadii.map((radius) => radius * spacingFt);
  const radialOrder = [...dancerIds].sort((firstId, secondId) =>
    Math.hypot(
      positions[firstId].x - center.x,
      positions[firstId].y - center.y,
    ) -
    Math.hypot(
      positions[secondId].x - center.x,
      positions[secondId].y - center.y,
    ),
  );
  const result = {};
  const assignments = new Map();
  let dancerOffset = 0;
  for (let ringIndex = 0; ringIndex < ringCount; ringIndex += 1) {
    const ringIds = radialOrder.slice(dancerOffset, dancerOffset + counts[ringIndex]);
    dancerOffset += counts[ringIndex];
    const angularOrder = [...ringIds].sort((firstId, secondId) =>
      Math.atan2(
        positions[firstId].y - center.y,
        positions[firstId].x - center.x,
      ) -
      Math.atan2(
        positions[secondId].y - center.y,
        positions[secondId].x - center.x,
      ),
    );
    const phase = ringIndex === 0 ? Math.PI / ringIds.length : 0;
    let bestRotation = 0;
    let bestDistance = Infinity;
    for (let rotation = 0; rotation < ringIds.length; rotation += 1) {
      let totalDistance = 0;
      angularOrder.forEach((dancerId, index) => {
        const angle =
          phase +
          (2 * Math.PI * ((index + rotation) % ringIds.length)) / ringIds.length;
        const slot = {
          x: center.x + radii[ringIndex] * Math.cos(angle),
          y: center.y + radii[ringIndex] * Math.sin(angle),
        };
        totalDistance += Math.hypot(
          positions[dancerId].x - slot.x,
          positions[dancerId].y - slot.y,
        );
      });
      if (totalDistance < bestDistance) {
        bestDistance = totalDistance;
        bestRotation = rotation;
      }
    }
    angularOrder.forEach((dancerId, index) => {
      const angle =
        phase +
        (2 * Math.PI * ((index + bestRotation) % ringIds.length)) / ringIds.length;
      result[dancerId] = {
        x: center.x + radii[ringIndex] * Math.cos(angle),
        y: center.y + radii[ringIndex] * Math.sin(angle),
      };
      assignments.set(dancerId, ringIndex);
    });
  }
  return { positions: result, assignments };
}

function addDancersToState(state, operation, settings) {
  const requestedCount = operation.count;
  if (!Number.isInteger(requestedCount) || requestedCount < 1) {
    throw new Error("add_dancers count must be a positive integer.");
  }
  const availableCount = Math.max(0, 30 - state.dancers.length);
  const addedCount = Math.min(requestedCount, availableCount);
  if (addedCount === 0) {
    return {
      dancerIds: [],
      reports: [`The 30-dancer limit prevented adding the ${requestedCount} requested dancers.`],
    };
  }
  const existingNames = new Set(state.dancers.map((dancer) => dancer.name));
  const suppliedNames = operation.names;
  if (suppliedNames !== undefined &&
      (!Array.isArray(suppliedNames) || suppliedNames.length !== requestedCount)) {
    throw new Error("add_dancers names must match the requested count.");
  }
  const names = [];
  let defaultNameNumber = 1;
  for (let index = 0; index < addedCount; index += 1) {
    if (suppliedNames) {
      const name = suppliedNames[index].trim();
      if (!name || existingNames.has(name)) {
        throw new Error(`Dancer name is empty or already in use: ${name}.`);
      }
      names.push(name);
      existingNames.add(name);
    } else {
      let candidate = `Dancer ${defaultNameNumber}`;
      while (existingNames.has(candidate)) {
        defaultNameNumber += 1;
        candidate = `Dancer ${defaultNameNumber}`;
      }
      names.push(candidate);
      existingNames.add(candidate);
      defaultNameNumber += 1;
    }
  }
  const existingIds = new Set(state.dancers.map((dancer) => dancer.id));
  let nextId = state.dancers.reduce(
    (next, dancer) => {
      const match = /^d(\d+)$/.exec(dancer.id);
      return match ? Math.max(next, Number(match[1]) + 1) : next;
    },
    1,
  );
  const dancerIds = names.map((name) => {
    let id = `d${String(nextId).padStart(2, "0")}`;
    while (existingIds.has(id)) {
      nextId += 1;
      id = `d${String(nextId).padStart(2, "0")}`;
    }
    existingIds.add(id);
    nextId += 1;
    return id;
  });
  const newDancers = names.map((name, index) => ({
    id: dancerIds[index],
    name,
    color: EDIT_COLOR_IDS[0],
  }));
  const marginFt = settings.marginFt ?? 2;
  state.formations.forEach((formation) => {
    newDancers.forEach((dancer) => {
      formation.positions[dancer.id] = FormationGeometry.findOpenPosition(
        formation.positions,
        state.stage,
        state.stage.depthFt - marginFt,
        marginFt,
      );
    });
  });
  state.dancers.push(...newDancers);
  const reports = [`Added ${addedCount} dancer${addedCount === 1 ? "" : "s"}.`];
  if (addedCount < requestedCount) {
    reports.push(
      `The 30-dancer limit allowed ${addedCount} of ${requestedCount} requested dancers.`,
    );
  }
  return { dancerIds, reports };
}

function addFormationToState(state, operation, formationIndex, settings) {
  const source = state.formations[formationIndex];
  if (!source) throw new Error("The selected formation no longer exists.");
  if (operation.copyFrom !== undefined && operation.copyFrom !== "current") {
    throw new Error("add_formation copyFrom must be current.");
  }
  if (operation.position !== undefined && operation.position !== "after current") {
    throw new Error("add_formation position must be after current.");
  }
  let name = typeof operation.name === "string" ? operation.name.trim() : "";
  if (!name) {
    const usedNames = new Set(state.formations.map((formation) => formation.name));
    let number = state.formations.reduce((maximum, formation) => {
      const match = /^Formation (\d+)$/.exec(formation.name);
      return match ? Math.max(maximum, Number(match[1])) : maximum;
    }, state.formations.length);
    name = `Formation ${number + 1}`;
    while (usedNames.has(name)) {
      number += 1;
      name = `Formation ${number + 1}`;
    }
  }
  const holdSec = settings.defaultHoldSec ?? 4;
  const transitionSec = settings.defaultTransitionSec ?? 2;
  const formation = {
    name,
    startSec: source.startSec,
    holdSec,
    transitionSec,
    positions: Object.fromEntries(
      state.dancers.map((dancer) => [
        dancer.id,
        { ...source.positions[dancer.id] },
      ]),
    ),
  };
  const insertAt = formationIndex + 1;
  state.formations.splice(insertAt, 0, formation);
  let nextStartSec = 0;
  state.formations.forEach((entry, index) => {
    entry.startSec = nextStartSec;
    if (index < state.formations.length - 1) {
      nextStartSec += entry.holdSec + entry.transitionSec;
    }
  });
  return { formationIndex: insertAt, formationName: name };
}

function assertEditPositions(
  before,
  after,
  dancers,
  targetIds,
  stage,
  marginFt,
  operationName,
) {
  const targetSet = new Set(targetIds);
  const assertion = (reason) => {
    const error = new Error(reason);
    error.name = "EditAssertionError";
    throw error;
  };
  dancers.forEach((dancer) => {
    const position = after[dancer.id];
    if (!position || !Number.isFinite(position.x) || !Number.isFinite(position.y)) {
      assertion(`${operationName}: ${dancer.name} has no finite position.`);
    }
    if (
      position.x < marginFt - 1e-8 ||
      position.y < marginFt - 1e-8 ||
      position.x > stage.widthFt - marginFt + 1e-8 ||
      position.y > stage.depthFt - marginFt + 1e-8
    ) {
      assertion(`${operationName}: ${dancer.name} is outside the ${marginFt} ft stage margin.`);
    }
    if (!targetSet.has(dancer.id)) {
      const previous = before[dancer.id];
      if (
        !previous ||
        Math.abs(previous.x - position.x) > 1e-8 ||
        Math.abs(previous.y - position.y) > 1e-8
      ) {
        assertion(`${operationName}: an unintended dancer moved (${dancer.name}).`);
      }
    }
  });

  const occupiedSlots = new Map();
  dancers.forEach((dancer) => {
    const position = after[dancer.id];
    const key = `${position.x.toFixed(7)},${position.y.toFixed(7)}`;
    if (occupiedSlots.has(key)) {
      assertion(
        `${operationName}: ${dancer.name} shares a slot with ${occupiedSlots.get(key)}.`,
      );
    }
    occupiedSlots.set(key, dancer.name);
  });
  targetIds.forEach((dancerId) => {
    if (!after[dancerId]) assertion(`${operationName}: a targeted dancer has no slot.`);
  });
}

function applyStructuredOperations(
  state,
  operations,
  formationIndex,
  selectedDancerIds = [],
  options = {},
) {
  const working = cloneEditState(state);
  const stage = working.stage;
  const settings = { ...working.settings, ...options };
  const selectedIds = new Set(selectedDancerIds);
  const ringAssignments = new Map();
  const selectorResolutions = [];
  const reports = [];
  const addedDancerIds = [];
  const addedFormations = [];
  let activeFormationIndex = formationIndex;
  const nameToId = () =>
    Object.fromEntries(working.dancers.map((dancer) => [dancer.id, dancer.id]));
  try {
    operations.forEach((operation, opIndex) => {
    if (!operation || typeof operation !== "object" || typeof operation.op !== "string") {
      throw new Error(`Operation ${opIndex + 1} is invalid.`);
    }
    if (operation.op === "add_dancers") {
      const previousDancers = [...working.dancers];
      const previousPositions = working.formations.map((formation) =>
        positionsInFeet(formation, previousDancers, stage),
      );
      const addition = addDancersToState(working, operation, settings);
      if (addition.dancerIds.length > 0) {
        working.formations.forEach((formation, index) => {
          const after = positionsInFeet(formation, working.dancers, stage);
          assertEditPositions(
            previousPositions[index],
            after,
            working.dancers,
            addition.dancerIds,
            stage,
            settings.marginFt ?? 2,
            operation.op,
          );
        });
        addedDancerIds.push(...addition.dancerIds);
        ringAssignments.clear();
      }
      reports.push(...addition.reports);
      return;
    }
    if (operation.op === "add_formation") {
      if (activeFormationIndex < 0 || activeFormationIndex >= working.formations.length) {
        throw new Error("The selected formation no longer exists.");
      }
      const afterFormationName = working.formations[activeFormationIndex].name;
      const addition = addFormationToState(
        working,
        operation,
        activeFormationIndex,
        settings,
      );
      activeFormationIndex = addition.formationIndex;
      addedFormations.push({
        name: addition.formationName,
        formationIndex: addition.formationIndex,
        afterFormationName,
      });
      reports.push(`New formation will be added after ${afterFormationName}.`);
      return;
    }
    if (![
      "swap",
      "move",
      "layout",
      "diagonal_lines",
      "move_group_to",
      "distribute_rows",
      "distribute_columns",
      "stagger_rows",
      "rotate",
      "rotate_ring",
      "triangle",
      "v",
      "double_v",
      "tidy",
      "scale",
      "compact",
      "rings",
      "remove_dancers",
      "set_color",
    ].includes(operation.op)) {
      throw new Error(`Operation ${opIndex + 1} uses unsupported op ${operation.op}.`);
    }
    if (
      activeFormationIndex < 0 ||
      activeFormationIndex >= working.formations.length
    ) {
      throw new Error("The selected formation no longer exists.");
    }
    const formation = working.formations[activeFormationIndex];
    const targetIds = operation.op === "swap"
      ? [operation.a, operation.b].map((name) => {
          const dancer = working.dancers.find((entry) => entry.name === name);
          if (!dancer) throw new Error(`Unknown dancer name: ${name}.`);
          return dancer.id;
        })
      : resolveDancerSelector(
          operation.dancers,
          working,
          formation,
          stage,
          selectedIds,
          ringAssignments,
          settings,
        );
    if (new Set(targetIds).size !== targetIds.length) {
      throw new Error(`Operation ${opIndex + 1} repeats a targeted dancer.`);
    }
    if (!targetIds.length) throw new Error(`Operation ${opIndex + 1} selected no dancers.`);
    selectorResolutions.push({
      operation: opIndex + 1,
      selector: operation.op === "swap" ? [operation.a, operation.b] : operation.dancers,
      names: targetIds.map(
        (id) => working.dancers.find((dancer) => dancer.id === id).name,
      ),
    });
    if (operation.op === "remove_dancers") {
      const removedNames = targetIds.map(
        (id) => working.dancers.find((dancer) => dancer.id === id)?.name,
      ).filter(Boolean);
      const removedSet = new Set(targetIds);
      working.dancers = working.dancers.filter((dancer) => !removedSet.has(dancer.id));
      working.formations.forEach((currentFormation) => {
        targetIds.forEach((id) => {
          delete currentFormation.positions[id];
        });
      });
      ringAssignments.clear();
      reports.push(
        `Removed ${removedNames.join(", ")}. ${working.dancers.length} dancers remain.`,
      );
      return;
    }
    const before = positionsInFeet(formation, working.dancers, stage);
    let applied;
    if (operation.op === "swap") {
      const positions = copyFeetPositions(before);
      [positions[targetIds[0]], positions[targetIds[1]]] = [
        positions[targetIds[1]],
        positions[targetIds[0]],
      ];
      applied = { positions, adjustments: [], reports: [] };
    } else if (operation.op === "v") {
      const tipDancer = operation.tipDancer === undefined
        ? undefined
        : working.dancers.find((dancer) => dancer.name === operation.tipDancer)?.id;
      applied = {
        positions: {
          ...before,
          ...makeV(
            before,
            targetIds,
            { ...operation, tipDancer },
            stage,
            settings,
          ),
        },
        adjustments: [],
        reports: [],
      };
    } else if (operation.op === "double_v") {
      applied = {
        positions: {
          ...before,
          ...makeDoubleV(before, targetIds, operation, stage, settings),
        },
        adjustments: [],
        reports: [],
      };
    } else if (operation.op === "tidy") {
      applied = {
        positions: {
          ...before,
          ...tidyShape(before, targetIds, operation.shape, stage, settings),
        },
        adjustments: [],
        reports: [],
      };
    } else if (operation.op === "stagger_rows") {
      applied = {
        positions: staggerRows(
          before,
          targetIds,
          operation.offsetFt,
          operation.direction,
          operation.toleranceFt ?? settings.layoutToleranceFt ?? 2,
        ),
        adjustments: [],
        reports: [
          `Offset alternating rows ${operation.offsetFt} ft toward ${operation.direction.replace("_", " ")}.`,
        ],
      };
    } else if (operation.op === "rotate" || operation.op === "rotate_ring") {
      const pivot = operation.about === "stage center"
        ? { x: stage.widthFt / 2, y: stage.depthFt / 2 }
        : meanPoint(before, targetIds);
      const selectedPositions = Object.fromEntries(
        targetIds.map((dancerId) => [dancerId, before[dancerId]]),
      );
      const rotatedPositions = operation.steps !== undefined
        ? rotateBySlots(
            selectedPositions,
            targetIds,
            operation.steps,
            operation.direction,
          )
        : rotate(selectedPositions, operation.degrees, stage, pivot);
      applied = {
        positions: {
          ...before,
          ...rotatedPositions,
        },
        adjustments: [],
        reports: operation.steps !== undefined
          ? [`Rotated the selected ring ${operation.steps} positions ${operation.direction}.`]
          : [],
      };
    } else if (operation.op === "scale" || operation.op === "compact") {
      applied = scaleGroup(
        before,
        targetIds,
        operation.op === "compact" ? 0.7 : operation.factor,
        operation.about ?? "centroid",
        stage,
        settings.marginFt ?? 2,
        operation.axis ?? "both",
      );
      if (operation.axis === "x") {
        applied.reports.push(
          spacingReport(
            applied.positions,
            targetIds,
            "columns",
            settings.layoutToleranceFt ?? 2,
          ),
        );
      }
    } else if (operation.op === "rings") {
      const ringResult = makeConcentricRings(
        before,
        targetIds,
        operation.count ?? 2,
        stage,
        settings,
      );
      ringResult.assignments.forEach((ringIndex, dancerId) => {
        ringAssignments.set(dancerId, ringIndex);
      });
      applied = {
        positions: { ...before, ...ringResult.positions },
        adjustments: [],
        reports: [],
      };
    } else if (operation.op === "set_color") {
      const allowedColors = settings.allowedColorIds ?? EDIT_COLOR_IDS;
      if (!allowedColors.includes(operation.color)) {
        throw new Error(
          `Unknown dancer color id ${operation.color}. Allowed colors: ${allowedColors.join(", ")}.`,
        );
      }
      working.dancers.forEach((dancer) => {
        if (targetIds.includes(dancer.id)) dancer.color = operation.color;
      });
      applied = { positions: before, adjustments: [], reports: [] };
      reports.push(`Recolor ${targetIds.length} dancers to ${operation.color}.`);
    } else if (operation.op === "move") {
      if (!Number.isFinite(operation.distanceFt) || operation.distanceFt <= 0) {
        throw new Error("move distanceFt must be a finite positive number.");
      }
      let dxFt = 0;
      let dyFt = 0;
      switch (operation.direction) {
        case "forward":
          dyFt = operation.distanceFt;
          break;
        case "back":
          dyFt = -operation.distanceFt;
          break;
        case "stage_left":
          dxFt = operation.distanceFt;
          break;
        case "stage_right":
          dxFt = -operation.distanceFt;
          break;
        default:
          throw new Error(
            "move direction must be forward, back, stage_left, or stage_right.",
          );
      }
      applied = FormationGeometry.applyOperations(
        before,
        [{ op: "move", dancers: targetIds, dxFt, dyFt }],
        nameToId(),
        stage,
        settings,
      );
    } else {
      const triangleLeaderId =
        operation.op === "triangle" && operation.leader
          ? working.dancers.find(
              (dancer) => dancer.name === operation.leader,
            )?.id
          : undefined;
      if (operation.op === "triangle" && operation.leader) {
        if (!triangleLeaderId) {
          throw new Error(`Unknown dancer name: ${operation.leader}.`);
        }
        if (!targetIds.includes(triangleLeaderId)) {
          throw new Error(`${operation.leader} is not included in the triangle selection.`);
        }
      }
      const resolvedOperation = operation.op === "triangle"
        ? {
            op: "layout",
            kind: "triangle_rows",
            dancers: targetIds,
            apex: operation.apex ?? "downstage",
            anchor: "center",
            extent: "current",
            ...(triangleLeaderId ? { leaders: [triangleLeaderId] } : {}),
          }
        : operation.op === "diagonal_lines"
          ? {
              op: "layout",
              kind: "diagonal_lines",
              dancers: targetIds,
              lines: operation.lines ?? 1,
              direction: operation.direction ?? "downstage_right",
              anchor: "center",
              extent: "current",
            }
        : { ...operation, dancers: targetIds };
      if (operation.op === "layout" && Array.isArray(operation.adjacentPairs)) {
        resolvedOperation.adjacentPairs = operation.adjacentPairs.map((pair) => ({
          ...pair,
          dancers: pair.dancers.map((name) => {
            const dancer = working.dancers.find((entry) => entry.name === name);
            if (!dancer) throw new Error(`Unknown dancer name: ${name}.`);
            if (!targetIds.includes(dancer.id)) {
              throw new Error(`${name} is not included in the layout selection.`);
            }
            return dancer.id;
          }),
        }));
      }
      if (operation.op === "layout" && Array.isArray(operation.namedSlots)) {
        resolvedOperation.namedSlots = operation.namedSlots.map((placement) => {
          const dancer = working.dancers.find(
            (entry) => entry.name === placement.dancer,
          );
          if (!dancer) throw new Error(`Unknown dancer name: ${placement.dancer}.`);
          if (!targetIds.includes(dancer.id)) {
            throw new Error(
              `${placement.dancer} is not included in the layout selection.`,
            );
          }
          return { ...placement, dancer: dancer.id };
        });
      }
      if (operation.op === "layout" && Array.isArray(operation.leaders)) {
        resolvedOperation.leaders = operation.leaders.map((name) => {
          const dancer = working.dancers.find((entry) => entry.name === name);
          if (!dancer) throw new Error(`Unknown dancer name: ${name}.`);
          if (!targetIds.includes(dancer.id)) {
            throw new Error(`${name} is not included in the layout selection.`);
          }
          return dancer.id;
        });
      }
      applied = FormationGeometry.applyOperations(
        before,
        [resolvedOperation],
        nameToId(),
        stage,
        settings,
      );
    }
    assertEditPositions(
      before,
      applied.positions,
      working.dancers,
      targetIds,
      stage,
      settings.marginFt ?? 2,
      operation.op,
    );
    formation.positions = positionsNormalized(applied.positions, working.dancers, stage);
    reports.push(...applied.adjustments, ...applied.reports);
    });
  } catch (error) {
    if (error && typeof error === "object") {
      error.selectorResolutions = selectorResolutions;
    }
    throw error;
  }

  return {
    state: working,
    formationIndex: activeFormationIndex,
    selectorResolutions,
    reports,
    addedDancerIds,
    addedFormations,
  };
}

var FormationGeometry = {
  wingWidthFt: WING_WIDTH_FT,
  sanitizePositions,
  layoutContext,
  layout,
  qualityCheck,
  swap,
  move: moveDancers,
  shiftAll,
  shiftAllWithAdjustment,
  exit: exitDancers,
  line,
  distribute,
  distributeRows,
  distributeColumns,
  shape,
  mirror,
  rotate,
  applyStructuredOperations,
  replaceStateSnapshot,
  findOpenPosition(positions, stage, maxRow = stage.depthFt - 2, marginFt = 2) {
    validateStage(stage);
    const occupied = Object.values(positions);
    let bestPosition = { x: 0.5, y: 0.5 };
    let bestDistance = -1;
    const margin = getSafeMargin(stage, marginFt);
    const minimumRow = Math.max(1, Math.ceil(margin));
    const maximumRow = Math.min(maxRow, Math.floor(stage.depthFt - margin));
    const minimumColumn = Math.max(1, Math.ceil(margin));
    const maximumColumn = Math.min(stage.widthFt - 1, Math.floor(stage.widthFt - margin));
    for (let row = minimumRow; row <= maximumRow; row += 1) {
      for (let column = minimumColumn; column <= maximumColumn; column += 1) {
        const candidate = { x: column / stage.widthFt, y: row / stage.depthFt };
        const nearestDistance = occupied.length
          ? Math.min(
              ...occupied.map((position) =>
                Math.hypot(
                  (candidate.x - position.x) * stage.widthFt,
                  (candidate.y - position.y) * stage.depthFt,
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
  },
  applyOperations(positions, operations, dancerIdsByName, stage, settings = {}) {
    let result = copyFeetPositions(positions);
    const adjustments = [];
    const reports = [];
    const layoutAssignments = [];
    const exitedDancerIds = new Set();
    const rigidDancerIds = new Set();
    const minSpacingFt = settings.minSpacingFt ?? 3;
    const marginFt = settings.marginFt ?? 2;
    const dancerId = (name) => {
      const id = dancerIdsByName[name];
      if (!id) throw new Error(`Unknown dancer name: ${name}.`);
      return id;
    };
    const dancerIds = (names) => names.map(dancerId);
    const operationDancers = (names) =>
      names === undefined ? Object.keys(result) : dancerIds(names);
    const clearMovementMetadata = (ids) => {
      ids.forEach((id) => {
        rigidDancerIds.delete(id);
        exitedDancerIds.delete(id);
      });
    };
    operations.forEach((operation) => {
      let movement;
      switch (operation.op) {
        case "swap": {
          const ids = [dancerId(operation.a), dancerId(operation.b)];
          clearMovementMetadata(ids);
          result = swap(result, ids[0], ids[1]);
          break;
        }
        case "move": {
          const ids = dancerIds(operation.dancers);
          clearMovementMetadata(ids);
          movement = translateGroup(
            result,
            ids,
            operation.dxFt,
            operation.dyFt,
            stage,
            marginFt,
          );
          result = movement.positions;
          ids.forEach((id) => rigidDancerIds.add(id));
          if (movement.adjustment) adjustments.push(movement.adjustment);
          break;
        }
        case "shiftAll": {
          const ids = Object.keys(result);
          clearMovementMetadata(ids);
          movement = shiftAllWithAdjustment(
            result,
            operation.direction,
            operation.distanceFt,
            stage,
            marginFt,
          );
          result = movement.positions;
          ids.forEach((id) => rigidDancerIds.add(id));
          if (movement.adjustment) adjustments.push(movement.adjustment);
          break;
        }
        case "move_group_to": {
          const ids = operationDancers(operation.dancers);
          clearMovementMetadata(ids);
          movement = moveGroupTo(
            result,
            ids,
            operation.region,
            stage,
            marginFt,
          );
          result = movement.positions;
          ids.forEach((id) => rigidDancerIds.add(id));
          if (movement.adjustment) adjustments.push(movement.adjustment);
          break;
        }
        case "layout": {
          const ids = operationDancers(operation.dancers);
          clearMovementMetadata(ids);
          movement = layout(result, ids, operation, stage, settings);
          layoutAssignments.push({
            placedDancerIds: [...ids],
            unmovedDancerIds: Object.keys(result).filter(
              (id) => !ids.includes(id),
            ),
            slots: ids.map((dancerId, index) => ({
              dancerId,
              slotIndex: movement.assignment[index],
              position: { ...movement.slots[movement.assignment[index]] },
            })),
          });
          result = movement.positions;
          ids.forEach((id) => rigidDancerIds.add(id));
          adjustments.push(...movement.warnings);
          break;
        }
        case "exit": {
          const ids = dancerIds(operation.dancers);
          clearMovementMetadata(ids);
          result = exitDancers(result, ids, stage, marginFt);
          ids.forEach((dancerId) => exitedDancerIds.add(dancerId));
          adjustments.push(
            "Warning: dancers were placed in the side wings, outside the stage.",
          );
          break;
        }
        case "line": {
          const ids = dancerIds(operation.dancers);
          clearMovementMetadata(ids);
          result = line(result, ids, operation.fromPoint, operation.toPoint);
          break;
        }
        case "distribute": {
          const ids = dancerIds(operation.dancers);
          clearMovementMetadata(ids);
          result = distribute(result, ids, operation.axis);
          break;
        }
        case "distribute_rows": {
          const ids = dancerIds(operation.dancers);
          clearMovementMetadata(ids);
          const toleranceFt = operation.toleranceFt ?? 2;
          result = distributeRows(result, ids, toleranceFt);
          reports.push(spacingReport(result, ids, "rows", toleranceFt));
          break;
        }
        case "distribute_columns": {
          const ids = dancerIds(operation.dancers);
          clearMovementMetadata(ids);
          const toleranceFt = operation.toleranceFt ?? 2;
          result = distributeColumns(result, ids, toleranceFt);
          reports.push(spacingReport(result, ids, "columns", toleranceFt));
          break;
        }
        case "shape": {
          const ids = dancerIds(operation.dancers);
          clearMovementMetadata(ids);
          movement = shapeWithAdjustment(
            result,
            ids,
            operation.name,
            operation.center,
            operation.sizeFt,
            stage,
            minSpacingFt,
            marginFt,
          );
          result = movement.positions;
          adjustments.push(...movement.adjustments);
          break;
        }
        case "mirror":
          clearMovementMetadata(Object.keys(result));
          result = mirror(result, operation.axis, stage);
          break;
        case "rotate":
        case "rotate_ring":
          clearMovementMetadata(Object.keys(result));
          if (operation.steps !== undefined) {
            const ids = operationDancers(operation.dancers);
            result = rotateBySlots(
              result,
              ids,
              operation.steps,
              operation.direction,
            );
            reports.push(
              `Rotated the selected ring ${operation.steps} positions ${operation.direction}.`,
            );
          } else {
            result = rotate(result, operation.degrees, stage);
          }
          break;
        default:
          throw new Error(`Unknown operation: ${operation.op}.`);
      }
    });
    return {
      positions: result,
      adjustments,
      reports,
      layoutAssignments,
      adjusted: adjustments.length > 0,
      rigidDancerIds: [...rigidDancerIds],
      wingDancerIds: [...exitedDancerIds].filter(
        (dancerId) => result[dancerId].x < 0 || result[dancerId].x > stage.widthFt,
      ),
    };
  },
};
