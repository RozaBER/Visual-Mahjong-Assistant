import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw

from .schemas import RoiConfig

logger = logging.getLogger(__name__)


@dataclass
class Detection:
    x: float
    y: float
    width: float
    height: float
    class_name: str
    confidence: float
    roi_name: str
    abs_x0: float
    abs_y0: float
    abs_x1: float
    abs_y1: float

    def as_dict(self) -> Dict[str, float]:
        return {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "class": self.class_name,
            "confidence": self.confidence,
        }


class YOLOv8Inference:
    def __init__(
        self,
        model_path: Path,
        class_names_path: Path,
        confidence_threshold: float = 0.7,
        iou_threshold: float = 0.8,
        input_size: Optional[Sequence[int]] = None,
    ):
        self.session = ort.InferenceSession(str(model_path))
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name
        model_inputs = self.session.get_inputs()[0]
        self.input_shape = model_inputs.shape

        if input_size:
            self.input_width, self.input_height = input_size
        else:
            height = self.input_shape[2]
            width = self.input_shape[3]
            if isinstance(height, int) and isinstance(width, int):
                self.input_height = height
                self.input_width = width
            else:
                self.input_height = 640
                self.input_width = 640

        self.confidence_threshold = confidence_threshold
        self.iou_threshold = iou_threshold
        with open(class_names_path, "r", encoding="utf-8") as file:
            self.class_names = [line.strip() for line in file if line.strip()]

    def preprocess(self, image: np.ndarray):
        image_height, image_width = image.shape[:2]
        scale = min(self.input_width / image_width, self.input_height / image_height)
        new_width = int(round(image_width * scale))
        new_height = int(round(image_height * scale))

        if (image_width, image_height) != (new_width, new_height):
            resized = cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
        else:
            resized = image

        dw = (self.input_width - new_width) / 2
        dh = (self.input_height - new_height) / 2

        top = int(round(dh - 0.1))
        bottom = int(round(dh + 0.1))
        left = int(round(dw - 0.1))
        right = int(round(dw + 0.1))

        padded = cv2.copyMakeBorder(
            resized, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(114, 114, 114)
        )

        tensor = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB)
        tensor = tensor.transpose((2, 0, 1))
        tensor = np.expand_dims(tensor, axis=0)
        tensor = np.ascontiguousarray(tensor, dtype=np.float32)
        tensor /= 255.0
        return tensor, scale, (dw, dh)

    def infer(
        self,
        frame: np.ndarray,
        conf_threshold: Optional[float] = None,
        iou_threshold: Optional[float] = None,
    ) -> List[Dict[str, float]]:
        confidence_threshold = (
            conf_threshold if conf_threshold is not None else self.confidence_threshold
        )
        iou_threshold_value = iou_threshold if iou_threshold is not None else self.iou_threshold

        tensor, scale, (dw, dh) = self.preprocess(frame)
        outputs = self.session.run([self.output_name], {self.input_name: tensor})[0]
        predictions = np.transpose(outputs, (0, 2, 1))[0]

        boxes = predictions[:, :4]
        scores = predictions[:, 4:]
        class_ids = np.argmax(scores, axis=1)
        max_scores = np.max(scores, axis=1)

        mask = max_scores > confidence_threshold
        boxes = boxes[mask]
        class_ids = class_ids[mask]
        scores = max_scores[mask]

        if len(boxes) == 0:
            return []

        xyxy = np.zeros_like(boxes)
        xyxy[:, 0] = boxes[:, 0] - boxes[:, 2] / 2
        xyxy[:, 1] = boxes[:, 1] - boxes[:, 3] / 2
        xyxy[:, 2] = boxes[:, 0] + boxes[:, 2] / 2
        xyxy[:, 3] = boxes[:, 1] + boxes[:, 3] / 2

        indices = cv2.dnn.NMSBoxes(xyxy.tolist(), scores.tolist(), confidence_threshold, iou_threshold_value)
        if len(indices) == 0:
            return []

        final_indices = np.array(indices).flatten()
        final_boxes = xyxy[final_indices]
        final_scores = scores[final_indices]
        final_class_ids = class_ids[final_indices]

        final_boxes[:, [0, 2]] -= dw
        final_boxes[:, [1, 3]] -= dh
        final_boxes[:, :] /= scale

        results = []
        for i, box in enumerate(final_boxes):
            x0, y0, x1, y1 = [float(value) for value in box]
            width = x1 - x0
            height = y1 - y0
            results.append(
                {
                    "x": x0 + width / 2,
                    "y": y0 + height / 2,
                    "width": width,
                    "height": height,
                    "class": self.class_names[int(final_class_ids[i])],
                    "confidence": float(final_scores[i]),
                }
            )
        return results


class YoloAdapter:
    def __init__(
        self,
        model_path: Path,
        class_names_path: Path,
        confidence_threshold: float,
        iou_threshold: float,
    ):
        self.model = YOLOv8Inference(
            model_path=model_path,
            class_names_path=class_names_path,
            confidence_threshold=confidence_threshold,
            iou_threshold=iou_threshold,
        )

    def detect(
        self,
        image: np.ndarray,
        roi_name: str,
        offset_x: int = 0,
        offset_y: int = 0,
    ) -> List[Detection]:
        predictions = self.model.infer(image)
        detections = []
        for prediction in predictions:
            width = prediction["width"]
            height = prediction["height"]
            x0 = prediction["x"] - width / 2
            y0 = prediction["y"] - height / 2
            x1 = prediction["x"] + width / 2
            y1 = prediction["y"] + height / 2
            detections.append(
                Detection(
                    x=float(prediction["x"]),
                    y=float(prediction["y"]),
                    width=float(width),
                    height=float(height),
                    class_name=str(prediction["class"]),
                    confidence=float(prediction["confidence"]),
                    roi_name=roi_name,
                    abs_x0=x0 + offset_x,
                    abs_y0=y0 + offset_y,
                    abs_x1=x1 + offset_x,
                    abs_y1=y1 + offset_y,
                )
            )
        return detections

    def draw_debug_snapshot(
        self,
        frame: np.ndarray,
        roi_config: RoiConfig,
        detections_by_roi: Dict[str, List[Detection]],
        output_path: Path,
    ) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(rgb_frame)
        draw = ImageDraw.Draw(image)
        frame_height, frame_width = frame.shape[:2]

        colors = {
            "hand": "#0ea5e9",
            "river": "#f97316",
            "melds": "#14b8a6",
        }

        for roi_name in ("hand", "river", "melds"):
            roi = getattr(roi_config, roi_name)
            if roi is None:
                continue
            x0 = roi.x * frame_width
            y0 = roi.y * frame_height
            x1 = (roi.x + roi.width) * frame_width
            y1 = (roi.y + roi.height) * frame_height
            color = colors.get(roi_name, "#ffffff")
            draw.rectangle([x0, y0, x1, y1], outline=color, width=4)
            draw.text((x0 + 8, y0 + 8), roi_name, fill=color)

        for roi_name, detections in detections_by_roi.items():
            color = colors.get(roi_name, "#ffffff")
            for detection in detections:
                draw.rectangle(
                    [detection.abs_x0, detection.abs_y0, detection.abs_x1, detection.abs_y1],
                    outline=color,
                    width=3,
                )
                draw.text(
                    (detection.abs_x0 + 4, max(0, detection.abs_y0 - 16)),
                    "%s %.2f" % (detection.class_name, detection.confidence),
                    fill=color,
                )

        image.save(output_path)
