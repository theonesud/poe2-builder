import json
import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import select

from config import logger, settings
from models.sql import AgentGene, ChatMessage, EvalQuery, transaction
from services.ai import ai as ai_service

EVAL_TABLES = {
    "build_snapshots",
    "api_cache",
}


def reconstruct_trajectory(messages: list[ChatMessage]) -> tuple[str, list[dict]]:
    user_message = ""
    steps = []
    has_tool_loop = False
    for m in messages:
        if m.role == "user":
            user_message = m.content or ""
        elif m.role == "assistant":
            if m.thinking:
                steps.append({"type": "reasoning", "content": m.thinking})
            if m.tool_calls:
                has_tool_loop = True
                for tc in m.tool_calls:
                    steps.append(
                        {
                            "type": "tool_call",
                            "tool_call_id": tc.get("id", ""),
                            "tool_name": tc.get("function", {}).get("name", ""),
                            "tool_args": tc.get("function", {}).get("arguments", "{}"),
                        }
                    )
            if not m.tool_calls and m.content:
                steps.append({"type": "final_answer", "content": m.content})
        elif m.role == "tool":
            steps.append(
                {
                    "type": "tool_result",
                    "tool_call_id": m.tool_call_id or "",
                    "tool_name": m.name or "",
                    "result": m.content or "",
                    "duration": (m.latency_ms / 1000.0) if m.latency_ms else 0,
                }
            )
    if not has_tool_loop:
        final = [s for s in steps if s["type"] == "final_answer"]
        steps = final if final else steps[-1:]
    return user_message, steps


class TraceRecorder:
    def __init__(self, chat_id: uuid.UUID, user_message: str):
        self.run_id = uuid.uuid4()
        self.chat_id = chat_id
        self.user_message = user_message

    async def save(self):
        pass


class HybridEvaluator:
    async def evaluate(
        self, user_message: str, trajectory: list[dict], use_llm: bool = False
    ) -> tuple[float, dict]:
        heuristic_score, heuristic_detail = self._heuristic_check(trajectory)
        if use_llm:
            llm_score, llm_detail = await self._llm_judge(user_message, trajectory)
        else:
            llm_score, llm_detail = heuristic_score, {"skipped": "fast mode"}
        combined = {
            "heuristic": heuristic_detail,
            "llm_judge": llm_detail,
            "heuristic_score": heuristic_score,
            "llm_score": llm_score,
            "final_score": round(heuristic_score * 0.3 + llm_score * 0.7, 2),
        }
        return combined["final_score"], combined

    def _heuristic_check(self, trajectory: list[dict]) -> tuple[float, dict]:
        checks = {}
        deductions = 0.0

        has_tool_call = any(s["type"] == "tool_call" for s in trajectory)
        has_result = any(s["type"] == "tool_result" for s in trajectory)
        has_final = any(s["type"] == "final_answer" for s in trajectory)

        for s in trajectory:
            if s["type"] == "tool_result":
                result_str = str(s.get("result", ""))
                if result_str.startswith("Error"):
                    checks["sql_error"] = True
                    deductions += 1.5
                if result_str in ("[]",):
                    checks["empty_result"] = True
                    deductions += 0.5
            if s["type"] == "tool_call":
                try:
                    args = json.loads(s.get("tool_args", "{}"))
                    query = args.get("query", "")
                    query_lower = query.lower()
                    mentioned = {
                        t
                        for t in EVAL_TABLES
                        if t.replace("_", " ") in query_lower or t in query_lower
                    }
                    if not mentioned and len(query) > 10:
                        checks["hallucinated_tables"] = True
                        deductions += 1.0
                except (json.JSONDecodeError, KeyError):
                    pass

        if has_tool_call and not has_result:
            checks["tool_no_result"] = True
            deductions += 1.0
        if not has_final:
            checks["no_final_answer"] = True
            deductions += 1.0

        base = 5.0
        score = max(1.0, base - deductions)
        return score, checks

    async def _llm_judge(
        self, user_message: str, trajectory: list[dict]
    ) -> tuple[float, dict]:
        try:
            return await ai_service.evaluate_trajectory(user_message, trajectory)
        except Exception:
            logger.exception("LLM judge failed")
        return 3.0, {"error": "judge_failed"}


