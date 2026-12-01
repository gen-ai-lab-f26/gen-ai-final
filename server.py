import json
import math
import os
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
    for dancer in dancers:
        if not isinstance(dancer, dict):
            raise EditRequestError("Each dancer must be an object.")
        dancer_id = dancer.get("id")
        if not isinstance(dancer_id, str) or not dancer_id or dancer_id in dancer_ids:
            raise EditRequestError("Dancer ids must be unique non-empty strings.")
        if not isinstance(dancer.get("name"), str) or not isinstance(dancer.get("color"), str):
            raise EditRequestError("Each dancer must include its current name and color.")
        dancer_ids.add(dancer_id)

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

    instruction = payload.get("instruction")
    if not isinstance(instruction, str) or not instruction.strip():
        raise EditRequestError("instruction must not be empty.")
    if len(instruction) > 2_000:
        raise EditRequestError("instruction must be 2,000 characters or fewer.")

    return state, formation_index, instruction.strip()


def validate_model_edit(result, state, formation_index):
    if not isinstance(result, dict) or set(result) != {"positions", "explanation"}:
        raise ModelResponseError("The model response must contain only positions and explanation.")
    proposed_positions = result["positions"]
    explanation = result["explanation"]
    if not isinstance(proposed_positions, dict):
        raise ModelResponseError("positions must be an object keyed by dancer id.")
    if not isinstance(explanation, str) or not explanation.strip():
        raise ModelResponseError("explanation must be a non-empty string.")

    formation = state["formations"][formation_index]
    dancer_ids = {dancer["id"] for dancer in state["dancers"]}
    positions = {}
    for dancer_id, position in proposed_positions.items():
        if dancer_id not in dancer_ids:
            continue
        if (
            not isinstance(position, dict)
            or not _finite_number(position.get("x"))
            or not _finite_number(position.get("y"))
        ):
            raise ModelResponseError(f"The proposed position for {dancer_id} is invalid.")
        old_position = formation["positions"][dancer_id]
        x = max(0.0, min(1.0, float(position["x"])))
        y = max(0.0, min(1.0, float(position["y"])))
        if x != old_position["x"] or y != old_position["y"]:
            positions[dancer_id] = {"x": x, "y": y}

    if not positions:
        raise ModelResponseError("The model returned no changed positions for known dancers.")

    return {
        "positions": positions,
        "explanation": " ".join(explanation.split()),
    }


def request_model_edit(payload, api_key, model=DEFAULT_MODEL, open_url=urlopen):
    state, formation_index, instruction = validate_edit_request(payload)
    system_message = (
        "You help choreographers adjust dancer positions within a stage formation. "
        "Return only a JSON object with exactly two keys: positions and explanation. "
        "positions must map existing dancer ids to normalized x and y numbers from 0 to 1. "
        "Only propose positions for dancers that should move. Never add, remove, rename, "
        "or recolor dancers. explanation must be one short line."
    )
    user_message = json.dumps(
        {
            "state": state,
            "formationIndex": formation_index,
            "instruction": instruction,
        },
        ensure_ascii=False,
    )
    request_body = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": system_message},
                {"role": "user", "content": user_message},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2,
        }
    ).encode("utf-8")
    request = Request(
        OPENROUTER_URL,
        data=request_body,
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
        raise ModelServiceError(f"Model provider returned HTTP {error.code}.") from None
    except (TimeoutError, URLError):
        raise ModelServiceError("Could not reach the model provider.") from None

    if len(provider_response) > MAX_RESPONSE_BYTES:
        raise ModelServiceError("Model provider response was too large.")
    try:
        envelope = json.loads(provider_response)
        content = envelope["choices"][0]["message"]["content"]
        result = json.loads(content)
    except (json.JSONDecodeError, KeyError, IndexError, TypeError):
        raise ModelResponseError("The model did not return valid JSON.") from None

    return validate_model_edit(result, state, formation_index)


class AppHandler(SimpleHTTPRequestHandler):
    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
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
            state, formation_index, _ = validate_edit_request(payload)
        except (json.JSONDecodeError, UnicodeDecodeError, EditRequestError) as error:
            self.send_json(400, {"error": str(error)})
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
            self.send_json(502, {"error": str(error)})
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
