import {
  PointerEvent as ReactPointerEvent,
  startTransition,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';

import { analyzeFrame, createSession, getSessionState, makeApiUrl, saveRoi } from './api';
import type {
  AdvicePanelState,
  AnalysisParameters,
  CameraState,
  RoiBox,
  RoiConfig,
  RoiTool,
} from './types';

const DEFAULT_ROI_CONFIG: RoiConfig = {
  hand: null,
  river: null,
  melds: null,
};

const FALLBACK_PARAMS: AnalysisParameters = {
  interval_ms: 1000,
  stable_frames: 2,
  yolo_conf_threshold: 0.54,
  yolo_iou_threshold: 0.85,
};

type DraftRect = {
  startX: number;
  startY: number;
  currentX: number;
  currentY: number;
};

function normalizeDraft(draft: DraftRect): RoiBox {
  const x0 = Math.min(draft.startX, draft.currentX);
  const y0 = Math.min(draft.startY, draft.currentY);
  const x1 = Math.max(draft.startX, draft.currentX);
  const y1 = Math.max(draft.startY, draft.currentY);
  return {
    x: x0,
    y: y0,
    width: Math.max(0.01, x1 - x0),
    height: Math.max(0.01, y1 - y0),
  };
}

function TileCountList({
  title,
  counts,
}: {
  title: string;
  counts: Record<string, number>;
}) {
  const entries = Object.entries(counts);
  return (
    <section className="panel-block">
      <div className="panel-header">
        <h3>{title}</h3>
        <span>{entries.length} tile types</span>
      </div>
      {entries.length === 0 ? (
        <p className="muted">No tiles detected yet.</p>
      ) : (
        <div className="count-grid">
          {entries.map(([tile, count]) => (
            <div key={tile} className="count-card">
              <strong>{tile}</strong>
              <span>{count}</span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function App() {
  const [sessionId, setSessionId] = useState<string>('');
  const [cameraState, setCameraState] = useState<CameraState>({ status: 'idle' });
  const [analysisParams, setAnalysisParams] = useState<AnalysisParameters>(FALLBACK_PARAMS);
  const [roiConfig, setRoiConfig] = useState<RoiConfig>(DEFAULT_ROI_CONFIG);
  const [roiDirty, setRoiDirty] = useState(false);
  const [activeTool, setActiveTool] = useState<RoiTool>('hand');
  const [draftRect, setDraftRect] = useState<DraftRect | null>(null);
  const [advicePanel, setAdvicePanel] = useState<AdvicePanelState>({
    loading: false,
    result: null,
  });
  const [showSnapshot, setShowSnapshot] = useState(false);
  const [saveStatus, setSaveStatus] = useState<string>('');

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const overlayRef = useRef<HTMLDivElement | null>(null);
  const captureCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const analyzingRef = useRef(false);

  useEffect(() => {
    let mounted = true;
    createSession()
      .then(async (session) => {
        if (!mounted) return;
        setSessionId(session.session_id);
        setAnalysisParams(session.analysis_params);
        setRoiConfig(session.roi_config ?? DEFAULT_ROI_CONFIG);
        const state = await getSessionState(session.session_id);
        if (!mounted) return;
        if (state.last_result) {
          setAdvicePanel({ loading: false, result: state.last_result });
        }
      })
      .catch((error: Error) => {
        if (!mounted) return;
        setCameraState({
          status: 'error',
          message: `Failed to initialize session: ${error.message}`,
        });
      });
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function setupCamera() {
      if (!navigator.mediaDevices?.getUserMedia) {
        setCameraState({
          status: 'error',
          message: 'This browser does not support camera access.',
        });
        return;
      }

      setCameraState({ status: 'requesting', message: 'Requesting camera access…' });
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: 'environment' },
            width: { ideal: 1280 },
            height: { ideal: 720 },
          },
          audio: false,
        });
        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play();
        }
        setCameraState({ status: 'ready', message: 'Camera connected.' });
      } catch (error) {
        setCameraState({
          status: 'error',
          message: `Camera unavailable: ${(error as Error).message}`,
        });
      }
    }

    setupCamera();
    return () => {
      cancelled = true;
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (
      !sessionId ||
      cameraState.status !== 'ready' ||
      roiDirty ||
      !roiConfig.hand ||
      !roiConfig.river
    ) {
      return;
    }

    const interval = window.setInterval(async () => {
      if (analyzingRef.current || !videoRef.current || !captureCanvasRef.current) {
        return;
      }

      const video = videoRef.current;
      if (video.videoWidth === 0 || video.videoHeight === 0) {
        return;
      }

      analyzingRef.current = true;
      setAdvicePanel((current) => ({ ...current, loading: true }));
      try {
        const canvas = captureCanvasRef.current;
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        const context = canvas.getContext('2d');
        if (!context) {
          throw new Error('Unable to read the video frame.');
        }
        context.drawImage(video, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise<Blob>((resolve, reject) => {
          canvas.toBlob((value) => {
            if (value) resolve(value);
            else reject(new Error('Frame capture failed.'));
          }, 'image/jpeg', 0.92);
        });
        const result = await analyzeFrame(sessionId, blob);
        startTransition(() => {
          setAdvicePanel({ loading: false, result });
        });
      } catch (error) {
        setAdvicePanel((current) => ({
          ...current,
          loading: false,
          result: current.result
            ? {
                ...current.result,
                state_status: 'error',
                warnings: [
                  `Analysis failed: ${(error as Error).message}`,
                  ...(current.result?.warnings ?? []),
                ],
              }
            : null,
        }));
      } finally {
        analyzingRef.current = false;
      }
    }, analysisParams.interval_ms);

    return () => {
      window.clearInterval(interval);
    };
  }, [analysisParams.interval_ms, cameraState.status, roiConfig, roiDirty, sessionId]);

  const debugImageUrl = useMemo(
    () => makeApiUrl(advicePanel.result?.debug_snapshot_url),
    [advicePanel.result?.debug_snapshot_url],
  );

  const handlePointerDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (!overlayRef.current) return;
    const bounds = overlayRef.current.getBoundingClientRect();
    const x = (event.clientX - bounds.left) / bounds.width;
    const y = (event.clientY - bounds.top) / bounds.height;
    setDraftRect({ startX: x, startY: y, currentX: x, currentY: y });
  };

  const handlePointerMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (!draftRect || !overlayRef.current) return;
    const bounds = overlayRef.current.getBoundingClientRect();
    const x = (event.clientX - bounds.left) / bounds.width;
    const y = (event.clientY - bounds.top) / bounds.height;
    setDraftRect((current) =>
      current ? { ...current, currentX: clamp(x), currentY: clamp(y) } : current,
    );
  };

  const handlePointerUp = () => {
    if (!draftRect) return;
    const nextBox = normalizeDraft({
      startX: clamp(draftRect.startX),
      startY: clamp(draftRect.startY),
      currentX: clamp(draftRect.currentX),
      currentY: clamp(draftRect.currentY),
    });
    setRoiConfig((current) => ({ ...current, [activeTool]: nextBox }));
    setRoiDirty(true);
    setSaveStatus('');
    setDraftRect(null);
  };

  const handleSaveRois = async () => {
    if (!sessionId || !roiConfig.hand || !roiConfig.river) return;
    setSaveStatus('Saving ROI…');
    try {
      await saveRoi(sessionId, roiConfig);
      setSaveStatus('ROI saved. Analysis will start on the next cycle.');
      setRoiDirty(false);
    } catch (error) {
      setSaveStatus(`Failed to save ROI: ${(error as Error).message}`);
    }
  };

  const handleResetTool = (tool: RoiTool) => {
    setRoiConfig((current) => ({ ...current, [tool]: null }));
    setRoiDirty(true);
    setSaveStatus('');
  };

  const renderRoiBox = (tool: RoiTool) => {
    const roi = roiConfig[tool];
    if (!roi) return null;
    return (
      <div
        key={tool}
        className={`roi-box roi-${tool}`}
        style={{
          left: `${roi.x * 100}%`,
          top: `${roi.y * 100}%`,
          width: `${roi.width * 100}%`,
          height: `${roi.height * 100}%`,
        }}
      >
        <span>{tool}</span>
      </div>
    );
  };

  const renderDraft = () => {
    if (!draftRect) return null;
    const draft = normalizeDraft(draftRect);
    return (
      <div
        className={`roi-box roi-${activeTool} roi-draft`}
        style={{
          left: `${draft.x * 100}%`,
          top: `${draft.y * 100}%`,
          width: `${draft.width * 100}%`,
          height: `${draft.height * 100}%`,
        }}
      />
    );
  };

  return (
    <div className="app-shell">
      <div className="hero-glow hero-left" />
      <div className="hero-glow hero-right" />
      <header className="topbar">
        <div>
          <p className="eyebrow">Local Vision + OpenRouter</p>
          <h1>Mahjong AI Assistant</h1>
        </div>
        <div className="topbar-meta">
          <span className={`status-pill status-${cameraState.status}`}>
            {cameraState.status === 'ready' ? 'Camera live' : cameraState.message ?? 'Preparing'}
          </span>
          <span className="status-pill status-neutral">
            {sessionId ? `Session ${sessionId.slice(0, 8)}` : 'Creating session'}
          </span>
        </div>
      </header>

      <main className="layout">
        <section className="stage-card">
          <div className="stage-header">
            <div>
              <h2>Live View</h2>
              <p>
                Draw `hand` and `river` first. `melds` is optional. The system analyzes
                one frame every {analysisParams.interval_ms / 1000} second(s).
              </p>
            </div>
            <div className="tool-group">
              {(['hand', 'river', 'melds'] as RoiTool[]).map((tool) => (
                <button
                  key={tool}
                  className={tool === activeTool ? 'tool-button is-active' : 'tool-button'}
                  onClick={() => setActiveTool(tool)}
                >
                  {tool}
                </button>
              ))}
            </div>
          </div>

          <div
            className="video-stage"
            ref={overlayRef}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
          >
            <video ref={videoRef} muted playsInline className="video-feed" />
            <div className="video-overlay">
              {renderRoiBox('hand')}
              {renderRoiBox('river')}
              {renderRoiBox('melds')}
              {renderDraft()}
            </div>
          </div>

          <canvas ref={captureCanvasRef} className="capture-canvas" />

          <div className="stage-footer">
            <div className="action-row">
              <button
                className="primary-button"
                onClick={handleSaveRois}
                disabled={!sessionId || !roiConfig.hand || !roiConfig.river}
              >
                Save ROI
              </button>
              <button className="secondary-button" onClick={() => handleResetTool(activeTool)}>
                Clear current ROI
              </button>
              <button
                className="secondary-button"
                onClick={() => {
                  setRoiConfig(DEFAULT_ROI_CONFIG);
                  setRoiDirty(true);
                  setSaveStatus('');
                }}
              >
                Reset all
              </button>
            </div>
            <div className="save-message">
              {roiDirty
                ? 'ROI has unsaved changes.'
                : saveStatus || 'Analysis starts automatically after ROI is saved.'}
            </div>
          </div>
        </section>

        <aside className="panel-card">
          <div className="panel-headline">
            <div>
              <p className="eyebrow">Advice Board</p>
              <h2>Table Readout</h2>
            </div>
            <div className={`state-badge state-${advicePanel.result?.state_status ?? 'idle'}`}>
              {advicePanel.loading ? 'Analyzing…' : advicePanel.result?.state_status ?? 'idle'}
            </div>
          </div>

          <section className="panel-block">
            <div className="panel-header">
              <h3>Current Hand</h3>
              <span>{advicePanel.result?.hand_tiles.length ?? 0} tiles</span>
            </div>
            <div className="tile-strip">
              {(advicePanel.result?.hand_tiles ?? []).map((tile, index) => (
                <span className="tile-chip" key={`${tile}-${index}`}>
                  {tile}
                </span>
              ))}
              {!advicePanel.result?.hand_tiles.length && (
                <p className="muted">Waiting for a stable recognition result.</p>
              )}
            </div>
          </section>

          <section className="panel-block">
            <div className="panel-header">
              <h3>Rule Engine Advice</h3>
              <span>
                Shanten {advicePanel.result?.engine_advice.shanten ?? '-'} / Ukeire{' '}
                {advicePanel.result?.engine_advice.ukeire ?? '-'}
              </span>
            </div>
            <p className="engine-summary">
              {advicePanel.result?.engine_advice.summary || 'Advice appears after the state is stable.'}
            </p>
            {!!advicePanel.result?.engine_advice.top_discards.length && (
              <div className="candidate-list">
                {advicePanel.result.engine_advice.top_discards.map((candidate) => (
                  <div className="candidate-card" key={candidate.tile}>
                    <strong>{candidate.tile}</strong>
                    <span>Shanten {candidate.shanten}</span>
                    <span>Ukeire {candidate.ukeire}</span>
                    <small>{candidate.ukeire_tiles.join(', ') || 'No listed improvements'}</small>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="panel-block">
            <div className="panel-header">
              <h3>OpenRouter Explanation</h3>
              <span>{advicePanel.result?.llm_advice.status ?? 'disabled'}</span>
            </div>
            <p className="llm-summary">
              {advicePanel.result?.llm_advice.content ??
                advicePanel.result?.llm_advice.warning ??
                'Set OPENROUTER_API_KEY and OPENROUTER_MODEL to enable LLM explanations.'}
            </p>
          </section>

          <TileCountList title="Visible River Tiles" counts={advicePanel.result?.river_counts ?? {}} />
          <TileCountList title="Visible Meld Tiles" counts={advicePanel.result?.meld_counts ?? {}} />

          <section className="panel-block">
            <div className="panel-header">
              <h3>Warnings and Timings</h3>
              <span>{advicePanel.result?.timings_ms.total ?? 0}ms</span>
            </div>
            <ul className="warning-list">
              {(advicePanel.result?.warnings ?? []).map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
              {!advicePanel.result?.warnings.length && <li>No warnings right now.</li>}
            </ul>
            <div className="timing-grid">
              {Object.entries(advicePanel.result?.timings_ms ?? {}).map(([key, value]) => (
                <div key={key} className="timing-cell">
                  <span>{key}</span>
                  <strong>{value}ms</strong>
                </div>
              ))}
            </div>
          </section>

          <section className="panel-block">
            <div className="panel-header">
              <h3>Recognition Snapshot</h3>
              <button
                className="secondary-button small-button"
                disabled={!debugImageUrl}
                onClick={() => setShowSnapshot((current) => !current)}
              >
                {showSnapshot ? 'Hide' : 'View recognition details'}
              </button>
            </div>
            {showSnapshot && debugImageUrl ? (
              <img src={debugImageUrl} alt="debug snapshot" className="snapshot-image" />
            ) : (
              <p className="muted">The debug snapshot stays hidden by default to keep the UI calm.</p>
            )}
          </section>
        </aside>
      </main>
    </div>
  );
}

function clamp(value: number) {
  return Math.max(0, Math.min(1, value));
}

export default App;
