import json
import time
import uuid
from datetime import datetime
from types import SimpleNamespace
from typing import AsyncIterator

import httpx
from bs4 import BeautifulSoup

from config import settings
from models.pydantic import (
    BatchDiagnosis,
    CatalogAnalysisResult,
    FailureReflection,
    PromptMutation,
    TaxonomyBase,
    TrajectoryEvaluation,
)
from models.sql import ChatMessage, SecretChatMessage, transaction
from services.ai import providers


async def tracked_completion(
    caller: str,
    messages: list,
    max_tokens: int = 300,
    temperature: float = 0.1,
    response_format: dict | None = None,
    tools: list | None = None,
    run_id: str | None = None,
    model: str | None = None,
    chat_id: str | None = None,
    is_secret: bool = False,
):
    model_cls = SecretChatMessage if is_secret else ChatMessage
    start = time.monotonic()
    try:
        resp = await providers.completion(
            model=model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            response_format=response_format,
            tools=tools,
        )
        elapsed_ms = int((time.monotonic() - start) * 1000)
    except BaseException:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        pt = sum(len(m.get("content", "")) // 4 for m in messages)
        active_model = model or providers.get_active_model()
        async with transaction() as session:
            session.add(
                model_cls(
                    id=uuid.uuid4(),
                    chat_id=uuid.UUID(chat_id) if chat_id else None,
                    role=caller,
                    content=None,
                    run_id=uuid.UUID(run_id) if run_id else None,
                    model=active_model,
                    prompt_tokens=pt,
                    completion_tokens=0,
                    cost=None,
                    latency_ms=elapsed_ms,
                    created_at=datetime.utcnow(),
                )
            )
        raise

    usage = getattr(resp, "usage", None)
    pt = usage.prompt_tokens if usage else None
    ct = usage.completion_tokens if usage else None
    cost = getattr(resp, "cost", None)
    active_model = getattr(resp, "model", None) or model or providers.get_active_model()

    choice = resp.choices[0] if getattr(resp, "choices", None) else None
    content = choice.message.content if choice and hasattr(choice, "message") else None
    is_hybrid_json = (
        settings.PROVIDER != "google" or bool(tools)
    ) and response_format is not None
    if content and is_hybrid_json:
        content = content.strip()
        if content.startswith("```"):
            lines = content.splitlines()
            if len(lines) > 2:
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines[-1].strip() == "```":
                    lines = lines[:-1]
                content = "\n".join(lines).strip()
            if choice and hasattr(choice, "message"):
                choice.message.content = content
    tool_calls = None
    if (
        choice
        and hasattr(choice, "message")
        and getattr(choice.message, "tool_calls", None)
    ):
        tool_calls = []
        for tc in choice.message.tool_calls:
            tool_calls.append(
                {
                    "id": tc.id or "",
                    "type": "function",
                    "function": {
                        "name": tc.function.name or "",
                        "arguments": tc.function.arguments or "",
                    },
                }
            )

    async with transaction() as session:
        msg = model_cls(
            id=uuid.uuid4(),
            chat_id=uuid.UUID(chat_id) if chat_id else None,
            role=caller,
            content=content,
            run_id=uuid.UUID(run_id) if run_id else None,
            model=active_model,
            prompt_tokens=pt,
            completion_tokens=ct,
            cost=cost,
            latency_ms=elapsed_ms,
            created_at=datetime.utcnow(),
        )
        if tool_calls:
            msg.tool_calls = tool_calls
        session.add(msg)

    return resp, SimpleNamespace(
        model=active_model,
        prompt_tokens=pt,
        completion_tokens=ct,
        cost=cost,
        latency_ms=elapsed_ms,
    )


async def extract_design_attributes(image_url: str, product_name: str | None) -> dict:
    res_resp, _ = await tracked_completion(
        caller="design_pattern_enrichment",
        messages=[
            {
                "role": "system",
                "content": """You are an expert fashion product analyst. Your task is to analyze a product image and extract its design attributes into a JSON object.
Return ONLY valid JSON with the exact keys listed below. Use null if an attribute is not applicable or not visible.
Values should be concise strings (1-3 words). If something is not applicable or not visible return 'Unknown'.

Here are the keys you must output, along with examples to guide you (you are free to use other values if they are more accurate, but these give you an idea):

- color: e.g., Navy Blue, Charcoal Grey, Mustard
- style: overall style
- fabric_type: e.g., Cotton, Linen, Silk, Polyester, Wool, Denim, Rayon, Velvet, Leather
- pattern: e.g., Solid, Striped, Checked, Floral, Graphic, Animal print, Polka dots, Camouflage
- fit: e.g., Slim fit, Regular fit, Oversized/Relaxed, Skinny fit, Tapered, Boxy
- neck_collar: e.g., Round neck, V-neck, Boat neck, Turtle neck, Mandarin collar, Lapel collar, Off-shoulder, Sweetheart
- sleeve_length: e.g., Sleeveless, Short sleeves, 3/4 sleeves, Full sleeves, Puff sleeves, Bell sleeves, Raglan sleeves
- occasion: e.g., Work/Formal, Party/Cocktail, Casual, Sports/Gym, Travel, Wedding/Festive
- print_type: e.g., Screen print, block print, embroidered
- item_length: e.g., Crop, Waist length, Knee length, Midi, Maxi/Full length
- waist_rise: e.g., High-rise, Mid-rise, Low-rise
- distress_level: e.g., Clean, lightly distressed, heavily distressed
- wash_type: e.g., Light wash, Medium wash, Dark wash, Distressed/Ripped
- transparency: e.g., Opaque, sheer, semi-sheer
- pocket_detailing: e.g., Patch pockets, slash pockets, flap pockets
- hemline: e.g., Straight, curved, asymmetrical
- leg_style: e.g., Bootcut, Wide leg, Straight leg, Jogger, Flare, Cigarette
- waistband: e.g., Elasticated, Drawstring, Fixed/Belted
- closure: e.g., Button, Zipper, Pull-on, Hook-and-eye, Lace-up
- season: e.g., Summer, Winter, Monsoon/Pre-fall""",
            },
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": image_url}},
                    {
                        "type": "text",
                        "text": f"Product: {product_name or 'unknown'}. Extract design attributes.",
                    },
                ],
            },
        ],
        max_tokens=512,
        temperature=0.1,
        response_format=TaxonomyBase,
    )
    content = res_resp.choices[0].message.content
    if not content:
        raise ValueError("Failed to generate design attributes")
    return json.loads(content)


