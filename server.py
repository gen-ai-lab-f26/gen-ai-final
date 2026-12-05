import json
import math
import os
import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-4o-mini"
MAX_REQUEST_BYTES = 2_000_000
MAX_RESPONSE_BYTES = 1_000_000
MAX_OPERATION_COUNT = 50
MAX_OPERATION_NUMBER = 1_000
ALLOWED_COLOR_IDS = {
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
}
SELECTOR_NAMES = {
    "all",
    "selected",
    "front row",
    "back row",
    "left half",
    "right half",
    "inner ring",
    "outer ring",
}
MODEL_FORMAT_ERROR = "The AI's reply wasn't in the expected format, try rephrasing"
_UNPARSED = object()


class EditRequestError(ValueError):
    pass


class ModelResponseError(ValueError):
    pass


class ModelServiceError(RuntimeError):
    pass


def load_dotenv(path):
    path = Path(path)
    if not path.exists():
        return

    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"Invalid .env entry on line {line_number}.")
        name, value = line.split("=", 1)
        name = name.strip()
        value = value.strip()
        if not name or not name.replace("_", "a").isalnum() or name[0].isdigit():
            raise ValueError(f"Invalid .env variable name on line {line_number}.")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if name not in os.environ:
            os.environ[name] = value


def _finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_edit_request(payload):
    if not isinstance(payload, dict):
        raise EditRequestError("Request body must be a JSON object.")

    state = payload.get("state")
    if not isinstance(state, dict):
        raise EditRequestError("state must be an object.")
    stage = state.get("stage")
    if not isinstance(stage, dict):
        raise EditRequestError("state.stage must be an object.")
    width = stage.get("widthFt")
    depth = stage.get("depthFt")
    if not _finite_number(width) or not _finite_number(depth) or width <= 0 or depth <= 0:
        raise EditRequestError("Stage dimensions must be finite positive numbers.")

    dancers = state.get("dancers")
    if not isinstance(dancers, list) or not 1 <= len(dancers) <= 30:
        raise EditRequestError("state.dancers must contain between 1 and 30 dancers.")
    dancer_ids = set()
    dancer_names = set()
    for dancer in dancers:
        if not isinstance(dancer, dict):
            raise EditRequestError("Each dancer must be an object.")
        dancer_id = dancer.get("id")
        if not isinstance(dancer_id, str) or not dancer_id or dancer_id in dancer_ids:
            raise EditRequestError("Dancer ids must be unique non-empty strings.")
        name = dancer.get("name")
        if not isinstance(name, str) or not name.strip() or not isinstance(dancer.get("color"), str):
            raise EditRequestError("Each dancer must include its current name and color.")
        if name in dancer_names:
            raise EditRequestError(f"Dancer names must be unique for AI edits: {name}.")
        dancer_ids.add(dancer_id)
        dancer_names.add(name)

    formations = state.get("formations")
    if not isinstance(formations, list) or not formations:
        raise EditRequestError("state.formations must contain at least one formation.")
    formation_index = payload.get("formationIndex")
    if (
        not isinstance(formation_index, int)
        or isinstance(formation_index, bool)
        or not 0 <= formation_index < len(formations)
    ):
        raise EditRequestError("formationIndex is outside the available formations.")

    formation = formations[formation_index]
    if not isinstance(formation, dict) or not isinstance(formation.get("positions"), dict):
        raise EditRequestError("The selected formation must contain positions.")
    for dancer_id in dancer_ids:
        position = formation["positions"].get(dancer_id)
        if (
            not isinstance(position, dict)
            or not _finite_number(position.get("x"))
            or not _finite_number(position.get("y"))
        ):
            raise EditRequestError(f"The selected formation is missing a valid position for {dancer_id}.")
    selected_dancer_ids = payload.get("selectedDancerIds", [])
    if not isinstance(selected_dancer_ids, list) or any(
        not isinstance(dancer_id, str) or dancer_id not in dancer_ids
        for dancer_id in selected_dancer_ids
    ):
        raise EditRequestError("selectedDancerIds must contain valid roster ids.")
    if len(set(selected_dancer_ids)) != len(selected_dancer_ids):
        raise EditRequestError("selectedDancerIds must not repeat ids.")

    instruction = payload.get("instruction")
    if not isinstance(instruction, str) or not instruction.strip():
        raise EditRequestError("instruction must not be empty.")
    if len(instruction) > 2_000:
        raise EditRequestError("instruction must be 2,000 characters or fewer.")

    layout_context = payload.get("layoutContext")
    _validate_layout_context(layout_context, stage)
    return state, formation_index, instruction.strip(), layout_context


