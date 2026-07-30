import base64
import json
import uuid
from types import SimpleNamespace
from typing import AsyncIterator

from google import genai
from google.genai import types as genai_types

from config import settings

_client = None


def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options={"api_version": "v1beta"},
        )
    return _client


def _prepare_inputs(messages: list, tools: list | None = None):
    contents = []
    system_instruction = None
    for m in messages:
        role = m.get("role")
        content = m.get("content")
        if role == "system":
            system_instruction = content
        else:
            gemini_role = "model" if role == "assistant" else "user"
            parts = []
            if role == "tool":
                gemini_role = "user"
                name = m.get("name")
                raw_content = m.get("content", "")
                try:
                    response_dict = json.loads(raw_content)
                    if not isinstance(response_dict, dict):
                        response_dict = {"result": response_dict}
                except Exception:
                    response_dict = {"result": raw_content}
                parts.append(
                    genai_types.Part.from_function_response(
                        name=name, response=response_dict
                    )
                )
            elif role == "assistant" and m.get("tool_calls"):
                if content:
                    parts.append(genai_types.Part.from_text(text=str(content)))
                for tc in m["tool_calls"]:
                    f_name = tc.get("function", {}).get("name")
                    f_args = tc.get("function", {}).get("arguments")
                    try:
                        args_dict = (
                            json.loads(f_args) if isinstance(f_args, str) else f_args
                        )
                    except Exception:
                        args_dict = {}
                    parts.append(
                        genai_types.Part.from_function_call(name=f_name, args=args_dict)
                    )
            else:
                if isinstance(content, list):
                    for part in content:
                        if isinstance(part, dict):
                            if part.get("type") == "text":
                                parts.append(part.get("text"))
                            elif part.get("type") == "image_url":
                                img_url = part.get("image_url", {}).get("url", "")
                                if img_url.startswith("data:"):
                                    mime_type = img_url.split(";")[0][5:]
                                    base64_data = img_url.split(",", 1)[1]
                                    parts.append(
                                        genai_types.Part.from_bytes(
                                            data=base64.b64decode(base64_data),
                                            mime_type=mime_type,
                                        )
                                    )
                        else:
                            parts.append(str(part))
                else:
                    parts.append(str(content or ""))

            if not parts:
                parts.append(genai_types.Part.from_text(text=""))

            contents.append(
                genai_types.Content(
                    role=gemini_role,
                    parts=[
                        (
                            genai_types.Part.from_text(text=p)
                            if isinstance(p, str)
                            else p
                        )
                        for p in parts
                    ],
                )
            )

    gemini_tools = None
    if tools:
        declarations = []
        gemini_tools = []
        for t in tools:
            if "google_search" in t:
                gemini_tools.append(
                    genai_types.Tool(google_search=genai_types.GoogleSearch())
                )
            elif t.get("type") == "function":
                f = t.get("function", {})
                declarations.append(
                    genai_types.FunctionDeclaration(
                        name=f.get("name"),
                        description=f.get("description"),
                        parameters_json_schema=f.get("parameters"),
                    )
                )
        if declarations:
            gemini_tools.append(genai_types.Tool(function_declarations=declarations))
        if not gemini_tools:
            gemini_tools = None

    return contents, system_instruction, gemini_tools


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
    contents, system_instruction, gemini_tools = _prepare_inputs(messages, tools)

    thinking = kwargs.pop("thinking", None)
    include_thoughts = kwargs.pop("include_thoughts", True)
    config_args = {
        "max_output_tokens": max_tokens,
        "temperature": temperature,
        **kwargs,
    }
    if thinking:
        if isinstance(thinking, dict) and thinking.get("type") == "enabled":
            config_args["thinking_config"] = genai_types.ThinkingConfig(
                thinking_budget=thinking.get("budget_tokens", 2048),
                include_thoughts=include_thoughts,
            )
        elif hasattr(thinking, "thinking_budget"):
            config_args["thinking_config"] = thinking

    if system_instruction:
        config_args["system_instruction"] = system_instruction

    if response_format and not gemini_tools:
        config_args["response_mime_type"] = "application/json"
        if hasattr(response_format, "model_json_schema"):
            config_args["response_schema"] = response_format

    if gemini_tools:
        config_args["tools"] = gemini_tools

    config = genai_types.GenerateContentConfig(**config_args)
    response = await client.aio.models.generate_content(
        model=model,
        contents=contents,
        config=config,
    )

    choices = []
    if response.candidates:
        candidate = response.candidates[0]
        text_content = ""
        tool_calls = []
        if candidate.content and candidate.content.parts:
            for i, part in enumerate(candidate.content.parts):
                if part.text:
                    text_content += part.text
                if part.function_call:
                    tool_calls.append(
                        SimpleNamespace(
                            index=i,
                            id=f"call_{uuid.uuid4().hex[:8]}",
                            function=SimpleNamespace(
                                name=part.function_call.name,
                                arguments=json.dumps(part.function_call.args),
                            ),
                        )
                    )

        choices.append(
            SimpleNamespace(
                message=SimpleNamespace(
                    content=text_content or None,
                    tool_calls=tool_calls or None,
                ),
                finish_reason=str(candidate.finish_reason).lower()
                if candidate.finish_reason
                else None,
            )
        )

    pt = response.usage_metadata.prompt_token_count if response.usage_metadata else None
    ct = (
        response.usage_metadata.candidates_token_count
        if response.usage_metadata
        else None
    )

    grounding_metadata = None
    if response.candidates and response.candidates[0].grounding_metadata:
        gm = response.candidates[0].grounding_metadata
        grounding_metadata = {
            "web_search_queries": list(gm.web_search_queries)
            if gm.web_search_queries
            else [],
            "sources": [
                {"title": chunk.web.title, "uri": chunk.web.uri}
                for chunk in (gm.grounding_chunks or [])
                if chunk.web
            ],
        }

    return SimpleNamespace(
        choices=choices,
        usage=SimpleNamespace(prompt_tokens=pt, completion_tokens=ct),
        cost=None,
        grounding_metadata=grounding_metadata,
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
    contents, system_instruction, gemini_tools = _prepare_inputs(messages, tools)

    thinking = kwargs.pop("thinking", None)
    include_thoughts = kwargs.pop("include_thoughts", True)
    config_args = {
        "max_output_tokens": max_tokens,
        "temperature": temperature,
        **kwargs,
    }
    if thinking:
        if isinstance(thinking, dict) and thinking.get("type") == "enabled":
            config_args["thinking_config"] = genai_types.ThinkingConfig(
                thinking_budget=thinking.get("budget_tokens", 2048),
                include_thoughts=include_thoughts,
            )
        elif hasattr(thinking, "thinking_budget"):
            config_args["thinking_config"] = thinking

    if system_instruction:
        config_args["system_instruction"] = system_instruction
    if response_format and not gemini_tools:
        config_args["response_mime_type"] = "application/json"
        if hasattr(response_format, "model_json_schema"):
            config_args["response_schema"] = response_format
    if gemini_tools:
        config_args["tools"] = gemini_tools

    config = genai_types.GenerateContentConfig(**config_args)
    response_stream = await client.aio.models.generate_content_stream(
        model=model,
        contents=contents,
        config=config,
    )

    async for chunk in response_stream:
        choices = []
        if chunk.candidates:
            candidate = chunk.candidates[0]
            text_content = ""
            reasoning_content = None
            tool_calls = []

            if candidate.content and candidate.content.parts:
                for i, part in enumerate(candidate.content.parts):
                    if part.thought:
                        reasoning_content = part.text
                    elif part.text:
                        text_content += part.text
                    if part.function_call:
                        tool_calls.append(
                            SimpleNamespace(
                                index=i,
                                id=f"call_{uuid.uuid4().hex[:8]}",
                                function=SimpleNamespace(
                                    name=part.function_call.name,
                                    arguments=json.dumps(part.function_call.args),
                                ),
                            )
                        )

            choices.append(
                SimpleNamespace(
                    delta=SimpleNamespace(
                        content=text_content or None,
                        reasoning_content=reasoning_content,
                        tool_calls=tool_calls or None,
                    ),
                    finish_reason=str(candidate.finish_reason).lower()
                    if candidate.finish_reason
                    else None,
                )
            )

        pt = chunk.usage_metadata.prompt_token_count if chunk.usage_metadata else None
        ct = (
            chunk.usage_metadata.candidates_token_count
            if chunk.usage_metadata
            else None
        )

        yield SimpleNamespace(
            choices=choices,
            usage=SimpleNamespace(prompt_tokens=pt, completion_tokens=ct),
            cost=None,
        )
