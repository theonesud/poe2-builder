from typing import Optional

from pydantic import BaseModel, Field


class TrajectoryEvaluation(BaseModel):
    correctness: int = Field(..., ge=1, le=5)
    sql_quality: int = Field(..., ge=1, le=5)
    helpfulness: int = Field(..., ge=1, le=5)
    tool_usage: int = Field(..., ge=1, le=5)


class FailureReflection(BaseModel):
    root_cause: str
    diagnosis: str
    prompt_fixes: list[str] = []
    tool_fixes: list[str] = []


class PromptCandidate(BaseModel):
    system_prompt: str
    tool_description: Optional[str] = None
    rationale: str


class PromptMutation(BaseModel):
    candidates: list[PromptCandidate]


class BatchDiagnosis(BaseModel):
    system_prompt: Optional[str] = None
    tool_description: Optional[str] = None
    rationale: str
    root_cause: str
