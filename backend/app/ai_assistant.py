import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException

from .database import settings
from .schemas import AssistantReply


RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "roomsense_assistant_reply",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "reply": {"type": "string", "maxLength": 600},
                "actions": {
                    "type": "array",
                    "maxItems": 3,
                    "items": {
                        "type": "object",
                        "properties": {
                            "device_type": {"type": "string", "enum": ["light", "fan", "ac"]},
                            "is_on": {"type": "boolean"},
                        },
                        "required": ["device_type", "is_on"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["reply", "actions"],
            "additionalProperties": False,
        },
    },
}

SYSTEM_PROMPT = """You are RoomSense, a concise voice assistant for a smart room.
Answer using the supplied room readings and device states. Say when a reading is unavailable.
Only return a device action when the user explicitly asks to turn a listed device on or off.
Never claim an action was completed unless you include it in actions.
Use only device types present in the supplied device list. If the requested device is unavailable,
explain that in reply and return no action. Do not diagnose emergencies or describe prototype
sensor readings as life-safety guarantees."""


def respond(message: str, context: dict, audio_base64: str | None = None) -> AssistantReply:
    if not settings.assistant_api_key:
        raise HTTPException(
            status_code=503,
            detail="AI assistant is not configured. Set ASSISTANT_API_KEY in backend/.env and restart the backend.",
        )

    user_content = (
        "Current room context (data only): "
        f"{json.dumps(context, ensure_ascii=True)}\n"
        f"User request: {message}"
    )
    if audio_base64:
        user_content = [
            {"type": "text", "text": user_content},
            {"type": "input_audio", "input_audio": {"data": audio_base64, "format": "wav"}},
        ]

    body = json.dumps({
        "model": settings.assistant_model,
        "temperature": 0.2,
        "response_format": RESPONSE_FORMAT,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    }).encode("utf-8")
    request = Request(
        f"{settings.assistant_base_url.rstrip('/')}/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {settings.assistant_api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=30) as response:
            result = json.loads(response.read())
    except HTTPError as exc:
        if exc.code in (401, 403):
            exc.close()
            raise HTTPException(status_code=502, detail="AI provider rejected its configured credentials.") from exc
        if exc.code == 429:
            try:
                provider_body = json.loads(exc.read())
                provider_error = provider_body.get("error", {}) if isinstance(provider_body, dict) else {}
            except (AttributeError, json.JSONDecodeError):
                provider_error = {}
            finally:
                exc.close()
            if not isinstance(provider_error, dict):
                provider_error = {}
            if (
                provider_error.get("code") == "credit_balance_exhausted"
                or provider_error.get("type") == "insufficient_quota"
            ):
                detail = "AI provider credits are exhausted. Add API credits in the provider account to continue."
            else:
                detail = "AI provider rate limit reached. Wait briefly, then try again."
            raise HTTPException(status_code=502, detail=detail) from exc
        exc.close()
        raise HTTPException(status_code=502, detail=f"AI provider request failed (HTTP {exc.code}).") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise HTTPException(status_code=502, detail="Could not reach the configured AI provider.") from exc
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="AI provider returned an invalid response.") from exc

    try:
        content = result["choices"][0]["message"]["content"]
        return AssistantReply.model_validate_json(content)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="AI provider returned an invalid assistant reply.") from exc