async def create_catalog(image_url: str) -> dict:
    content_resp, _ = await tracked_completion(
        caller="catalog_creation",
        messages=[
            {
                "role": "system",
                "content": "Analyze this fashion clothing item image and extract all of its exact design parameters and drafting specifications. If any attribute is not applicable or unknown, set its value to null (do not use placeholder strings like 'Unknown', 'N/A', or 'Not applicable').",
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": image_url},
                    }
                ],
            },
        ],
        response_format=CatalogAnalysisResult,
    )
    content = content_resp.choices[0].message.content
    if not content:
        raise ValueError("Failed to generate response")
    return json.loads(content)


async def generate_backdrop_image(
    backdrop_id: int, specs: dict, image_url: str
) -> tuple[bytes, str]:
    start = time.monotonic()
    prompt = {
        1: f"You are a high-end fashion photographer. Using the exact clothing item shown in the reference image, generate a premium studio fashion photograph. The garment is a {specs.get('color', '')} {specs.get('category', '')} for {specs.get('gender', '')}, {specs.get('pattern', 'solid')} pattern, {specs.get('material', 'premium fabric')}, {specs.get('fit', '')} fit. Place it on a natural realistic human model in a minimalist Scandinavian studio with warm ambient lighting. CRITICAL: Do NOT alter the product design, color, style, fit, pattern, material, or any detail. Reproduce the exact garment faithfully.",
        2: f"You are a high-end fashion photographer. Using the exact clothing item shown in the reference image, generate a premium editorial fashion photograph. The garment is a {specs.get('color', '')} {specs.get('category', '')} for {specs.get('gender', '')}, {specs.get('pattern', 'solid')} pattern, {specs.get('material', 'premium fabric')}. Place it on a natural realistic human model in a sunlit art studio loft. CRITICAL: Do NOT alter the product design, color, style, fit, pattern, material, or any detail. Reproduce the exact garment faithfully.",
        3: f"You are a high-end fashion photographer. Using the exact clothing item shown in the reference image, generate a luxury lifestyle fashion photograph. The garment is a {specs.get('color', '')} {specs.get('category', '')} for {specs.get('gender', '')}, {specs.get('pattern', 'solid')} pattern, {specs.get('material', 'premium fabric')}. Place it on a natural realistic human model on a coastal villa terrace at golden hour. CRITICAL: Do NOT alter the product design, color, style, fit, pattern, material, or any detail. Reproduce the exact garment faithfully.",
        4: f"You are a high-end fashion photographer. Using the exact clothing item shown in the reference image, generate a beautiful outdoor editorial fashion photograph. The garment is a {specs.get('color', '')} {specs.get('category', '')} for {specs.get('gender', '')}, {specs.get('pattern', 'solid')} pattern, {specs.get('material', 'premium fabric')}. Place it on a natural realistic human model in a manicured classical European garden with dappled sunlight. CRITICAL: Do NOT alter the product design, color, style, fit, pattern, material, or any detail. Reproduce the exact garment faithfully.",
    }.get(
        backdrop_id,
        f"You are a high-end fashion photographer. Using the exact clothing item shown in the reference image, generate a premium studio fashion photograph. The garment is a {specs.get('color', '')} {specs.get('category', '')} for {specs.get('gender', '')}, {specs.get('pattern', 'solid')} pattern, {specs.get('material', 'premium fabric')}, {specs.get('fit', '')} fit. Place it on a natural realistic human model in a minimalist Scandinavian studio with warm ambient lighting. CRITICAL: Do NOT alter the product design, color, style, fit, pattern, material, or any detail. Reproduce the exact garment faithfully.",
    )
    try:
        data, mime, usage = await providers.generate_image(
            model=settings.GEMINI_IMAGEGEN_MODEL,
            prompt=prompt,
            image_url=image_url,
        )
        elapsed_ms = int((time.monotonic() - start) * 1000)
        async with transaction() as session:
            session.add(
                ChatMessage(
                    id=uuid.uuid4(),
                    chat_id=None,
                    role="backdrop_generation",
                    content=prompt,
                    model=settings.GEMINI_IMAGEGEN_MODEL,
                    prompt_tokens=usage.prompt_tokens if usage else None,
                    completion_tokens=usage.completion_tokens if usage else None,
                    latency_ms=elapsed_ms,
                    created_at=datetime.utcnow(),
                )
            )
        return data, mime
    except BaseException:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        async with transaction() as session:
            session.add(
                ChatMessage(
                    id=uuid.uuid4(),
                    chat_id=None,
                    role="backdrop_generation",
                    content=prompt,
                    model=settings.GEMINI_IMAGEGEN_MODEL,
                    latency_ms=elapsed_ms,
                    created_at=datetime.utcnow(),
                )
            )
        raise