class ReflectionEngine:
    async def reflect(
        self,
        user_message: str,
        trajectory: list[dict],
        score: float,
        score_detail: dict,
    ) -> dict | None:
        if score >= 4.0:
            return None
        try:
            return await ai_service.reflect_on_failure(
                user_message, trajectory, score_detail
            )
        except Exception:
            logger.exception("Reflection failed")
        return None


class PromptMutator:
    async def mutate(
        self,
        current_prompt: str,
        current_tool_desc: str,
        diagnosis: dict,
    ) -> list[dict]:
        try:
            return await ai_service.mutate_prompt(
                current_prompt, current_tool_desc, diagnosis
            )
        except Exception:
            logger.exception("Mutation failed")
        return []


class EvalDataset:
    async def load(self) -> list[dict]:
        async with transaction() as session:
            result = await session.execute(select(EvalQuery))
            rows = result.scalars().all()
        return [
            {
                "id": str(r.id),
                "query": r.query,
                "expected_behavior": r.expected_behavior,
            }
            for r in rows
        ]

    async def add(
        self,
        query: str,
        expected_behavior: str | None = None,
        category: str = "general",
    ) -> str:
        qid = str(uuid.uuid4())
        async with transaction() as session:
            session.add(
                EvalQuery(
                    id=uuid.UUID(qid),
                    query=query,
                    expected_behavior=expected_behavior,
                    category=category,
                    created_at=datetime.utcnow(),
                )
            )
        return qid

    async def sync_from_top_runs(self, min_score: float = 4.5, max_items: int = 10):
        async with transaction() as session:
            result = await session.execute(
                select(ChatMessage)
                .where(
                    ChatMessage.role == "user",
                    ChatMessage.run_id.isnot(None),
                    ChatMessage.run_score.isnot(None),
                    ChatMessage.run_score >= min_score,
                )
                .order_by(ChatMessage.run_score.desc())
                .limit(max_items * 2)
            )
            rows = result.scalars().all()
        seen = set()
        items = []
        for r in rows:
            rid = str(r.run_id)
            if rid in seen:
                continue
            seen.add(rid)
            items.append({"query": r.content or "", "run_id": rid})
            if len(items) >= max_items:
                break
        if not items:
            logger.info("No top runs to sync")
            return
        async with transaction() as session:
            for item in items:
                existing = await session.execute(
                    select(EvalQuery).where(EvalQuery.query == item["query"])
                )
                if not existing.scalar_one_or_none():
                    session.add(
                        EvalQuery(
                            id=uuid.uuid4(),
                            query=item["query"],
                            expected_behavior=None,
                            category="auto_synced",
                            created_at=datetime.utcnow(),
                        )
                    )
        logger.info(f"Synced {len(items)} eval queries from top runs")


class GenePool:
    @staticmethod
    async def get_active(target: str) -> str | None:
        async with transaction() as session:
            result = await session.execute(
                select(AgentGene)
                .where(AgentGene.is_active.is_(True), AgentGene.target == target)
                .order_by(AgentGene.version.desc())
                .limit(1)
            )
            gene = result.scalar_one_or_none()
            return gene.content if gene else None

    @staticmethod
    async def get_best(target: str) -> str | None:
        async with transaction() as session:
            result = await session.execute(
                select(AgentGene)
                .where(AgentGene.target == target, AgentGene.score.isnot(None))
                .order_by(AgentGene.score.desc())
                .limit(1)
            )
            gene = result.scalar_one_or_none()
            return gene.content if gene else None

    @staticmethod
    async def save(
        target: str,
        content: str,
        score: float | None,
        score_detail: dict | None,
        generation: int,
        parent_id: str | None = None,
        trace_ids: list[str] | None = None,
        mutation_type: str | None = None,
    ) -> str:
        async with transaction() as session:
            result = await session.execute(
                select(AgentGene)
                .where(AgentGene.target == target)
                .order_by(AgentGene.version.desc())
                .limit(1)
            )
            last = result.scalar_one_or_none()
            version = (last.version + 1) if last else 1

            gid = uuid.uuid4()
            gene = AgentGene(
                id=gid,
                version=version,
                target=target,
                content=content,
                parent_id=uuid.UUID(parent_id) if parent_id else None,
                score=score,
                score_detail=score_detail,
                generation=generation,
                is_active=False,
                trace_ids=trace_ids,
                mutation_type=mutation_type,
                created_at=datetime.utcnow(),
            )
            session.add(gene)
        return str(gid)

    @staticmethod
    async def activate(gene_id: str, target: str):
        async with transaction() as session:
            result = await session.execute(
                select(AgentGene).where(AgentGene.target == target)
            )
            for g in result.scalars().all():
                g.is_active = False
            gene = await session.get(AgentGene, uuid.UUID(gene_id))
            if gene:
                gene.is_active = True

    @staticmethod
    async def list_genes(target: str | None = None, limit: int = 20) -> list[dict]:
        async with transaction() as session:
            q = select(AgentGene).order_by(AgentGene.created_at.desc()).limit(limit)
            if target:
                q = q.where(AgentGene.target == target)
            result = await session.execute(q)
            genes = result.scalars().all()
        return [
            {
                "id": str(g.id),
                "version": g.version,
                "target": g.target,
                "score": g.score,
                "generation": g.generation,
                "is_active": g.is_active,
                "mutation_type": g.mutation_type,
                "created_at": g.created_at.isoformat(),
                "content_preview": g.content[:200],
            }
            for g in genes
        ]