def _validate_layout_context(context, stage):
    if not isinstance(context, dict):
        raise EditRequestError("layoutContext must be an object.")
    for point_name in ("centroid",):
        point = context.get(point_name)
        if (
            not isinstance(point, dict)
            or not _finite_number(point.get("xFt"))
            or not _finite_number(point.get("yFt"))
        ):
            raise EditRequestError(f"layoutContext.{point_name} must contain finite xFt and yFt.")
    for bounds_name in ("boundingBox", "allowedArea"):
        bounds = context.get(bounds_name)
        if not isinstance(bounds, dict):
            raise EditRequestError(f"layoutContext.{bounds_name} must be an object.")
        for coordinate in ("minXFt", "maxXFt", "minYFt", "maxYFt"):
            if not _finite_number(bounds.get(coordinate)):
                raise EditRequestError(
                    f"layoutContext.{bounds_name}.{coordinate} must be finite."
                )
        if bounds["minXFt"] > bounds["maxXFt"] or bounds["minYFt"] > bounds["maxYFt"]:
            raise EditRequestError(f"layoutContext.{bounds_name} bounds are invalid.")
        for size_name, lower_name, upper_name in (
            ("widthFt", "minXFt", "maxXFt"),
            ("heightFt", "minYFt", "maxYFt"),
        ):
            size = bounds.get(size_name)
            if (
                not _finite_number(size)
                or size < 0
                or abs(size - (bounds[upper_name] - bounds[lower_name])) > 1e-6
            ):
                raise EditRequestError(
                    f"layoutContext.{bounds_name}.{size_name} does not match its bounds."
                )
    if not _finite_number(context.get("medianNearestNeighborFt")) or context[
        "medianNearestNeighborFt"
    ] < 0:
        raise EditRequestError("layoutContext.medianNearestNeighborFt must be nonnegative.")
    for count_name in ("rowCount", "columnCount"):
        count = context.get(count_name)
        if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 30:
            raise EditRequestError(f"layoutContext.{count_name} must be an integer from 1 to 30.")
    allowed_area = context["allowedArea"]
    if (
        allowed_area["minXFt"] < 0
        or allowed_area["maxXFt"] > stage["widthFt"]
        or allowed_area["minYFt"] < 0
        or allowed_area["maxYFt"] > stage["depthFt"]
    ):
        raise EditRequestError("layoutContext.allowedArea must be within the stage.")


def _validate_operation_number(value, name, minimum=-MAX_OPERATION_NUMBER, maximum=MAX_OPERATION_NUMBER):
    if not _finite_number(value) or not minimum <= value <= maximum:
        raise ModelResponseError(
            f"{name} must be a finite number between {minimum} and {maximum}."
        )


def _validate_operation_dancers(value, dancer_names, operation_name, selected_names=None):
    if isinstance(value, str):
        if value not in SELECTOR_NAMES:
            raise ModelResponseError(
                f"{operation_name}.dancers must be a supported selector or explicit name list."
            )
        if value == "selected" and not selected_names:
            raise ModelResponseError(
                f"{operation_name}.dancers uses selected, but no dancers are selected."
            )
        if value in {"inner ring", "outer ring"} and len(dancer_names) < 6:
            raise ModelResponseError(
                f"{operation_name}.dancers cannot select rings with fewer than six dancers."
            )
        return
    if not isinstance(value, list) or not 1 <= len(value) <= 30:
        raise ModelResponseError(
            f"{operation_name}.dancers must be a selector or a list of 1 to 30 names."
        )
    if any(not isinstance(name, str) or name not in dancer_names for name in value):
        raise ModelResponseError(f"{operation_name}.dancers contains an unknown dancer name.")
    if len(set(value)) != len(value):
        raise ModelResponseError(f"{operation_name}.dancers must not repeat dancer names.")


def _contains_raw_coordinates(value):
    coordinate_keys = {
        "x",
        "y",
        "xft",
        "yft",
        "dxft",
        "dyft",
        "frompoint",
        "topoint",
        "coordinates",
        "positions",
    }
    if isinstance(value, dict):
        return any(
            key.lower() in coordinate_keys
            or (
                key.lower() in {"position", "point", "center", "origin", "location"}
                and isinstance(nested, (dict, list))
            )
            or _contains_raw_coordinates(nested)
            for key, nested in value.items()
            if isinstance(key, str)
        )
    if isinstance(value, list):
        return any(_contains_raw_coordinates(item) for item in value)
    return False


def _validate_operation_point(point, name):
    if not isinstance(point, dict) or set(point) != {"x", "y"}:
        raise ModelResponseError(f"{name} must contain only x and y coordinates in feet.")
    _validate_operation_number(point["x"], f"{name}.x")
    _validate_operation_number(point["y"], f"{name}.y")


def _line_spans_multiple_rows(dancer_names, state, formation_index, tolerance_ft=2):
    formation = state["formations"][formation_index]
    dancer_ids_by_name = {dancer["name"]: dancer["id"] for dancer in state["dancers"]}
    depth_ft = state["stage"]["depthFt"]
    row_anchors = []
    row_positions = sorted(
        formation["positions"][dancer_ids_by_name[name]]["y"] * depth_ft
        for name in dancer_names
    )
    for y_ft in row_positions:
        if not row_anchors or y_ft - row_anchors[-1] > tolerance_ft:
            row_anchors.append(y_ft)
            if len(row_anchors) > 1:
                return True
    return False


