export type CameraState = {
  status: 'idle' | 'requesting' | 'ready' | 'error';
  message?: string;
};

export type RoiBox = {
  x: number;
  y: number;
  width: number;
  height: number;
};

export type RoiConfig = {
  hand: RoiBox | null;
  river: RoiBox | null;
  melds: RoiBox | null;
};

export type AnalysisParameters = {
  interval_ms: number;
  stable_frames: number;
  yolo_conf_threshold: number;
  yolo_iou_threshold: number;
};

export type DiscardCandidate = {
  tile: string;
  shanten: number;
  ukeire: number;
  ukeire_tiles: string[];
};

export type WaitOpportunity = {
  tile: string;
  action: string;
  shanten_after: number;
  ukeire_after: number;
  discard_suggestion?: string | null;
  used_tiles: string[];
};

export type ImprovementPath = {
  draw: string;
  discard: string;
  shanten: number;
  ukeire: number;
};

export type EngineAdvice = {
  mode: string;
  summary: string;
  shanten?: number | null;
  ukeire?: number | null;
  best_discard?: string | null;
  top_discards: DiscardCandidate[];
  waits: string[];
  watch_list: WaitOpportunity[];
  keep_list: ImprovementPath[];
};

export type LlmAdvice = {
  status: string;
  content?: string | null;
  warning?: string | null;
};

export type AnalysisResult = {
  session_id: string;
  state_status: string;
  hand_tiles: string[];
  river_counts: Record<string, number>;
  meld_counts: Record<string, number>;
  warnings: string[];
  engine_advice: EngineAdvice;
  llm_advice: LlmAdvice;
  timings_ms: Record<string, number>;
  debug_snapshot_url?: string | null;
  stable: boolean;
  frame_signature?: string | null;
  last_updated_at?: string | null;
};

export type SessionCreateResponse = {
  session_id: string;
  analysis_params: AnalysisParameters;
  roi_config: RoiConfig;
};

export type SessionStateResponse = {
  session_id: string;
  roi_config: RoiConfig;
  analysis_params: AnalysisParameters;
  last_result: AnalysisResult | null;
};

export type AdvicePanelState = {
  loading: boolean;
  result: AnalysisResult | null;
};

export type RoiTool = 'hand' | 'river' | 'melds';