async def google_search(query: str, use_ddg: bool = False) -> str:
    if use_ddg or settings.PROVIDER != "gemini":
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36"
        }
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"https://html.duckduckgo.com/html/?q={query}", headers=headers
            )
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            results = []
            for div in soup.find_all("div", class_="result")[:5]:
                title_a = div.find("a", class_="result__url")
                snippet_a = div.find("a", class_="result__snippet")
                if title_a and snippet_a:
                    results.append(
                        f"Source: {title_a.get_text(strip=True)}\nInformation: {snippet_a.get_text(strip=True)}"
                    )
            return "\n\n".join(results)
    response, _ = await tracked_completion(
        caller="google_search",
        messages=[{"role": "user", "content": query}],
        tools=[{"google_search": {}}],
        temperature=0.1,
    )
    return response.choices[0].message.content


async def generate_chat_title(
    message: str,
    run_id: str | None = None,
    chat_id: str | None = None,
    is_secret: bool = False,
) -> str | None:
    title_resp, _ = await tracked_completion(
        caller="title_gen",
        run_id=run_id,
        chat_id=chat_id,
        is_secret=is_secret,
        messages=[
            {
                "role": "system",
                "content": "Create a short title for a chat that starts with the message the user sends. What you respond with will become the title of the chat.",
            },
            {"role": "user", "content": message},
        ],
        max_tokens=200,
        temperature=0.1,
    )
    return title_resp.choices[0].message.content


