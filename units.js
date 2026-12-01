var GeometryUnits = (() => {
  function feetToBoxes(valueFt, boxFt) {
    return valueFt / boxFt;
  }

  function boxesToFeet(valueBoxes, boxFt) {
    return valueBoxes * boxFt;
  }

  function normalizeSettings(settings) {
    const unit = Object.prototype.hasOwnProperty.call(settings, "unit")
      ? settings.unit
      : "ft";
    const boxFt = Object.prototype.hasOwnProperty.call(settings, "boxFt")
      ? settings.boxFt
      : 5;
    if (unit !== "ft" && unit !== "box") {
      throw new Error('settings.unit must be "ft" or "box".');
    }
    if (typeof boxFt !== "number" || !Number.isFinite(boxFt) || boxFt < 1 || boxFt > 20) {
      throw new Error("settings.boxFt must be a finite number between 1 and 20.");
    }
    return { unit, boxFt };
  }

  return { feetToBoxes, boxesToFeet, normalizeSettings };
})();
