import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  Clock,
  Flame,
  Play,
  SlidersHorizontal,
  Sparkles,
  Timer,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiClientError } from "../api/client";
import { recommendationsApi, workoutsApi } from "../api/endpoints";
import { FormCuesPanel } from "../components/FormCuesPanel";
import { ErrorAlert, LoadingSpinner, WarningBanner } from "../components/UiPrimitives";
import {
  ALL_MUSCLE_GROUPS,
  type MuscleGroup,
  type PlannedWorkoutExercise,
  type SessionRecommendationResponse,
} from "../types/api";
import {
  formatLabel,
  progressionActionLabel,
  progressionBadgeClass,
} from "../utils/format";
import { savePlannedExercises } from "../utils/workoutPlanStorage";

const DURATION_OPTIONS: readonly number[] = [30, 45, 60, 75] as const;

export function TodayPage(): React.JSX.Element {
  const navigate = useNavigate();
  const [availableMinutes, setAvailableMinutes] = useState<number>(45);
  const [includeSecondary, setIncludeSecondary] = useState<boolean>(true);
  const [focusMuscles, setFocusMuscles] = useState<MuscleGroup[]>([]);
  const [showFocusPicker, setShowFocusPicker] = useState<boolean>(false);
  const [warmupOpen, setWarmupOpen] = useState<boolean>(false);

  const [plan, setPlan] = useState<SessionRecommendationResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [starting, setStarting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const fetchRecommendation = useCallback(async (): Promise<void> => {
    setLoading(true);
    setError(null);
    try {
      const response = await recommendationsApi.session({
        available_minutes: availableMinutes,
        include_secondary: includeSecondary,
        focus_muscles: focusMuscles,
      });
      setPlan(response);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(err.message);
      } else {
        setError("Failed to generate today's session recommendation.");
      }
    } finally {
      setLoading(false);
    }
  }, [availableMinutes, includeSecondary, focusMuscles]);

  useEffect(() => {
    void fetchRecommendation();
  }, [fetchRecommendation]);

  const toggleFocusMuscle = (muscle: MuscleGroup): void => {
    setFocusMuscles((prev) => {
      if (prev.includes(muscle)) {
        return prev.filter((item) => item !== muscle);
      }
      if (prev.length >= 3) {
        return [...prev.slice(1), muscle];
      }
      return [...prev, muscle];
    });
  };

  const handleStartRecommended = async (): Promise<void> => {
    if (!plan) {
      return;
    }
    setStarting(true);
    setError(null);
    try {
      const musclesTitle = plan.selected_muscle_groups
        .map((m) => formatLabel(m.muscle_group))
        .join(" / ");
      const title = musclesTitle ? `Today: ${musclesTitle}` : "Recommended Session";
      const session = await workoutsApi.start({ title });

      const plannedExercises: PlannedWorkoutExercise[] = plan.exercises.map((ex) => ({
        exercise_id: ex.exercise_id,
        exercise_name: ex.exercise_name,
        is_compound: ex.is_compound,
        recommended_sets: ex.recommended_sets,
        target_rep_min: ex.target_rep_min,
        target_rep_max: ex.target_rep_max,
        target_rpe: Number(ex.target_rpe) || 8,
        recommended_weight_kg:
          ex.recommended_weight_kg !== null ? Number(ex.recommended_weight_kg) : null,
        default_rest_seconds: ex.default_rest_seconds,
        form_cues: ex.form_cues,
        progression_action: ex.progression_action,
        progression_message: ex.progression_message,
        deload_applied: ex.deload_applied,
        deload_note: ex.deload_note,
      }));

      savePlannedExercises(session.id, plannedExercises);
      navigate(`/workouts/${session.id}`, { state: { plannedExercises } });
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(err.message);
      } else {
        setError("Could not start the recommended workout session.");
      }
    } finally {
      setStarting(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Page Title */}
      <div className="flex flex-col gap-1">
        <div className="flex items-center gap-2 text-emerald-400 text-xs font-semibold uppercase tracking-wider">
          <Sparkles className="h-4 w-4" />
          <span>Smart Session Planner</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-zinc-100">
          What Should I Train Today?
        </h1>
      </div>

      {/* Quick Controls Card */}
      <section className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 space-y-4">
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-400">
            <span className="flex items-center gap-1.5">
              <Clock className="h-3.5 w-3.5 text-emerald-400" />
              Available Time
            </span>
            {plan && (
              <span className="text-emerald-400 font-semibold">
                Est. {plan.estimated_duration_minutes} min
              </span>
            )}
          </div>
          <div className="grid grid-cols-4 gap-2">
            {DURATION_OPTIONS.map((minutes) => {
              const active = availableMinutes === minutes;
              return (
                <button
                  key={minutes}
                  type="button"
                  onClick={() => setAvailableMinutes(minutes)}
                  className={`min-h-[44px] rounded-xl text-sm font-semibold transition border ${
                    active
                      ? "bg-emerald-500 text-zinc-950 border-emerald-400"
                      : "bg-zinc-950 text-zinc-300 border-zinc-800 hover:border-zinc-700"
                  }`}
                >
                  {minutes}m
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1 border-t border-zinc-800/80">
          <label className="flex items-center gap-2.5 min-h-[44px] cursor-pointer select-none">
            <input
              type="checkbox"
              checked={includeSecondary}
              onChange={(e) => setIncludeSecondary(e.target.checked)}
              className="h-5 w-5 rounded border-zinc-600 bg-zinc-950 accent-emerald-500"
            />
            <span className="text-sm text-zinc-200">Include Secondary Muscles (0.5x)</span>
          </label>

          <button
            type="button"
            onClick={() => setShowFocusPicker((prev) => !prev)}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-zinc-700 bg-zinc-950 px-3 text-xs font-semibold text-zinc-200 hover:border-zinc-600"
          >
            <SlidersHorizontal className="h-4 w-4 text-emerald-400" />
            <span>
              Focus Muscles{focusMuscles.length > 0 ? ` (${focusMuscles.length})` : ""}
            </span>
          </button>
        </div>

        {showFocusPicker && (
          <div className="space-y-2 pt-2 border-t border-zinc-800/80">
            <div className="flex items-center justify-between">
              <p className="text-xs text-zinc-400">Optional: select up to 3 muscle groups</p>
              {focusMuscles.length > 0 && (
                <button
                  type="button"
                  onClick={() => setFocusMuscles([])}
                  className="text-xs font-semibold text-emerald-400 hover:text-emerald-300 min-h-[32px] px-2"
                >
                  Reset Auto
                </button>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              {ALL_MUSCLE_GROUPS.map((muscle) => {
                const selected = focusMuscles.includes(muscle);
                return (
                  <button
                    key={muscle}
                    type="button"
                    onClick={() => toggleFocusMuscle(muscle)}
                    className={`min-h-[44px] px-3 rounded-xl text-xs font-semibold border transition ${
                      selected
                        ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/50"
                        : "bg-zinc-950 text-zinc-400 border-zinc-800 hover:text-zinc-200"
                    }`}
                  >
                    {formatLabel(muscle)}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </section>

      {error && <ErrorAlert message={error} />}

      {loading && <LoadingSpinner label="Analyzing recovery and weekly volume..." />}

      {!loading && plan && (
        <div className="space-y-4">
          {plan.recovery_warning && (
            <WarningBanner title="Recovery Warning (< 48h)" message={plan.recovery_warning} />
          )}

          {/* Selected Muscle Groups & Rationale */}
          <section className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              {plan.selected_muscle_groups.map((muscle) => (
                <div
                  key={muscle.muscle_group}
                  className="rounded-xl border border-zinc-700/80 bg-zinc-950 px-3 py-2 text-xs"
                >
                  <p className="font-semibold text-zinc-100">
                    {formatLabel(muscle.muscle_group)}
                  </p>
                  <p className="text-zinc-400">
                    {muscle.hours_since_last_trained !== null
                      ? `${Math.round(muscle.hours_since_last_trained)}h rested`
                      : "Fresh"}{" "}
                    · {Number(muscle.weekly_sets_remaining).toFixed(1)} sets left
                  </p>
                </div>
              ))}
            </div>
            <p className="text-xs sm:text-sm text-zinc-300 leading-relaxed">{plan.rationale}</p>

            <button
              type="button"
              onClick={() => void handleStartRecommended()}
              disabled={starting || plan.exercises.length === 0}
              className="w-full min-h-[52px] rounded-xl bg-emerald-500 px-4 font-bold text-zinc-950 hover:bg-emerald-400 disabled:opacity-60 transition flex items-center justify-center gap-2 shadow-lg shadow-emerald-500/15"
            >
              <Play className="h-5 w-5 fill-current" />
              <span>
                {starting ? "Starting Session..." : "Start Recommended Workout"}
              </span>
            </button>
          </section>

          {/* Collapsible Warmup Protocol */}
          {plan.warmup_protocol.target_exercise_name && (
            <section className="rounded-2xl border border-zinc-800 bg-zinc-900/70 overflow-hidden">
              <button
                type="button"
                onClick={() => setWarmupOpen((prev) => !prev)}
                className="flex w-full min-h-[52px] items-center justify-between gap-3 px-4 py-3 text-left"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <Flame className="h-5 w-5 shrink-0 text-amber-400" />
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-zinc-100 truncate">
                      Warmup Protocol · {plan.warmup_protocol.target_exercise_name}
                    </p>
                    <p className="text-xs text-zinc-400">
                      {plan.warmup_protocol.general_warmup_minutes} min general +{" "}
                      {plan.warmup_protocol.ramp_up_sets.length} ramp-up sets
                    </p>
                  </div>
                </div>
                {warmupOpen ? (
                  <ChevronUp className="h-5 w-5 shrink-0 text-zinc-400" />
                ) : (
                  <ChevronDown className="h-5 w-5 shrink-0 text-zinc-400" />
                )}
              </button>

              {warmupOpen && (
                <div className="border-t border-zinc-800 px-4 py-3.5 space-y-3 bg-zinc-950/40">
                  <p className="text-xs text-zinc-300 leading-relaxed">
                    {plan.warmup_protocol.general_guidance}
                  </p>
                  <div className="space-y-2">
                    {plan.warmup_protocol.ramp_up_sets.map((step) => (
                      <div
                        key={step.set_number}
                        className="flex items-center justify-between gap-2 rounded-xl border border-zinc-800 bg-zinc-900 px-3 py-2.5 text-xs"
                      >
                        <div className="min-w-0">
                          <p className="font-semibold text-zinc-100">
                            Warmup #{step.set_number} ·{" "}
                            {step.weight_kg !== null
                              ? `${step.weight_kg} kg (${step.percentage_of_working_weight}%)`
                              : "Light / Empty Bar"}{" "}
                            × {step.reps} reps
                          </p>
                          <p className="text-zinc-400">{step.note}</p>
                        </div>
                        <span className="shrink-0 text-zinc-400 font-mono">
                          {step.rest_seconds}s
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </section>
          )}

          {/* Ordered Recommended Exercises */}
          <section className="space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-400">
              Recommended Order ({plan.exercises.length} Exercises)
            </h2>

            {plan.exercises.map((exercise) => (
              <article
                key={exercise.exercise_id}
                className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 space-y-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="space-y-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="inline-flex h-6 w-6 items-center justify-center rounded-lg bg-zinc-800 text-xs font-bold text-emerald-400">
                        {exercise.order}
                      </span>
                      <h3 className="text-base font-bold text-zinc-100">
                        {exercise.exercise_name}
                      </h3>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                      <span className="rounded-md bg-zinc-800 px-2 py-0.5 text-zinc-300">
                        {formatLabel(exercise.primary_muscle)}
                      </span>
                      <span className="rounded-md bg-zinc-800 px-2 py-0.5 text-zinc-400">
                        {exercise.is_compound ? "Compound" : "Isolation"}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-md bg-zinc-800 px-2 py-0.5 text-zinc-300">
                        <Timer className="h-3 w-3 text-emerald-400" />
                        {exercise.default_rest_seconds}s rest
                      </span>
                    </div>
                  </div>

                  {exercise.deload_applied ? (
                    <span className="shrink-0 inline-flex items-center gap-1 rounded-full border border-amber-500/40 bg-amber-500/15 px-2.5 py-1 text-[11px] font-semibold text-amber-300">
                      <AlertTriangle className="h-3 w-3" />
                      Deload Applied
                    </span>
                  ) : (
                    <span
                      className={`shrink-0 rounded-full border px-2.5 py-1 text-[11px] font-semibold ${progressionBadgeClass(
                        exercise.progression_action
                      )}`}
                    >
                      {progressionActionLabel(exercise.progression_action)}
                    </span>
                  )}
                </div>

                {/* Target Metrics Grid */}
                <div className="grid grid-cols-3 gap-2 rounded-xl border border-zinc-800/80 bg-zinc-950/70 p-2.5 text-center">
                  <div>
                    <p className="text-[11px] text-zinc-400">Target Load</p>
                    <p className="text-sm font-bold text-zinc-100">
                      {exercise.recommended_weight_kg !== null
                        ? `${exercise.recommended_weight_kg} kg`
                        : "Pick Load"}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] text-zinc-400">Sets × Reps</p>
                    <p className="text-sm font-bold text-zinc-100">
                      {exercise.recommended_sets} × {exercise.target_rep_min}–
                      {exercise.target_rep_max}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] text-zinc-400">Target RPE</p>
                    <p className="text-sm font-bold text-emerald-400">
                      RPE {exercise.target_rpe}
                    </p>
                  </div>
                </div>

                {exercise.deload_applied && exercise.deload_note && (
                  <p className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
                    {exercise.deload_note}
                  </p>
                )}

                <p className="text-xs text-zinc-400 leading-relaxed">
                  {exercise.progression_message}
                </p>

                <FormCuesPanel cues={exercise.form_cues} />
              </article>
            ))}
          </section>
        </div>
      )}
    </div>
  );
}