async def generate_agent_stream(
    messages: list,
    tools: list | None = None,
) -> AsyncIterator:
    stream = providers.completion_stream(
        messages=messages,
        max_tokens=8192,
        temperature=0.1,
        tools=tools,
        thinking={"type": "enabled", "budget_tokens": 2048},
        include_thoughts=True,
    )
    async for chunk in stream:
        yield chunk


async def evaluate_trajectory(
    user_message: str, trajectory: list
) -> tuple[float, dict]:
    resp, _ = await tracked_completion(
        caller="llm_judge",
        messages=[
            {
                "role": "system",
                "content": """You are evaluating a PoE2 Build Assistant's performance.

Rate the assistant's response on a scale of 1-5 for each criterion:

1. **Correctness** (1-5): Did the assistant give accurate PoE2 information? No hallucinated item names, stats, or mechanics.
2. **Tool Usage** (1-5): Did the assistant use tools appropriately? Called calculate_stats, search_items, or other tools when needed?
3. **Helpfulness** (1-5): Did the assistant answer the user's build question directly and provide useful insights?
4. **Build Knowledge** (1-5): Does the assistant demonstrate good understanding of PoE2 mechanics, itemization, and build dynamics?""",
            },
            {
                "role": "user",
                "content": f"User message: {user_message}\n\nAgent trajectory:\n{json.dumps(trajectory, indent=2)}",
            },
        ],
        response_format=TrajectoryEvaluation,
        max_tokens=500,
        temperature=0.1,
    )
    raw = resp.choices[0].message.content
    if not raw:
        raise ValueError("Empty evaluation response")
    parsed = TrajectoryEvaluation.model_validate_json(raw)
    return (
        parsed.correctness + parsed.sql_quality + parsed.helpfulness + parsed.tool_usage
    ) / 4.0, parsed.model_dump()


async def reflect_on_failure(
    user_message: str, trajectory: list, score_detail: dict
) -> dict | None:
    resp, _ = await tracked_completion(
        caller="reflect",
        messages=[
            {
                "role": "system",
                "content": """You are analyzing why a PoE2 Build Assistant failed at a task.

The assistant's job is to answer questions about Path of Exile 2 character builds, using tools to calculate stats, search items, query the skill tree, and search the trade market.

Below is the user's question, the assistant's full trajectory (reasoning, tool calls, results), and evaluation scores.

Diagnose what went wrong. Consider:
1. Was the system prompt missing key information?
2. Were the tool descriptions unclear or misleading?
3. Did the assistant misunderstand the build data model?
4. Were there issues with how the assistant approached the problem?""",
            },
            {
                "role": "user",
                "content": f"User message: {user_message}\n\nTrajectory:\n{json.dumps(trajectory, indent=2)}\n\nScores:\n{json.dumps(score_detail, indent=2)}",
            },
        ],
        response_format=FailureReflection,
        max_tokens=1000,
        temperature=0.3,
    )
    raw = resp.choices[0].message.content
    return FailureReflection.model_validate_json(raw).model_dump() if raw else None


