from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from app.analysis_service import AnalysisService
from app.config import Settings
from app.main import create_app
from app.riichi_advisor import RiichiAdvisor
from app.schemas import AnalysisParameters
from app.session_store import SessionStore


class FakeYoloAdapter:
    def __init__(self, *args, **kwargs):
        pass

    def detect(self, image, roi_name, offset_x=0, offset_y=0):
        if roi_name == "hand":
            tiles = [
                "1m",
                "1m",
                "2m",
                "3m",
                "4m",
                "5m",
                "6m",
                "7m",
                "8m",
                "9m",
                "1p",
                "1p",
                "5z",
                "6z",
            ]
            return [
                FakeDetection(index * 32 + 16, 40, 24, 48, tile, 0.96, roi_name, offset_x, offset_y)
                for index, tile in enumerate(tiles)
            ]
        if roi_name == "river":
            tiles = ["9m", "1z", "2z", "3z"]
            return [
                FakeDetection(index * 28 + 14, 36, 22, 44, tile, 0.95, roi_name, offset_x, offset_y)
                for index, tile in enumerate(tiles)
            ]
        return []

    def draw_debug_snapshot(self, frame, roi_config, detections_by_roi, output_path):
        Image.fromarray(frame[:, :, ::-1]).save(output_path)


class FakeDetection:
    def __init__(self, x, y, width, height, tile, confidence, roi_name, offset_x, offset_y):
        from app.tile_mapper import YOLO_TO_MPSZ

        reverse_map = {value: key for key, value in YOLO_TO_MPSZ.items()}
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.class_name = reverse_map[tile]
        self.confidence = confidence
        self.roi_name = roi_name
        self.abs_x0 = offset_x + x - width / 2
        self.abs_y0 = offset_y + y - height / 2
        self.abs_x1 = offset_x + x + width / 2
        self.abs_y1 = offset_y + y + height / 2

    def as_dict(self):
        return {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "class": self.class_name,
            "confidence": self.confidence,
        }


class FakeOpenRouterAdvisor:
    is_configured = True

    def placeholder_response(self, state_status):
        if state_status == "invalid":
            return {
                "status": "blocked",
                "content": None,
                "warning": "OpenRouter explanation is skipped until tile recognition is valid.",
            }
        return {
            "status": "waiting",
            "content": None,
            "warning": "OpenRouter explanation will run after the table state is stable.",
        }

    def explain(self, payload):
        return {
            "status": "ready",
            "content": "Discard 6z first because the isolated honor tile has the lowest efficiency here.",
            "warning": None,
        }


def make_test_client():
    settings = Settings()
    params = AnalysisParameters(
        interval_ms=1000,
        stable_frames=2,
        yolo_conf_threshold=0.54,
        yolo_iou_threshold=0.85,
    )
    store = SessionStore(analysis_params=params)
    service = AnalysisService(
        settings=settings,
        session_store=store,
        yolo_adapter=FakeYoloAdapter(),
        riichi_advisor=RiichiAdvisor(),
        openrouter_advisor=FakeOpenRouterAdvisor(),
    )
    app = create_app(analysis_service=service, session_store=store)
    return TestClient(app)


def make_sample_image():
    image = Image.new("RGB", (1280, 720), color=(30, 30, 30))
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    buffer.seek(0)
    return buffer


def test_api_flow_with_stable_second_frame():
    client = make_test_client()
    session_response = client.post("/api/session")
    assert session_response.status_code == 200
    session_id = session_response.json()["session_id"]

    roi_response = client.post(
        "/api/session/%s/roi" % session_id,
        json={
            "hand": {"x": 0.05, "y": 0.55, "width": 0.75, "height": 0.3},
            "river": {"x": 0.05, "y": 0.05, "width": 0.75, "height": 0.3},
        },
    )
    assert roi_response.status_code == 200

    first = client.post(
        "/api/analyze-frame",
        files={"image": ("frame.jpg", make_sample_image(), "image/jpeg")},
        data={"session_id": session_id},
    )
    second = client.post(
        "/api/analyze-frame",
        files={"image": ("frame.jpg", make_sample_image(), "image/jpeg")},
        data={"session_id": session_id},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["state_status"] == "unstable"
    assert first.json()["llm_advice"]["status"] == "waiting"
    assert "stable" in first.json()["llm_advice"]["warning"]
    assert second.json()["state_status"] == "ready"
    assert second.json()["engine_advice"]["mode"] == "discard"
    assert second.json()["llm_advice"]["status"] == "ready"
    assert second.json()["debug_snapshot_url"].startswith("/debug/")