async def _fetch_runs_with_messages(
    score_is_null: bool = False,
    score_below: float | None = None,
    limit: int = 20,
) -> list[dict]:
    q = (
        select(ChatMessage)
        .where(ChatMessage.run_id.isnot(None))
        .order_by(ChatMessage.created_at.desc())
    )
    async with transaction() as session:
        result = await session.execute(q)
        all_msgs = result.scalars().all()

    run_groups: dict[str, list[ChatMessage]] = {}
    for m in all_msgs:
        rid = str(m.run_id)
        if rid not in run_groups:
            run_groups[rid] = []
        run_groups[rid].append(m)

    runs = []
    for rid, msgs in run_groups.items():
        run_score = msgs[0].run_score
        if score_is_null and run_score is not None:
            continue
        if score_below is not None and (run_score is None or run_score >= score_below):
            continue
        run_msgs = sorted(msgs, key=lambda x: x.created_at)
        user_message, trajectory = reconstruct_trajectory(run_msgs)
        runs.append(
            {
                "run_id": rid,
                "user_message": user_message,
                "trajectory": trajectory,
                "score": run_score,
                "score_detail": msgs[0].run_score_detail,
                "created_at": run_msgs[0].created_at,
            }
        )
        if len(runs) >= limit:
            break

    return runs


