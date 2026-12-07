"""Reusable geometry and response assertions for the AI edit evaluation."""

from __future__ import annotations

import math
from collections import defaultdict
from statistics import median


def _positions(state, formation_index=0):
    formation = state["formations"][formation_index]
    dancers = {dancer["id"]: dancer["name"] for dancer in state["dancers"]}
    return {
        dancers[dancer_id]: (
            point["x"] * state["stage"]["widthFt"],
            point["y"] * state["stage"]["depthFt"],
        )
        for dancer_id, point in formation["positions"].items()
        if dancer_id in dancers
    }


def _centroid(points):
    if not points:
        return (0.0, 0.0)
    return (
        sum(point[0] for point in points.values()) / len(points),
        sum(point[1] for point in points.values()) / len(points),
    )


def _row_groups(points, tolerance_ft=0.75):
    rows = []
    for name, point in sorted(points.items(), key=lambda item: item[1][1]):
        if not rows or point[1] - rows[-1]["anchor"] > tolerance_ft:
            rows.append({"anchor": point[1], "members": []})
        rows[-1]["members"].append((name, point))
    return rows


def _column_groups(points, tolerance_ft=0.75):
    columns = []
    for name, point in sorted(points.items(), key=lambda item: item[1][0]):
        if not columns or point[0] - columns[-1]["anchor"] > tolerance_ft:
            columns.append({"anchor": point[0], "members": []})
        columns[-1]["members"].append((name, point))
    return columns


def _equal_gaps(groups, axis, tolerance_ft):
    for group in groups:
        values = sorted(point[axis] for _, point in group["members"])
        if len(values) < 3:
            continue
        gaps = [right - left for left, right in zip(values, values[1:])]
        if max(gaps) - min(gaps) > tolerance_ft:
            return False
    return True


def _moved_names(before, after, tolerance_ft=0.05):
    moved = set()
    for name in set(before) & set(after):
        if math.dist(before[name], after[name]) > tolerance_ft:
            moved.add(name)
    return moved


def _fit_arm(points):
    mean_x = sum(point[0] for point in points) / len(points)
    mean_y = sum(point[1] for point in points) / len(points)
    denominator = sum((point[0] - mean_x) ** 2 for point in points)
    if denominator < 1e-9:
        return None
    slope = sum(
        (point[0] - mean_x) * (point[1] - mean_y) for point in points
    ) / denominator
    intercept = mean_y - slope * mean_x
    norm = math.sqrt(1 + slope * slope)
    residuals = [abs(point[1] - slope * point[0] - intercept) / norm for point in points]
    return slope, intercept, max(residuals)


def _check_v(points, tolerance_ft, downstage_tip=False):
    if len(points) < 5:
        return False, "V requires at least five dancers."
    if downstage_tip:
        tip_name, tip = max(points.items(), key=lambda item: item[1][1])
        arms = [
            [point for name, point in points.items() if name != tip_name and point[0] < tip[0]],
            [point for name, point in points.items() if name != tip_name and point[0] > tip[0]],
        ]
    else:
        center_x = _centroid(points)[0]
        arms = [
            [point for point in points.values() if point[0] < center_x],
            [point for point in points.values() if point[0] > center_x],
        ]
    for arm in arms:
        if len(arm) < 2:
            return False, "V must have dancers on both arms."
    fits = [_fit_arm(arm) for arm in arms]
    if any(fit is None or fit[2] > tolerance_ft for fit in fits):
        return False, "V arm is not collinear within tolerance."
    if fits[0][0] * fits[1][0] >= 0:
        return False, "V arms do not converge toward a shared tip."
    if downstage_tip:
        center_x = (fits[0][1] - fits[1][1]) / (fits[1][0] - fits[0][0])
        intersection_y = fits[0][0] * center_x + fits[0][1]
        if math.hypot((tip[0] - center_x), (tip[1] - intersection_y)) > tolerance_ft:
            return False, "The downstage tip is not at the arm intersection."
        if any(point[1] > tip[1] + 1e-6 for point in points.values()):
            return False, "V tip is not the most downstage point."
    return True, ""