def validate_model_edit(
    result,
    state,
    formation_index,
    instruction="",
    selected_dancer_names=None,
):
    if not isinstance(result, dict):
        raise ModelResponseError("The model response must be a JSON object.")
    if _contains_raw_coordinates(result):
        raise ModelResponseError("Model replies must not contain raw coordinates.")
    operations = result.get("ops")
    explanation = result.get("explanation", "")
    if not isinstance(operations, list) or len(operations) > MAX_OPERATION_COUNT:
        raise ModelResponseError(f"ops must be an array of at most {MAX_OPERATION_COUNT} operations.")
    if not isinstance(explanation, str):
        raise ModelResponseError("explanation must be a string when provided.")

    dancer_names = {dancer["name"] for dancer in state["dancers"]}
    selected_names = set(selected_dancer_names or [])
    if not selected_names.issubset(dancer_names):
        raise ModelResponseError("The selected dancers must be present in the roster.")
    allowed_shapes = {"x", "v", "circle", "diamond", "line", "grid"}
    allowed_regions = {"stage_left", "stage_right", "upstage", "downstage", "center"}
    for index, operation in enumerate(operations, 1):
        if not isinstance(operation, dict) or not isinstance(operation.get("op"), str):
            raise ModelResponseError(f"Operation {index} must be an object with an op name.")
        operation_name = operation["op"]
        operation_keys = {
            "swap": ({"op", "a", "b"}, set()),
            "move_group_to": ({"op", "dancers", "region"}, set()),
            "layout": (
                {"op", "kind", "dancers"},
                {"rows", "cols", "perRow", "spacingFt", "extent", "anchor"},
            ),
            "distribute_rows": ({"op", "dancers"}, {"toleranceFt"}),
            "distribute_columns": ({"op", "dancers"}, {"toleranceFt"}),
            "v": ({"op", "dancers"}, {"openingAngleDeg", "tip"}),
            "tidy": ({"op", "dancers", "shape"}, set()),
            "scale": ({"op", "dancers", "factor"}, {"about"}),
            "compact": ({"op", "dancers"}, set()),
            "rings": ({"op", "dancers"}, {"count"}),
            "remove_dancers": ({"op", "dancers"}, set()),
            "add_dancers": ({"op", "count"}, {"names"}),
            "add_formation": ({"op"}, {"copyFrom", "name", "position"}),
            "set_color": ({"op", "dancers", "color"}, set()),
        }.get(operation_name)
        if operation_keys is None:
            raise ModelResponseError(f"Operation {index} uses unknown op {operation_name!r}.")
        required_keys, optional_keys = operation_keys
        if not required_keys.issubset(operation) or not set(operation).issubset(
            required_keys | optional_keys
        ):
            raise ModelResponseError(
                f"Operation {index} ({operation_name}) has missing or unsupported parameters."
            )
        if "dancers" in operation:
            _validate_operation_dancers(
                operation["dancers"],
                dancer_names,
                f"Operation {index}",
                selected_names,
            )

        if operation_name == "swap":
            if (
                not isinstance(operation["a"], str)
                or not isinstance(operation["b"], str)
                or operation["a"] not in dancer_names
                or operation["b"] not in dancer_names
            ):
                raise ModelResponseError(f"Operation {index} swap names unknown dancers.")
            if operation["a"] == operation["b"]:
                raise ModelResponseError(f"Operation {index} swap requires two different dancers.")
        elif operation_name == "move_group_to":
            if not isinstance(operation["region"], str) or operation["region"] not in allowed_regions:
                raise ModelResponseError(f"Operation {index} has an unsupported region.")
        elif operation_name == "layout":
            selector = operation["dancers"]
            names = (
                selector
                if isinstance(selector, list)
                else list(dancer_names)
                if selector == "all"
                else list(selected_names)
                if selector == "selected"
                else None
            )
            allowed_kinds = {
                "grid", "rows", "circle", "arc", "wedge", "v", "diamond", "x", "line"
            }
            if not isinstance(operation["kind"], str) or operation["kind"] not in allowed_kinds:
                raise ModelResponseError(f"Operation {index} has an unsupported layout kind.")
            if operation["kind"] == "grid":
                for key in ("rows", "cols"):
                    value = operation.get(key)
                    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 30:
                        raise ModelResponseError(f"Operation {index} grid {key} must be from 1 to 30.")
                if names is not None and operation["rows"] * operation["cols"] != len(names):
                    raise ModelResponseError(
                        f"Operation {index} grid has "
                        f"{operation['rows'] * operation['cols']} slots but "
                        f"{len(names)} dancers were selected."
                    )
                if "perRow" in operation:
                    raise ModelResponseError(f"Operation {index} grid does not use perRow.")
            elif operation["kind"] == "rows":
                if "rows" not in operation and "perRow" not in operation:
                    raise ModelResponseError(f"Operation {index} rows layout needs rows or perRow.")
                for key in ("rows", "perRow"):
                    if key in operation and (
                        not isinstance(operation[key], int)
                        or isinstance(operation[key], bool)
                        or not 1 <= operation[key] <= 30
                    ):
                        raise ModelResponseError(f"Operation {index} {key} must be from 1 to 30.")
                if "cols" in operation:
                    raise ModelResponseError(f"Operation {index} rows layout does not use cols.")
            elif any(key in operation for key in ("rows", "cols", "perRow")):
                raise ModelResponseError(
                    f"Operation {index} layout dimensions are only valid for grid or rows."
                )
            if "spacingFt" in operation:
                _validate_operation_number(
                    operation["spacingFt"], f"Operation {index} spacingFt", minimum=0
                )
                if operation["spacingFt"] == 0:
                    raise ModelResponseError(f"Operation {index} spacingFt must be positive.")
            if "extent" in operation:
                if not isinstance(operation["extent"], str) or operation["extent"] not in {
                    "current", "wide", "tight"
                }:
                    raise ModelResponseError(
                        f"Operation {index} extent must be current, wide, or tight."
                    )
                if operation["extent"] == "wide" and not _requests_wide_extent(instruction):
                    raise ModelResponseError(
                        f"Operation {index} may use extent wide only when the request clearly "
                        "asks to spread out or use the whole stage."
                    )
            if "anchor" in operation and (
                not isinstance(operation["anchor"], str)
                or operation["anchor"] not in {
                    "current", "upstage", "downstage", "stage_left", "stage_right", "center"
                }
            ):
                raise ModelResponseError(f"Operation {index} has an unsupported layout anchor.")
        elif operation_name in {"distribute_rows", "distribute_columns"}:
            if "toleranceFt" in operation:
                _validate_operation_number(
                    operation["toleranceFt"],
                    f"Operation {index} toleranceFt",
                    minimum=0,
                    maximum=20,
                )
        elif operation_name == "v":
            _validate_operation_number(
                operation.get("openingAngleDeg", 90),
                f"Operation {index} openingAngleDeg",
                minimum=10,
                maximum=170,
            )
            if not isinstance(operation.get("tip", "downstage"), str) or operation.get(
                "tip", "downstage"
            ) not in {"downstage", "upstage"}:
                raise ModelResponseError(
                    f"Operation {index} tip must be downstage or upstage."
                )
        elif operation_name == "tidy":
            if not isinstance(operation["shape"], str) or operation["shape"] not in {
                "v", "line", "circle", "x", "diamond", "grid"
            }:
                raise ModelResponseError(f"Operation {index} uses an unsupported tidy shape.")
        elif operation_name == "scale":
            _validate_operation_number(
                operation["factor"], f"Operation {index} factor", minimum=0.1, maximum=4
            )
            if not isinstance(operation.get("about", "centroid"), str) or operation.get(
                "about", "centroid"
            ) not in {"centroid", "stage center"}:
                raise ModelResponseError(
                    f"Operation {index} about must be centroid or stage center."
                )
        elif operation_name == "rings":
            count = operation.get("count", 2)
            if not isinstance(count, int) or isinstance(count, bool) or not 2 <= count <= 10:
                raise ModelResponseError(f"Operation {index} rings count must be from 2 to 10.")
            selector = operation["dancers"]
            selected_count = (
                len(selector)
                if isinstance(selector, list)
                else len(dancer_names)
                if selector == "all"
                else len(selected_names)
                if selector == "selected"
                else None
            )
            if selected_count is not None and selected_count < 3 * count:
                raise ModelResponseError(
                    f"Operation {index} rings need at least three dancers per ring."
                )
        elif operation_name == "add_dancers":
            count = operation["count"]
            if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 30:
                raise ModelResponseError(f"Operation {index} count must be from 1 to 30.")
            if "names" in operation:
                names = operation["names"]
                normalized_names = (
                    [name.strip() for name in names]
                    if isinstance(names, list) and all(isinstance(name, str) for name in names)
                    else []
                )
                if (
                    not isinstance(names, list)
                    or len(names) != count
                    or len(normalized_names) != count
                    or any(not name for name in normalized_names)
                    or len(set(normalized_names)) != len(normalized_names)
                    or set(normalized_names) & dancer_names
                ):
                    raise ModelResponseError(
                        f"Operation {index} names must be unique new dancer names matching count."
                    )
                dancer_names.update(normalized_names)
            else:
                for _ in range(min(count, max(0, 30 - len(dancer_names)))):
                    candidate_number = 1
                    candidate = f"Dancer {candidate_number}"
                    while candidate in dancer_names:
                        candidate_number += 1
                        candidate = f"Dancer {candidate_number}"
                    dancer_names.add(candidate)
        elif operation_name == "add_formation":
            if operation.get("copyFrom", "current") != "current":
                raise ModelResponseError(f"Operation {index} copyFrom must be current.")
            if operation.get("position", "after current") != "after current":
                raise ModelResponseError(f"Operation {index} position must be after current.")
            name = operation.get("name")
            if name is not None and (
                not isinstance(name, str) or not name.strip() or len(name.strip()) > 60
            ):
                raise ModelResponseError(
                    f"Operation {index} name must be 1 to 60 non-empty characters."
                )
        elif operation_name == "set_color":
            if not isinstance(operation["color"], str) or operation["color"] not in ALLOWED_COLOR_IDS:
                raise ModelResponseError(
                    f"Operation {index} color must be one of: "
                    f"{', '.join(sorted(ALLOWED_COLOR_IDS))}."
                )
    return {
        "ops": operations,
        "explanation": " ".join(explanation.split()),
    }


