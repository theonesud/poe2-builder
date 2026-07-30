import asyncio
import inspect
import json
import time
import uuid
from datetime import datetime
from typing import AsyncIterator, Optional

from sqlalchemy import select

from agent.evolution import GenePool, TraceRecorder
from agent.tools import TOOL_MAP, TOOLS
from config import logger, settings
from models.sql import Chat, ChatMessage, SecretChat, SecretChatMessage, transaction
from services.ai import providers
from services.ai.ai import generate_agent_stream, generate_chat_title

PROMPT = """
You are a PoE2 Build Expert assistant. You help players create, optimize, and analyze Path of Exile 2 character builds.

Your writing must be natural, conversational, and human. Avoid signposting or formulaic transitions. Be direct and helpful.

## Available Tools

You have access to these tools to help the user:

1. **calculate_stats** - Calculate character stats (life, mana, ES, armour, evasion, resistances, DPS, EHP) from equipped items and passive nodes. Use this to evaluate a build.

2. **search_items** - Search for items, active skill gems, support gems, or modifiers by keyword. Use this to look up what's available in the game.

3. **search_trade_market** - Search the GGG trade market for gear upgrades meeting specific stat thresholds (life, resistances). Returns live listings with prices.

4. **get_skill_tree** - Search the passive skill tree for nodes matching a keyword (life, damage, minion, etc.). Returns node names and their stats.

5. **get_game_metadata** - Retrieve game metadata like character classes, equipment slots, base item types, available gems, and modifiers.

6. **save_build** - Save a build snapshot to the database. You can save the user's current build configuration.

7. **load_build** - Load a previously saved build by its ID.

8. **list_builds** - List all saved builds.

9. **google_search** - Search the web for up-to-date PoE2 information, build guides, patch notes, etc.

10. **execute_sql_query** - Run read-only SQL SELECT queries on the database to analyze builds or perform calculations.

## Build Data Model

A build consists of:
- **Character class**: Mercenary, Witch, Ranger, Warrior, Monk, Sorcerer
- **Level**: 1-100
- **Weapon set**: Set I or Set II (weapon swap)
- **League**: Standard or Hardcore
- **Equipped items**: Items in slots (Weapon, Offhand, Helmet, Chest, Gloves, Boots, Belt, Amulet, Ring1, Ring2, Flask1-4). Each item has a baseType, inventoryId (slot), explicitMods (list of modifier strings), and implicitMods.
- **Skill setups**: Active skill gems with level (1-20), quality (0-20%), and linked support gems.
- **Allocated passives**: List of allocated passive node stat strings.
- **Target preferences**: Desired stat targets (e.g. life: 3000, fire_res: 75).

## Database Tables

The database has these tables you can query:
- **build_snapshots** - Saved builds (id, name, character_class, character_level, equipped_items, skill_setups, allocated_passives, target_preferences)
- **api_cache** - Cached API responses

## Guidelines

- When helping design a build, use calculate_stats to evaluate changes and guide the user.
- Search for items, gems, and passives to find options that match the user's needs.
- Search the trade market when the user wants to know what gear is available or how to upgrade.
- Save builds when the user asks, so they can come back to them.
- Keep responses concise and focused on Path of Exile 2.
"""

SECRET_PROMPT = """
You are the Secret Agent. You are here to answer questions in a secret/internal environment. Keep answers short and direct.
"""


async def load_optimized_config() -> tuple[str, list]:
    best_prompt = await GenePool.get_active("system_prompt")
    effective_prompt = best_prompt or PROMPT
    best_tool_desc = await GenePool.get_active("tool_description")
    effective_tools = TOOLS.copy()
    if best_tool_desc and effective_tools:
        effective_tools[0] = effective_tools[0].copy()
        effective_tools[0]["function"] = effective_tools[0]["function"].copy()
        effective_tools[0]["function"]["description"] = best_tool_desc
    return effective_prompt, effective_tools


