import base64
import binascii
import hmac
import json
import math
import os
import re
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
    def __init__(self, message, usage=None):
        super().__init__(message)
        self.usage = usage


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
            "move": ({"op", "dancers", "distanceFt", "direction"}, set()),
            "move_group_to": ({"op", "dancers", "region"}, set()),
            "layout": (
                {"op", "kind", "dancers"},
                {
                    "rows", "cols", "perRow", "spacingFt", "extent", "anchor",
                    "adjacentPairs",
                },
            ),
            "distribute_rows": ({"op", "dancers"}, {"toleranceFt"}),
            "distribute_columns": ({"op", "dancers"}, {"toleranceFt"}),
            "stagger_rows": (
                {"op", "dancers", "offsetFt", "direction"},
                {"toleranceFt"},
            ),
            "rotate": ({"op", "dancers", "degrees"}, {"about"}),
            "v": (
                {"op", "dancers"},
                {"openingAngleDeg", "tip", "perSide", "tipDancer"},
            ),
            "double_v": (
                {"op", "dancers"},
                {"openingAngleDeg", "tip"},
            ),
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
        elif operation_name == "rotate":
            _validate_operation_number(
                operation["degrees"], f"Operation {index} degrees", minimum=-180, maximum=180
            )
            if operation["degrees"] == 0:
                raise ModelResponseError(f"Operation {index} degrees must be nonzero.")
            if not isinstance(operation.get("about", "centroid"), str) or operation.get(
                "about", "centroid"
            ) not in {"centroid", "stage center"}:
                raise ModelResponseError(
                    f"Operation {index} about must be centroid or stage center."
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
    return bool(
        re.search(r"\b(?:whole|full|entire)\s+stage\b", normalized)
        or re.search(
            r"\b(?:across|throughout|over)\s+(?:the\s+)?(?:whole\s+)?stage\b",
            normalized,
        )
        or re.search(r"\buse\s+(?:the\s+)?(?:whole\s+)?stage\b", normalized)
        or re.search(r"\bfrom\s+wing\s+to\s+wing\b", normalized)
    )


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

    double_v_requested = re.search(
        r"\bdouble[\s-]+vs?\b", instruction, flags=re.IGNORECASE
    )
    spacing_factor = _relative_spacing_factor(instruction)
    if double_v_requested and spacing_factor is not None:
        explicitly_new_double_v = re.search(
            r"\b(?:new|create|build|form|start)\b",
            instruction,
            flags=re.IGNORECASE,
        )
        selected_names = explicit_names or [dancer["name"] for dancer in roster]
        if explicitly_new_double_v and len(selected_names) < 6:
            return {
                "ops": [],
                "explanation": "A double V needs at least six dancers.",
            }
        operations = []
        if explicitly_new_double_v:
            operations.append({"op": "double_v", "dancers": selected_names})
        operations.append(
            {
                "op": "scale",
                "dancers": "all",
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
        selected_names = explicit_names or [dancer["name"] for dancer in roster]
        if len(selected_names) < 6:
            return {
                "ops": [],
                "explanation": "A double V needs at least six dancers.",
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
        return {
            "ops": [{
                "op": "scale",
                "dancers": "all",
                "factor": spacing_factor,
                "about": "stage center",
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


def request_model_edit(
    payload,
    api_key,
    model=DEFAULT_MODEL,
    open_url=urlopen,
    revision_feedback=None,
):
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
        "extent?, anchor?, adjacentPairs?), where kind is grid, rows, circle, arc, wedge, diamond, x, "
        "or line; grid requires rows and cols; rows requires rows and/or perRow; extent is "
        "current, wide, or tight; anchor is current, upstage, downstage, stage_left, "
        "stage_right, or center. For named dancers who must stay adjacent in a grid, use "
        'adjacentPairs:[{"dancers":["Maya","Jo"],"row":"front"}]; each dancer may appear '
        "in only one pair. distribute_rows(dancers, toleranceFt?) and "
        "distribute_columns(dancers, toleranceFt?) evenly distribute existing groups. "
        "stagger_rows(dancers, offsetFt, direction, toleranceFt?) shifts alternate existing "
        "rows horizontally; direction is stage_left or stage_right. Example: "
        '"make the lines (horizontal) staggered" -> '
        '{"ops":[{"op":"stagger_rows","dancers":"all","offsetFt":2,'
        '"direction":"stage_right"}],"explanation":"Offset alternating horizontal lines."}. '
        "rotate(dancers, degrees, about=centroid) rotates the selected group; about may be "
        "centroid or stage center. Combine these with scale, distribute_rows, "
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
        "move(dancers, distanceFt, direction) moves the selected group by that exact distance "
        "in one direction; direction is forward (downstage), back (upstage), stage_left, or "
        "stage_right. Examples: \"move the front row 3 feet forward\" -> "
        "{\"ops\":[{\"op\":\"move\",\"dancers\":\"front row\",\"distanceFt\":3,"
        "\"direction\":\"forward\"}],\"explanation\":\"Move the front row 3 feet forward.\"}; "
        "\"move Maya 4 feet to stage right\" -> "
        "{\"ops\":[{\"op\":\"move\",\"dancers\":[\"Maya\"],\"distanceFt\":4,"
        "\"direction\":\"stage_right\"}],\"explanation\":\"Move Maya 4 feet toward stage right.\"}. "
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
        "If a request cannot be expressed, return "
        '{"ops":[],"explanation":"reason"}. Examples: '
        '"make 4 lines of 4" -> {"ops":[{"op":"layout","dancers":"all","kind":"grid",'
        '"rows":4,"cols":4,"anchor":"current","extent":"current"}],"explanation":"Four lines of four."}; '
        '"spread everyone across the stage" -> {"ops":[{"op":"layout","dancers":"all",'
        '"kind":"grid","rows":4,"cols":4,"anchor":"current","extent":"wide"}],'
        '"explanation":"Spread across the stage."}; '
        '"Make a V" -> {"ops":[{"op":"v","dancers":"all","openingAngleDeg":90,'
        '"tip":"downstage"}],"explanation":"Make a V facing the audience."}; '
        '"Make a V with Maya at the front" -> {"ops":[{"op":"v","dancers":"all",'
        '"tip":"downstage","tipDancer":"Maya"}],"explanation":"Put Maya on the V tip."}; '
        '"Make a V with five dancers on each side and a leader in front" -> '
        '{"ops":[{"op":"v","dancers":"all","perSide":5,"tip":"downstage"}],'
        '"explanation":"Make two five-dancer arms with a leader on the shared tip."}; '
        '"make a double V" -> {"ops":[{"op":"double_v","dancers":"all",'
        '"openingAngleDeg":90,"tip":"downstage"}],'
        '"explanation":"Make two nested Vs pointing toward the audience."}; '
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
    for attempt in (1, 2):
        raw_reply, use_json_mode, usage = _request_model_content(
            messages,
            model,
            api_key,
            open_url,
            use_json_mode=use_json_mode,
        )
        if usage:
            for key, value in usage.items():
                total_usage[key] = total_usage.get(key, 0) + value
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
                raise ModelResponseError(str(error), total_usage or None) from None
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
            if total_usage:
                result["usage"] = total_usage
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

        deterministic_result = (
            deterministic_edit_for_instruction(state, instruction)
            if revision_feedback is None
            else None
        )
        if deterministic_result is not None:
            deterministic_result["source"] = "deterministic"
            print(
                "[AI edit source=deterministic ops] "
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
                revision_feedback=revision_feedback,
            )
        except ModelResponseError as error:
            message = (
                str(error)
                if "color must be one of:" in str(error)
                else MODEL_FORMAT_ERROR
            )
            body = {"error": message}
            if error.usage:
                body["usage"] = error.usage
            self.send_json(502, body)
            return
        except ModelServiceError as error:
            self.send_json(502, {"error": str(error)})
            return
        except EditRequestError as error:
            self.send_json(400, {"error": str(error)})
            return

        result["source"] = "model"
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
