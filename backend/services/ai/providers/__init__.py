import base64
import json
from types import SimpleNamespace

import httpx

from config import settings
from services.ai.providers import google, ollama, openrouter


def _handle_json_hybrid(messages: list, response_format):
    if response_format and hasattr(response_format, "model_json_schema"):
        schema = response_format.model_json_schema()
        props = schema.get("properties", {})
        template = {}
        for k, v in props.items():
            desc = v.get("description", "")
            if len(desc) > 80:
                desc = desc[:80] + "..."
            template[k] = desc or v.get("type", "string")
        template_str = json.dumps(template)
        if messages:
            last_msg = messages[-1]
            content = last_msg.get("content", "")
            if isinstance(content, str):
                last_msg["content"] = (
                    content
                    + f"\n\nProvide a structured JSON output matching this template: {template_str}"
                )
            elif isinstance(content, list):
                content.append(
                    {
                        "type": "text",
                        "text": f"\n\nProvide a structured JSON output matching this template: {template_str}",
                    }
                )
        return {"type": "json_object"}
    return response_format


async def _resolve_image_urls(messages: list) -> list:
    resolved = []
    async with httpx.AsyncClient() as client:
        for m in messages:
            content = m.get("content")
            if isinstance(content, list):
                new_content = []
                for part in content:
                    if isinstance(part, dict) and part.get("type") == "image_url":
                        img_url = part.get("image_url", {}).get("url", "")
                        if img_url and not img_url.startswith("data:"):
                            resp = await client.get(img_url)
                            resp.raise_for_status()
                            mime = resp.headers.get("content-type", "image/jpeg")
                            b64 = base64.b64encode(resp.content).decode("utf-8")
                            part = {
                                "type": "image_url",
                                "image_url": {"url": f"data:{mime};base64,{b64}"},
                            }
                    new_content.append(part)
                resolved.append({**m, "content": new_content})
            else:
                resolved.append(m)
    return resolved


def get_active_model() -> str:
    if settings.PROVIDER == "openrouter":
        return settings.OPENROUTER_TEXTGEN_MODEL
    if settings.PROVIDER == "ollama":
        return settings.OLLAMA_TEXTGEN_MODEL
    return settings.GEMINI_TEXTGEN_MODEL


def get_provider():
    if settings.PROVIDER == "openrouter":
        return openrouter
    if settings.PROVIDER == "ollama":
        return ollama
    return google


async def completion(
    model: str | None = None,
    messages: list | None = None,
    max_tokens: int | None = None,
    temperature: float | None = None,
    response_format: dict | None = None,
    tools: list | None = None,
    **kwargs,
):
    active_model = model or get_active_model()
    resolved_messages = await _resolve_image_urls(messages)
    if settings.PROVIDER != "google" or tools:
        response_format = _handle_json_hybrid(resolved_messages, response_format)
    resp = await get_provider().completion(
        active_model,
        resolved_messages,
        max_tokens,
        temperature,
        response_format,
        tools,
        **kwargs,
    )
    resp.model = active_model
    return resp


async def completion_stream(
    model: str | None = None,
    messages: list | None = None,
    max_tokens: int | None = None,
    temperature: float | None = None,
    response_format: dict | None = None,
    tools: list | None = None,
    **kwargs,
):
    active_model = model or get_active_model()
    resolved_messages = await _resolve_image_urls(messages)
    if settings.PROVIDER != "google" or tools:
        response_format = _handle_json_hybrid(resolved_messages, response_format)
    async for chunk in get_provider().completion_stream(
        active_model,
        resolved_messages,
        max_tokens,
        temperature,
        response_format,
        tools,
        **kwargs,
    ):
        chunk.model = active_model
        yield chunk


async def generate_image(
    model: str,
    prompt: str,
    image_url: str,
) -> tuple[bytes, str, SimpleNamespace]:
    return await google.generate_image(model, prompt, image_url)


def get_chat_model(model: str | None = None, **kwargs):
    active_model = model or get_active_model()
    return get_provider().get_chat_model(active_model, **kwargs)
