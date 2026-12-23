export type UnitPreference = "kg" | "lbs";

export type EquipmentType =
  | "barbell"
  | "dumbbell"
  | "machine"
  | "cable"
  | "bodyweight"
  | "kettlebell"
  | "other";

export type MuscleGroup =
  | "chest"
  | "back"
  | "shoulders"
  | "quads"
  | "hamstrings"
  | "glutes"
  | "biceps"
  | "triceps"
  | "calves"
  | "core"
  | "forearms"
  | "traps";

export type MuscleRole = "primary" | "secondary";

export type SetType = "warmup" | "working" | "dropset" | "failure";

export type ProgressionAction =
  | "insufficient_data"
  | "increase_weight"
  | "increase_reps"
  | "reduce_or_consolidate";

export const ALL_MUSCLE_GROUPS: readonly MuscleGroup[] = [
  "chest",
  "back",
  "shoulders",
  "quads",
  "hamstrings",
  "glutes",
  "biceps",
  "triceps",
  "calves",
  "core",
  "forearms",
  "traps",
] as const;

export const ALL_EQUIPMENT_TYPES: readonly EquipmentType[] = [
  "barbell",
  "dumbbell",
  "machine",
  "cable",
  "bodyweight",
  "kettlebell",
  "other",
] as const;

export const ALL_SET_TYPES: readonly SetType[] = [
  "working",
  "warmup",
  "dropset",
  "failure",
] as const;

export interface ApiErrorPayload {
  detail?: string | Array<{ msg?: string; loc?: Array<string | number> }>;
  error_code?: string;
}

// --- Auth ---
export interface UserResponse {
  id: string;
  email: string;
  display_name: string;
  unit_preference: UnitPreference;
  is_active: boolean;
  created_at: string;
}

export interface TokenPairResponse {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  expires_in: number;
}

export interface AuthResponse {
  user: UserResponse;
  tokens: TokenPairResponse;
}

export interface RegisterRequest {
  email: string;
  password: string;
  display_name: string;
  unit_preference?: UnitPreference;
}

export interface LoginRequest {
  email: string;
  password: string;
}

// --- Exercises ---
export interface ExerciseMuscleResponse {
  muscle_group: MuscleGroup;
  role: MuscleRole;
  volume_factor: string;
}

export interface ExerciseResponse {
  id: string;
  user_id: string | null;
  is_global: boolean;
  name: string;
  equipment: EquipmentType;
  is_compound: boolean;
  default_increment_kg: string;
  default_rest_seconds: number;
  form_cues: string[];
  muscle_groups: ExerciseMuscleResponse[];
  created_at: string;
}

export interface ExerciseCreateRequest {
  name: string;
  equipment: EquipmentType;
  is_compound: boolean;
  default_increment_kg: number;
  default_rest_seconds: number;
  form_cues: string[];
  primary_muscle: MuscleGroup;
  secondary_muscles: MuscleGroup[];
}

export interface ExerciseUpdateRequest {
  name?: string;
  equipment?: EquipmentType;
  is_compound?: boolean;
  default_increment_kg?: number;
  default_rest_seconds?: number;
  form_cues?: string[];
  primary_muscle?: MuscleGroup;
  secondary_muscles?: MuscleGroup[];
}

// --- Routines ---
export interface RoutineExerciseInput {
  exercise_id: string;
  sort_order: number;
  target_sets: number;
  target_rep_min: number;
  target_rep_max: number;
  target_rpe: number | null;
  rest_seconds: number;
  progression_increment_kg?: number | null;
}

export interface RoutineDayInput {
  name: string;
  day_order: number;
  exercises: RoutineExerciseInput[];
}

export interface RoutineCreateRequest {
  name: string;
  description: string | null;
  is_active: boolean;
  days: RoutineDayInput[];
}

export type RoutineUpdateRequest = RoutineCreateRequest;

export interface RoutineExerciseResponse {
  id: string;
  exercise_id: string;
  exercise_name: string;
  is_compound: boolean;
  sort_order: number;
  target_sets: number;
  target_rep_min: number;
  target_rep_max: number;
  target_rpe: string | null;
  rest_seconds: number;
  progression_increment_kg: string;
}

export interface RoutineDayResponse {
  id: string;
  name: string;
  day_order: number;
  exercises: RoutineExerciseResponse[];
}

export interface RoutineResponse {
  id: string;
  user_id: string;
  name: string;
  description: string | null;
  is_active: boolean;
  days: RoutineDayResponse[];
  created_at: string;
  updated_at: string;
}

// --- Workouts ---
export interface WorkoutStartRequest {
  routine_day_id?: string | null;
  title?: string | null;
  started_at?: string | null;
  notes?: string | null;
}

export interface WorkoutCompleteRequest {
  completed_at?: string | null;
  notes?: string | null;
}

export interface WorkoutSetCreateRequest {
  exercise_id: string;
  set_order?: number | null;
  set_type: SetType;
  weight_kg: number;
  reps: number;
  rpe?: number | null;
  rir?: number | null;
}

export interface WorkoutSetUpdateRequest {
  set_order?: number | null;
  set_type?: SetType;
  weight_kg?: number;
  reps?: number;
  rpe?: number | null;
  clear_rpe?: boolean;
}

