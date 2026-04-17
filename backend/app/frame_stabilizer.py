from dataclasses import dataclass
from typing import Optional


@dataclass
class StabilityDecision:
    committed: bool
    count: int
    signature: Optional[str]


class FrameStabilizer:
    def __init__(self, required_frames: int = 2):
        self.required_frames = max(required_frames, 1)
        self.current_signature = None
        self.current_count = 0

    def observe(self, signature: Optional[str], valid: bool) -> StabilityDecision:
        if not valid or not signature:
            self.current_signature = None
            self.current_count = 0
            return StabilityDecision(committed=False, count=0, signature=signature)

        if signature == self.current_signature:
            self.current_count += 1
        else:
            self.current_signature = signature
            self.current_count = 1

        return StabilityDecision(
            committed=self.current_count >= self.required_frames,
            count=self.current_count,
            signature=signature,
        )
