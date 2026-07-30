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


class TaxonomyBase(BaseModel):
    color: Optional[str] = None
    style: Optional[str] = None
    fabric_type: Optional[str] = None
    pattern: Optional[str] = None
    fit: Optional[str] = None
    neck_collar: Optional[str] = None
    sleeve_length: Optional[str] = None
    occasion: Optional[str] = None
    print_type: Optional[str] = None
    item_length: Optional[str] = None
    waist_rise: Optional[str] = None
    distress_level: Optional[str] = None
    wash_type: Optional[str] = None
    transparency: Optional[str] = None
    pocket_detailing: Optional[str] = None
    hemline: Optional[str] = None
    leg_style: Optional[str] = None
    waistband: Optional[str] = None
    closure: Optional[str] = None
    season: Optional[str] = None


class CatalogAnalysisResult(BaseModel):
    pass