export interface WorkoutSetResponse {
  id: string;
  session_id: string;
  exercise_id: string;
  exercise_name: string;
  set_order: number;
  set_type: SetType;
  weight_kg: string;
  reps: number;
  rpe: string | null;
  rir: string | null;
  estimated_1rm: string;
  created_at: string;
}

export interface WorkoutSessionResponse {
  id: string;
  user_id: string;
  routine_day_id: string | null;
  title: string;
  started_at: string;
  completed_at: string | null;
  notes: string | null;
  sets: WorkoutSetResponse[];
  created_at: string;
}

export interface PaginatedWorkoutListResponse {
  items: WorkoutSessionResponse[];
  total: number;
  limit: number;
  offset: number;
}

// --- Bodyweight ---
export interface BodyweightUpsertRequest {
  logged_date: string;
  weight_kg: number;
  notes?: string | null;
}

export interface BodyweightLogResponse {
  id: string;
  user_id: string;
  logged_date: string;
  weight_kg: string;
  notes: string | null;
  created_at: string;
}

// --- Analytics ---
export interface E1RMPointResponse {
  session_id: string;
  session_date: string;
  best_e1rm_kg: string;
  top_weight_kg: string;
  top_reps: number;
}

export interface E1RMHistoryResponse {
  exercise_id: string;
  exercise_name: string;
  is_compound: boolean;
  points: E1RMPointResponse[];
}

export interface WeeklyVolumeEntryResponse {
  week_start: string;
  total_effective_sets: string;
  muscle_sets: Record<string, string>;
}

export interface WeeklyVolumeResponse {
  include_secondary: boolean;
  weeks: WeeklyVolumeEntryResponse[];
}

export interface BodyweightTrendPointResponse {
  logged_date: string;
  weight_kg: string;
  rolling_avg_7d: string;
  window_sample_count: number;
}

export interface BodyweightTrendResponse {
  latest_weight_kg: string | null;
  latest_rolling_avg_7d: string | null;
  net_weekly_change_kg: string | null;
  points: BodyweightTrendPointResponse[];
}

export interface ExerciseProgressionResponse {
  exercise_id: string;
  exercise_name: string;
  is_compound: boolean;
  target_rep_min: number;
  target_rep_max: number;
  action: ProgressionAction;
  recommended_weight_kg: string | null;
  recommended_rep_target: number | null;
  load_delta_kg: string | null;
  sessions_analyzed: number;
  latest_weight_kg: string | null;
  latest_avg_reps: string | null;
  latest_avg_rpe: string | null;
  message: string;
}

export interface StagnationAlertResponse {
  exercise_id: string;
  exercise_name: string;
  plateau_detected: boolean;
  consecutive_stagnant_weeks: number;
  baseline_e1rm_kg: string | null;
  latest_e1rm_kg: string | null;
  deload_suggestion: string | null;
}

export interface AnalyticsRecommendationsResponse {
  progressions: ExerciseProgressionResponse[];
  stagnation_alerts: StagnationAlertResponse[];
}

// --- Session Recommendations (Phase 2.5) ---
export interface MuscleRecoveryStatusResponse {
  muscle_group: MuscleGroup;
  hours_since_last_trained: number | null;
  weekly_sets_completed: string;
  weekly_sets_remaining: string;
  is_recovered: boolean;
}

export interface WarmupSetResponse {
  set_number: number;
  percentage_of_working_weight: number | null;
  weight_kg: string | null;
  reps: number;
  rest_seconds: number;
  note: string;
}

export interface WarmupProtocolResponse {
  target_exercise_id: string | null;
  target_exercise_name: string | null;
  general_warmup_minutes: number;
  general_guidance: string;
  ramp_up_sets: WarmupSetResponse[];
}

export interface RecommendedExerciseResponse {
  order: number;
  exercise_id: string;
  exercise_name: string;
  equipment: EquipmentType;
  is_compound: boolean;
  primary_muscle: MuscleGroup;
  recommended_sets: number;
  target_rep_min: number;
  target_rep_max: number;
  target_rpe: string;
  recommended_weight_kg: string | null;
  progression_action: ProgressionAction;
  progression_message: string;
  deload_applied: boolean;
  deload_note: string | null;
  default_rest_seconds: number;
  form_cues: string[];
  selection_reason: string;
}

export interface SessionRecommendationResponse {
  is_cold_start: boolean;
  available_minutes: number;
  estimated_duration_minutes: number;
  weekly_set_target: string;
  include_secondary: boolean;
  selected_muscle_groups: MuscleRecoveryStatusResponse[];
  rationale: string;
  recovery_warning: string | null;
  warmup_protocol: WarmupProtocolResponse;
  exercises: RecommendedExerciseResponse[];
}

export interface PlannedWorkoutExercise {
  exercise_id: string;
  exercise_name: string;
  is_compound: boolean;
  recommended_sets: number;
  target_rep_min: number;
  target_rep_max: number;
  target_rpe: number;
  recommended_weight_kg: number | null;
  default_rest_seconds: number;
  form_cues: string[];
  progression_action?: ProgressionAction;
  progression_message?: string;
  deload_applied?: boolean;
  deload_note?: string | null;
}