def _check_v_gaps(points, tolerance_ft):
    tip_name, tip = max(points.items(), key=lambda item: item[1][1])
    arms = [
        [point for name, point in points.items() if name != tip_name and point[0] < tip[0]],
        [point for name, point in points.items() if name != tip_name and point[0] > tip[0]],
    ]
    gaps = []
    for arm in arms:
        end = max(arm, key=lambda point: math.dist(point, tip))
        direction_length = math.dist(end, tip)
        direction = (
            (end[0] - tip[0]) / direction_length,
            (end[1] - tip[1]) / direction_length,
        )
        projections = sorted(
            (point[0] - tip[0]) * direction[0]
            + (point[1] - tip[1]) * direction[1]
            for point in [tip, *arm]
        )
        gaps.extend(right - left for left, right in zip(projections, projections[1:]))
    return max(gaps) - min(gaps) <= tolerance_ft


def _check_circle(state, points, tolerance_ft):
    if len(points) < 3:
        return False, "Circle requires at least three dancers."
    center = _centroid(points)
    stage_center = (state["stage"]["widthFt"] / 2, state["stage"]["depthFt"] / 2)
    if math.dist(center, stage_center) > tolerance_ft:
        return False, "Circle centroid is more than the allowed distance from stage center."
    angles = sorted(
        math.atan2(y - center[1], x - center[0]) % (2 * math.pi)
        for x, y in points.values()
    )
    gaps = [
        (angles[(index + 1) % len(angles)] - angle) % (2 * math.pi)
        for index, angle in enumerate(angles)
    ]
    if max(gaps) - min(gaps) > 0.12:
        return False, "Circle angular gaps are not even."
    return True, ""


def _check_x(points):
    center_x, center_y = _centroid(points)
    span_x = max(x for x, _ in points.values()) - min(x for x, _ in points.values())
    span_y = max(y for _, y in points.values()) - min(y for _, y in points.values())
    if span_x <= 0 or span_y <= 0:
        return False, "X has no diagonal extent."
    slope = span_y / span_x
    norm = math.sqrt(1 + slope * slope)
    distances = []
    for point in points.values():
        dx, dy = point[0] - center_x, point[1] - center_y
        distances.append(
            (
                abs(dy - slope * dx) / norm,
                abs(dy + slope * dx) / norm,
            )
        )
    tolerance = min(span_x, span_y) * 0.08
    on_first = [first for first, second in distances if first <= second and first <= tolerance]
    on_second = [second for first, second in distances if second < first and second <= tolerance]
    if len(on_first) < 2 or len(on_second) < 2:
        return False, "Dancers do not form two crossing diagonal arms."
    if max(min(first, second) for first, second in distances) > tolerance:
        return False, "Dancers are too far from the X diagonal arms."
    return True, ""


def _check_diamond(points):
    center_x, center_y = _centroid(points)
    radius_x = max(abs(x - center_x) for x, _ in points.values())
    radius_y = max(abs(y - center_y) for _, y in points.values())
    if radius_x <= 0 or radius_y <= 0:
        return False, "Diamond has no width or height."
    tolerance = min(radius_x, radius_y) * 0.1
    errors = [
        abs(abs(x - center_x) / radius_x + abs(y - center_y) / radius_y - 1)
        * min(radius_x, radius_y)
        for x, y in points.values()
    ]
    return (
        (True, "")
        if max(errors) <= tolerance
        else (False, "Dancers do not follow a diamond perimeter.")
    )


def _line_geometry(points):
    values = list(points.values())
    if len(values) < 2:
        return None
    first, second = max(
        (
            (first, second)
            for index, first in enumerate(values)
            for second in values[index + 1:]
        ),
        key=lambda pair: math.dist(*pair),
    )
    dx, dy = second[0] - first[0], second[1] - first[1]
    length = math.hypot(dx, dy)
    if length <= 1e-9:
        return None
    direction = (dx / length, dy / length)
    projections = sorted(
        (point[0] - first[0]) * direction[0]
        + (point[1] - first[1]) * direction[1]
        for point in values
    )
    residuals = [
        abs(
            (point[0] - first[0]) * -direction[1]
            + (point[1] - first[1]) * direction[0]
        )
        for point in values
    ]
    gaps = [
        right - left for left, right in zip(projections, projections[1:])
    ]
    return direction, max(residuals), gaps


