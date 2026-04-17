from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class RoiBox(BaseModel):
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    width: float = Field(..., gt=0.0, le=1.0)
    height: float = Field(..., gt=0.0, le=1.0)


class RoiConfig(BaseModel):
    hand: RoiBox
    river: RoiBox
    melds: Optional[RoiBox] = None


class SessionRoiConfig(BaseModel):
    hand: Optional[RoiBox] = None
    river: Optional[RoiBox] = None
    melds: Optional[RoiBox] = None


class AnalysisParameters(BaseModel):
    interval_ms: int
    stable_frames: int
    yolo_conf_threshold: float
    yolo_iou_threshold: float


class SessionCreateResponse(BaseModel):
    session_id: str
    analysis_params: AnalysisParameters
    roi_config: SessionRoiConfig


class SaveRoiResponse(BaseModel):
    session_id: str
    roi_config: RoiConfig


class DiscardCandidate(BaseModel):
    tile: str
    shanten: int
    ukeire: int
    ukeire_tiles: List[str] = Field(default_factory=list)


class WaitOpportunity(BaseModel):
    tile: str
    action: str
    shanten_after: int
    ukeire_after: int
    discard_suggestion: Optional[str] = None
    used_tiles: List[str] = Field(default_factory=list)


class ImprovementPath(BaseModel):
    draw: str
    discard: str
    shanten: int
    ukeire: int


class EngineAdvice(BaseModel):
    mode: str = "unavailable"
    summary: str = ""
    shanten: Optional[int] = None
    ukeire: Optional[int] = None
    best_discard: Optional[str] = None
    top_discards: List[DiscardCandidate] = Field(default_factory=list)
    waits: List[str] = Field(default_factory=list)
    watch_list: List[WaitOpportunity] = Field(default_factory=list)
    keep_list: List[ImprovementPath] = Field(default_factory=list)


class LlmAdvice(BaseModel):
    status: str = "disabled"
    content: Optional[str] = None
    warning: Optional[str] = None


class AnalysisResult(BaseModel):
    session_id: str
    state_status: str
    hand_tiles: List[str] = Field(default_factory=list)
    river_counts: Dict[str, int] = Field(default_factory=dict)
    meld_counts: Dict[str, int] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)
    engine_advice: EngineAdvice = Field(default_factory=EngineAdvice)
    llm_advice: LlmAdvice = Field(default_factory=LlmAdvice)
    timings_ms: Dict[str, int] = Field(default_factory=dict)
    debug_snapshot_url: Optional[str] = None
    stable: bool = False
    frame_signature: Optional[str] = None
    last_updated_at: Optional[str] = None


class SessionStateResponse(BaseModel):
    session_id: str
    roi_config: SessionRoiConfig
    analysis_params: AnalysisParameters
    last_result: Optional[AnalysisResult] = None
