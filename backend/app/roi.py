from dataclasses import dataclass
from typing import Tuple

import numpy as np

from .schemas import RoiBox


@dataclass
class CroppedRegion:
    image: np.ndarray
    origin: Tuple[int, int]
    size: Tuple[int, int]


class RoiCropper:
    def crop(self, image: np.ndarray, roi: RoiBox) -> CroppedRegion:
        frame_height, frame_width = image.shape[:2]
        x0 = max(0, min(int(round(roi.x * frame_width)), frame_width - 1))
        y0 = max(0, min(int(round(roi.y * frame_height)), frame_height - 1))
        x1 = max(x0 + 1, min(int(round((roi.x + roi.width) * frame_width)), frame_width))
        y1 = max(y0 + 1, min(int(round((roi.y + roi.height) * frame_height)), frame_height))
        cropped = image[y0:y1, x0:x1].copy()
        return CroppedRegion(
            image=cropped,
            origin=(x0, y0),
            size=(x1 - x0, y1 - y0),
        )
