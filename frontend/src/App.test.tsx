import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

vi.mock('./api', () => ({
  createSession: vi.fn().mockResolvedValue({
    session_id: 'test-session',
    analysis_params: {
      interval_ms: 1000,
      stable_frames: 2,
      yolo_conf_threshold: 0.54,
      yolo_iou_threshold: 0.85,
    },
    roi_config: {
      hand: null,
      river: null,
      melds: null,
    },
  }),
  getSessionState: vi.fn().mockResolvedValue({
    session_id: 'test-session',
    roi_config: { hand: null, river: null, melds: null },
    analysis_params: {
      interval_ms: 1000,
      stable_frames: 2,
      yolo_conf_threshold: 0.54,
      yolo_iou_threshold: 0.85,
    },
    last_result: null,
  }),
  saveRoi: vi.fn(),
  analyzeFrame: vi.fn(),
  makeApiUrl: vi.fn(),
}));

import App from './App';

describe('App', () => {
  it('shows a camera error when permissions are rejected', async () => {
    Object.defineProperty(globalThis.navigator, 'mediaDevices', {
      value: {
        getUserMedia: vi.fn().mockRejectedValue(new Error('permission denied')),
      },
      configurable: true,
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/camera unavailable/i)).toBeInTheDocument();
    });
  });
});
