import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional

from dotenv import dotenv_values


BASE_DIR = Path(__file__).resolve().parents[1]


def _read_env_file(base_dir: Path) -> Dict[str, str]:
    values = dotenv_values(base_dir / ".env")
    return {
        key: value
        for key, value in values.items()
        if isinstance(key, str) and isinstance(value, str)
    }


def _string_setting(
    explicit: Optional[str],
    env_values: Dict[str, str],
    env_name: str,
    default: str = "",
) -> str:
    if explicit is not None:
        return explicit
    return os.getenv(env_name, env_values.get(env_name, default))


def _float_setting(
    explicit: Optional[float],
    env_values: Dict[str, str],
    env_name: str,
    default: float,
) -> float:
    if explicit is not None:
        return explicit
    return float(os.getenv(env_name, env_values.get(env_name, str(default))))


def _int_setting(
    explicit: Optional[int],
    env_values: Dict[str, str],
    env_name: str,
    default: int,
) -> int:
    if explicit is not None:
        return explicit
    return int(os.getenv(env_name, env_values.get(env_name, str(default))))


@dataclass(frozen=True)
class Settings:
    app_name: str = "Mahjong AI Assistant"
    base_dir: Path = BASE_DIR
    assets_dir: Path = field(init=False)
    tmp_dir: Path = field(init=False)
    debug_dir: Path = field(init=False)
    yolo_model_path: Path = field(init=False)
    yolo_class_names_path: Path = field(init=False)
    yolo_conf_threshold: Optional[float] = None
    yolo_iou_threshold: Optional[float] = None
    analysis_interval_ms: Optional[int] = None
    state_stable_frames: Optional[int] = None
    openrouter_api_key: Optional[str] = None
    openrouter_model: Optional[str] = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_timeout_seconds: Optional[float] = None
    openrouter_http_referer: Optional[str] = None
    openrouter_app_title: Optional[str] = None
    log_level: Optional[str] = None
    low_confidence_floor: Optional[float] = None

    def __post_init__(self):
        env_values = _read_env_file(self.base_dir)
        assets_dir = self.base_dir / "assets"
        tmp_dir = self.base_dir / "tmp"
        yolo_conf_threshold = _float_setting(
            self.yolo_conf_threshold,
            env_values,
            "YOLO_CONF_THRESHOLD",
            0.54,
        )

        object.__setattr__(self, "assets_dir", assets_dir)
        object.__setattr__(self, "tmp_dir", tmp_dir)
        object.__setattr__(self, "debug_dir", tmp_dir / "debug")
        object.__setattr__(self, "yolo_model_path", assets_dir / "weights.onnx")
        object.__setattr__(self, "yolo_class_names_path", assets_dir / "class_names.txt")
        object.__setattr__(self, "yolo_conf_threshold", yolo_conf_threshold)
        object.__setattr__(
            self,
            "yolo_iou_threshold",
            _float_setting(self.yolo_iou_threshold, env_values, "YOLO_IOU_THRESHOLD", 0.85),
        )
        object.__setattr__(
            self,
            "analysis_interval_ms",
            _int_setting(self.analysis_interval_ms, env_values, "ANALYSIS_INTERVAL_MS", 1000),
        )
        object.__setattr__(
            self,
            "state_stable_frames",
            _int_setting(self.state_stable_frames, env_values, "STATE_STABLE_FRAMES", 2),
        )
        object.__setattr__(
            self,
            "openrouter_api_key",
            _string_setting(self.openrouter_api_key, env_values, "OPENROUTER_API_KEY"),
        )
        object.__setattr__(
            self,
            "openrouter_model",
            _string_setting(self.openrouter_model, env_values, "OPENROUTER_MODEL"),
        )
        object.__setattr__(
            self,
            "openrouter_timeout_seconds",
            _float_setting(
                self.openrouter_timeout_seconds,
                env_values,
                "OPENROUTER_TIMEOUT_SECONDS",
                8,
            ),
        )
        object.__setattr__(
            self,
            "openrouter_http_referer",
            _string_setting(
                self.openrouter_http_referer,
                env_values,
                "OPENROUTER_HTTP_REFERER",
            ),
        )
        object.__setattr__(
            self,
            "openrouter_app_title",
            _string_setting(
                self.openrouter_app_title,
                env_values,
                "OPENROUTER_APP_TITLE",
                "Mahjong AI Assistant",
            ),
        )
        object.__setattr__(
            self,
            "log_level",
            _string_setting(self.log_level, env_values, "LOG_LEVEL", "INFO"),
        )
        object.__setattr__(
            self,
            "low_confidence_floor",
            self.low_confidence_floor
            if self.low_confidence_floor is not None
            else max(yolo_conf_threshold + 0.15, 0.7),
        )


settings = Settings()