def _requests_wide_extent(instruction):
    normalized = instruction.lower()
    return any(
        phrase in normalized
        for phrase in (
            "spread out",
            "spread everyone",
            "spread the dancers",
            "spread across",
            "whole stage",
            "full stage",
            "entire stage",
            "across the stage",
            "use the stage",
        )
    )


def deterministic_edit_for_instruction(state, instruction):
    roster = state["dancers"]
    explicit_names = [
        dancer["name"]
        for dancer in roster
        if re.search(
            rf"(?<!\w){re.escape(dancer['name'])}(?!\w)",
            instruction,
            flags=re.IGNORECASE,
        )
    ]

    grid_match = re.search(
        r"\b(\d{1,2})\s+(?:lines?|rows?)\s+of\s+(\d{1,2})\b",
        instruction,
        flags=re.IGNORECASE,
    )
    if grid_match is None and re.search(r"\bgrid\b", instruction, re.IGNORECASE):
        grid_match = re.search(
            r"\b(\d{1,2})\s*[x×]\s*(\d{1,2})\b",
            instruction,
            flags=re.IGNORECASE,
        )
    if grid_match is not None:
        rows, columns = (int(value) for value in grid_match.groups())
        if not 1 <= rows <= 30 or not 1 <= columns <= 30:
            return None
        slot_count = rows * columns
        selected_names = explicit_names or [
            dancer["name"] for dancer in roster[:slot_count]
        ]
        anchor_match = re.search(
            r"\b(stage\s*left|stage\s*right|left|right|upstage|downstage|center(?:ed|ing)?|middle)\b",
            instruction,
            flags=re.IGNORECASE,
        )
        anchor = "center"
        if anchor_match:
            anchor_text = anchor_match.group(1).lower().replace(" ", "_")
            if anchor_text in {"stage_left", "stage_right", "upstage", "downstage"}:
                anchor = anchor_text
            elif anchor_text in {"left", "right"}:
                anchor = f"stage_{anchor_text}"
        if len(selected_names) < slot_count:
            explanation = (
                f"The {rows} by {columns} grid has {slot_count} slots, but only "
                f"{len(selected_names)} dancers were selected."
            )
        elif len(selected_names) > slot_count:
            explanation = (
                f"The {rows} by {columns} grid has {slot_count} slots, but "
                f"{len(selected_names)} dancers were named."
            )
        elif len(selected_names) < len(roster):
            explanation = (
                f"Moved {len(selected_names)} of {len(roster)} dancers; "
                f"{len(roster) - len(selected_names)} stayed where they were."
            )
        else:
            explanation = f"Arranging all {len(roster)} dancers in a {rows} by {columns} grid."
        return {
            "ops": [
                {
                    "op": "layout",
                    "kind": "grid",
                    "rows": rows,
                    "cols": columns,
                    "dancers": selected_names,
                    "anchor": anchor,
                    "extent": "current",
                }
            ],
            "explanation": explanation,
        }

    normalized = instruction.lower()
    asks_even_spacing = re.search(
        r"\b(?:even(?:ly)?|equal(?:ly)?|uniform(?:ly)?|spacing|spaced|space)\b",
        normalized,
    )
    if asks_even_spacing and re.search(r"\b(columns?|vertical)\b", normalized):
        operation = "distribute_columns"
        subject = "columns"
    elif asks_even_spacing and re.search(r"\b(rows?|lines?)\b", normalized):
        operation = "distribute_rows"
        subject = "rows"
    else:
        return None

    selected_names = explicit_names or [dancer["name"] for dancer in roster]
    return {
        "ops": [{"op": operation, "dancers": selected_names}],
        "explanation": f"Measuring and evenly spacing the selected {subject}.",
    }


