import asyncio
import json
import logging
import re
from typing import Any, Dict, List, Optional

import httpx

from ..core.config import settings, is_masked_api_key

logger = logging.getLogger(__name__)


class LLMHTTPError(Exception):
    """The endpoint answered with a non-200 status."""

    def __init__(self, status: int, text: str):
        super().__init__(f"API Error {status}: {text}")
        self.status = status


class LLMTimeout(Exception):
    """No answer within LLM_TIMEOUT (the message says "timed out")."""


class LLMBadReply(Exception):
    """HTTP 200 without a chat reply in it: an error body (LM Studio sends
    {"error": "..."} with 200 while a model unloads or after a crash), or not
    JSON at all."""


# a local model answers one request at a time: a storyboard queued behind
# another request (or a model still loading) needs minutes, and a request we
# give up on keeps the model busy anyway
LLM_TIMEOUT = 900.0


class StoryboardJSONError(ValueError):
    """The model's storyboard reply could not be read as JSON panels."""


# Structured output: LM Studio (MLX and llama.cpp) and OpenAI constrain the
# reply to this schema, so quotes from the story can't break the JSON.
STORYBOARD_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "panels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "scene": {"type": "string"},
                    "characters": {"type": "array", "items": {"type": "string"}},
                    "dialogue": {"type": "string"},
                },
                "required": ["scene", "characters", "dialogue"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["panels"],
    "additionalProperties": False,
}
STORYBOARD_FORMAT = {"type": "json_schema",
                     "json_schema": {"name": "storyboard", "strict": True,
                                     "schema": STORYBOARD_SCHEMA}}

_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)


def _repair_json(text: str) -> str:
    """Fix what small models get wrong in JSON: a double quote inside a
    string that is not escaped (copied dialogue: "Jack: "Wait!""), raw
    newlines or tabs inside strings, and trailing commas. A quote closes the
    string only when what follows could follow a JSON string."""
    out = []
    i, n = 0, len(text)
    in_str = False

    def next_nonspace(j: int) -> int:
        while j < n and text[j] in " \t\r\n":
            j += 1
        return j

    while i < n:
        c = text[i]
        if in_str:
            if c == "\\" and i + 1 < n:
                out.append(text[i:i + 2])
                i += 2
                continue
            if c == '"':
                j = next_nonspace(i + 1)
                closes = j >= n or text[j] in ":}]"
                if not closes and text[j] == ",":
                    k = next_nonspace(j + 1)
                    closes = k >= n or text[k] in '"{[]}' or text[k].isdigit()
                if closes:
                    in_str = False
                    out.append(c)
                else:
                    out.append('\\"')
            elif c == "\n":
                out.append("\\n")
            elif c == "\t":
                out.append("\\t")
            elif c == "\r":
                pass
            else:
                out.append(c)
        else:
            if c == '"':
                in_str = True
            elif c == ",":
                j = next_nonspace(i + 1)
                if j < n and text[j] in "}]":
                    i += 1
                    continue
            out.append(c)
        i += 1
    return "".join(out)


def _normalise_panels(data: Any) -> List[Dict[str, Any]]:
    if isinstance(data, dict):
        data = data.get("panels", next((v for v in data.values() if isinstance(v, list)), None))
    if not isinstance(data, list):
        raise StoryboardJSONError("the reply has no list of panels")
    panels = []
    for item in data:
        if not isinstance(item, dict) or not str(item.get("scene") or "").strip():
            continue
        p = dict(item)
        chars = p.get("characters")
        if isinstance(chars, str):
            chars = [c.strip() for c in chars.split(",") if c.strip()]
        p["characters"] = [str(c) for c in chars] if isinstance(chars, list) else []
        p["dialogue"] = "" if p.get("dialogue") is None else str(p["dialogue"])
        panels.append(p)
    if not panels:
        raise StoryboardJSONError("the reply has no panels with a scene")
    return panels


def parse_storyboard(content: str) -> List[Dict[str, Any]]:
    """Panels from a storyboard reply: ``{"panels": [...]}`` or a bare array,
    after any <think> block and code fence; repaired once if it is not
    valid JSON. Raises StoryboardJSONError."""
    text = _THINK.sub("", content or "")
    text = re.sub(r"^.*?</think>", "", text, flags=re.S | re.I)   # unopened end tag
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if not starts:
        raise StoryboardJSONError("the reply contains no JSON")
    start = min(starts)
    end = max(text.rfind("}"), text.rfind("]"))
    if end <= start:
        raise StoryboardJSONError("the reply contains no complete JSON")
    blob = text[start:end + 1]
    try:
        data = json.loads(blob)
    except json.JSONDecodeError as first:
        try:
            data = json.loads(_repair_json(blob))
        except json.JSONDecodeError:
            raise StoryboardJSONError(str(first)) from None
    return _normalise_panels(data)


