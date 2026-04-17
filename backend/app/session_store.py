from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Optional
from uuid import uuid4

from .frame_stabilizer import FrameStabilizer
from .schemas import AnalysisParameters, AnalysisResult, RoiConfig, SessionRoiConfig


@dataclass
class SessionRecord:
    session_id: str
    analysis_params: AnalysisParameters
    roi_config: SessionRoiConfig = field(default_factory=SessionRoiConfig)
    stabilizer: FrameStabilizer = field(default_factory=FrameStabilizer)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_result: Optional[AnalysisResult] = None
    last_ready_signature: Optional[str] = None
    last_llm_signature: Optional[str] = None
    last_llm_advice: Optional[dict] = None


class SessionStore:
    def __init__(self, analysis_params: AnalysisParameters):
        self.analysis_params = analysis_params
        self._sessions: Dict[str, SessionRecord] = {}

    def create(self) -> SessionRecord:
        session_id = str(uuid4())
        record = SessionRecord(
            session_id=session_id,
            analysis_params=self.analysis_params,
            stabilizer=FrameStabilizer(required_frames=self.analysis_params.stable_frames),
        )
        self._sessions[session_id] = record
        return record

    def get(self, session_id: str) -> Optional[SessionRecord]:
        return self._sessions.get(session_id)

    def save_roi(self, session_id: str, roi_config: RoiConfig) -> SessionRecord:
        record = self._sessions[session_id]
        payload = roi_config.model_dump() if hasattr(roi_config, "model_dump") else roi_config.dict()
        record.roi_config = SessionRoiConfig(**payload)
        record.updated_at = datetime.now(timezone.utc)
        return record

    def save_result(self, session_id: str, result: AnalysisResult) -> SessionRecord:
        record = self._sessions[session_id]
        record.last_result = result
        record.updated_at = datetime.now(timezone.utc)
        return record