def parse_model_reply(raw_reply):
    if not isinstance(raw_reply, str):
        raise ModelResponseError("The model reply must be text.")
    start = raw_reply.find("{")
    end = raw_reply.rfind("}")
    if start < 0 or end < start:
        raise ModelResponseError("The model reply did not contain a JSON object.")
    try:
        return json.loads(raw_reply[start : end + 1])
    except json.JSONDecodeError as error:
        raise ModelResponseError(
            f"The model reply contains invalid JSON: {error.msg} at character {error.pos}."
        ) from None


def _log_model_reply(attempt, raw_reply, parsed=_UNPARSED, error=None):
    print(
        f"[AI model reply raw, attempt {attempt}] "
        f"{json.dumps(raw_reply, ensure_ascii=False)}",
        flush=True,
    )
    if parsed is not _UNPARSED:
        print(
            f"[AI model reply parsed JSON, attempt {attempt}] "
            f"{json.dumps(parsed, ensure_ascii=False)}",
            flush=True,
        )
    if error is not None:
        print(f"[AI model validation error, attempt {attempt}] {error}", flush=True)


def _json_mode_unsupported(status, body):
    message = body.lower()
    return (
        status in {400, 404, 422}
        and ("response_format" in message or "json_object" in message)
        and any(term in message for term in ("unsupported", "not support", "does not support"))
    )