def _principal_line_axis(points):
    center_x, center_y = _centroid(points)
    values = list(points.values())
    covariance_xx = sum((x - center_x) ** 2 for x, _ in values)
    covariance_yy = sum((y - center_y) ** 2 for _, y in values)
    covariance_xy = sum(
        (x - center_x) * (y - center_y) for x, y in values
    )
    angle = 0.5 * math.atan2(
        2 * covariance_xy, covariance_xx - covariance_yy
    )
    direction = (math.cos(angle), math.sin(angle))
    if direction[0] < 0:
        direction = (-direction[0], -direction[1])
    return direction


def _parallel_line_groups(points, direction, tolerance_ft):
    normal = (-direction[1], direction[0])
    projected = sorted(
        (
            point[0] * normal[0] + point[1] * normal[1],
            name,
            point,
        )
        for name, point in points.items()
    )
    groups = []
    for offset, name, point in projected:
        if not groups or offset - groups[-1]["anchor"] > tolerance_ft:
            groups.append({"anchor": offset, "members": []})
        groups[-1]["members"].append((name, point))
    return groups


def _failures_for_check(check, before_state, after_state, outcome, message):
    kind = check["type"]
    before = _positions(before_state)
    after = _positions(after_state)
    width = after_state["stage"]["widthFt"]
    depth = after_state["stage"]["depthFt"]
    names = {dancer["name"]: dancer for dancer in after_state["dancers"]}

    def fail(text):
        return [f"{kind}: {text}"]

    if kind == "count":
        expected = check["expected"]
        return [] if len(after_state["dancers"]) == expected else fail(
            f"expected {expected} dancers, got {len(after_state['dancers'])}."
        )
    if kind == "formation_count":
        expected = check["expected"]
        return [] if len(after_state["formations"]) == expected else fail(
            f"expected {expected} formations, got {len(after_state['formations'])}."
        )
    if kind == "stage_margins":
        wing = 4 if check.get("wings") else 0
        min_x, max_x = -wing, width + wing
        violations = [
            name for name, (x, y) in after.items()
            if x < min_x or x > max_x or y < 0 or y > depth
        ]
        return [] if not violations else fail(f"outside permitted stage margins: {', '.join(violations)}.")
    if kind == "min_spacing":
        limit = after_state["settings"]["minSpacingFt"]
        too_close = [
            (first, second)
            for index, first in enumerate(after)
            for second in list(after)[index + 1:]
            if math.dist(after[first], after[second]) < limit - 1e-6
        ]
        return [] if not too_close else fail(f"{len(too_close)} dancer pairs are closer than {limit:g} ft.")
    if kind in {"only_intended_moved", "nobody_else_moved"}:
        moved = _moved_names(before, after)
        target = check.get("dancers", check.get("except", []))
        if target == "all":
            allowed = set(before) & set(after)
        elif target == "front_row":
            rows = _row_groups(before)
            allowed = {name for name, _ in max(rows, key=lambda row: row["anchor"])["members"]}
        elif target == "back_row":
            rows = _row_groups(before)
            allowed = {name for name, _ in min(rows, key=lambda row: row["anchor"])["members"]}
        else:
            allowed = set(target)
        unexpected = moved - allowed if kind == "only_intended_moved" else moved - allowed
        if unexpected:
            return fail(f"unexpectedly moved: {', '.join(sorted(unexpected))}.")
        if kind == "only_intended_moved" and not moved:
            return fail("no intended dancer moved.")
        return []
    if kind == "equal_gaps":
        tolerance = check.get("toleranceFt", 0.1)
        scope = check.get("scope")
        groups = _row_groups(after)
        if scope in {"rows_and_columns", "rows"} and not _equal_gaps(groups, 0, tolerance):
            return fail("gaps within rows differ by more than tolerance.")
        if scope in {"rows_and_columns", "columns"} and not _equal_gaps(_column_groups(after), 1, tolerance):
            return fail("gaps within columns differ by more than tolerance.")
        if scope == "diagonals":
            valid, detail = _check_v(after, max(tolerance, 0.2), downstage_tip=True)
            if not valid:
                return fail(detail)
            return [] if _check_v_gaps(after, tolerance) else fail(
                "V-arm gaps differ by more than tolerance."
            )
        return []
    if kind == "windows":
        tolerance = check.get("toleranceFt", 0.2)
        rows = _row_groups(after)
        if len(rows) != check["rows"]:
            return fail(f"expected {check['rows']} rows, got {len(rows)}.")
        for previous, current in zip(rows, rows[1:]):
            previous_x = sorted(point[0] for _, point in previous["members"])
            current_x = sorted(point[0] for _, point in current["members"])
            previous_spacing = median(
                right - left
                for left, right in zip(previous_x, previous_x[1:])
            )
            current_spacing = median(
                right - left
                for left, right in zip(current_x, current_x[1:])
            )
            spacing = median([previous_spacing, current_spacing])
            if spacing <= 0:
                return fail("rows need positive horizontal dancer spacing.")
            phase = (current_x[0] - previous_x[0]) % spacing
            if abs(phase - spacing / 2) > tolerance:
                return fail("adjacent rows are not offset by half a dancer spacing.")
        if not _equal_gaps(rows, 0, tolerance):
            return fail("gaps within rows differ by more than tolerance.")
        row_gaps = [
            right - left
            for row in rows
            for left, right in zip(
                *(
                    [sorted(point[0] for _, point in row["members"])[:-1],
                     sorted(point[0] for _, point in row["members"])[1:]]
                )
            )
        ]
        if not row_gaps:
            return fail("rows need at least two dancers to check window spacing.")
        spacing = median(row_gaps)
        if max(row_gaps) - min(row_gaps) > tolerance:
            return fail("horizontal dancer spacing differs between rows.")
        center = _centroid(after)
        if math.dist(center, (width / 2, depth / 2)) > 1:
            return fail("formation centroid is more than 1 ft from stage center.")
        return []
    if kind == "diagonal_lines":
        tolerance = check.get("toleranceFt", 0.2)
        direction = _principal_line_axis(after)
        if min(abs(direction[0]), abs(direction[1])) < 0.2:
            return fail("line direction is horizontal or vertical, not diagonal.")
        groups = _parallel_line_groups(after, direction, 0.75)
        expected_lines = check["lines"]
        if len(groups) != expected_lines:
            return fail(f"expected {expected_lines} diagonal lines, got {len(groups)}.")
        line_sizes = [len(group["members"]) for group in groups]
        if max(line_sizes) - min(line_sizes) > 1:
            return fail("dancers are not distributed evenly across the diagonal lines.")
        line_directions = []
        for index, group in enumerate(groups, 1):
            line = dict(group["members"])
            geometry = _line_geometry(line)
            if geometry is None:
                return fail(f"diagonal line {index} has fewer than two dancers.")
            line_direction, residual, gaps = geometry
            if residual > tolerance:
                return fail(f"diagonal line {index} is not straight within tolerance.")
            if gaps and max(gaps) - min(gaps) > tolerance:
                return fail(f"diagonal line {index} has uneven dancer spacing.")
            if check.get("direction") == "downstage_right" and (
                line_direction[0] * line_direction[1] <= 0
            ):
                return fail(f"diagonal line {index} runs in the wrong direction.")
            if check.get("direction") == "downstage_left" and (
                line_direction[0] * line_direction[1] >= 0
            ):
                return fail(f"diagonal line {index} runs in the wrong direction.")
            line_directions.append(line_direction)
        if len(line_directions) > 1 and any(
            abs(
                first[0] * second[1] - first[1] * second[0]
            ) > 0.03
            for index, first in enumerate(line_directions)
            for second in line_directions[index + 1:]
        ):
            return fail("diagonal lines are not parallel.")
        offsets = [group["anchor"] for group in groups]
        line_gaps = [right - left for left, right in zip(offsets, offsets[1:])]
        if line_gaps and max(line_gaps) - min(line_gaps) > tolerance:
            return fail("parallel diagonal lines are not evenly spaced.")
        if check.get("centered"):
            center = _centroid(after)
            if math.dist(center, (width / 2, depth / 2)) > 1:
                return fail("formation centroid is more than 1 ft from stage center.")
        return []
    if kind == "rotate_steps":
        if not before or set(before) != set(after):
            return fail("rotation changed the dancer set.")
        selected = check.get("dancers", list(before))
        if len(selected) < 3 or any(name not in before for name in selected):
            return fail("rotation needs a valid ring of at least three dancers.")
        center = _centroid({name: before[name] for name in selected})
        ordered = sorted(
            selected,
            key=lambda name: math.atan2(
                before[name][1] - center[1],
                before[name][0] - center[0],
            ),
        )
        offset = check["steps"] * (
            1 if check.get("direction") == "clockwise" else -1
        )
        for index, name in enumerate(ordered):
            expected = before[ordered[(index + offset) % len(ordered)]]
            if math.dist(after[name], expected) > check.get("toleranceFt", 0.1):
                return fail(
                    f"{name} did not move exactly {check['steps']} ring positions "
                    f"{check['direction']}."
                )
        return []
    if kind == "leaders_front":
        orientation = check.get("orientation")
        groups = (
            _column_groups(after)
            if orientation == "columns"
            else _row_groups(after)
            if orientation == "rows"
            else []
        )
        leaders = check.get("leaders", [])
        if not groups or len(groups) != len(leaders):
            return fail(
                f"expected one named leader for each {orientation[:-1] if orientation else 'formation'}."
            )
        for leader, group in zip(leaders, groups):
            names_in_group = {name for name, _point in group["members"]}
            if leader not in names_in_group:
                return fail(f"{leader} is not in the expected {orientation[:-1]}.")
            leader_y = after[leader][1]
            if abs(leader_y - max(point[1] for _name, point in group["members"])) > 0.1:
                return fail(f"{leader} is not at the front of its {orientation[:-1]}.")
        return []
    if kind == "layout":
        layout = check["kind"]
        if layout in {"grid", "rows"}:
            rows = _row_groups(after)
            if check.get("rows") is not None and len(rows) != check["rows"]:
                return fail(f"expected {check['rows']} rows, got {len(rows)}.")
            if check.get("columns") is not None and any(
                len(row["members"]) != check["columns"] for row in rows
            ):
                return fail(f"not every row has {check['columns']} dancers.")
            if check.get("centered"):
                center = _centroid(after)
                if math.dist(center, (width / 2, depth / 2)) > 1:
                    return fail("formation centroid is more than 1 ft from stage center.")
            if check.get("row_sizes") is not None:
                sizes = [len(row["members"]) for row in rows]
                if sizes != check["row_sizes"]:
                    return fail(
                        f"expected row sizes {check['row_sizes']}, got {sizes}."
                    )
            if check.get("center_each_row"):
                formation_center_x = _centroid(after)[0]
                off_center = [
                    index + 1
                    for index, row in enumerate(rows)
                    if abs(
                        sum(point[0] for _name, point in row["members"])
                        / len(row["members"])
                        - formation_center_x
                    ) > 0.1
                ]
                if off_center:
                    return fail(
                        f"rows are not horizontally centered: {off_center}."
                    )
        elif layout == "columns":
            columns = _column_groups(after)
            if check.get("columns") is not None and len(columns) != check["columns"]:
                return fail(
                    f"expected {check['columns']} columns, got {len(columns)}."
                )
        elif layout == "line":
            rows = _row_groups(after)
            columns = _column_groups(after)
            if len(rows) != 1 and len(columns) != 1:
                return fail("dancers do not form one line.")
        elif layout == "circle":
            ok, detail = _check_circle(after_state, after, 1)
            return [] if ok else fail(detail)
        elif layout == "diamond":
            ok, detail = _check_diamond(after)
            return [] if ok else fail(detail)
        elif layout == "x":
            ok, detail = _check_x(after)
            return [] if ok else fail(detail)
        return []
    if kind == "axis_only":
        if not before or set(before) != set(after):
            return fail("axis transform changed the dancer set.")
        axis = check["axis"]
        other_axis = 1 if axis == "x" else 0
        tolerance = check.get("toleranceFt", 0.1)
        if axis not in {"x", "y"}:
            return fail(f"unsupported axis {axis}.")
        if any(
            abs(after[name][other_axis] - before[name][other_axis]) > tolerance
            for name in before
        ):
            return fail(f"the {('y' if axis == 'x' else 'x')} coordinates changed.")
        before_values = [point[0 if axis == "x" else 1] for point in before.values()]
        after_values = [point[0 if axis == "x" else 1] for point in after.values()]
        before_span = max(before_values) - min(before_values)
        after_span = max(after_values) - min(after_values)
        if check.get("change") == "expand" and after_span <= before_span + 0.05:
            return fail(f"{axis} spread did not increase.")
        if check.get("change") == "contract_center":
            center = width / 2 if axis == "x" else depth / 2
            before_distance = sum(abs(value - center) for value in before_values)
            after_distance = sum(abs(value - center) for value in after_values)
            if after_distance >= before_distance - 0.05:
                return fail(f"{axis} positions did not move closer to stage center.")
        return []
    if kind == "triangle_rows":
        rows = sorted(_row_groups(after), key=lambda row: row["anchor"], reverse=True)
        sizes = [len(row["members"]) for row in rows]
        if sizes != check["row_sizes"]:
            return fail(
                f"expected front-to-back triangle rows {check['row_sizes']}, got {sizes}."
            )
        formation_center_x = _centroid(after)[0]
        if any(
            abs(
                sum(point[0] for _name, point in row["members"])
                / len(row["members"])
                - formation_center_x
            ) > 0.1
            for row in rows
        ):
            return fail("triangle rows are not centered.")
        leader = check.get("leader")
        if leader not in after:
            return fail(f"{leader} is missing.")
        if check.get("apex") == "downstage":
            valid_apex = after[leader][1] >= max(point[1] for point in after.values()) - 0.05
        else:
            valid_apex = after[leader][1] <= min(point[1] for point in after.values()) + 0.05
        return [] if valid_apex else fail(f"{leader} is not at the triangle apex.")
    if kind == "v_arms":
        if isinstance(check.get("dancers"), list):
            missing = set(check["dancers"]) - set(after)
            if missing:
                return fail(f"missing selected dancers: {', '.join(sorted(missing))}.")
            after = {name: after[name] for name in check["dancers"]}
        ok, detail = _check_v(
            after,
            check.get("toleranceFt", 0.2),
            downstage_tip=check.get("downstage_tip", False),
        )
        if not ok:
            return fail(detail)
        return [] if _check_v_gaps(after, 0.1) else fail(
            "V-arm gaps differ by more than 0.1 ft."
        )
    if kind == "circle":
        ok, detail = _check_circle(after_state, after, check.get("centroidToleranceFt", 1))
        return [] if ok else fail(detail)
    if kind == "rings":
        center = _centroid(after)
        radial = sorted(
            (math.dist(center, point), name, point)
            for name, point in after.items()
        )
        radii = [radius for radius, _name, _point in radial]
        if check.get("count", 2) != 2 or len(radii) < 6:
            return fail("ring check requires two rings and at least six dancers.")
        gaps = [
            (radii[index + 1] - radii[index], index)
            for index in range(len(radii) - 1)
        ]
        largest, split = max(gaps)
        inner = radial[:split + 1]
        outer = radial[split + 1:]
        if min(len(inner), len(outer)) < 3:
            return fail("each ring must contain at least three dancers.")
        ring_angles = []
        for ring in (inner, outer):
            angles = sorted(
                math.atan2(point[1] - center[1], point[0] - center[0])
                % (2 * math.pi)
                for _radius, _name, point in ring
            )
            angular_gaps = [
                (angles[(index + 1) % len(angles)] - angle) % (2 * math.pi)
                for index, angle in enumerate(angles)
            ]
            if max(angular_gaps) - min(angular_gaps) > 0.12:
                return fail("ring angular spacing is not even.")
            step = 2 * math.pi / len(angles)
            ring_angles.append((min(angle % step for angle in angles), step))
        inner_phase, inner_step = ring_angles[0]
        outer_phase, _outer_step = ring_angles[1]
        phase_error = (inner_phase - outer_phase - inner_step / 2) % inner_step
        phase_error = min(phase_error, inner_step - phase_error)
        if phase_error > 0.12:
            return fail("inner ring is not offset by half an angular step.")
        inner_points = [point for _radius, _name, point in inner]
        inner_spacing = median(
            min(
                math.dist(point, other)
                for other_index, other in enumerate(inner_points)
                if other_index != index
            )
            for index, point in enumerate(inner_points)
        )
        if largest < 1.5 * inner_spacing - 0.1:
            return fail("ring separation is less than 1.5 times typical spacing.")
        min_spacing = after_state["settings"]["minSpacingFt"]
        if any(
            math.dist(first, second) < min_spacing - 1e-6
            for index, first in enumerate(after.values())
            for second in list(after.values())[index + 1:]
        ):
            return fail("ring dancers violate minimum spacing.")
        return []
    if kind in {"centroid_moved_toward_stage_center", "formation_compacted", "formation_expanded"}:
        if not before or not after:
            return fail("cannot compare empty formation.")
        before_center = _centroid(before)
        after_center = _centroid(after)
        stage_center = (width / 2, depth / 2)
        if kind == "centroid_moved_toward_stage_center":
            bdist, adist = math.dist(before_center, stage_center), math.dist(after_center, stage_center)
            return [] if adist < bdist - 0.05 else fail("centroid did not move closer to stage center.")
        before_span = math.hypot(
            max(x for x, _ in before.values()) - min(x for x, _ in before.values()),
            max(y for _, y in before.values()) - min(y for _, y in before.values()),
        )
        after_span = math.hypot(
            max(x for x, _ in after.values()) - min(x for x, _ in after.values()),
            max(y for _, y in after.values()) - min(y for _, y in after.values()),
        )
        valid = after_span < before_span - 0.05 if kind == "formation_compacted" else after_span > before_span + 0.05
        return [] if valid else fail("formation extent did not change in the requested direction.")
    if kind == "region":
        target_names = check.get("dancers", "all")
        if target_names == "all":
            target_names = list(after)
        selected = [after[name] for name in target_names if name in after]
        if not selected:
            return fail("no target dancers found.")
        center_x, center_y = width / 2, depth / 2
        region = check["region"]
        selected_center = _centroid(
            {name: after[name] for name in target_names if name in after}
        )
        valid = (
            selected_center[0] > center_x if region == "stage_left" else
            selected_center[0] < center_x if region == "stage_right" else
            selected_center[1] < center_y if region == "upstage" else
            selected_center[1] > center_y if region == "downstage" else
            math.dist(selected_center, (center_x, center_y)) <= 1
        )
        return [] if valid else fail(f"target dancers are not in {region}.")
    if kind == "row_shift":
        row_names = check.get("row", "front_row")
        original_rows = _row_groups(before)
        row = max(original_rows, key=lambda item: item["anchor"]) if row_names == "front_row" else min(original_rows, key=lambda item: item["anchor"])
        names_in_row = [name for name, _ in row["members"] if name in after]
        delta = sum(after[name][1] - before[name][1] for name in names_in_row) / max(1, len(names_in_row))
        if check.get("distanceFt") is not None:
            expected = check["distanceFt"]
            tolerance = check.get("toleranceFt", 0.1)
            return [] if abs(delta - expected) <= tolerance else fail(
                f"row moved {delta:.2f} ft; expected {expected:.2f} ft."
            )
        return [] if delta > 0.05 else fail("front row did not move downstage.")
    if kind == "movement_distance":
        name = check["name"]
        if name not in before or name not in after:
            return fail(f"{name} is missing.")
        dx = after[name][0] - before[name][0]
        dy = after[name][1] - before[name][1]
        actual = math.hypot(dx, dy)
        expected = check["distanceFt"]
        tolerance = check.get("toleranceFt", 0.1)
        if abs(actual - expected) > tolerance:
            return fail(f"{name} moved {actual:.2f} ft; expected {expected:.2f} ft.")
        direction = check.get("direction")
        if direction == "stage_right" and dx >= 0:
            return fail(f"{name} did not move toward stage right.")
        if direction == "stage_left" and dx <= 0:
            return fail(f"{name} did not move toward stage left.")
        if direction == "upstage" and dy >= 0:
            return fail(f"{name} did not move upstage.")
        if direction == "downstage" and dy <= 0:
            return fail(f"{name} did not move downstage.")
        return []
    if kind == "swap":
        first, second = check["dancers"]
        swapped = first in before and second in before and first in after and second in after
        swapped = swapped and math.dist(before[first], after[second]) < 0.05 and math.dist(before[second], after[first]) < 0.05
        return [] if swapped else fail(f"{first} and {second} did not exchange positions.")
    if kind == "named_tip":
        name = check["name"]
        if name not in after:
            return fail(f"{name} is missing.")
        return [] if after[name][1] >= max(y for _, y in after.values()) - 0.05 else fail(f"{name} is not the downstage tip.")
    if kind == "absent":
        name = check["name"]
        return [] if name not in names else fail(f"{name} remains in the roster.")
    if kind == "unsupported_message":
        return (
            []
            if check["term"].casefold() in message.casefold()
            and "can't do that yet" in message.casefold()
            else fail(f"response does not clearly identify unsupported {check['term']}.")
        )
    if kind == "color":
        row = check.get("dancers")
        if row == "back_row":
            row_group = min(_row_groups(after), key=lambda item: item["anchor"])
        else:
            row_group = max(_row_groups(after), key=lambda item: item["anchor"])
        selected = {name for name, _ in row_group["members"]}
        wrong = [name for name in selected if names[name].get("color") != check["color"]]
        return [] if not wrong else fail(f"expected {check['color']} for {', '.join(wrong)}.")
    if kind in {"unchanged", "rejected", "refused", "clarification", "clarification_or_refusal", "rejected_or_refused", "human_message"}:
        unchanged = before_state == after_state
        if kind == "unchanged":
            return [] if unchanged else fail("state changed despite a no-change outcome.")
        if kind == "human_message":
            return [] if isinstance(message, str) and bool(message.strip()) else fail("response has no human-readable message.")
        if kind == "rejected":
            return [] if outcome == "rejected" else fail(f"expected rejection, got {outcome}.")
        if kind == "refused":
            return [] if outcome == "refusal" else fail(f"expected refusal, got {outcome}.")
        if kind == "clarification":
            return [] if outcome == "clarification" else fail(f"expected clarification, got {outcome}.")
        if kind == "clarification_or_refusal":
            return [] if outcome in {"clarification", "refusal"} else fail(f"expected clarification or refusal, got {outcome}.")
        return [] if outcome in {"rejected", "refusal"} else fail(f"expected rejection or refusal, got {outcome}.")
    return fail("unknown check type.")


def run_checks(case, before_state, after_state, outcome="accepted", message=""):
    """Return all failed checks, including stage bounds and spacing for every case."""
    failures = []
    expected_outcome = case.get("expected_outcome")
    allowed_outcomes = (
        expected_outcome
        if isinstance(expected_outcome, list)
        else [expected_outcome]
    )
    if outcome not in allowed_outcomes:
        failures.append(
            f"expected_outcome: expected {allowed_outcomes}, got {outcome}."
        )
    for check in case["checks"]:
        failures.extend(
            _failures_for_check(check, before_state, after_state, outcome, message)
        )
    if not any(check["type"] == "human_message" for check in case["checks"]):
        failures.extend(
            _failures_for_check(
                {"type": "human_message"},
                before_state,
                after_state,
                outcome,
                message,
            )
        )
    if outcome == "accepted":
        failures.extend(
            _failures_for_check(
                {"type": "stage_margins", "wings": False},
                before_state,
                after_state,
                outcome,
                message,
            )
        )
        failures.extend(
            _failures_for_check(
                {"type": "min_spacing"},
                before_state,
                after_state,
                outcome,
                message,
            )
        )
    return failures