async def mutate_prompt(
    current_prompt: str, current_tool_desc: str, diagnosis: dict
) -> list[dict]:
    resp, _ = await tracked_completion(
        caller="mutate",
        messages=[
            {
                "role": "system",
                "content": """You are improving a PoE2 Build Assistant's configuration based on failure analysis.

Generate exactly 2 candidate improvements:

Candidate A: A refined system prompt that addresses the failures found.
Candidate B: An alternative refined system prompt with a different approach.""",
            },
            {
                "role": "user",
                "content": f"""Current system prompt:
```
{current_prompt}
```

Current tool description:
```
{current_tool_desc}
```

Failure diagnosis:
{diagnosis.get("diagnosis", "No diagnosis available")}

Suggested fixes from analysis:
- Prompt fixes: {"; ".join(diagnosis.get("prompt_fixes", []))}
- Tool fixes: {"; ".join(diagnosis.get("tool_fixes", []))}""",
            },
        ],
        response_format=PromptMutation,
        max_tokens=4000,
        temperature=0.7,
    )
    raw = resp.choices[0].message.content
    if raw:
        return [
            c.model_dump() for c in PromptMutation.model_validate_json(raw).candidates
        ]
    return []


async def batch_diagnose_failures(
    failing_runs: list[dict], current_prompt: str, current_tool_desc: str
) -> list[dict]:
    traces_text = ""
    for i, run in enumerate(failing_runs[:3]):
        traces_text += f"""--- Failure {i + 1} ---
User message: {run["user_message"]}
Score: {run["score"]}
Trajectory:
{json.dumps(run["trajectory"], indent=2)}

"""
    resp, _ = await tracked_completion(
        caller="batch_diagnose",
        messages=[
            {
                "role": "system",
                "content": """You are analyzing why a PoE2 Build Assistant failed at multiple tasks.

The assistant answers questions about Path of Exile 2 character builds using tools for stat calculation, item search, trade search, and skill tree lookup.

Analyze all failures together. What patterns do you see? What single change to the system prompt or tool description would fix most of these failures?""",
            },
            {
                "role": "user",
                "content": f"""{traces_text}Current system prompt:
```
{current_prompt}
```

Current tool description:
```
{current_tool_desc}
```""",
            },
        ],
        response_format=BatchDiagnosis,
        max_tokens=4000,
        temperature=0.5,
    )
    raw = resp.choices[0].message.content
    if raw:
        result = BatchDiagnosis.model_validate_json(raw)
        return [
            {
                "system_prompt": result.system_prompt or current_prompt,
                "tool_description": result.tool_description,
                "rationale": result.rationale,
                "diagnosis": result.root_cause,
                "trace_id": failing_runs[0]["run_id"],
            }
        ]
    return []


async def validate_candidate_prompt(prompt: str, query: str) -> str:
    resp, _ = await tracked_completion(
        caller="validation_gen",
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": query},
        ],
        max_tokens=300,
        temperature=0.1,
    )
    return resp.choices[0].message.content or ""


async def judge_candidate_response(query: str, response: str) -> float:
    judge, _ = await tracked_completion(
        caller="validation_judge",
        messages=[
            {
                "role": "system",
                "content": "Rate this assistant response 1-5 for accuracy and helpfulness. Return ONLY a single number.",
            },
            {
                "role": "user",
                "content": f"Query: {query}\nResponse: {response}",
            },
        ],
        max_tokens=10,
        temperature=0.1,
    )
    raw = judge.choices[0].message.content
    if not raw:
        raise ValueError("Empty judge response")
    return float(raw.strip())