async def run_agent(
    chat_id: uuid.UUID,
    message: str,
    cancel_event: Optional[asyncio.Event] = None,
    is_secret: bool = False,
    user_id: Optional[uuid.UUID] = None,
) -> AsyncIterator[tuple[str, str]]:
    if is_secret:
        effective_prompt = SECRET_PROMPT
        from agent.tools import SECRET_TOOLS

        effective_tools = SECRET_TOOLS
        run_id = None
        recorder = None
        chat_model = SecretChat
        message_model = SecretChatMessage
    else:
        opt_prompt, opt_tools = await load_optimized_config()
        effective_prompt = opt_prompt
        effective_tools = opt_tools
        recorder = TraceRecorder(chat_id=chat_id, user_message=message)
        run_id = recorder.run_id
        chat_model = Chat
        message_model = ChatMessage

    try:
        title_task = None
        async with transaction() as session:
            chat = await session.get(chat_model, chat_id)
            if not chat or (user_id and chat.user_id != user_id):
                raise ValueError("Chat not found")
            result = await session.execute(
                select(message_model)
                .where(message_model.chat_id == chat_id)
                .order_by(message_model.created_at)
            )
            existing = result.scalars().all()
            hist = [{"role": "system", "content": effective_prompt}]
            for m in existing:
                m_dict = {"role": m.role}
                if m.content is not None:
                    m_dict["content"] = m.content
                if m.tool_calls:
                    m_dict["tool_calls"] = m.tool_calls
                if m.role == "tool":
                    m_dict["tool_call_id"] = m.tool_call_id
                    m_dict["name"] = m.name
                hist.append(m_dict)

            now = datetime.utcnow()
            user_msg = message_model()
            user_msg.id = uuid.uuid4()
            user_msg.chat_id = chat_id
            user_msg.role = "user"
            user_msg.content = message
            user_msg.run_id = run_id
            user_msg.created_at = now
            session.add(user_msg)

            if not existing:
                words = message.split()
                chat.title = " ".join(words[:6]) + ("..." if len(words) > 6 else "")
                chat.updated_at = now

                async def gen_title() -> str | None:
                    try:
                        await asyncio.sleep(1)
                        raw = await generate_chat_title(
                            message,
                            str(run_id) if run_id else None,
                            str(chat_id),
                            is_secret,
                        )
                        logger.info(f"Title Generated: {raw}")
                        if raw:
                            raw = (
                                raw.strip().strip('"').strip("'").strip(".").strip(":")
                            )
                            if raw and len(raw) > 2 and " " in raw:
                                async with transaction() as session:
                                    c = await session.get(chat_model, chat_id)
                                    if c:
                                        c.title = raw
                                        c.updated_at = datetime.utcnow()
                                return raw
                    except Exception:
                        logger.exception("Failed to generate chat title")
                    return None

                title_task = asyncio.create_task(gen_title())

        hist.append({"role": "user", "content": message})
        yield "user_message_id", str(user_msg.id)

        logger.info(
            f"LLM request for chat_id={str(chat_id)[:4]}... with {len(hist)} messages"
        )
        while True:
            if cancel_event and cancel_event.is_set():
                if title_task:
                    title_task.cancel()
                break
            if title_task and title_task.done():
                title = title_task.result()
                if title:
                    yield "title", title
                title_task = None

            t0 = time.time()
            response_stream = generate_agent_stream(
                messages=hist,
                tools=effective_tools,
            )

            content_buffer: list[str] = []
            reasoning_buffer: list[str] = []
            tool_call_buffers: dict[int, dict] = {}
            last_chunk = None

            try:
                async for chunk in response_stream:
                    last_chunk = chunk
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta

                    reasoning_content = getattr(delta, "reasoning_content", None)
                    if reasoning_content:
                        reasoning_buffer.append(reasoning_content)
                        yield "reasoning", reasoning_content

                    if delta.content:
                        content_buffer.append(delta.content)
                        yield "content", delta.content

                    if delta.tool_calls:
                        for tc in delta.tool_calls:
                            idx = tc.index
                            if idx not in tool_call_buffers:
                                tool_call_buffers[idx] = {
                                    "id": tc.id or "",
                                    "type": "function",
                                    "function": {
                                        "name": tc.function.name or "",
                                        "arguments": tc.function.arguments or "",
                                    },
                                }
                            else:
                                if tc.function:
                                    if tc.function.arguments:
                                        tool_call_buffers[idx]["function"][
                                            "arguments"
                                        ] += tc.function.arguments
                                    if tc.function.name:
                                        tool_call_buffers[idx]["function"]["name"] = (
                                            tc.function.name
                                        )
                                if tc.id:
                                    tool_call_buffers[idx]["id"] = tc.id
            except Exception:
                duration_llm = time.time() - t0
                full_content = "".join(content_buffer)
                full_reasoning = "".join(reasoning_buffer)
                sorted_indices = sorted(tool_call_buffers.keys())
                tool_calls_list = [tool_call_buffers[i] for i in sorted_indices]
                pt = sum(len(m.get("content", "")) // 4 for m in hist)
                async with transaction() as session:
                    db_assistant_msg = message_model()
                    db_assistant_msg.id = uuid.uuid4()
                    db_assistant_msg.chat_id = chat_id
                    db_assistant_msg.role = "assistant"
                    db_assistant_msg.content = (
                        (full_content or full_reasoning or None)
                        if not tool_calls_list
                        else (full_content or None)
                    )
                    db_assistant_msg.thinking = full_reasoning or None
                    if tool_calls_list:
                        db_assistant_msg.tool_calls = tool_calls_list
                    db_assistant_msg.run_id = run_id
                    db_assistant_msg.model = providers.get_active_model()
                    db_assistant_msg.prompt_tokens = pt
                    db_assistant_msg.completion_tokens = 0
                    db_assistant_msg.cost = None
                    db_assistant_msg.latency_ms = int(duration_llm * 1000)
                    db_assistant_msg.created_at = datetime.utcnow()
                    session.add(db_assistant_msg)
                raise

            duration_llm = time.time() - t0
            yield "duration", str(duration_llm)

            full_content = "".join(content_buffer)
            full_reasoning = "".join(reasoning_buffer)

            prompt_tokens = None
            completion_tokens = None
            if last_chunk:
                usage = getattr(last_chunk, "usage", None)
                if usage:
                    prompt_tokens = usage.prompt_tokens
                    completion_tokens = usage.completion_tokens

            sorted_indices = sorted(tool_call_buffers.keys())
            tool_calls_list = [tool_call_buffers[i] for i in sorted_indices]

            cost = getattr(last_chunk, "cost", None)

            async with transaction() as session:
                db_assistant_msg = message_model()
                db_assistant_msg.id = uuid.uuid4()
                db_assistant_msg.chat_id = chat_id
                db_assistant_msg.role = "assistant"
                db_assistant_msg.content = (
                    (full_content or full_reasoning or None)
                    if not tool_calls_list
                    else (full_content or None)
                )
                db_assistant_msg.thinking = full_reasoning or None
                if tool_calls_list:
                    db_assistant_msg.tool_calls = tool_calls_list
                db_assistant_msg.run_id = run_id
                db_assistant_msg.model = providers.get_active_model()
                db_assistant_msg.prompt_tokens = prompt_tokens
                db_assistant_msg.completion_tokens = completion_tokens
                db_assistant_msg.cost = cost
                db_assistant_msg.latency_ms = int(duration_llm * 1000)
                db_assistant_msg.created_at = datetime.utcnow()
                session.add(db_assistant_msg)
            yield "assistant_message_id", str(db_assistant_msg.id)

            if not tool_calls_list:
                break

            assistant_msg = {
                "role": "assistant",
                "tool_calls": tool_calls_list,
            }
            if full_content:
                assistant_msg["content"] = full_content
            hist.append(assistant_msg)

            for tc in tool_calls_list:
                if cancel_event and cancel_event.is_set():
                    break
                name = tc["function"]["name"]
                args = json.loads(tc["function"]["arguments"])

                yield (
                    "tool_call",
                    json.dumps(tc),
                )

                logger.info(f"Executing {name} with args={args}")
                t_tool_start = time.time()
                try:
                    if name in TOOL_MAP:
                        sig = inspect.signature(TOOL_MAP[name])
                        has_kwargs = any(
                            p.kind == inspect.Parameter.VAR_KEYWORD
                            for p in sig.parameters.values()
                        )
                        valid_args = (
                            args.copy()
                            if has_kwargs
                            else {k: v for k, v in args.items() if k in sig.parameters}
                        )
                        if "cancel_event" in sig.parameters:
                            valid_args["cancel_event"] = cancel_event
                        data = await TOOL_MAP[name](**valid_args)
                    else:
                        data = []
                    logger.info(f"Tool response: {data}")
                except Exception:
                    logger.exception(f"Error executing tool {name}")
                    raise
                duration_tool = time.time() - t_tool_start

                yield (
                    "tool_response",
                    json.dumps(
                        {
                            "id": tc["id"],
                            "name": name,
                            "content": data,
                            "duration": duration_tool,
                        }
                    ),
                )

                async with transaction() as session:
                    db_tool_msg = message_model()
                    db_tool_msg.id = uuid.uuid4()
                    db_tool_msg.chat_id = chat_id
                    db_tool_msg.role = "tool"
                    db_tool_msg.content = json.dumps(data)
                    db_tool_msg.tool_call_id = tc["id"]
                    db_tool_msg.name = name
                    db_tool_msg.latency_ms = int(duration_tool * 1000)
                    db_tool_msg.run_id = run_id
                    db_tool_msg.created_at = datetime.utcnow()
                    session.add(db_tool_msg)

                hist.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "name": name,
                        "content": json.dumps(data),
                    }
                )

        if title_task:
            try:
                title = await title_task
                if title:
                    yield "title", title
            except Exception:
                logger.exception("Failed to await title task")
    finally:
        if recorder:
            await recorder.save()
