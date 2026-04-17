import numpy as np

from app.roi import RoiCropper
from app.schemas import RoiBox


def test_roi_cropper_returns_expected_shape():
    image = np.zeros((100, 200, 3), dtype=np.uint8)
    roi = RoiBox(x=0.25, y=0.1, width=0.5, height=0.4)
    cropped = RoiCropper().crop(image, roi)
    assert cropped.image.shape[:2] == (40, 100)
    assert cropped.origin == (50, 10)
