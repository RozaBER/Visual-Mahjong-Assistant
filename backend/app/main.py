import logging

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .analysis_service import AnalysisService
from .config import Settings
from .openrouter_advisor import OpenRouterAdvisor
from .riichi_advisor import RiichiAdvisor
from .schemas import (
    AnalysisParameters,
    RoiConfig,
    SaveRoiResponse,
    SessionCreateResponse,
    SessionStateResponse,
)
from .session_store import SessionStore
from .yolo_adapter import YoloAdapter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)


def create_app(
    analysis_service: AnalysisService = None,
    session_store: SessionStore = None,
) -> FastAPI:
    settings = Settings()
    logging.getLogger().setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    analysis_params = AnalysisParameters(
        interval_ms=settings.analysis_interval_ms,
        stable_frames=settings.state_stable_frames,
        yolo_conf_threshold=settings.yolo_conf_threshold,
        yolo_iou_threshold=settings.yolo_iou_threshold,
    )
    store = session_store or SessionStore(analysis_params=analysis_params)

    service = analysis_service or AnalysisService(
        settings=settings,
        session_store=store,
        yolo_adapter=YoloAdapter(
            model_path=settings.yolo_model_path,
            class_names_path=settings.yolo_class_names_path,
            confidence_threshold=settings.yolo_conf_threshold,
            iou_threshold=settings.yolo_iou_threshold,
        ),
        riichi_advisor=RiichiAdvisor(),
        openrouter_advisor=OpenRouterAdvisor(settings),
    )

    app = FastAPI(title=settings.app_name)
    app.state.analysis_service = service
    app.state.session_store = store
    app.state.analysis_params = analysis_params

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    settings.debug_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/debug", StaticFiles(directory=settings.debug_dir), name="debug")

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.post("/api/session", response_model=SessionCreateResponse)
    def create_session():
        record = app.state.session_store.create()
        return SessionCreateResponse(
            session_id=record.session_id,
            analysis_params=analysis_params,
            roi_config=record.roi_config,
        )

    @app.post("/api/session/{session_id}/roi", response_model=SaveRoiResponse)
    def save_roi(session_id: str, roi_config: RoiConfig):
        record = app.state.session_store.get(session_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Session not found")
        app.state.session_store.save_roi(session_id, roi_config)
        return SaveRoiResponse(session_id=session_id, roi_config=roi_config)

    @app.get("/api/session/{session_id}/state", response_model=SessionStateResponse)
    def get_state(session_id: str):
        record = app.state.session_store.get(session_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return SessionStateResponse(
            session_id=session_id,
            roi_config=record.roi_config,
            analysis_params=record.analysis_params,
            last_result=record.last_result,
        )

    @app.post("/api/analyze-frame")
    async def analyze_frame(
        session_id: str = Form(...),
        image: UploadFile = File(...),
    ):
        if app.state.session_store.get(session_id) is None:
            raise HTTPException(status_code=404, detail="Session not found")
        image_bytes = await image.read()
        return app.state.analysis_service.analyze_frame(session_id=session_id, image_bytes=image_bytes)

    return app


app = create_app()