class EvolutionEngine:
    def __init__(self):
        self.evaluator = HybridEvaluator()
        self.reflector = ReflectionEngine()
        self.mutator = PromptMutator()
        self.dataset = EvalDataset()

    async def evaluate_pending_traces(
        self, limit: int = 20, use_llm: bool = False
    ) -> list[dict]:
        runs = await _fetch_runs_with_messages(score_is_null=True, limit=limit)
        results = []
        for run in runs:
            score, detail = await self.evaluator.evaluate(
                run["user_message"], run["trajectory"], use_llm=use_llm
            )
            async with transaction() as session:
                result = await session.execute(
                    select(ChatMessage).where(
                        ChatMessage.run_id == uuid.UUID(run["run_id"])
                    )
                )
                for msg in result.scalars().all():
                    msg.run_score = score
                    msg.run_score_detail = detail
            results.append({"run_id": run["run_id"], "score": score, "detail": detail})
            logger.info(f"Evaluated run {run['run_id'][:8]}... score={score}")
        return results

    async def _batch_diagnose_and_mutate(
        self, failing: list[dict], current_prompt: str, current_tool_desc: str
    ) -> list[dict]:
        try:
            return await ai_service.batch_diagnose_failures(
                failing, current_prompt, current_tool_desc
            )
        except Exception:
            logger.exception("Batch diagnose+mutate failed")
        return []

    async def _validate_candidate_fast(
        self, candidate: dict, baseline_prompt: str
    ) -> float:
        eval_items = await self.dataset.load()
        if not eval_items:
            return 3.0
        prompt = candidate.get("system_prompt", baseline_prompt)
        results = []
        for item in eval_items[:1]:
            try:
                res = await ai_service.validate_candidate_prompt(prompt, item["query"])
                results.append(res)
            except Exception:
                logger.exception("Validation query failed")
        if not results:
            return 0.0
        try:
            return await ai_service.judge_candidate_response(
                eval_items[0]["query"], results[0]
            )
        except Exception:
            logger.exception("Fast validation judge failed")
        return 3.0

    async def evolve_from_failures(
        self,
        current_prompt: str,
        current_tool_desc: str,
        fast: bool = True,
    ) -> list[dict]:
        failing = await _fetch_runs_with_messages(score_below=3.5, limit=3)

        if len(failing) < 1:
            logger.info("No failing runs found")
            return []

        latest_gene = await GenePool.get_active("system_prompt")
        prompt = latest_gene or current_prompt
        latest_tool = await GenePool.get_active("tool_description")
        tool_desc = latest_tool or current_tool_desc

        trace_ids = [r["run_id"] for r in failing]

        if fast:
            candidates = await self._batch_diagnose_and_mutate(
                failing, prompt, tool_desc
            )
        else:
            all_candidates = []
            for run in failing:
                diagnosis = await self.reflector.reflect(
                    run["user_message"],
                    run["trajectory"],
                    run["score"] or 0,
                    run["score_detail"] or {},
                )
                if not diagnosis:
                    continue
                candidates = await self.mutator.mutate(prompt, tool_desc, diagnosis)
                for c in candidates:
                    all_candidates.append(
                        {
                            **c,
                            "trace_id": run["run_id"],
                            "diagnosis": diagnosis.get("root_cause", ""),
                        }
                    )
            candidates = all_candidates[:2]

        if not candidates:
            return []

        best = candidates[0]
        best["validation_score"] = await self._validate_candidate_fast(
            best, current_prompt
        )

        if best.get("validation_score", 0) > 0:
            for target_key, content_key in [
                ("system_prompt", "system_prompt"),
                ("tool_description", "tool_description"),
            ]:
                content = best.get(content_key)
                if content and content != (
                    current_prompt
                    if target_key == "system_prompt"
                    else current_tool_desc
                ):
                    await GenePool.save(
                        target=target_key,
                        content=content,
                        score=best["validation_score"],
                        score_detail={
                            "source": "evolution",
                            "rationale": best.get("rationale"),
                        },
                        generation=1,
                        trace_ids=trace_ids,
                        mutation_type="batch_evolved",
                    )
                    await GenePool.activate(
                        await self._find_gene_id(target_key, content), target_key
                    )
                    logger.info(f"Evolved and activated new {target_key}")

        return [best]

    async def _validate_candidate(self, candidate: dict, baseline_prompt: str) -> float:
        return await self._validate_candidate_fast(candidate, baseline_prompt)

    @staticmethod
    async def _find_gene_id(target: str, content: str) -> str | None:
        async with transaction() as session:
            result = await session.execute(
                select(AgentGene)
                .where(AgentGene.target == target, AgentGene.content == content)
                .order_by(AgentGene.created_at.desc())
                .limit(1)
            )
            gene = result.scalar_one_or_none()
            return str(gene.id) if gene else None

    async def run_full_evolution(
        self, current_prompt: str, current_tool_desc: str, fast: bool = True
    ) -> dict:
        await self.dataset.sync_from_top_runs()
        eval_results = await self.evaluate_pending_traces(use_llm=not fast)
        evolution_results = await self.evolve_from_failures(
            current_prompt, current_tool_desc, fast=fast
        )
        active_prompt = await GenePool.get_active("system_prompt")
        active_tool = await GenePool.get_active("tool_description")

        eval_calls = len(eval_results) if not fast else 0
        evolve_calls = 1 if fast else len(evolution_results) * 2
        validate_calls = 2
        total_calls = eval_calls + evolve_calls + validate_calls

        return {
            "traces_evaluated": len(eval_results),
            "candidates_generated": len(evolution_results),
            "active_prompt": (active_prompt or current_prompt)[:200],
            "active_tool_desc": (active_tool or current_tool_desc)[:200],
            "llm_calls": {
                "total": total_calls,
                "eval": eval_calls,
                "diagnose_mutate": evolve_calls,
                "validation": validate_calls,
                "note": "heuristic eval + batch diagnose"
                if fast
                else "llm judge eval + per-trace reflect+mutate",
            },
            "details": {
                "evaluations": eval_results,
                "candidates": evolution_results,
            },
        }
