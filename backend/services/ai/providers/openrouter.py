import json
from types import SimpleNamespace
from typing import AsyncIterator

from browser_use import ChatOpenAI
from openai import AsyncOpenAI

from config import settings


def _prepare_messages_and_kwargs(messages, response_format, tools, kwargs):
    clean_messages = []
    for m in messages:
        clean_m = {"role": m["role"], "content": m.get("content")}
        if "tool_calls" in m and m["tool_calls"]:
            clean_m["tool_calls"] = m["tool_calls"]
        if m["role"] == "tool" and "tool_call_id" in m:
            clean_m["tool_call_id"] = m["tool_call_id"]
        clean_messages.append(clean_m)

    if response_format:
        if hasattr(response_format, "model_json_schema"):
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": response_format.__name__,
                    "strict": True,
                    "schema": response_format.model_json_schema(),
                },
            }
        else:
            kwargs["response_format"] = response_format

    if tools:
        kwargs["tools"] = tools

    return clean_messages


def _parse_tool_calls(tool_calls):
    parsed = []
    if tool_calls:
        for tc in tool_calls:
            parsed.append(
                SimpleNamespace(
                    index=getattr(tc, "index", 0),
                    id=tc.id,
                    function=SimpleNamespace(
                        name=getattr(tc.function, "name", None),
                        arguments=getattr(tc.function, "arguments", None),
                    ),
                )
            )
    return parsed or None


_client = None


def _get_client():
    global _client
    if _client is None:
        key = settings.OPENROUTER_API_KEY
        base_url = settings.OPENROUTER_BASE_URL
        _client = AsyncOpenAI(api_key=key, base_url=base_url)
    return _client


async def completion(
    model: str,
    messages: list,
    max_tokens: int,
    temperature: float,
    response_format: dict | None = None,
    tools: list | None = None,
    **kwargs,
) -> SimpleNamespace:
    client = _get_client()

    api_kwargs = {
        "model": model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        **kwargs,
    }
    thinking = api_kwargs.pop("thinking", None)
    include_thoughts = api_kwargs.pop("include_thoughts", None)
    if thinking:
        budget = thinking.get("budget_tokens") if isinstance(thinking, dict) else None
        reasoning_config = {
            "exclude": not include_thoughts if include_thoughts is not None else False
        }
        if budget:
            reasoning_config["max_tokens"] = budget
        extra_body = api_kwargs.setdefault("extra_body", {})
        extra_body["reasoning"] = reasoning_config
    clean_messages = _prepare_messages_and_kwargs(
        messages, response_format, tools, api_kwargs
    )
    api_kwargs["messages"] = clean_messages

    resp = await client.chat.completions.create(**api_kwargs)
    choices = [
        SimpleNamespace(
            message=SimpleNamespace(
                content=c.message.content,
                reasoning_content=getattr(c.message, "reasoning", None)
                or getattr(c.message, "reasoning_content", None),
                tool_calls=_parse_tool_calls(getattr(c.message, "tool_calls", None)),
            ),
            finish_reason=c.finish_reason,
        )
        for c in resp.choices
    ]
    pt = resp.usage.prompt_tokens if resp.usage else None
    ct = resp.usage.completion_tokens if resp.usage else None
    cost = getattr(resp.usage, "cost", None) if resp.usage else None
    return SimpleNamespace(
        choices=choices,
        usage=SimpleNamespace(prompt_tokens=pt, completion_tokens=ct),
        cost=cost,
    )


async def completion_stream(
    model: str,
    messages: list,
    max_tokens: int,
    temperature: float,
    response_format: dict | None = None,
    tools: list | None = None,
    **kwargs,
) -> AsyncIterator[SimpleNamespace]:
    client = _get_client()

    api_kwargs = {
        "model": model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": True,
        "stream_options": {"include_usage": True},
        **kwargs,
    }
    thinking = api_kwargs.pop("thinking", None)
    include_thoughts = api_kwargs.pop("include_thoughts", None)
    if thinking:
        budget = thinking.get("budget_tokens") if isinstance(thinking, dict) else None
        reasoning_config = {
            "exclude": not include_thoughts if include_thoughts is not None else False
        }
        if budget:
            reasoning_config["max_tokens"] = budget
        extra_body = api_kwargs.setdefault("extra_body", {})
        extra_body["reasoning"] = reasoning_config
    clean_messages = _prepare_messages_and_kwargs(
        messages, response_format, tools, api_kwargs
    )
    api_kwargs["messages"] = clean_messages

    response_stream = await client.chat.completions.create(**api_kwargs)
    async for chunk in response_stream:
        choices = [
            SimpleNamespace(
                delta=SimpleNamespace(
                    content=getattr(c.delta, "content", None),
                    reasoning_content=getattr(c.delta, "reasoning", None)
                    or getattr(c.delta, "reasoning_content", None),
                    tool_calls=_parse_tool_calls(getattr(c.delta, "tool_calls", None)),
                ),
                finish_reason=c.finish_reason,
            )
            for c in chunk.choices
        ]
        pt = chunk.usage.prompt_tokens if chunk.usage else None
        ct = chunk.usage.completion_tokens if chunk.usage else None
        cost = getattr(chunk.usage, "cost", None) if chunk.usage else None
        yield SimpleNamespace(
            choices=choices,
            usage=SimpleNamespace(prompt_tokens=pt, completion_tokens=ct),
            cost=cost,
        )


async def generate_image(
    model: str,
    prompt: str,
    image_url: str,
) -> tuple[bytes, str]:
    raise NotImplementedError("Image generation not supported by this provider")


def get_chat_model(model: str, **kwargs):
    return ChatOpenAI(
        model=model,
        base_url=settings.OPENROUTER_BASE_URL,
        api_key=settings.OPENROUTER_API_KEY,
        **kwargs,
    )