def _norm_endpoint(url: str) -> str:
    return (url or "").strip().rstrip("/").lower()


def _chat_url(endpoint: str) -> str:
    """``<endpoint>/chat/completions``; an endpoint saved as ".../v1/" must
    not become ".../v1//chat/completions"."""
    return f"{(endpoint or '').strip().rstrip('/')}/chat/completions"


class OpenAIClient:
    """An OpenAI-compatible chat client configured from settings.api.

    Request handlers must not reconfigure the shared module-level ``client``:
    two concurrent requests (a batch enhance awaiting each scene, a
    storyboard on another endpoint) would then send with each other's
    endpoint, key and model. ``for_request`` builds a request-local client
    instead."""

    def __init__(self):
        self.reload_from_settings()

    @classmethod
    def for_request(cls, endpoint: Optional[str] = None, api_key: Optional[str] = None,
                    model: Optional[str] = None, temperature: Optional[float] = None,
                    thinking: Optional[bool] = None) -> "OpenAIClient":
        """A fresh client from the current settings with this request's
        overrides applied (the stored key still only goes to the stored
        endpoint, see apply_request_endpoint). Nothing shared is mutated."""
        c = cls()
        c.apply_request_endpoint(endpoint, api_key)
        if model:
            c.update_config(model=model)
        if temperature is not None:
            c.update_config(temperature=temperature)
        if thinking is not None:
            c.update_config(thinking=thinking)
        return c

    def reload_from_settings(self):
        self.endpoint = settings.api.endpoint
        self.api_key = settings.api.api_key
        self.model = settings.api.model
        self.temperature = settings.api.temperature
        self.max_tokens = settings.api.max_tokens
        self.thinking = settings.api.thinking
        self.storyboard_system_prompt = settings.api.storyboard_system_prompt
        self.prompt_system_prompt = settings.api.prompt_system_prompt
        self.tags_system_prompt = settings.api.tags_system_prompt

    def update_config(self, endpoint: str = None, api_key: str = None, 
                     model: str = None, temperature: float = None, 
                     max_tokens: int = None, thinking: bool = None):
        if endpoint:
            self.endpoint = endpoint
        if api_key is not None:
            self.api_key = api_key
        if model:
            self.model = model
        if temperature is not None:
            self.temperature = temperature
        if max_tokens:
            self.max_tokens = max_tokens
        if thinking is not None:
            self.thinking = thinking

    def apply_request_endpoint(self, endpoint: Optional[str],
                               api_key: Optional[str]) -> None:
        """Per-request endpoint/key overrides (call after reload_from_settings).

        The stored api_key is only ever sent to the stored endpoint: a
        request naming another endpoint must bring its own key (or gets
        none) — otherwise any caller could point the server at their own
        host and collect the user's key. A masked echo of the stored key
        (from GET /api/settings/) never counts as a key."""
        own_key = api_key if api_key is not None and not is_masked_api_key(api_key) \
            else None
        if endpoint and _norm_endpoint(endpoint) != _norm_endpoint(settings.api.endpoint):
            self.update_config(endpoint=endpoint, api_key=own_key or "")
        elif own_key is not None:
            self.update_config(api_key=own_key)

    async def ping(self, timeout: float = 60.0) -> Dict[str, Any]:
        """One tiny chat request (Settings → API "Test"): ``{ok, model, reply,
        durationMs}`` or ``{ok: False, error, hint, status}``. Never raises."""
        import time
        if not (self.endpoint or "").strip().rstrip("/"):
            return {"ok": False, "status": None, "error": "No API endpoint set.",
                    "hint": "Enter the endpoint, e.g. https://api.openai.com/v1 or http://127.0.0.1:1234/v1 for LM Studio."}
        url = _chat_url(self.endpoint)
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload: Dict[str, Any] = {"messages": [{"role": "user", "content": "Reply with the word OK."}],
                                   "max_tokens": 16}
        if self.model:
            payload["model"] = self.model
        started = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=timeout, trust_env=False, http2=False) as http_client:
                response = await http_client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException:
            return {"ok": False, "status": None, "error": f"No answer from {url} within {int(timeout)} s.",
                    "hint": "The server is reachable but slow: a large model may still be loading. Try again in a moment."}
        except httpx.HTTPError as e:
            return {"ok": False, "status": None, "error": f"Could not reach {url}: {e}",
                    "hint": "Check the address and that the server (LM Studio, Ollama, …) is running."}
        ms = int((time.monotonic() - started) * 1000)
        if response.status_code != 200:
            body = (response.text or "")[:300]
            try:
                err = response.json().get("error")
                body = (err.get("message") if isinstance(err, dict) else err) or body
            except Exception:
                pass
            status = response.status_code
            hint = ("The API key was rejected: check it." if status in (401, 403)
                    else "The endpoint usually ends in /v1 (e.g. http://127.0.0.1:1234/v1), and the model name must exist there."
                    if status == 404
                    else "Check the model name: the server did not accept the request." if status in (400, 422)
                    else "The server had a problem; see its log (a crashed model in LM Studio?).")
            return {"ok": False, "status": status, "error": f"HTTP {status}: {body}".strip(), "hint": hint}
        try:
            data = response.json()
            reply = data["choices"][0]["message"].get("content") or ""
        except Exception:
            return {"ok": False, "status": 200, "error": f"{url} answered, but not an OpenAI-compatible reply.",
                    "hint": "The endpoint usually ends in /v1 (e.g. http://127.0.0.1:1234/v1)."}
        return {"ok": True, "model": data.get("model") or self.model or "", "reply": reply.strip()[:200],
                "durationMs": ms}

    async def chat_completion(self, messages: list, temperature: float = None,
                              system_prompt: str = None,
                              response_format: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        temp = temperature if temperature is not None else self.temperature
        
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        all_messages = []
        if system_prompt:
            all_messages.append({"role": "system", "content": system_prompt})
        all_messages.extend(messages)
        
        payload: Dict[str, Any] = {
            "messages": all_messages,
        }
        
        if temp and temp > 0:
            payload["temperature"] = temp
        
        if self.max_tokens and self.max_tokens > 0:
            payload["max_tokens"] = min(self.max_tokens, 8192)
        
        if self.model:
            payload["model"] = self.model

        if response_format:
            payload["response_format"] = response_format
        
        url = _chat_url(self.endpoint)
        logger.info(
            "openai.chat_completion url=%s model=%s msgs=%d max_tokens=%d",
            url,
            self.model or "<none>",
            len(all_messages),
            payload.get("max_tokens", 0),
        )
        
        try:
            async with httpx.AsyncClient(timeout=LLM_TIMEOUT, trust_env=False, http2=False) as http_client:
                response = await http_client.post(
                    url,
                    headers=headers,
                    json=payload
                )
        except httpx.TimeoutException as e:
            logger.warning("openai.chat_completion timed out url=%s", url)
            raise LLMTimeout(f"timed out: no answer from {url} within {int(LLM_TIMEOUT // 60)} min "
                             "(the model may still be loading, or busy with another request)") from e
        except httpx.HTTPError as e:
            logger.exception("openai.chat_completion transport error url=%s: %s", url, e)
            raise httpx.TransportError(f"could not reach {url}: {e or e.__class__.__name__}") from e
        
        logger.info(
            "openai.chat_completion response status=%d url=%s",
            response.status_code,
            url,
        )
        
        if response.status_code != 200:
            error_text = response.text[:500] if response.text else ""
            logger.error(
                "openai.chat_completion non-200 status=%d body=%s",
                response.status_code,
                error_text,
            )
            raise LLMHTTPError(response.status_code, error_text)

        try:
            data = response.json()
        except ValueError:
            data = None
        if not isinstance(data, dict) or not isinstance(data.get("choices"), list) or not data["choices"] \
                or not isinstance(data["choices"][0], dict) or "message" not in data["choices"][0]:
            err = data.get("error") if isinstance(data, dict) else None
            if isinstance(err, dict):
                err = err.get("message") or json.dumps(err)
            body = (response.text or "")[:300]
            logger.error("openai.chat_completion 200 without a reply url=%s body=%s", url, body)
            raise LLMBadReply(f"the LLM answered with an error: {err}" if err
                              else f"{url} answered, but not an OpenAI-compatible reply: {body[:200]!r}")
        return data

    async def generate_storyboard(self, text: str, detail_level: int) -> Dict[str, Any]:
        """{"panels": [...]} or {"panels": [], "error": "..."}. Asks for
        structured output (falls back without it when the endpoint refuses
        it), repairs near-JSON, and retries the model once with the parse
        error before giving up. A writer's script (PAGE / PANEL / VISUAL) is
        read one panel per script panel instead, without the LLM
        (``"source": "script"``): asked for 5-6 scenes, the LLM summarises it."""
        from ..script_panels import script_panels
        panels = await asyncio.to_thread(script_panels, text)
        if panels:
            logger.info("storyboard: read %d panels from a writer's script", len(panels))
            return {"panels": panels, "source": "script"}
        detail_prompts = {
            1: "Provide a very abstract summary with only 1-2 key scenes.",
            2: "Provide a brief summary with 3-4 main scenes.",
            3: "Provide a balanced breakdown with 5-6 key scenes.",
            4: "Provide a detailed breakdown with 7-8 scenes including character interactions.",
            5: "Provide a highly detailed breakdown with 10+ scenes, including specific actions, emotions, and dialogues."
        }

        prompt = f"""{detail_prompts.get(detail_level, detail_prompts[3])}

Return ONLY a JSON object with this exact structure (no other text):
{{"panels": [
  {{"scene": "scene description", "characters": ["char1", "char2"], "dialogue": "optional dialogue"}},
  ...
]}}
Inside strings, write a double quote as \\" (dialogue often contains quotes).

Novel text:
{text}
"""
        messages: List[Dict[str, str]] = [{"role": "user", "content": prompt}]
        fmt: Optional[Dict[str, Any]] = STORYBOARD_FORMAT

        async def ask(msgs) -> str:
            nonlocal fmt
            try:
                result = await self.chat_completion(
                    msgs, system_prompt=self.storyboard_system_prompt, response_format=fmt)
            except LLMHTTPError as e:
                if fmt is None or e.status not in (400, 422):
                    raise
                logger.info("storyboard: endpoint refused response_format (%s); "
                            "retrying without it", e.status)
                fmt = None
                result = await self.chat_completion(
                    msgs, system_prompt=self.storyboard_system_prompt)
            return result["choices"][0]["message"]["content"] or ""

        try:
            try:
                content = await ask(messages)
            except LLMBadReply as e:
                # e.g. LM Studio still loading or reloading the model: once more
                logger.warning("storyboard: %s; asking again", e)
                content = await ask(messages)
            try:
                return {"panels": parse_storyboard(content)}
            except StoryboardJSONError as e:
                logger.warning("storyboard: unreadable reply (%s); asking again", e)
                retry = messages + [
                    {"role": "assistant", "content": content},
                    {"role": "user", "content":
                        f"Your reply was not valid JSON ({e}). Reply again with only the "
                        'JSON object {"panels": [...]}, escaping every double quote inside '
                        'a string as \\".'}]
                content = await ask(retry)
                try:
                    return {"panels": parse_storyboard(content)}
                except StoryboardJSONError as e2:
                    return {"panels": [], "error":
                            f"the model ({self.model or 'default'}) returned invalid JSON "
                            f"twice ({e2}). Try again, or pick a stronger model in "
                            "Settings → API"}
        except Exception as e:
            msg = str(e) or e.__class__.__name__
            logger.warning("storyboard failed (model %s): %s", self.model or "default", msg)
            return {"panels": [], "error": msg}

    async def enhance_prompt(self, scene_description: str, mode: str) -> Dict[str, Any]:
        if mode == "turbo":
            system = self.prompt_system_prompt
            prompt_text = f"""Enhance this scene description for AI image generation. Make it more vivid and detailed while maintaining the core elements.

Scene: {scene_description}

Return ONLY the enhanced prompt (no other text):"""
        else:
            system = self.tags_system_prompt
            prompt_text = f"""Convert this scene description into comma-separated SDXL tags with quality and style modifiers. Include (1.0) weight for important elements.

Scene: {scene_description}

Return ONLY the tags (no other text):"""
        
        messages = [{"role": "user", "content": prompt_text}]
        
        try:
            result = await self.chat_completion(messages, temperature=0.8, system_prompt=system)
            
            enhanced = result["choices"][0]["message"]["content"].strip()
            
            return {"enhanced_prompt": enhanced, "mode": mode}
        except Exception as e:
            return {"enhanced_prompt": "", "error": str(e), "mode": mode}


client = OpenAIClient()
