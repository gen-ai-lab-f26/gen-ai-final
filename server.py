import base64
import binascii
import hmac
import json
import math
import os
import re
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
STATIC_FILES = {
    "index.html",
    "styles.css",
    "geometry.js",
    "units.js",
    "performance-library.js",
    "geometry-issue-ui.js",
    "app.js",
    "assets/blockr-logo-dark.svg",
    "assets/blockr-logo-light.svg",
    "assets/blockr-mark-dark.svg",
    "assets/blockr-mark-light.svg",
}
STATIC_NOT_FOUND = ROOT / "__blockr_static_file_not_found__"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-4o-mini"
DEFAULT_ADVANCED_MODEL = "deepseek/deepseek-chat"
MAX_MODEL_ATTEMPTS = 2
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
_UNPARSED = object()


class EditRequestError(ValueError):
    pass


class ModelResponseError(ValueError):
    def __init__(self, message, usage=None, routing=None):
        super().__init__(message)
        self.usage = usage
        self.routing = routing


class ModelServiceError(RuntimeError):
    def __init__(self, message, usage=None, routing=None):
        super().__init__(message)
        self.usage = usage
        self.routing = routing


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


def access_code_required():
    return os.environ.get("BLOCKR_REQUIRE_ACCESS_CODE", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }


def validate_runtime_configuration():
    if not access_code_required():
        return
    access_code = os.environ.get("BLOCKR_ACCESS_CODE", "").strip()
    if not access_code:
        raise RuntimeError(
            "BLOCKR_ACCESS_CODE is required when BLOCKR_REQUIRE_ACCESS_CODE is enabled."
        )
    if len(access_code) < 16:
        raise RuntimeError("BLOCKR_ACCESS_CODE must be at least 16 characters.")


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