def _request_model_content(messages, model, api_key, open_url, use_json_mode=True):
    request_payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
    }
    if use_json_mode:
        request_payload["response_format"] = {"type": "json_object"}
    request = Request(
        OPENROUTER_URL,
        data=json.dumps(request_payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with open_url(request, timeout=60) as response:
            provider_response = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as error:
        error_body = error.read(MAX_RESPONSE_BYTES + 1).decode("utf-8", errors="replace")
        if use_json_mode and _json_mode_unsupported(error.code, error_body):
            print(
                "[AI provider] JSON mode is unsupported for this model; retrying without response_format.",
                flush=True,
            )
            content, _ = _request_model_content(
                messages,
                model,
                api_key,
                open_url,
                use_json_mode=False,
            )
            return content, False
        raise ModelServiceError(f"Model provider returned HTTP {error.code}.") from None
    except (TimeoutError, URLError):
        raise ModelServiceError("Could not reach the model provider.") from None

    if len(provider_response) > MAX_RESPONSE_BYTES:
        raise ModelServiceError("Model provider response was too large.")
    try:
        envelope = json.loads(provider_response)
        content = envelope["choices"][0]["message"]["content"]
    except (json.JSONDecodeError, KeyError, IndexError, TypeError):
        raise ModelServiceError("Model provider returned an invalid response envelope.") from None
    if not isinstance(content, str):
        raise ModelServiceError("Model provider returned a non-text model reply.")
    return content, use_json_mode


def request_model_edit(payload, api_key, model=DEFAULT_MODEL, open_url=urlopen):
    state, formation_index, instruction, layout_context = validate_edit_request(payload)
    selected_ids = set(payload.get("selectedDancerIds", []))
    selected_names = [
        dancer["name"] for dancer in state["dancers"] if dancer["id"] in selected_ids
    ]
    print(
        f"[AI layout context] {json.dumps(layout_context, ensure_ascii=False)}",
        flush=True,
    )
    system_message = (
        "You choose structured operations for a deterministic choreography editor. Return "
        'ONLY JSON shaped {"ops":[{"op":"..."}],"explanation":"..."}. Never return '
        "coordinates, positions, or numeric dancer locations. Every position is computed by "
        "the app. Each position operation must contain a dancers selector: one of "
        '"all", "selected", "front row", "back row", "left half", "right half", '
        '"inner ring", "outer ring", or an explicit list of exact roster names. '
        "Do not omit the dancers selector. Use the supplied selectedDancers list for "
        '"selected". The user context gives the current roster count (the hard limit is 30), '
        "formation count, selected formation, selected dancers, and allowed color IDs. "
        "A new dancer or formation created by an operation may be targeted by later operations "
        "in the same reply. Operations: layout(dancers, kind, rows?, cols?, perRow?, spacingFt?, "
        "extent?, anchor?), where kind is grid, rows, circle, arc, wedge, diamond, x, "
        "or line; grid requires rows and cols; rows requires rows and/or perRow; extent is "
        "current, wide, or tight; anchor is current, upstage, downstage, stage_left, "
        "stage_right, or center. distribute_rows(dancers, toleranceFt?) and "
        "distribute_columns(dancers, toleranceFt?) evenly distribute existing groups. "
        "v(dancers, openingAngleDeg=90, tip=downstage) creates a V. Use tip=upstage for an "
        "inverted V or a tip upstage/back. tidy(dancers, shape) straightens and evens an "
        "existing line, circle, x, diamond, grid, or V. scale(dancers, factor, about=centroid) "
        "scales the group as one rigid shape; about may be centroid or stage center. "
        "compact(dancers) makes the selected group tighter. rings(dancers, count=2) makes "
        "concentric rings; map double circle, circle inside a circle, and two circles to "
        "rings with count 2. After rings, inner ring and outer ring select their respective "
        "dancers. add_dancers(count, names?) adds up to 30 dancers total, using names when "
        "provided and otherwise unique names like Dancer 1; when the roster is near the limit, "
        "add as many as fit. New dancers receive the default color and an open position in "
        "every formation. add_formation(copyFrom=current, name?, position=after current) "
        "copies the selected formation and makes the new formation current for later ops. "
        "remove_dancers(dancers) removes exact roster names or an allowed selector from the "
        "roster and every formation. "
        "set_color(dancers, color) recolors selected dancers; color must be one of the "
        "supplied allowedColorIds. "
        "move_group_to(dancers, region), where region is stage_left, stage_right, upstage, "
        "downstage, or center. swap(a, b) swaps two exact roster names. Never invent a "
        "spacing; omit spacingFt to use the formation's current typical spacing. Use extent "
        "wide only when the user clearly asks to spread out or use the whole stage. "
        "Front means audience/downstage/bottom of screen (larger y). Stage right is the "
        "performer's right facing the audience, which is the audience's LEFT. "
        "If a request cannot be expressed, return "
        '{"ops":[],"explanation":"reason"}. Examples: '
        '"make 4 lines of 4" -> {"ops":[{"op":"layout","dancers":"all","kind":"grid",'
        '"rows":4,"cols":4,"anchor":"current","extent":"current"}],"explanation":"Four lines of four."}; '
        '"spread everyone across the stage" -> {"ops":[{"op":"layout","dancers":"all",'
        '"kind":"grid","rows":4,"cols":4,"anchor":"current","extent":"wide"}],'
        '"explanation":"Spread across the stage."}; '
        '"Make a V" -> {"ops":[{"op":"v","dancers":"all","openingAngleDeg":90,'
        '"tip":"downstage"}],"explanation":"Make a V facing the audience."}; '
        '"clean up the V" -> {"ops":[{"op":"tidy","shape":"v","dancers":"all"}],'
        '"explanation":"Straighten and evenly space the V."}; '
        '"make a double circle" -> {"ops":[{"op":"rings","dancers":"all","count":2}],'
        '"explanation":"Make two concentric circles."}; '
        '"Remove Jo and reshape everyone else into a V formation" -> '
        '{"ops":[{"op":"remove_dancers","dancers":["Jo"]},{"op":"v","dancers":"all","openingAngleDeg":90,'
        '"tip":"downstage"}],"explanation":"Remove Jo and make the remaining dancers a V."}; '
        '"Alex is sick, take him out and make 3 lines of 5" -> '
        '{"ops":[{"op":"remove_dancers","dancers":["Alex"]},{"op":"layout","dancers":"all",'
        '"kind":"grid","rows":3,"cols":5,"anchor":"center","extent":"current"}],'
        '"explanation":"Remove Alex and arrange the remaining 15 dancers in 3 lines of 5."}; '
        '"everyone in the V should be evenly spaced in their diagonals and closer to center" '
        '-> {"ops":[{"op":"tidy","shape":"v","dancers":"all"},{"op":"scale",'
        '"dancers":"all","factor":0.75,"about":"stage center"}],"explanation":"Tidy and center the V."}; '
        '"add 4 dancers and make a circle" -> {"ops":[{"op":"add_dancers","count":4},'
        '{"op":"layout","kind":"circle","dancers":"all"}],"explanation":"Add dancers and form a circle."}; '
        '"add a formation called Finale" -> {"ops":[{"op":"add_formation","copyFrom":"current",'
        '"name":"Finale","position":"after current"}],"explanation":"Add the Finale formation."}; '
        '"make the back row blue" -> {"ops":[{"op":"set_color","dancers":"back row",'
        '"color":"blue"}],"explanation":"Recolor the back row."}; '
        '"make everyone tighter" -> {"ops":[{"op":"compact","dancers":"all"}],'
        '"explanation":"Bring the group closer together."}; '
        '"move the group upstage" -> {"ops":[{"op":"move_group_to","dancers":"all",'
        '"region":"upstage"}],"explanation":"Move upstage."}.'
    )
    formation = state["formations"][formation_index]
    width_ft = state["stage"]["widthFt"]
    depth_ft = state["stage"]["depthFt"]
    user_message = json.dumps(
        {
            "stage": {"widthFt": width_ft, "depthFt": depth_ft},
            "dancers": [
                {
                    "id": dancer["id"],
                    "name": dancer["name"],
                    "color": dancer["color"],
                    "positionFt": {
                        "x": formation["positions"][dancer["id"]]["x"] * width_ft,
                        "y": formation["positions"][dancer["id"]]["y"] * depth_ft,
                    },
                }
                for dancer in state["dancers"]
            ],
            "selectedDancers": selected_names,
            "rosterCount": len(state["dancers"]),
            "formationCount": len(state["formations"]),
            "selectedFormationIndex": formation_index,
            "selectedFormationName": formation["name"],
            "selectedDancerIds": sorted(selected_ids),
            "allowedColorIds": sorted(ALLOWED_COLOR_IDS),
            "layoutContext": layout_context,
            "instruction": instruction,
        },
        ensure_ascii=False,
    )
    messages = [
        {"role": "system", "content": system_message},
        {"role": "user", "content": user_message},
    ]
    use_json_mode = True
    for attempt in (1, 2):
        raw_reply, use_json_mode = _request_model_content(
            messages,
            model,
            api_key,
            open_url,
            use_json_mode=use_json_mode,
        )
        parsed = _UNPARSED
        try:
            parsed = parse_model_reply(raw_reply)
            returned_ops = parsed.get("ops") if isinstance(parsed, dict) else None
            print(
                f"[AI model ops, attempt {attempt}] "
                f"{json.dumps(returned_ops, ensure_ascii=False)}",
                flush=True,
            )
            result = validate_model_edit(
                parsed,
                state,
                formation_index,
                instruction,
                selected_names,
            )
        except ModelResponseError as error:
            if parsed is _UNPARSED:
                print(
                    f"[AI model ops, attempt {attempt}] unavailable (reply did not parse)",
                    flush=True,
                )
            _log_model_reply(attempt, raw_reply, parsed, error)
            if attempt == 2:
                raise ModelResponseError(str(error)) from None
            messages = [
                *messages,
                {"role": "assistant", "content": raw_reply},
                {
                    "role": "user",
                    "content": (
                        "Your previous reply was invalid. Specific validation error: "
                        f"{error} Return a corrected JSON-only reply using the required "
                        "ops/explanation format. Do not include markdown or extra text."
                    ),
                },
            ]
        else:
            _log_model_reply(attempt, raw_reply, parsed)
            return result
    raise ModelResponseError("The model reply remained invalid after one retry.")


class AppHandler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".svg": "image/svg+xml",
    }

    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path == "/api/edit/audit":
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self.send_json(400, {"error": "Invalid Content-Length."})
                return
            if content_length <= 0 or content_length > MAX_REQUEST_BYTES:
                self.send_json(413, {"error": "Audit body must be between 1 byte and 2 MB."})
                return
            try:
                audit = json.loads(self.rfile.read(content_length))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self.send_json(400, {"error": "Audit body must be valid JSON."})
                return
            if (
                not isinstance(audit, dict)
                or not isinstance(audit.get("ops"), list)
                or not isinstance(audit.get("selectorResolutions"), list)
                or len(audit["ops"]) > MAX_OPERATION_COUNT
                or len(audit["selectorResolutions"]) > MAX_OPERATION_COUNT
            ):
                self.send_json(400, {"error": "Audit data has an invalid shape."})
                return
            failure = audit.get("assertionFailure")
            if failure is not None and not isinstance(failure, str):
                self.send_json(400, {"error": "assertionFailure must be text or null."})
                return
            print(f"[AI edit ops] {json.dumps(audit['ops'], ensure_ascii=False)}", flush=True)
            print(
                "[AI edit selector resolutions] "
                f"{json.dumps(audit['selectorResolutions'], ensure_ascii=False)}",
                flush=True,
            )
            if failure:
                print(
                    f"[AI edit assertion failure] {json.dumps(failure, ensure_ascii=False)}",
                    flush=True,
                )
            self.send_json(200, {"ok": True})
            return

        if self.path != "/api/edit":
            self.send_json(404, {"error": "Not found."})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Invalid Content-Length."})
            return
        if content_length <= 0 or content_length > MAX_REQUEST_BYTES:
            self.send_json(413, {"error": "Request body must be between 1 byte and 2 MB."})
            return

        try:
            payload = json.loads(self.rfile.read(content_length))
            state, _formation_index, instruction, _layout_context = validate_edit_request(payload)
        except (json.JSONDecodeError, UnicodeDecodeError, EditRequestError) as error:
            self.send_json(400, {"error": str(error)})
            return

        deterministic_result = deterministic_edit_for_instruction(state, instruction)
        if deterministic_result is not None:
            print(
                f"[Deterministic edit ops] "
                f"{json.dumps(deterministic_result['ops'], ensure_ascii=False)}",
                flush=True,
            )
            self.send_json(200, deterministic_result)
            return

        api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        if not api_key:
            self.send_json(503, {"error": "OPENROUTER_API_KEY is not configured in .env."})
            return

        try:
            result = request_model_edit(
                payload,
                api_key,
                os.environ.get("OPENROUTER_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
            )
        except ModelResponseError as error:
            message = (
                str(error)
                if "color must be one of:" in str(error)
                else MODEL_FORMAT_ERROR
            )
            self.send_json(502, {"error": message})
            return
        except ModelServiceError as error:
            self.send_json(502, {"error": str(error)})
            return
        except EditRequestError as error:
            self.send_json(400, {"error": str(error)})
            return

        self.send_json(200, result)


def main():
    load_dotenv(ROOT / ".env")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(
        ("127.0.0.1", port),
        partial(AppHandler, directory=str(ROOT)),
    )
    print(f"Serving Blockr at http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
