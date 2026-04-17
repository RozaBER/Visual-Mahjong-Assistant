import io
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import cv2
import numpy as np
from PIL import Image

from .config import Settings
from .openrouter_advisor import OpenRouterAdvisor
from .riichi_advisor import RiichiAdvisor
from .roi import RoiCropper
from .schemas import AnalysisResult, EngineAdvice, LlmAdvice, RoiConfig
from .session_store import SessionRecord, SessionStore
from .tile_mapper import TileMapper
from .yolo_adapter import Detection, YoloAdapter


class AnalysisService:
    def __init__(
        self,
        settings: Settings,
        session_store: SessionStore,
        yolo_adapter: YoloAdapter,
        riichi_advisor: RiichiAdvisor,
        openrouter_advisor: OpenRouterAdvisor,
    ):
        self.settings = settings
        self.session_store = session_store
        self.yolo_adapter = yolo_adapter
        self.riichi_advisor = riichi_advisor
        self.openrouter_advisor = openrouter_advisor
        self.tile_mapper = TileMapper()
        self.roi_cropper = RoiCropper()

    def analyze_frame(self, session_id: str, image_bytes: bytes) -> AnalysisResult:
        session = self.session_store.get(session_id)
        if session is None:
            raise KeyError("Session not found")

        if session.roi_config.hand is None or session.roi_config.river is None:
            return self._build_pending_roi_result(session)

        start = time.perf_counter()
        image_start = time.perf_counter()
        frame = self._decode_image(image_bytes)
        timings = {"decode": int((time.perf_counter() - image_start) * 1000)}

        detect_start = time.perf_counter()
        detections_by_roi = self._detect_by_roi(frame, session.roi_config)
        timings["detect"] = int((time.perf_counter() - detect_start) * 1000)

        map_start = time.perf_counter()
        hand_tiles, river_counts, meld_counts, warnings = self._map_state(detections_by_roi)
        timings["map"] = int((time.perf_counter() - map_start) * 1000)

        warnings.extend(
            self.tile_mapper.validate_total_counts(hand_tiles, river_counts, meld_counts)
        )
        warnings.extend(self._confidence_warnings(detections_by_roi))

        is_valid = len(hand_tiles) in (13, 14) and not warnings
        if len(hand_tiles) not in (13, 14):
            warnings.insert(
                0,
                "Detected %d hand tiles. Please retake the frame or adjust the ROI."
                % len(hand_tiles),
            )

        signature = self.tile_mapper.state_signature(hand_tiles, river_counts, meld_counts)
        stability = session.stabilizer.observe(signature if is_valid else None, is_valid)
        state_status = "ready" if stability.committed else ("invalid" if warnings else "unstable")

        debug_start = time.perf_counter()
        snapshot_url = self._write_debug_snapshot(session_id, frame, session.roi_config, detections_by_roi)
        timings["snapshot"] = int((time.perf_counter() - debug_start) * 1000)

        engine_advice = EngineAdvice()
        llm_advice = LlmAdvice(**self.openrouter_advisor.placeholder_response(state_status))

        if state_status == "ready":
            advice_start = time.perf_counter()
            visible_counts = self.tile_mapper.combined_counts(river_counts, meld_counts)
            engine_payload = self.riichi_advisor.analyze(hand_tiles, visible_counts)
            engine_advice = EngineAdvice(**engine_payload)
            timings["engine"] = int((time.perf_counter() - advice_start) * 1000)

            llm_start = time.perf_counter()
            llm_advice = self._llm_advice_for_signature(
                session,
                signature,
                hand_tiles,
                river_counts,
                meld_counts,
                warnings,
                engine_advice,
            )
            timings["llm"] = int((time.perf_counter() - llm_start) * 1000)
        else:
            timings["engine"] = 0
            timings["llm"] = 0
            if session.last_result is not None:
                engine_advice = session.last_result.engine_advice
                if session.last_result.llm_advice.status == "ready":
                    llm_advice = session.last_result.llm_advice

        timings["total"] = int((time.perf_counter() - start) * 1000)
        result = AnalysisResult(
            session_id=session_id,
            state_status=state_status,
            hand_tiles=hand_tiles,
            river_counts=river_counts,
            meld_counts=meld_counts,
            warnings=warnings if warnings else self._stability_message(stability.committed, stability.count),
            engine_advice=engine_advice,
            llm_advice=llm_advice,
            timings_ms=timings,
            debug_snapshot_url=snapshot_url,
            stable=stability.committed and state_status == "ready",
            frame_signature=signature,
            last_updated_at=datetime.now(timezone.utc).isoformat(),
        )
        self.session_store.save_result(session_id, result)
        if result.stable:
            session.last_ready_signature = signature
        return result

    def _build_pending_roi_result(self, session: SessionRecord) -> AnalysisResult:
        warnings = ["Please draw and save both the hand and river ROI before analysis."]
        if session.last_result is not None:
            payload = (
                session.last_result.model_dump()
                if hasattr(session.last_result, "model_dump")
                else session.last_result.dict()
            )
            payload["state_status"] = "pending_roi"
            payload["warnings"] = warnings
            payload["stable"] = False
            return AnalysisResult(**payload)
        return AnalysisResult(
            session_id=session.session_id,
            state_status="pending_roi",
            warnings=warnings,
            llm_advice=LlmAdvice(**self.openrouter_advisor.placeholder_response("pending_roi")),
            stable=False,
            last_updated_at=datetime.now(timezone.utc).isoformat(),
        )

    def _decode_image(self, image_bytes: bytes) -> np.ndarray:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        rgb = np.array(image)
        return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

    def _detect_by_roi(self, frame: np.ndarray, roi_config: RoiConfig) -> Dict[str, List[Detection]]:
        detections_by_roi = {}
        for roi_name in ("hand", "river", "melds"):
            roi = getattr(roi_config, roi_name)
            if roi is None:
                continue
            cropped = self.roi_cropper.crop(frame, roi)
            detections_by_roi[roi_name] = self.yolo_adapter.detect(
                cropped.image,
                roi_name=roi_name,
                offset_x=cropped.origin[0],
                offset_y=cropped.origin[1],
            )
        return detections_by_roi

    def _map_state(self, detections_by_roi: Dict[str, List[Detection]]):
        warnings = []
        hand_tiles, hand_warnings = self.tile_mapper.detections_to_hand(
            [item.as_dict() for item in detections_by_roi.get("hand", [])]
        )
        river_counts, river_warnings = self.tile_mapper.detections_to_counts(
            [item.as_dict() for item in detections_by_roi.get("river", [])], "River"
        )
        meld_counts, meld_warnings = self.tile_mapper.detections_to_counts(
            [item.as_dict() for item in detections_by_roi.get("melds", [])], "Meld"
        )
        warnings.extend(hand_warnings)
        warnings.extend(river_warnings)
        warnings.extend(meld_warnings)
        return hand_tiles, river_counts, meld_counts, warnings

    def _confidence_warnings(self, detections_by_roi: Dict[str, List[Detection]]) -> List[str]:
        warnings = []
        for roi_name, detections in detections_by_roi.items():
            low_confidence = [
                detection for detection in detections if detection.confidence < self.settings.low_confidence_floor
            ]
            if low_confidence:
                warnings.append(
                    "Low-confidence detections were found in the %s ROI. Retake the frame or adjust the box."
                    % roi_name
                )
        return warnings

    def _write_debug_snapshot(
        self,
        session_id: str,
        frame: np.ndarray,
        roi_config: RoiConfig,
        detections_by_roi: Dict[str, List[Detection]],
    ) -> Optional[str]:
        filename = "%s_latest.jpg" % session_id
        output_path = self.settings.debug_dir / filename
        self.yolo_adapter.draw_debug_snapshot(frame, roi_config, detections_by_roi, output_path)
        return "/debug/%s" % filename

    def _llm_advice_for_signature(
        self,
        session: SessionRecord,
        signature: str,
        hand_tiles: List[str],
        river_counts: Dict[str, int],
        meld_counts: Dict[str, int],
        warnings: List[str],
        engine_advice: EngineAdvice,
    ) -> LlmAdvice:
        if session.last_llm_signature == signature and session.last_llm_advice is not None:
            return LlmAdvice(**session.last_llm_advice)

        payload = {
            "hand_tiles": hand_tiles,
            "river_visible_counts": river_counts,
            "meld_visible_counts": meld_counts,
            "shanten": engine_advice.shanten,
            "ukeire": engine_advice.ukeire,
            "top_discards": [
                candidate.model_dump() if hasattr(candidate, "model_dump") else candidate.dict()
                for candidate in engine_advice.top_discards
            ],
            "best_discard": engine_advice.best_discard,
            "waits": engine_advice.waits,
            "warnings": warnings,
            "engine_summary": engine_advice.summary,
        }
        llm_payload = self.openrouter_advisor.explain(payload)
        session.last_llm_signature = signature
        session.last_llm_advice = llm_payload
        return LlmAdvice(**llm_payload)

    def _stability_message(self, committed: bool, count: int) -> List[str]:
        if committed:
            return []
        if count > 0:
            return [
                "The table state has matched for %d frame(s). One more stable frame is required before advice updates."
                % count
            ]
        return ["Waiting for a stable recognition result."]