def validate_revision_feedback(feedback, state, formation_index, instruction, selected_names):
    if not isinstance(feedback, dict) or set(feedback) != {"plan", "failure"}:
        raise EditRequestError("revisionFeedback must contain a plan and failure.")
    if not isinstance(feedback["failure"], str) or not feedback["failure"].strip():
        raise EditRequestError("revisionFeedback.failure must be non-empty text.")
    if len(feedback["failure"]) > 500:
        raise EditRequestError("revisionFeedback.failure must be 500 characters or fewer.")
    validated_plan = validate_model_edit(
        {"ops": feedback["plan"], "explanation": ""},
        state,
        formation_index,
        instruction,
        selected_names,
    )
    return {"plan": validated_plan["ops"], "failure": feedback["failure"].strip()}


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
    message = result.get("message")
    if not isinstance(operations, list) or len(operations) > MAX_OPERATION_COUNT:
        raise ModelResponseError(f"ops must be an array of at most {MAX_OPERATION_COUNT} operations.")
    if not isinstance(explanation, str):
        raise ModelResponseError("explanation must be a string when provided.")
    if message is not None and (
        not isinstance(message, str)
        or "explanation" in result
        or operations
    ):
        raise ModelResponseError(
            "A message reply must contain no operations and cannot include explanation."
        )
    user_text = message if message is not None else explanation
    numeric_words = "|".join(
        re.escape(word) for word in sorted(_NUMBER_WORDS, key=len, reverse=True)
    )
    if re.search(
        rf"(?<![A-Za-z0-9])(?:\d+(?:\.\d+)?"
        rf"(?:\s*(?:ft|feet|people|dancers|positions?|rows?|columns?|degrees?))?"
        rf"(?![A-Za-z0-9])|\b(?:{numeric_words})\b)",
        user_text,
        flags=re.IGNORECASE,
    ):
        raise ModelResponseError(
            "Numeric claims must come from geometry measurements, not the AI reply."
        )

    dancer_names = {dancer["name"] for dancer in state["dancers"]}
    selected_names = set(selected_dancer_names or [])
    if not selected_names.issubset(dancer_names):
        raise ModelResponseError("The selected dancers must be present in the roster.")
    allowed_shapes = {"x", "v", "triangle", "circle", "diamond", "line", "grid"}
    allowed_regions = {"stage_left", "stage_right", "upstage", "downstage", "center"}
    for index, operation in enumerate(operations, 1):
        if not isinstance(operation, dict) or not isinstance(operation.get("op"), str):
            raise ModelResponseError(f"Operation {index} must be an object with an op name.")
        operation_name = operation["op"]
        operation_keys = {
            "swap": ({"op", "a", "b"}, set()),
            "move": ({"op", "dancers", "distanceFt", "direction"}, set()),
            "move_group_to": ({"op", "dancers", "region"}, set()),
            "layout": (
                {"op", "kind", "dancers"},
                {
                    "rows", "cols", "perRow", "spacingFt", "extent", "anchor",
                    "adjacentPairs", "namedSlots", "leaders",
                },
            ),
            "diagonal_lines": (
                {"op", "dancers"},
                {"lines", "direction"},
            ),
            "distribute_rows": ({"op", "dancers"}, {"toleranceFt"}),
            "distribute_columns": ({"op", "dancers"}, {"toleranceFt"}),
            "stagger_rows": (
                {"op", "dancers", "offsetFt", "direction"},
                {"toleranceFt"},
            ),
            "rotate": (
                {"op", "dancers"},
                {"degrees", "steps", "direction", "about"},
            ),
            "rotate_ring": (
                {"op", "dancers", "steps", "direction"},
                set(),
            ),
            "triangle": ({"op", "dancers"}, {"apex", "leader"}),
            "v": (
                {"op", "dancers"},
                {"openingAngleDeg", "tip", "perSide", "tipDancer"},
            ),
            "double_v": (
                {"op", "dancers"},
                {"openingAngleDeg", "tip"},
            ),
            "tidy": ({"op", "dancers", "shape"}, set()),
            "scale": ({"op", "dancers", "factor"}, {"about", "axis"}),
            "compact": ({"op", "dancers"}, {"axis"}),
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
        elif operation_name == "move":
            _validate_operation_number(
                operation["distanceFt"],
                f"Operation {index} distanceFt",
                minimum=0,
            )
            if operation["distanceFt"] == 0:
                raise ModelResponseError(f"Operation {index} distanceFt must be positive.")
            if operation["direction"] not in {
                "forward", "back", "stage_left", "stage_right"
            }:
                raise ModelResponseError(
                    f"Operation {index} direction must be forward, back, stage_left, or stage_right."
                )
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
                "grid", "rows", "columns", "circle", "arc", "wedge", "v",
                "diamond", "x", "line", "windows"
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
            elif operation["kind"] == "windows":
                rows = operation.get("rows")
                if (
                    not isinstance(rows, int)
                    or isinstance(rows, bool)
                    or not 2 <= rows <= 30
                    or any(key in operation for key in ("cols", "perRow"))
                ):
                    raise ModelResponseError(
                        f"Operation {index} windows layout needs rows from 2 to 30 and does not use cols or perRow."
                    )
                if names is not None and rows > len(names):
                    raise ModelResponseError(
                        f"Operation {index} row count exceeds the selected dancer count."
                    )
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
                if names is not None and operation.get("rows", 1) > len(names):
                    raise ModelResponseError(
                        f"Operation {index} row count exceeds the selected dancer count."
                    )
                if "cols" in operation:
                    raise ModelResponseError(f"Operation {index} rows layout does not use cols.")
            elif operation["kind"] == "columns":
                if "cols" not in operation or any(
                    key in operation for key in ("rows", "perRow")
                ):
                    raise ModelResponseError(
                        f"Operation {index} columns layout needs cols and does not use rows or perRow."
                    )
                if (
                    not isinstance(operation["cols"], int)
                    or isinstance(operation["cols"], bool)
                    or not 1 <= operation["cols"] <= 30
                ):
                    raise ModelResponseError(
                        f"Operation {index} columns cols must be from 1 to 30."
                    )
                if names is not None and operation["cols"] > len(names):
                    raise ModelResponseError(
                        f"Operation {index} column count exceeds the selected dancer count."
                    )
            elif any(key in operation for key in ("rows", "cols", "perRow")):
                raise ModelResponseError(
                    f"Operation {index} layout dimensions are only valid for grid, rows, or columns."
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
            if "adjacentPairs" in operation:
                pairs = operation["adjacentPairs"]
                if not isinstance(pairs, list) or not pairs:
                    raise ModelResponseError(
                        f"Operation {index} adjacentPairs must be a non-empty array."
                    )
                paired_names = set()
                for pair in pairs:
                    if (
                        not isinstance(pair, dict)
                        or not {"dancers"}.issubset(pair)
                        or not set(pair).issubset({"dancers", "row"})
                    ):
                        raise ModelResponseError(
                            f"Operation {index} has an invalid adjacent dancer pair."
                        )
                    pair_names = pair["dancers"]
                    if (
                        not isinstance(pair_names, list)
                        or len(pair_names) != 2
                        or any(
                            not isinstance(name, str) or name not in dancer_names
                            for name in pair_names
                        )
                        or pair_names[0] == pair_names[1]
                    ):
                        raise ModelResponseError(
                            f"Operation {index} adjacent pair must contain two different known dancers."
                        )
                    if paired_names.intersection(pair_names):
                        raise ModelResponseError(
                            f"Operation {index} adjacent pairs cannot reuse dancers."
                        )
                    paired_names.update(pair_names)
                    if names is not None and not set(pair_names).issubset(names):
                        raise ModelResponseError(
                            f"Operation {index} adjacent dancers must be included in the layout selection."
                        )
                    if "row" in pair and (
                        not isinstance(pair["row"], str)
                        or pair["row"] not in {"front", "back"}
                    ):
                        raise ModelResponseError(
                            f"Operation {index} adjacent pair row must be front or back."
                        )
            if "namedSlots" in operation:
                placements = operation["namedSlots"]
                if not isinstance(placements, list) or not placements:
                    raise ModelResponseError(
                        f"Operation {index} namedSlots must be a non-empty array."
                    )
                placed_names = set()
                for placement in placements:
                    if (
                        not isinstance(placement, dict)
                        or set(placement) != {"dancer", "position"}
                        or not isinstance(placement["dancer"], str)
                        or placement["dancer"] not in dancer_names
                        or not isinstance(placement["position"], str)
                        or placement["position"] not in {"front", "back"}
                    ):
                        raise ModelResponseError(
                            f"Operation {index} has an invalid named slot."
                        )
                    if placement["dancer"] in placed_names:
                        raise ModelResponseError(
                            f"Operation {index} namedSlots cannot reuse dancers."
                        )
                    if names is not None and placement["dancer"] not in names:
                        raise ModelResponseError(
                            f"Operation {index} named dancers must be included in the layout selection."
                        )
                    placed_names.add(placement["dancer"])
            if "leaders" in operation:
                leaders = operation["leaders"]
                if operation["kind"] not in {"rows", "columns"}:
                    raise ModelResponseError(
                        f"Operation {index} leaders are only supported for rows or columns."
                    )
                if "namedSlots" in operation:
                    raise ModelResponseError(
                        f"Operation {index} leaders cannot be combined with namedSlots."
                    )
                if operation["kind"] == "rows":
                    selected_count = len(names) if names is not None else len(dancer_names)
                    row_count = operation.get("rows")
                    if row_count is None:
                        per_row = operation.get("perRow", selected_count)
                        row_count = (selected_count + per_row - 1) // per_row
                else:
                    row_count = operation["cols"]
                if (
                    not isinstance(leaders, list)
                    or not leaders
                    or len(leaders) > row_count
                    or any(
                        not isinstance(name, str) or name not in dancer_names
                        for name in leaders
                    )
                    or len(set(leaders)) != len(leaders)
                ):
                    raise ModelResponseError(
                        f"Operation {index} leaders must be distinct known dancers, with no more "
                        "leaders than rows or columns."
                    )
                if names is not None and not set(leaders).issubset(names):
                    raise ModelResponseError(
                        f"Operation {index} leaders must be included in the layout selection."
                    )
        elif operation_name == "diagonal_lines":
            lines = operation.get("lines", 1)
            if (
                not isinstance(lines, int)
                or isinstance(lines, bool)
                or not 1 <= lines <= 15
            ):
                raise ModelResponseError(
                    f"Operation {index} diagonal lines must be from 1 to 15."
                )
            direction = operation.get("direction", "downstage_right")
            if (
                not isinstance(direction, str)
                or direction not in {"downstage_right", "downstage_left"}
            ):
                raise ModelResponseError(
                    f"Operation {index} diagonal direction must be downstage_right or downstage_left."
                )
            selector = operation["dancers"]
            selected_count = (
                len(dancer_names)
                if selector == "all"
                else len(selected_names)
                if selector == "selected"
                else len(selector)
                if isinstance(selector, list)
                else None
            )
            if selected_count is not None and lines * 2 > selected_count:
                raise ModelResponseError(
                    f"Operation {index} diagonal lines need at least two selected dancers per line."
                )
        elif operation_name in {"distribute_rows", "distribute_columns"}:
            if "toleranceFt" in operation:
                _validate_operation_number(
                    operation["toleranceFt"],
                    f"Operation {index} toleranceFt",
                    minimum=0,
                    maximum=20,
                )
        elif operation_name == "stagger_rows":
            _validate_operation_number(
                operation["offsetFt"],
                f"Operation {index} offsetFt",
                minimum=0,
                maximum=20,
            )
            if operation["offsetFt"] == 0:
                raise ModelResponseError(f"Operation {index} offsetFt must be positive.")
            if not isinstance(operation["direction"], str) or operation["direction"] not in {
                "stage_left",
                "stage_right",
            }:
                raise ModelResponseError(
                    f"Operation {index} direction must be stage_left or stage_right."
                )
            if "toleranceFt" in operation:
                _validate_operation_number(
                    operation["toleranceFt"],
                    f"Operation {index} toleranceFt",
                    minimum=0,
                    maximum=20,
                )
        elif operation_name in {"rotate", "rotate_ring"}:
            has_degrees = "degrees" in operation
            has_steps = "steps" in operation
            if (
                has_degrees == has_steps
                or (operation_name == "rotate_ring" and not has_steps)
            ):
                raise ModelResponseError(
                    f"Operation {index} {operation_name} must specify dancer steps or degrees, as appropriate."
                )
            if has_degrees:
                if operation_name == "rotate_ring":
                    raise ModelResponseError(
                        f"Operation {index} rotate_ring uses dancer steps, not degrees."
                    )
                if not re.search(
                    r"\b(?:rotate|turn)\b[^.!?]{0,100}\bdegrees?\b",
                    instruction,
                    flags=re.IGNORECASE,
                ):
                    raise ModelResponseError(
                        f"Operation {index} degree rotation requires the user to request degrees."
                    )
                _validate_operation_number(
                    operation["degrees"],
                    f"Operation {index} degrees",
                    minimum=-180,
                    maximum=180,
                )
                if operation["degrees"] == 0 or "direction" in operation:
                    raise ModelResponseError(
                        f"Operation {index} degrees must be nonzero and cannot use direction."
                    )
            else:
                if operation_name == "rotate":
                    operation.setdefault("direction", "clockwise")
                if (
                    not isinstance(operation["steps"], int)
                    or isinstance(operation["steps"], bool)
                    or not 1 <= operation["steps"] <= 30
                    or not isinstance(operation.get("direction"), str)
                    or operation["direction"]
                    not in {"clockwise", "counterclockwise"}
                ):
                    raise ModelResponseError(
                        f"Operation {index} steps must be 1 to 30 with clockwise or counterclockwise direction."
                    )
            if operation_name == "rotate" and (
                not isinstance(operation.get("about", "centroid"), str)
                or operation.get("about", "centroid")
                not in {"centroid", "stage center"}
            ):
                raise ModelResponseError(f"Operation {index} about must be centroid or stage center.")
        elif operation_name == "triangle":
            apex = operation.get("apex", "downstage")
            if not isinstance(apex, str) or apex not in {"downstage", "upstage"}:
                raise ModelResponseError(
                    f"Operation {index} triangle apex must be downstage or upstage."
                )
            leader = operation.get("leader")
            if leader is not None:
                if not isinstance(leader, str) or leader not in dancer_names:
                    raise ModelResponseError(
                        f"Operation {index} triangle leader must name a roster dancer."
                    )
                selector = operation["dancers"]
                if isinstance(selector, list) and leader not in selector:
                    raise ModelResponseError(
                        f"Operation {index} triangle leader must be included in dancers."
                    )
                if selector == "selected" and leader not in selected_names:
                    raise ModelResponseError(
                        f"Operation {index} triangle leader must be selected."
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
            tip_dancer = operation.get("tipDancer")
            if tip_dancer is not None:
                if not isinstance(tip_dancer, str) or tip_dancer not in dancer_names:
                    raise ModelResponseError(
                        f"Operation {index} tipDancer must name a roster dancer."
                    )
                selector = operation["dancers"]
                if isinstance(selector, list) and tip_dancer not in selector:
                    raise ModelResponseError(
                        f"Operation {index} tipDancer must be included in dancers."
                    )
                if selector == "selected" and tip_dancer not in selected_names:
                    raise ModelResponseError(
                        f"Operation {index} tipDancer must be selected."
                    )
            per_side = operation.get("perSide")
            if per_side is not None:
                if (
                    not isinstance(per_side, int)
                    or isinstance(per_side, bool)
                    or not 1 <= per_side <= 14
                ):
                    raise ModelResponseError(
                        f"Operation {index} perSide must be from 1 to 14."
                    )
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
                if selected_count is not None and selected_count < 2 * per_side + 1:
                    raise ModelResponseError(
                        f"Operation {index} perSide needs a tip and at least "
                        f"{per_side} dancers on each arm."
                    )
        elif operation_name == "double_v":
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
            if selected_count is not None and selected_count < 6:
                raise ModelResponseError(
                    f"Operation {index} double_v needs at least six dancers."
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
            if "axis" in operation and (
                not isinstance(operation["axis"], str)
                or operation["axis"] not in {"x", "y", "both"}
            ):
                raise ModelResponseError(
                    f"Operation {index} scale axis must be x, y, or both."
                )
            if not isinstance(operation.get("about", "centroid"), str) or operation.get(
                "about", "centroid"
            ) not in {"centroid", "stage center"}:
                raise ModelResponseError(
                    f"Operation {index} about must be centroid or stage center."
                )
        elif operation_name == "compact":
            if "axis" in operation and (
                not isinstance(operation["axis"], str)
                or operation["axis"] not in {"x", "y", "both"}
            ):
                raise ModelResponseError(
                    f"Operation {index} compact axis must be x, y, or both."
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
    validated = {"ops": operations}
    if message is not None:
        validated["message"] = " ".join(message.split())
    else:
        validated["explanation"] = " ".join(explanation.split())
    return validated


def _requests_wide_extent(instruction):
    normalized = instruction.lower()
    return bool(
        re.search(r"\b(?:whole|full|entire)\s+stage\b", normalized)
        or re.search(
            r"\b(?:across|throughout|over)\s+(?:the\s+)?(?:whole\s+)?stage\b",
            normalized,
        )
        or re.search(r"\buse\s+(?:the\s+)?(?:whole\s+)?stage\b", normalized)
        or re.search(r"\bfrom\s+wing\s+to\s+wing\b", normalized)
    )


_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "twenty-one": 21,
    "twenty-two": 22,
    "twenty-three": 23,
    "twenty-four": 24,
    "twenty-five": 25,
    "twenty-six": 26,
    "twenty-seven": 27,
    "twenty-eight": 28,
    "twenty-nine": 29,
    "thirty": 30,
}
_COUNT_TOKEN = r"(?:\d{1,2}|" + "|".join(
    re.escape(word).replace(r"\-", "[- ]")
    for word in sorted(_NUMBER_WORDS, key=len, reverse=True)
) + ")"


def _parse_count_token(token):
    normalized = token.lower().replace(" ", "-")
    return int(normalized) if normalized.isdigit() else _NUMBER_WORDS.get(normalized)


def ai_request_failure_message(instruction):
    request_text = " ".join(instruction.split())[:60].rstrip(" .!?")
    if not request_text:
        request_text = "this request"
    return (
        f"I can't do that yet: {request_text}. I can: arrange layouts (grid, rows, columns, "
        "circle, V, X, diamond, triangle), swap dancers, move groups, rotate rings, "
        "add/remove dancers, add formations, set colors. Try rephrasing, or do this one by hand."
    )


def known_unsupported_request_message(instruction, state):
    text = instruction.casefold()
    if re.search(
        r"\brename\b|\brenaming\b|\b(?:change|edit|update|set)\s+"
        r"(?:the\s+)?(?:dancer(?:s)?\s+)?name\b|\bname\s+(?:the\s+)?dancers?\b",
        text,
    ):
        return "I can't rename dancers yet. Change a dancer's name in Dancer Controls."
    if re.search(r"\b(?:song|music|audio)\b", text):
        return "I can't work with songs, music, or audio yet. Add music separately from Blockr."
    colors = "|".join(re.escape(color) for color in sorted(ALLOWED_COLOR_IDS | {"gray"}))
    if re.search(
        rf"\b(?:(?:all|every)\s+(?:of\s+)?(?:the\s+)?|the\s+)?"
        rf"(?:{colors})\s+dancers?\b",
        text,
    ):
        return "I can't select dancers by color yet. Select the dancers on stage, then retry."
    add_match = re.search(
        rf"\badd\s+({_COUNT_TOKEN})\s+(?:new\s+)?dancers?\b",
        text,
    )
    if add_match:
        count = _parse_count_token(add_match.group(1))
        if count is not None and len(state["dancers"]) + count > 30:
            return (
                "I can't add that many dancers yet. Remove dancers or add fewer so the "
                "roster stays within its limit."
            )
    return None


def _reject_unusable_model_reply(raw_reply):
    normalized = raw_reply.strip().casefold()
    if not normalized or normalized == "reason" or "operation" in normalized:
        raise ModelResponseError("The model reply did not contain a usable operation plan.")


def _reject_model_refusal(parsed, result):
    user_text = parsed.get("message", parsed.get("explanation", ""))
    if (
        not result["ops"]
        or "message" in parsed
        or re.search(r"\b(?:cannot|can't|unable|unsupported|not supported|couldn't)\b", user_text, re.I)
        or "operation" in user_text.casefold()
        or user_text.strip().casefold() == "reason"
    ):
        raise ModelResponseError("The model declined or did not return a usable operation plan.")


def _relative_spacing_factor(instruction):
    normalized = instruction.lower()
    contraction_patterns = (
        r"\b(?:less|a little less|a bit less|slightly less)\s+"
        r"(?:spread(?:\s+out)?|spaced(?:\s+out)?|space|room|breathing room|open|wide(?:r)?)\b",
        r"\b(?:more|much more)\s+(?:compact|crowded)\b",
        r"\b(?:tighten|compact)\s+(?:it|this|that|the formation|the group|everyone|them)?\b",
        r"\b(?:make|keep)\s+(?:it|this|that|the formation|the group|everyone|"
        r"the dancers|dancers|them)?\s*"
        r"(?:more compact|tighter|closer together)\b",
        r"\bbring\s+(?:it|this|that|the formation|the group|everyone|them)\s+"
        r"closer(?:\s+together)?\b",
        r"\b(?:bring|move)\s+(?:the\s+)?columns?\s+closer(?:\s+together)?\b",
    )
    if any(re.search(pattern, normalized) for pattern in contraction_patterns):
        return 0.8

    expansion_patterns = (
        r"\b(?:spread|space|widen|expand|loosen|open)\s+"
        r"(?:them|everyone|dancers|the dancers|the formation|the group|it|this|that)"
        r"(?:\s+(?:out|up))?\b",
        r"\b(?:spread|space)\s+out(?:\s+(?:a little|a bit|slightly|more|further|farther))*\b",
        r"\bopen\s+up\s+(?:the\s+)?(?:formation|group|dancers|everyone|them|it)\b",
        r"\b(?:more|a little more|a bit more|slightly more)\s+"
        r"(?:spread(?:\s+out)?|space|spaced(?:\s+out)?|spacious|room|roomier|"
        r"breathing room|open|wide(?:r)?)\b",
        r"\b(?:less|not so)\s+(?:cramped|crowded|tight)\b",
        r"\bincrease\s+(?:the\s+)?(?:dancer\s+)?spacing\b",
        r"\b(?:more|extra|increased?)\s+(?:space|spacing)\s+between\s+(?:the\s+)?columns?\b",
        r"\b(?:give|add)\s+(?:everyone|them|dancers|the dancers|the formation|the group)\s+"
        r"(?:(?:some|more|a little more|a bit more)\s+)?(?:space|room|breathing room)\b",
        r"\b(?:farther|further)\s+apart\b",
        r"\bloosen\s+(?:it|this|that|the formation|the group)\b",
    )
    return 1.25 if any(
        re.search(pattern, normalized) for pattern in expansion_patterns
    ) else None


def _requests_new_formation(instruction):
    return bool(
        re.search(
            r"\b(?:create|build|form|start)\s+(?:(?:a|an)\s+(?:new\s+)?|new\s+)"
            r"(?:nested\s+)?(?:double[\s-]+)?(?:v|circle|diamond|x|grid|line)\b",
            instruction,
            flags=re.IGNORECASE,
        )
        or re.search(
            r"\bmake\s+(?:a|an)\s+new\s+(?:nested\s+)?"
            r"(?:double[\s-]+)?(?:v|circle|diamond|x|grid|line)\b",
            instruction,
            flags=re.IGNORECASE,
        )
    )


def deterministic_edit_for_instruction(
    state, instruction, layout_context=None, selected_dancer_ids=None
):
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
    ordered_name_matches = sorted(
        (
            (match.start(), dancer["name"])
            for dancer in roster
            for match in re.finditer(
                rf"(?<!\w){re.escape(dancer['name'])}(?!\w)",
                instruction,
                flags=re.IGNORECASE,
            )
        ),
        key=lambda item: item[0],
    )
    ordered_explicit_names = []
    for _position, name in ordered_name_matches:
        if name not in ordered_explicit_names:
            ordered_explicit_names.append(name)

    has_selection = bool(selected_dancer_ids) and bool(
        re.search(
            r"\b(?:selected|these|them)\b|\bthe\s+\w+\s+ones\b",
            instruction,
            flags=re.IGNORECASE,
        )
    )
    layout_selector = (
        "selected"
        if has_selection
        else "all"
    )
    double_v_requested = re.search(
        r"\bdouble[\s-]+vs?\b", instruction, flags=re.IGNORECASE
    )
    spacing_factor = _relative_spacing_factor(instruction)
    move_match = re.search(
        r"^\s*(?:please\s+)?move\b.*?\b(\d+(?:\.\d+)?)\s*(?:ft|feet|foot)\b\s+"
        r"(?:(?:off(?:\s+the)?\s+stage|offstage)\s+)?"
        r"(?:to\s+(?:the\s+)?)?"
        r"(stage\s+left|stage\s+right|left|right|forward|back|upstage|downstage)\b"
        r"(?:\s+and\s+ignore\s+(?:all\s+)?spacing\s+warnings)?[.!?]?\s*$",
        instruction,
        flags=re.IGNORECASE,
    )
    if move_match:
        distance_ft = float(move_match.group(1))
        if distance_ft > 0:
            requested_direction = move_match.group(2).casefold()
            direction = {
                "left": "stage_left",
                "right": "stage_right",
                "stage left": "stage_left",
                "stage right": "stage_right",
                "upstage": "back",
                "downstage": "forward",
            }.get(requested_direction, requested_direction)
            return {
                "ops": [{
                    "op": "move",
                    "dancers": explicit_names or layout_selector,
                    "distanceFt": distance_ft,
                    "direction": direction,
                }],
                "explanation": "Move the requested dancers in the requested direction.",
            }
    if re.search(r"\btriangle\b", instruction, flags=re.IGNORECASE):
        operation = {
            "op": "triangle",
            "dancers": layout_selector,
            "apex": "downstage",
        }
        if ordered_explicit_names and re.search(r"\bfront\b", instruction, flags=re.IGNORECASE):
            operation["leader"] = ordered_explicit_names[0]
        return {
            "ops": [operation],
            "explanation": (
                "Arrange the dancers in a triangle with the requested leader."
                if "leader" in operation
                else "Arrange the dancers in a triangular formation."
            ),
        }
    if re.search(r"\bwindows?\b", instruction, flags=re.IGNORECASE):
        explicit_rows = re.search(
            rf"\b({_COUNT_TOKEN})\s+(?:rows?|lines?)\b",
            instruction,
            flags=re.IGNORECASE,
        )
        row_count = (
            _parse_count_token(explicit_rows.group(1))
            if explicit_rows
            else (layout_context or {}).get("rowCount", 2)
        )
        if not isinstance(row_count, int) or row_count < 2:
            row_count = 2
        if row_count > len(roster):
            return {
                "ops": [],
                "message": "I can't make more rows than there are dancers.",
            }
        return {
            "ops": [{
                "op": "layout",
                "kind": "windows",
                "dancers": layout_selector,
                "rows": row_count,
                "anchor": "center",
                "extent": "current",
            }],
            "explanation": "Arrange the dancers in evenly spaced, alternating rows.",
        }

    parallel_diagonal_match = re.search(
        rf"\b({_COUNT_TOKEN})\s+parallel\s+diagonal\s+lines?\b",
        instruction,
        flags=re.IGNORECASE,
    )
    single_diagonal_match = re.search(
        r"\bdiagonal\s+lines?\b|\bin\s+(?:a|one)\s+diagonal\b",
        instruction,
        flags=re.IGNORECASE,
    )
    if parallel_diagonal_match or single_diagonal_match:
        line_count = (
            _parse_count_token(parallel_diagonal_match.group(1))
            if parallel_diagonal_match
            else 1
        )
        if not 1 <= line_count <= min(15, len(roster) // 2):
            return {
                "ops": [],
                "message": "I can't make diagonal lines with the available dancers.",
            }
        direction = (
            "downstage_left"
            if re.search(r"\b(?:upstage\s+right|downstage\s+left)\b", instruction, re.I)
            else "downstage_right"
        )
        return {
            "ops": [{
                "op": "diagonal_lines",
                "dancers": layout_selector,
                "lines": line_count,
                "direction": direction,
            }],
            "explanation": "Arrange the dancers in evenly spaced, parallel diagonal lines.",
        }

    rotation_match = re.search(
        rf"\b(?:rotate|turn)\b[^.!?]{{0,120}}?\b({_COUNT_TOKEN})\s+"
        r"(?:people|dancers|positions?|places?|spots?|steps?)\b",
        instruction,
        flags=re.IGNORECASE,
    )
    if rotation_match:
        direction = (
            "counterclockwise"
            if re.search(r"\b(?:counter[\s-]?clockwise|anticlockwise|ccw)\b", instruction, re.I)
            else "clockwise"
        )
        return {
            "ops": [{
                "op": "rotate_ring",
                "dancers": layout_selector,
                "steps": _parse_count_token(rotation_match.group(1)),
                "direction": direction,
            }],
            "explanation": f"Rotate the circular arrangement {direction}.",
        }

    if (
        re.search(r"\bcolumns?\b", instruction, flags=re.IGNORECASE)
        and re.search(r"\b(?:closer|nearer)\b.*\bcenter\b|\bto(?:ward|wards)\s+the\s+center\b",
                      instruction, flags=re.IGNORECASE)
    ):
        return {
            "ops": [{
                "op": "scale",
                "dancers": "all",
                "factor": 0.8,
                "about": "stage center",
                "axis": "x",
            }],
            "explanation": "Move the columns closer to center without changing their vertical positions.",
        }

    if re.search(r"\bhorizontally\b", instruction, flags=re.IGNORECASE) and re.search(
        r"\b(?:out|apart|spread|space)\b", instruction, flags=re.IGNORECASE
    ):
        return {
            "ops": [{
                "op": "scale",
                "dancers": "all",
                "factor": spacing_factor or 1.25,
                "about": "centroid",
                "axis": "x",
            }],
            "explanation": "Spread the dancers horizontally without changing their vertical positions.",
        }

    if double_v_requested and spacing_factor is not None:
        explicitly_new_double_v = re.search(
            r"\b(?:new|create|build|form|start)\b",
            instruction,
            flags=re.IGNORECASE,
        )
        selected_names = explicit_names or (
            layout_selector
            if layout_selector == "selected"
            else [dancer["name"] for dancer in roster]
        )
        if (
            explicitly_new_double_v
            and isinstance(selected_names, list)
            and len(selected_names) < 6
        ):
            return {
                "ops": [],
                "explanation": "A double V needs more dancers.",
            }
        operations = []
        if explicitly_new_double_v:
            operations.append({"op": "double_v", "dancers": selected_names})
        operations.append(
            {
                "op": "scale",
                "dancers": layout_selector,
                "factor": spacing_factor,
                "about": "stage center",
            }
        )
        return {
            "ops": operations,
            "explanation": (
                (
                    "Expanded the current double V within the available stage space."
                    if spacing_factor > 1
                    else "Tightened the current double V within the available stage space."
                )
                if not explicitly_new_double_v
                else (
                    "Created and expanded two nested Vs within the available stage space."
                    if spacing_factor > 1
                    else "Created and tightened two nested Vs within the available stage space."
                )
            ),
        }

    if double_v_requested:
        selected_names = explicit_names or (
            layout_selector
            if layout_selector == "selected"
            else [dancer["name"] for dancer in roster]
        )
        if isinstance(selected_names, list) and len(selected_names) < 6:
            return {
                "ops": [],
                "explanation": "A double V needs more dancers.",
            }
        return {
            "ops": [{"op": "double_v", "dancers": selected_names}],
            "explanation": "Arrange the dancers in two nested Vs.",
        }

    if re.search(
        r"\b(?:stagger(?:ed|ing)?|rigid|natural(?:ly)?|organic(?:ally)?|"
        r"flow(?:ing)?|less\s+predictable)\b",
        instruction,
        flags=re.IGNORECASE,
    ):
        return None

    grid_match = re.search(
        rf"\b({_COUNT_TOKEN})\s+(?:lines?|rows?)\s+of\s+({_COUNT_TOKEN})\b",
        instruction,
        flags=re.IGNORECASE,
    )
    if grid_match is None and re.search(r"\bgrid\b", instruction, re.IGNORECASE):
        grid_match = re.search(
            rf"\b({_COUNT_TOKEN})\s*[x×]\s*({_COUNT_TOKEN})\b",
            instruction,
            flags=re.IGNORECASE,
        )
    if grid_match is not None:
        rows, columns = (
            _parse_count_token(value) for value in grid_match.groups()
        )
        if rows > len(roster):
            return {
                "ops": [],
                "message": "I can't make more rows than there are dancers.",
            }
        if not 1 <= rows <= 30 or not 1 <= columns <= 30:
            return None
        slot_count = rows * columns
        selected_names = explicit_names or layout_selector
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
        if isinstance(selected_names, list) and len(selected_names) < slot_count:
            explanation = "The requested grid needs more selected dancers."
        elif isinstance(selected_names, list) and len(selected_names) > slot_count:
            explanation = "The requested grid has fewer positions than selected dancers."
        elif selected_names == "selected":
            explanation = "Arrange the selected dancers in the requested grid."
        else:
            explanation = "Arrange the dancers in the requested grid."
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
    row_match = re.search(
        rf"\b({_COUNT_TOKEN})\s+(?:rows?|lines?)\b",
        instruction,
        flags=re.IGNORECASE,
    )
    if row_match and not re.search(r"\bwindows?\b", normalized):
        rows = _parse_count_token(row_match.group(1))
        if rows > len(roster):
            return {
                "ops": [],
                "message": "I can't make more rows than there are dancers.",
            }
        if 1 <= rows <= 30:
            return {
                "ops": [{
                    "op": "layout",
                    "kind": "rows",
                    "dancers": layout_selector,
                    "rows": rows,
                    "anchor": "current",
                    "extent": "current",
                }],
                "explanation": "Arrange the dancers in the requested evenly spaced rows.",
            }

    column_match = re.search(
        rf"\b({_COUNT_TOKEN})\s+columns?\b",
        instruction,
        flags=re.IGNORECASE,
    )
    if column_match:
        columns = _parse_count_token(column_match.group(1))
        if 1 <= columns <= 30:
            operation = {
                "op": "layout",
                "kind": "columns",
                "dancers": layout_selector,
                "cols": columns,
                "anchor": "current",
                "extent": "current",
            }
            if re.search(r"\bfront\b", normalized) and ordered_explicit_names:
                operation["leaders"] = ordered_explicit_names
            return {
                "ops": [operation],
                "explanation": (
                    "Arrange the dancers in columns."
                    + (" Place the named dancers at the front." if "leaders" in operation else "")
                ),
            }

    if (
        re.search(r"\bfront\s+(?:row|line)\b", normalized)
        and spacing_factor is not None
    ):
        return {
            "ops": [
                {
                    "op": "scale",
                    "dancers": "front row",
                    "factor": spacing_factor,
                    "about": "centroid",
                }
            ],
            "explanation": (
                "Spread the front row farther apart."
                if spacing_factor > 1
                else "Bring the front row closer together."
            ),
        }
    if (
        spacing_factor is not None
        and not _requests_wide_extent(instruction)
        and not _requests_new_formation(instruction)
    ):
        column_spacing = re.search(r"\bcolumns?\b", normalized)
        return {
            "ops": [{
                "op": "scale",
                "dancers": "all",
                "factor": spacing_factor,
                "about": "centroid" if column_spacing else "stage center",
                **({"axis": "x"} if column_spacing else {}),
            }],
            "explanation": (
                "Expanded the current formation uniformly within the available stage space."
                if spacing_factor > 1
                else "Tightened the current formation uniformly within the available stage space."
            ),
        }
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
            content, _, usage = _request_model_content(
                messages,
                model,
                api_key,
                open_url,
                use_json_mode=False,
            )
            return content, False, usage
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
    usage_data = envelope.get("usage")
    usage = {}
    if isinstance(usage_data, dict):
        for key in ("cost", "prompt_tokens", "completion_tokens", "total_tokens"):
            value = usage_data.get(key)
            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and value >= 0
            ):
                usage[key] = value
    return content, use_json_mode, usage or None


def _accumulate_usage(total_usage, usage):
    if not isinstance(usage, dict):
        return
    for key, value in usage.items():
        if (
            key in {"cost", "prompt_tokens", "completion_tokens", "total_tokens"}
            and isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            and value >= 0
        ):
            total_usage[key] = total_usage.get(key, 0) + value


def request_model_edit(
    payload,
    api_key,
    model=DEFAULT_MODEL,
    open_url=urlopen,
    revision_feedback=None,
    max_attempts=MAX_MODEL_ATTEMPTS,
):
    if (
        not isinstance(max_attempts, int)
        or isinstance(max_attempts, bool)
        or max_attempts not in {1, MAX_MODEL_ATTEMPTS}
    ):
        raise ValueError("max_attempts must be one or two.")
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
        'ONLY JSON shaped {"ops":[{"op":"..."}],"explanation":"..."} or '
        '{"ops":[]}. Never return '
        "coordinates, positions, or numeric dancer locations. Every position is computed by "
        "the app. Each position operation must contain a dancers selector: one of "
        '"all", "selected", "front row", "back row", "left half", "right half", '
        '"inner ring", "outer ring", or an explicit list of exact roster names. '
        "Do not omit the dancers selector. Use the supplied selectedDancers list for "
        '"selected". The user context gives the current roster count (the hard limit is 30), '
        "formation count, selected formation, selected dancers, and allowed color IDs. "
        "A new dancer or formation created by an operation may be targeted by later operations "
        "in the same reply. Operations: layout(dancers, kind, rows?, cols?, perRow?, spacingFt?, "
        "extent?, anchor?, adjacentPairs?, namedSlots?, leaders?), where kind is grid, rows, columns, "
        "windows, circle, arc, wedge, v, diamond, x, or line; grid requires rows and cols, "
        "rows requires rows and/or perRow, windows requires rows from 2 to the selected dancer count, "
        "and columns requires cols. Windows rows alternate by half a within-row spacing so dancers "
        "line up with gaps in adjacent rows; keep the complete formation centered. For a windows "
        "request without a row count, use layoutContext.rowCount when it is at least two. For a request for "
        "N lines without a count per line, use kind rows with rows=N and omit cols; this "
        "distributes the whole roster even when row sizes differ. Example: "
        '"put them in 5 lines" -> {"ops":[{"op":"layout","dancers":"all",'
        '"kind":"rows","rows":5}],"explanation":"Arrange the dancers in the requested rows."}. '
        "Use grid only when both row and column counts are requested. Honor requested row "
        "and column counts exactly from 1 to the selected dancer count; do not substitute a "
        "familiar example count. "
        "Extent is "
        "current, wide, or tight; anchor is current, upstage, downstage, stage_left, "
        "stage_right, or center. For named dancers who must stay adjacent in a grid, use "
        'adjacentPairs:[{"dancers":["Maya","Jo"],"row":"front"}]; each dancer may appear '
        "in only one pair. Use namedSlots:[{\"dancer\":\"Maya\",\"position\":\"front\"}] "
        "to lock exact named dancers into the front or back slots. For columns, front "
        "positions are the downstage end of each column; for rows and grids, they are the "
        "front row. Use leaders:[\"Maya\",\"Jo\"] on a rows or columns layout to place "
        "leaders in order: stage-left to stage-right across columns, and upstage to downstage "
        "across rows. For horizontal rows, each leader takes the centered slot in its row. "
        "Do not combine leaders with namedSlots. Example: "
        '"make 4 columns with Maya, Jo, Eli, Kai in front" -> '
        '{"ops":[{"op":"layout","kind":"columns","dancers":"all","cols":4,'
        '"leaders":["Maya","Jo","Eli","Kai"]}],"explanation":"Place the named dancers at the front of the columns."}. '
        "triangle(dancers, apex=downstage, leader?) creates centered, evenly spaced rows "
        "of increasing size, with the final row taking all remaining dancers. Its apex "
        "faces downstage by default; use apex=upstage to invert it. A named leader occupies "
        "the single-person apex. This row-based triangle is distinct from an open V. "
        "distribute_rows(dancers, toleranceFt?) and "
        "distribute_columns(dancers, toleranceFt?) evenly distribute existing groups. "
        "diagonal_lines(dancers, lines=1, direction=downstage_right) creates straight, evenly spaced "
        "parallel diagonal lines, centers them on stage, and distributes dancers as evenly as possible. "
        "lines must leave at least two dancers in each line. direction is downstage_right or "
        "downstage_left. "
        "stagger_rows(dancers, offsetFt, direction, toleranceFt?) shifts alternate existing "
        "rows horizontally; direction is stage_left or stage_right. Example: "
        '"make the lines (horizontal) staggered" -> '
        '{"ops":[{"op":"stagger_rows","dancers":"all","offsetFt":2,'
        '"direction":"stage_right"}],"explanation":"Offset alternating horizontal lines."}. '
        "rotate(dancers, degrees, about=centroid) rotates the selected group by degrees, "
        "and use it only when the user explicitly says degrees. For dancers arranged in a "
        "ring, rotate_ring(dancers, steps, direction) moves every dancer to the position "
        "exactly that many dancer slots away around the ring. Sort dancers by angle around "
        "the ring centroid. With the audience at the bottom, increasing angle is clockwise "
        "as viewed from above; counterclockwise uses the opposite order. Never convert "
        "people/positions/places into degrees. Example: "
        '"rotate counterclockwise 2 people" -> '
        '{"ops":[{"op":"rotate_ring","dancers":"all","steps":2,'
        '"direction":"counterclockwise"}],"explanation":"Rotate the ring counterclockwise."}. '
        "about may be centroid or stage center for degree rotations. Combine these with scale, distribute_rows, "
        "distribute_columns, and move_group_to for reusable multi-step transformations. "
        "Preserve dancer identities, grouping, and existing relative positions unless the "
        "instruction asks to change them. "
        "When revisionFeedback is supplied, use its geometry failure to revise the previous "
        "plan, changing only what is needed to satisfy stage bounds and preserving the user's "
        "intent. Return a complete replacement plan, not a patch. "
        "v(dancers, openingAngleDeg=90, tip=downstage, perSide?, tipDancer?) creates a V "
        "with one dancer on the shared tip and the remaining dancers divided between both arms. "
        "For an even roster, the arms may differ by one dancer. Use perSide=N for exactly N "
        "dancers on each arm; any extra selected dancers stay where they are. Use tipDancer "
        "when a named dancer should occupy the tip. Use tip=upstage for an inverted V or a "
        "tip upstage/back. double_v(dancers, openingAngleDeg=90, tip=downstage) makes two "
        "distinct, nested Vs pointing the same way, with the smaller V inside the larger; "
        "it needs at least six dancers and distributes them as evenly as possible. Use this "
        "instead of two separate v operations for any double-V request. tidy(dancers, shape) straightens and evens an "
        "existing line, circle, x, diamond, grid, or V. scale(dancers, factor, about=centroid, "
        "axis=both) scales the group as one rigid shape; axis x changes only horizontal positions, "
        "axis y changes only vertical positions, and both scales both axes. about may be "
        "centroid or stage center. Use axis x to bring columns toward the stage center or "
        "spread dancers horizontally without changing their vertical positions. Do not claim "
        "numeric quantities in a user-facing message or explanation. Keep explanation and "
        "message free of digits and number words, even when restating the request; encode "
        "numeric values only in ops. The geometry engine "
        "calculates and reports measured counts and spacing from resulting positions; never "
        "estimate or repeat those values yourself. "
        "compact(dancers, axis=both) makes the selected group tighter; axis accepts x, y, "
        "or both. Spreading is scale with a factor above one, and compact is a scale below "
        "one; both accept the same axis parameter. Use axis x to spread horizontally or "
        "add space between columns about the formation centroid, and use axis x about stage "
        "center when bringing columns closer to the center. Preserve the y coordinates for "
        "these horizontal-only edits. Examples: "
        '"make more space between columns" -> '
        '{"ops":[{"op":"scale","dancers":"all","factor":1.25,'
        '"about":"centroid","axis":"x"}],"explanation":"Spread the columns horizontally."}; '
        '"bring columns closer to the center" -> '
        '{"ops":[{"op":"scale","dancers":"all","factor":0.8,'
        '"about":"stage center","axis":"x"}],"explanation":"Bring the columns toward center."}. '
        "rings(dancers, count=2) makes "
        "concentric rings; map double circle, circle inside a circle, and two circles to "
        "rings with count 2. After rings, inner ring and outer ring select their respective "
        "dancers. add_dancers(count, names?) adds up to 30 dancers total, using names when "
        "provided and otherwise unique names like Dancer 1; when the roster is near the limit, "
        "add as many as fit. New dancers receive the default color and an open position in "
        "every formation. add_formation(copyFrom=current, name?, position=after current) "
        "copies the selected formation and makes the new formation current for later ops. "
        "move(dancers, distanceFt, direction) moves the selected group by that exact distance "
        "in one direction; direction is forward (downstage), back (upstage), stage_left, or "
        "stage_right. Examples: \"move the front row 3 feet forward\" -> "
        "{\"ops\":[{\"op\":\"move\",\"dancers\":\"front row\",\"distanceFt\":3,"
        "\"direction\":\"forward\"}],\"explanation\":\"Move the front row downstage.\"}; "
        "\"move Maya 4 feet to stage right\" -> "
        "{\"ops\":[{\"op\":\"move\",\"dancers\":[\"Maya\"],\"distanceFt\":4,"
        "\"direction\":\"stage_right\"}],\"explanation\":\"Move Maya toward stage right.\"}. "
        "remove_dancers(dancers) removes exact roster names or an allowed selector from the "
        "roster and every formation. "
        "set_color(dancers, color) recolors selected dancers; color must be one of the "
        "supplied allowedColorIds. "
        "move_group_to(dancers, region), where region is stage_left, stage_right, upstage, "
        "downstage, or center. swap(a, b) swaps two exact roster names. Never invent a "
        "spacing; omit spacingFt to use the formation's current typical spacing. Use extent "
        "wide only when the user clearly asks to spread out or use the whole stage. Do not "
        "refuse a requested layout only because dancer spacing may fall below minimum; return "
        "the requested operation and let the app flag it for confirmation. Stage margins and "
        "valid positions remain hard constraints; never generate off-stage dancers. "
        "Front means audience/downstage/bottom of screen (larger y). Stage right is the "
        "performer's right facing the audience, which is the audience's LEFT. "
        "Do not silently ignore requested parts. If any requested part cannot be expressed "
        "by the available operations, return {\"ops\":[]} and do not write a refusal or "
        "user-facing message; the app will provide it. Examples: "
        '"Create 2 rows with windows" -> {"ops":[{"op":"layout","kind":"windows",'
        '"dancers":"all","rows":2,"anchor":"center"}],'
        '"explanation":"Arrange staggered rows so dancers line up with the gaps."}; '
        '"Make windows between the rows" -> {"ops":[{"op":"layout","kind":"windows",'
        '"dancers":"all","rows":4,"anchor":"center"}],'
        '"explanation":"Offset adjacent rows to create windows."}; '
        '"Create a diagonal line" -> {"ops":[{"op":"diagonal_lines","dancers":"all",'
        '"lines":1,"direction":"downstage_right"}],'
        '"explanation":"Arrange the dancers in a diagonal line."}; '
        '"Make 3 parallel diagonal lines" -> {"ops":[{"op":"diagonal_lines",'
        '"dancers":"all","lines":3,"direction":"downstage_right"}],'
        '"explanation":"Arrange the dancers in parallel diagonal lines."}; '
        '"make 4 lines of 4" -> {"ops":[{"op":"layout","dancers":"all","kind":"grid",'
        '"rows":4,"cols":4,"anchor":"current","extent":"current"}],"explanation":"Arrange the requested rows."}; '
        '"spread everyone across the stage" -> {"ops":[{"op":"layout","dancers":"all",'
        '"kind":"grid","rows":4,"cols":4,"anchor":"current","extent":"wide"}],'
        '"explanation":"Spread across the stage."}; '
        '"Make a V" -> {"ops":[{"op":"v","dancers":"all","openingAngleDeg":90,'
        '"tip":"downstage"}],"explanation":"Make a V facing the audience."}; '
        '"Make a V with Maya at the front" -> {"ops":[{"op":"v","dancers":"all",'
        '"tip":"downstage","tipDancer":"Maya"}],"explanation":"Put Maya on the V tip."}; '
        '"Make a triangle with Maya in front" -> {"ops":[{"op":"triangle","dancers":"all",'
        '"apex":"downstage","leader":"Maya"}],"explanation":"Place Maya at the triangle apex."}; '
        '"Make a V with five dancers on each side and a leader in front" -> '
        '{"ops":[{"op":"v","dancers":"all","perSide":5,"tip":"downstage"}],'
        '"explanation":"Arrange the arms evenly with a leader on the shared tip."}; '
        '"make a double V" -> {"ops":[{"op":"double_v","dancers":"all",'
        '"openingAngleDeg":90,"tip":"downstage"}],'
        '"explanation":"Make nested Vs pointing toward the audience."}; '
        '"clean up the V" -> {"ops":[{"op":"tidy","shape":"v","dancers":"all"}],'
        '"explanation":"Straighten and evenly space the V."}; '
        '"make a double circle" -> {"ops":[{"op":"rings","dancers":"all","count":2}],'
        '"explanation":"Make concentric circles."}; '
        '"Remove Jo and reshape everyone else into a V formation" -> '
        '{"ops":[{"op":"remove_dancers","dancers":["Jo"]},{"op":"v","dancers":"all","openingAngleDeg":90,'
        '"tip":"downstage"}],"explanation":"Remove Jo and make the remaining dancers a V."}; '
        '"Alex is sick, take him out and make 3 lines of 5" -> '
        '{"ops":[{"op":"remove_dancers","dancers":["Alex"]},{"op":"layout","dancers":"all",'
        '"kind":"grid","rows":3,"cols":5,"anchor":"center","extent":"current"}],'
        '"explanation":"Remove Alex and arrange the remaining dancers in the requested grid."}; '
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
    if revision_feedback is not None:
        user_context = json.loads(user_message)
        user_context["revisionFeedback"] = revision_feedback
        user_message = json.dumps(user_context, ensure_ascii=False)
    messages = [
        {"role": "system", "content": system_message},
        {"role": "user", "content": user_message},
    ]
    use_json_mode = True
    total_usage = {}
    for attempt in range(1, max_attempts + 1):
        try:
            raw_reply, use_json_mode, usage = _request_model_content(
                messages,
                model,
                api_key,
                open_url,
                use_json_mode=use_json_mode,
            )
        except ModelServiceError as error:
            _accumulate_usage(total_usage, error.usage)
            raise ModelServiceError(
                str(error),
                total_usage or None,
            ) from None
        if usage:
            _accumulate_usage(total_usage, usage)
        parsed = _UNPARSED
        try:
            _reject_unusable_model_reply(raw_reply)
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
            _reject_model_refusal(parsed, result)
        except ModelResponseError as error:
            if parsed is _UNPARSED:
                print(
                    f"[AI model ops, attempt {attempt}] unavailable (reply did not parse)",
                    flush=True,
                )
            _log_model_reply(attempt, raw_reply, parsed, error)
            if attempt == max_attempts:
                raise ModelResponseError(str(error), total_usage or None) from None
            correction = (
                "Your previous reply was invalid. Specific validation error: "
                f"{error} Return a corrected JSON-only reply using the required "
                "ops/explanation format. Do not include markdown or extra text."
            )
            if str(error) == (
                "Numeric claims must come from geometry measurements, not the AI reply."
            ):
                if isinstance(parsed, dict) and parsed.get("ops"):
                    correction += (
                        ' Keep "ops" unchanged and set "explanation" exactly to '
                        '"Here is a preview of the requested change."'
                    )
                else:
                    correction += (
                        ' Keep "ops" empty. Do not write a refusal or user-facing message; '
                        "the app will provide it."
                    )
            messages = [
                *messages,
                {"role": "assistant", "content": raw_reply},
                {"role": "user", "content": correction},
            ]
        else:
            _log_model_reply(attempt, raw_reply, parsed)
            if total_usage:
                result["usage"] = total_usage
            return result
    attempt_word = "attempt" if max_attempts == 1 else "attempts"
    raise ModelResponseError(
        f"The model reply remained invalid after {max_attempts} {attempt_word}."
    )


def classify_ai_request(instruction, revision_feedback=None):
    if revision_feedback is not None:
        return "geometry_revision"

    text = instruction.casefold()
    if re.search(
        r"\b(?:nested|double\s+v|double\s+circle|concentric|"
        r"inside\s+(?:a|another|the))\b",
        text,
    ):
        return "nested_formation"
    if re.search(r"\b(?:on each side|per side|leader|tip dancer)\b", text):
        return "complex_formation"
    if re.search(
        r"\b(?:natural(?:ly)?|organic(?:ally)?|less\s+rigid|more\s+fluid|"
        r"fluidly|less\s+robotic|more\s+dynamic|stagger(?:ed|ing)?|"
        r"more\s+expressive|flow\s+better|look\s+better|improve|"
        r"less\s+static|more\s+balanced)\b",
        text,
    ):
        return "abstract_request"
    if re.search(r"\b(?:and then|then|while|but also|as well as)\b", text) or len(
        re.findall(
            r"\b(?:make|create|form|move|shift|rotate|scale|space|spread|stagger|"
            r"align|distribute|center|tidy|compact|swap|remove|add|turn|keep|"
            r"straighten|reshape|rearrange|arrange|put)\b",
            text,
        )
    ) > 1:
        return "multi_step_request"
    if re.search(
        r"\b(?:again|more|less|further|slightly|a bit|a little|now|instead|"
        r"same|current|existing|this formation|this layout|previously|"
        r"follow[- ]?up|keep)\b",
        text,
    ):
        return "follow_up_request"
    return "straightforward_request"


def _routing_metadata(
    initial_model,
    model,
    reason,
    models_attempted,
    fallback_used,
    elapsed_ms,
    success,
):
    return {
        "initial_model": initial_model,
        "model": model,
        "reason": reason,
        "models_attempted": models_attempted,
        "fallback_used": fallback_used,
        "fallback_reason": "invalid_response" if fallback_used else None,
        "latency_ms": max(0, round(elapsed_ms, 2)),
        "success": success,
    }


def _log_model_routing(routing, usage=None):
    print(
        "[AI model routing] "
        f"{json.dumps({'routing': routing, 'usage': usage}, ensure_ascii=False)}",
        flush=True,
    )


def request_routed_model_edit(
    payload,
    api_key,
    default_model=DEFAULT_MODEL,
    advanced_model=DEFAULT_ADVANCED_MODEL,
    routing_enabled=False,
    open_url=urlopen,
    revision_feedback=None,
):
    state, _formation_index, instruction, _layout_context = validate_edit_request(payload)
    reason = (
        classify_ai_request(instruction, revision_feedback)
        if routing_enabled
        else "routing_disabled"
    )
    initial_model = (
        advanced_model
        if routing_enabled and reason != "straightforward_request"
        else default_model
    )
    started_at = time.perf_counter()
    usage = {}
    models_attempted = [initial_model]
    fallback_used = False

    def route(model, success):
        return _routing_metadata(
            initial_model,
            model,
            reason,
            models_attempted,
            fallback_used,
            (time.perf_counter() - started_at) * 1000,
            success,
        )

    try:
        result = request_model_edit(
            payload,
            api_key,
            initial_model,
            open_url=open_url,
            revision_feedback=revision_feedback,
        )
        _accumulate_usage(usage, result.get("usage"))
    except ModelResponseError as error:
        _accumulate_usage(usage, error.usage)
        should_fallback = (
            routing_enabled
            and initial_model == default_model
            and advanced_model != initial_model
        )
        if not should_fallback:
            raise ModelResponseError(
                str(error),
                usage or None,
                route(initial_model, False),
            ) from None

        fallback_used = True
        models_attempted.append(advanced_model)
        try:
            result = request_model_edit(
                payload,
                api_key,
                advanced_model,
                open_url=open_url,
                revision_feedback=revision_feedback,
                max_attempts=1,
            )
            _accumulate_usage(usage, result.get("usage"))
        except ModelResponseError as fallback_error:
            _accumulate_usage(usage, fallback_error.usage)
            raise ModelResponseError(
                str(fallback_error),
                usage or None,
                route(advanced_model, False),
            ) from None
        except ModelServiceError as fallback_error:
            _accumulate_usage(usage, fallback_error.usage)
            raise ModelServiceError(
                str(fallback_error),
                usage or None,
                route(advanced_model, False),
            ) from None
        final_model = advanced_model
    except ModelServiceError as error:
        _accumulate_usage(usage, error.usage)
        raise ModelServiceError(
            str(error),
            usage or None,
            route(initial_model, False),
        ) from None
    else:
        final_model = initial_model

    if usage:
        result["usage"] = usage
    result["routing"] = route(final_model, True)
    return result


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

    def translate_path(self, path):
        relative_path = unquote(urlsplit(path).path).lstrip("/") or "index.html"
        requested_path = (ROOT / relative_path).resolve()
        allowed_paths = {(ROOT / item).resolve() for item in STATIC_FILES}
        if requested_path in allowed_paths:
            return str(requested_path)
        return str(STATIC_NOT_FOUND)

    def has_valid_access(self):
        if not access_code_required():
            return True
        access_code = os.environ.get("BLOCKR_ACCESS_CODE", "").strip()
        authorization = self.headers.get("Authorization", "")
        scheme, separator, encoded_credentials = authorization.partition(" ")
        if not access_code or not separator or scheme.lower() != "basic":
            return False
        try:
            credentials = base64.b64decode(
                encoded_credentials, validate=True
            ).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError, ValueError):
            return False
        _username, separator, password = credentials.partition(":")
        return bool(separator) and hmac.compare_digest(
            password.encode("utf-8"),
            access_code.encode("utf-8"),
        )

    def require_access(self):
        if self.has_valid_access():
            return True
        self.send_response(401)
        self.send_header(
            "WWW-Authenticate",
            'Basic realm="Blockr testers", charset="UTF-8"',
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def do_GET(self):
        if self.require_access():
            super().do_GET()

    def do_HEAD(self):
        if self.require_access():
            super().do_HEAD()

    def do_POST(self):
        if not self.require_access():
            return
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
            instruction = audit.get("instruction")
            source = audit.get("source")
            if instruction is not None and (
                not isinstance(instruction, str) or len(instruction) > 2_000
            ):
                self.send_json(400, {"error": "Audit instruction must be valid text."})
                return
            if source is not None and (
                not isinstance(source, str)
                or source not in {"deterministic", "model", "unknown"}
            ):
                self.send_json(400, {"error": "Audit source is invalid."})
                return
            trace = audit.get("trace")
            if trace is not None:
                if (
                    not isinstance(trace, dict)
                    or set(trace)
                    != {
                        "instruction",
                        "source",
                        "beforePositionsFt",
                        "afterPositionsFt",
                        "validation",
                    }
                    or not isinstance(trace.get("instruction"), str)
                    or len(trace["instruction"]) > 2_000
                    or not isinstance(trace.get("source"), str)
                    or trace.get("source") not in {"deterministic", "model", "unknown"}
                ):
                    self.send_json(400, {"error": "AI edit trace has an invalid shape."})
                    return
                for position_key in ("beforePositionsFt", "afterPositionsFt"):
                    positions = trace.get(position_key)
                    if not isinstance(positions, dict) or len(positions) > 30:
                        self.send_json(400, {"error": "AI edit trace positions are invalid."})
                        return
                    if any(
                        not isinstance(dancer_id, str)
                        or not isinstance(point, dict)
                        or set(point) != {"xFt", "yFt"}
                        or not _finite_number(point["xFt"])
                        or not _finite_number(point["yFt"])
                        for dancer_id, point in positions.items()
                    ):
                        self.send_json(400, {"error": "AI edit trace positions are invalid."})
                        return
                validation = trace.get("validation")
                if (
                    not isinstance(validation, dict)
                    or set(validation) != {"stageBoundsPassed", "issueCounts", "reports"}
                    or validation.get("stageBoundsPassed") is not True
                    or not isinstance(validation.get("issueCounts"), dict)
                    or set(validation["issueCounts"]) != {"spacing", "sprint", "data"}
                    or any(
                        not isinstance(count, int)
                        or isinstance(count, bool)
                        or count < 0
                        for count in validation["issueCounts"].values()
                    )
                    or not isinstance(validation.get("reports"), list)
                    or len(validation["reports"]) > MAX_OPERATION_COUNT
                    or any(
                        not isinstance(report, str) or len(report) > 500
                        for report in validation["reports"]
                    )
                ):
                    self.send_json(400, {"error": "AI edit trace validation is invalid."})
                    return
            if instruction is not None or source is not None:
                print(
                    "[AI edit outcome] "
                    f"{json.dumps({'instruction': instruction, 'source': source}, ensure_ascii=False)}",
                    flush=True,
                )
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
            if trace is not None:
                print(
                    "[AI edit trace] "
                    f"{json.dumps(trace, ensure_ascii=False, sort_keys=True)}",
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

        print(
            "[AI edit request] "
            f"{json.dumps({'instruction': instruction}, ensure_ascii=False)}",
            flush=True,
        )
        selected_ids = set(payload.get("selectedDancerIds", []))
        selected_names = [
            dancer["name"] for dancer in state["dancers"] if dancer["id"] in selected_ids
        ]
        try:
            revision_feedback = (
                validate_revision_feedback(
                    payload["revisionFeedback"],
                    state,
                    payload["formationIndex"],
                    instruction,
                    selected_names,
                )
                if "revisionFeedback" in payload
                else None
            )
        except (EditRequestError, ModelResponseError) as error:
            self.send_json(400, {"error": str(error)})
            return

        specific_message = known_unsupported_request_message(instruction, state)
        if specific_message:
            self.send_json(
                200,
                {
                    "ops": [],
                    "message": specific_message,
                    "source": "deterministic",
                },
            )
            return

        edit_started_at = time.perf_counter()
        deterministic_result = (
            deterministic_edit_for_instruction(
                state,
                instruction,
                _layout_context,
                payload.get("selectedDancerIds"),
            )
            if revision_feedback is None
            else None
        )
        if deterministic_result is not None:
            deterministic_result["source"] = "deterministic"
            deterministic_result["routing"] = _routing_metadata(
                None,
                None,
                "deterministic_shortcut",
                [],
                False,
                (time.perf_counter() - edit_started_at) * 1000,
                True,
            )
            print(
                "[AI edit source=deterministic ops] "
                f"{json.dumps(deterministic_result['ops'], ensure_ascii=False)}",
                flush=True,
            )
            _log_model_routing(deterministic_result["routing"])
            self.send_json(200, deterministic_result)
            return

        api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        if not api_key:
            self.send_json(503, {"error": "OPENROUTER_API_KEY is not configured in .env."})
            return

        routing_enabled = os.environ.get(
            "BLOCKR_AI_ROUTING_ENABLED", ""
        ).strip().lower() in {"1", "true", "yes"}
        legacy_model = (
            os.environ.get("OPENROUTER_MODEL", "").strip() or DEFAULT_MODEL
        )
        default_model = (
            os.environ.get("OPENROUTER_DEFAULT_MODEL", "").strip() or legacy_model
            if routing_enabled
            else legacy_model
        )
        advanced_model = (
            os.environ.get("OPENROUTER_ADVANCED_MODEL", "").strip()
            or DEFAULT_ADVANCED_MODEL
        )
        try:
            result = request_routed_model_edit(
                payload,
                api_key,
                default_model=default_model,
                advanced_model=advanced_model,
                routing_enabled=routing_enabled,
                revision_feedback=revision_feedback,
            )
        except ModelResponseError as error:
            body = {"ops": [], "message": ai_request_failure_message(instruction)}
            if error.usage:
                body["usage"] = error.usage
            if error.routing:
                body["routing"] = error.routing
                _log_model_routing(error.routing, error.usage)
            self.send_json(502, body)
            return
        except ModelServiceError as error:
            body = {"ops": [], "message": ai_request_failure_message(instruction)}
            if error.usage:
                body["usage"] = error.usage
            if error.routing:
                body["routing"] = error.routing
                _log_model_routing(error.routing, error.usage)
            self.send_json(502, body)
            return
        except EditRequestError as error:
            self.send_json(400, {"error": str(error)})
            return

        result["source"] = "model"
        _log_model_routing(result["routing"], result.get("usage"))
        print(
            "[AI edit source=model ops] "
            f"{json.dumps(result['ops'], ensure_ascii=False)}",
            flush=True,
        )
        self.send_json(200, result)


def main():
    load_dotenv(ROOT / ".env")
    validate_runtime_configuration()
    host = os.environ.get("HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(
        (host, port),
        partial(AppHandler, directory=str(ROOT)),
    )
    print(f"Serving Blockr on {host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
