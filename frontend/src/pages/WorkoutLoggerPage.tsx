import {
  ArrowLeft,
  BarChart3,
  Check,
  CheckCircle2,
  Edit3,
  Minus,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { ApiClientError } from "../api/client";
import { analyticsApi, exercisesApi, workoutsApi } from "../api/endpoints";
import { FormCuesPanel } from "../components/FormCuesPanel";
import { RestTimerBar } from "../components/RestTimerBar";
import { ErrorAlert, LoadingSpinner } from "../components/UiPrimitives";
import { useRestTimer } from "../hooks/useRestTimer";
import {
  ALL_SET_TYPES,
  type ExerciseProgressionResponse,
  type ExerciseResponse,
  type PlannedWorkoutExercise,
  type SetType,
  type WorkoutSessionResponse,
  type WorkoutSetResponse,
} from "../types/api";
import {
  formatDateTime,
  formatLabel,
  progressionActionLabel,
  progressionBadgeClass,
} from "../utils/format";
import { loadPlannedExercises, savePlannedExercises } from "../utils/workoutPlanStorage";

const RPE_OPTIONS: readonly number[] = [6, 7, 7.5, 8, 8.5, 9, 9.5, 10] as const;

interface LoggerLocationState {
  plannedExercises?: PlannedWorkoutExercise[];
}

interface DraftSetInput {
  weight_kg: number;
  reps: number;
  set_type: SetType;
  rpe: number;
}

export function WorkoutLoggerPage(): React.JSX.Element {
  const { id: sessionId } = useParams<{ id: string }>();
  const location = useLocation();
  const restTimer = useRestTimer();

  const [session, setSession] = useState<WorkoutSessionResponse | null>(null);
  const [catalog, setCatalog] = useState<ExerciseResponse[]>([]);
  const [planned, setPlanned] = useState<PlannedWorkoutExercise[]>([]);
  const [selectedExerciseId, setSelectedExerciseId] = useState<string>("");
  const [progressions, setProgressions] = useState<
    Record<string, ExerciseProgressionResponse>
  >({});

  const [draft, setDraft] = useState<DraftSetInput>({
    weight_kg: 60,
    reps: 8,
    set_type: "working",
    rpe: 8,
  });

  const [editingSetId, setEditingSetId] = useState<string | null>(null);
  const [editWeight, setEditWeight] = useState<string>("");
  const [editReps, setEditReps] = useState<string>("");
  const [editRpe, setEditRpe] = useState<string>("");

  const [showPicker, setShowPicker] = useState<boolean>(false);
  const [pickerSearch, setPickerSearch] = useState<string>("");
  const [showSummary, setShowSummary] = useState<boolean>(false);

  const [loading, setLoading] = useState<boolean>(true);
  const [savingSet, setSavingSet] = useState<boolean>(false);
  const [finishing, setFinishing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const catalogById = useMemo(() => {
    const map: Record<string, ExerciseResponse> = {};
    for (const ex of catalog) {
      map[ex.id] = ex;
    }
    return map;
  }, [catalog]);

  const loadSessionAndCatalog = useCallback(async (): Promise<void> => {
    if (!sessionId) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [sessionData, exerciseList] = await Promise.all([
        workoutsApi.get(sessionId),
        exercisesApi.list(),
      ]);
      setSession(sessionData);
      setCatalog(exerciseList);

      const navState = location.state as LoggerLocationState | null;
      let initialPlanned =
        navState?.plannedExercises && navState.plannedExercises.length > 0
          ? navState.plannedExercises
          : loadPlannedExercises(sessionId);

      // Enrich planned exercises with catalog form cues and default rest if missing
      const exMap = new Map(exerciseList.map((e) => [e.id, e]));
      initialPlanned = initialPlanned.map((item) => {
        const cat = exMap.get(item.exercise_id);
        return {
          ...item,
          form_cues: item.form_cues.length > 0 ? item.form_cues : (cat?.form_cues ?? []),
          default_rest_seconds: item.default_rest_seconds || (cat?.default_rest_seconds ?? 90),
        };
      });

      // Ensure any exercises already present in logged sets are also in our workspace list
      const existingIds = new Set(initialPlanned.map((p) => p.exercise_id));
      for (const loggedSet of sessionData.sets) {
        if (!existingIds.has(loggedSet.exercise_id)) {
          existingIds.add(loggedSet.exercise_id);
          const cat = exMap.get(loggedSet.exercise_id);
          initialPlanned.push({
            exercise_id: loggedSet.exercise_id,
            exercise_name: loggedSet.exercise_name,
            is_compound: cat?.is_compound ?? false,
            recommended_sets: 3,
            target_rep_min: cat?.is_compound ? 5 : 8,
            target_rep_max: cat?.is_compound ? 8 : 12,
            target_rpe: 8,
            recommended_weight_kg: Number(loggedSet.weight_kg),
            default_rest_seconds: cat?.default_rest_seconds ?? 90,
            form_cues: cat?.form_cues ?? [],
          });
        }
      }

      setPlanned(initialPlanned);
      if (initialPlanned.length > 0) {
        setSelectedExerciseId(initialPlanned[0].exercise_id);
      } else if (exerciseList.length > 0) {
        setShowPicker(true);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load workout session.");
    } finally {
      setLoading(false);
    }
  }, [sessionId, location.state]);

  useEffect(() => {
    void loadSessionAndCatalog();
  }, [loadSessionAndCatalog]);

  // Sync draft weight/reps whenever selected exercise changes
  useEffect(() => {
    if (!selectedExerciseId) {
      return;
    }
    const exerciseSets =
      session?.sets.filter((s) => s.exercise_id === selectedExerciseId) ?? [];
    const lastSet = exerciseSets[exerciseSets.length - 1];
    const planEntry = planned.find((p) => p.exercise_id === selectedExerciseId);

    if (lastSet) {
      setDraft({
        weight_kg: Number(lastSet.weight_kg),
        reps: lastSet.reps,
        set_type: "working",
        rpe: lastSet.rpe !== null ? Number(lastSet.rpe) : 8,
      });
    } else if (planEntry) {
      setDraft({
        weight_kg: planEntry.recommended_weight_kg ?? 60,
        reps: planEntry.target_rep_min,
        set_type: "working",
        rpe: planEntry.target_rpe || 8,
      });
    }

    if (!progressions[selectedExerciseId]) {
      void analyticsApi
        .progression(selectedExerciseId)
        .then((rec) => {
          setProgressions((prev) => ({ ...prev, [selectedExerciseId]: rec }));
          if (!lastSet && rec.recommended_weight_kg !== null) {
            setDraft((prev) => ({
              ...prev,
              weight_kg: Number(rec.recommended_weight_kg),
              reps: rec.recommended_rep_target ?? prev.reps,
            }));
          }
        })
        .catch(() => {
          // Non-critical guidance fetch
        });
    }
  }, [selectedExerciseId, session?.sets.length]); // eslint-disable-line react-hooks/exhaustive-deps

  const activePlan = planned.find((p) => p.exercise_id === selectedExerciseId) ?? null;
  const activeCatalogExercise = selectedExerciseId ? catalogById[selectedExerciseId] : undefined;
  const activeProgression = selectedExerciseId ? progressions[selectedExerciseId] : undefined;

  const setsForActiveExercise = useMemo(
    () => (session?.sets ?? []).filter((s) => s.exercise_id === selectedExerciseId),
    [session, selectedExerciseId]
  );

  const handleAddExerciseToWorkout = (ex: ExerciseResponse): void => {
    if (!planned.some((p) => p.exercise_id === ex.id)) {
      const next: PlannedWorkoutExercise[] = [
        ...planned,
        {
          exercise_id: ex.id,
          exercise_name: ex.name,
          is_compound: ex.is_compound,
          recommended_sets: 3,
          target_rep_min: ex.is_compound ? 5 : 8,
          target_rep_max: ex.is_compound ? 8 : 12,
          target_rpe: 8,
          recommended_weight_kg: null,
          default_rest_seconds: ex.default_rest_seconds,
          form_cues: ex.form_cues,
        },
      ];
      setPlanned(next);
      if (sessionId) {
        savePlannedExercises(sessionId, next);
      }
    }
    setSelectedExerciseId(ex.id);
    setShowPicker(false);
    setPickerSearch("");
  };

  const handleLogSet = async (): Promise<void> => {
    if (!sessionId || !selectedExerciseId) {
      return;
    }
    setSavingSet(true);
    setError(null);
    try {
      const created = await workoutsApi.addSet(sessionId, {
        exercise_id: selectedExerciseId,
        set_type: draft.set_type,
        weight_kg: Math.max(0, Number(draft.weight_kg.toFixed(2))),
        reps: Math.max(0, Math.round(draft.reps)),
        rpe: draft.rpe,
      });

      setSession((prev) =>
        prev ? { ...prev, sets: [...prev.sets, created] } : prev
      );

      // Auto-start rest timer on effective sets using exercise's default_rest_seconds
      if (draft.set_type !== "warmup") {
        const restSecs =
          activePlan?.default_rest_seconds ??
          activeCatalogExercise?.default_rest_seconds ??
          90;
        const exName = activePlan?.exercise_name ?? created.exercise_name;
        restTimer.start(restSecs, exName);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to save set.");
    } finally {
      setSavingSet(false);
    }
  };

  const beginEditSet = (item: WorkoutSetResponse): void => {
    setEditingSetId(item.id);
    setEditWeight(item.weight_kg);
    setEditReps(String(item.reps));
    setEditRpe(item.rpe ?? "8.0");
  };

  const handleSaveEditSet = async (setId: string): Promise<void> => {
    if (!sessionId) {
      return;
    }
    setError(null);
    try {
      const updated = await workoutsApi.updateSet(sessionId, setId, {
        weight_kg: Math.max(0, Number(editWeight)),
        reps: Math.max(0, Number(editReps)),
        rpe: editRpe ? Number(editRpe) : null,
      });
      setSession((prev) =>
        prev
          ? { ...prev, sets: prev.sets.map((s) => (s.id === setId ? updated : s)) }
          : prev
      );
      setEditingSetId(null);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to update set.");
    }
  };

  const handleDeleteSet = async (setId: string): Promise<void> => {
    if (!sessionId) {
      return;
    }
    setError(null);
    try {
      await workoutsApi.deleteSet(sessionId, setId);
      setSession((prev) =>
        prev ? { ...prev, sets: prev.sets.filter((s) => s.id !== setId) } : prev
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to delete set.");
    }
  };

  const handleFinishWorkout = async (): Promise<void> => {
    if (!sessionId) {
      return;
    }
    setFinishing(true);
    setError(null);
    try {
      const completed = await workoutsApi.complete(sessionId);
      setSession(completed);
      restTimer.skip();
      setShowSummary(true);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not complete workout.");
    } finally {
      setFinishing(false);
    }
  };

  const filteredPickerExercises = useMemo(() => {
    const q = pickerSearch.trim().toLowerCase();
    if (!q) {
      return catalog;
    }
    return catalog.filter((ex) => ex.name.toLowerCase().includes(q));
  }, [catalog, pickerSearch]);

  const summaryStats = useMemo(() => {
    const sets = session?.sets ?? [];
    const effective = sets.filter((s) => s.set_type !== "warmup");
    const totalVolumeKg = effective.reduce(
      (acc, s) => acc + Number(s.weight_kg) * s.reps,
      0
    );
    const bestE1RM = effective.reduce(
      (max, s) => Math.max(max, Number(s.estimated_1rm)),
      0
    );
    return {
      effectiveSets: effective.length,
      totalSets: sets.length,
      totalVolumeKg: Math.round(totalVolumeKg),
      bestE1RM: bestE1RM.toFixed(1),
    };
  }, [session]);

  if (loading) {
    return <LoadingSpinner label="Opening workout logger..." />;
  }

  if (!session) {
    return (
      <div className="space-y-4">
        <ErrorAlert message={error ?? "Workout session not found."} />
        <Link
          to="/workouts"
          className="inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-zinc-700 px-4 text-sm font-semibold text-zinc-200"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Workouts
        </Link>
      </div>
    );
  }

  const isCompleted = session.completed_at !== null;
  const formCues = activePlan?.form_cues?.length
    ? activePlan.form_cues
    : (activeCatalogExercise?.form_cues ?? []);

  return (
    <div className="space-y-4">
      {/* Integrated Sticky Rest Timer */}
      <RestTimerBar timer={restTimer} />

      {/* Top Session Bar */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-0.5">
          <Link
            to="/workouts"
            className="inline-flex items-center gap-1 text-xs font-medium text-zinc-400 hover:text-zinc-200"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Workouts
          </Link>
          <h1 className="text-xl sm:text-2xl font-bold tracking-tight truncate">
            {session.title}
          </h1>
          <p className="text-xs text-zinc-400">
            Started {formatDateTime(session.started_at)} · {summaryStats.effectiveSets} working
            sets
          </p>
        </div>

        {!isCompleted ? (
          <button
            type="button"
            disabled={finishing}
            onClick={() => void handleFinishWorkout()}
            className="shrink-0 min-h-[44px] rounded-xl bg-emerald-500 px-3.5 text-sm font-bold text-zinc-950 hover:bg-emerald-400 disabled:opacity-60"
          >
            {finishing ? "Finishing..." : "Finish Workout"}
          </button>
        ) : (
          <span className="shrink-0 inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/40 bg-emerald-500/15 px-3 py-2 text-xs font-semibold text-emerald-300">
            <CheckCircle2 className="h-4 w-4" />
            Completed
          </span>
        )}
      </div>

      {error && <ErrorAlert message={error} />}

      {/* Post-Workout Summary Banner */}
      {showSummary && (
        <section className="rounded-2xl border border-emerald-500/40 bg-emerald-950/40 p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-emerald-300 font-bold">
              <CheckCircle2 className="h-5 w-5" />
              <span>Workout Saved!</span>
            </div>
            <Link
              to="/analytics"
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl bg-emerald-500 px-3.5 text-xs font-bold text-zinc-950 hover:bg-emerald-400"
            >
              <BarChart3 className="h-4 w-4" />
              View Analytics
            </Link>
          </div>
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-xl bg-zinc-950/70 p-2.5">
              <p className="text-[11px] text-zinc-400">Effective Sets</p>
              <p className="text-lg font-bold text-zinc-100">{summaryStats.effectiveSets}</p>
            </div>
            <div className="rounded-xl bg-zinc-950/70 p-2.5">
              <p className="text-[11px] text-zinc-400">Total Volume</p>
              <p className="text-lg font-bold text-zinc-100">
                {summaryStats.totalVolumeKg} kg
              </p>
            </div>
            <div className="rounded-xl bg-zinc-950/70 p-2.5">
              <p className="text-[11px] text-zinc-400">Best e1RM</p>
              <p className="text-lg font-bold text-emerald-400">{summaryStats.bestE1RM} kg</p>
            </div>
          </div>
        </section>
      )}

      {/* Exercise Selector Pills + Add Extra Exercise */}
      <section className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          {planned.map((item) => {
            const active = item.exercise_id === selectedExerciseId;
            const loggedCount = session.sets.filter(
              (s) => s.exercise_id === item.exercise_id && s.set_type !== "warmup"
            ).length;
            return (
              <button
                key={item.exercise_id}
                type="button"
                onClick={() => setSelectedExerciseId(item.exercise_id)}
                className={`min-h-[44px] px-3 rounded-xl text-xs font-semibold border transition flex items-center gap-1.5 ${
                  active
                    ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/50"
                    : "bg-zinc-900 text-zinc-300 border-zinc-800 hover:border-zinc-700"
                }`}
              >
                <span className="truncate max-w-[180px]">{item.exercise_name}</span>
                <span className="rounded-md bg-zinc-950/80 px-1.5 py-0.5 text-[10px] text-zinc-400">
                  {loggedCount}/{item.recommended_sets}
                </span>
              </button>
            );
          })}

          <button
            type="button"
            onClick={() => setShowPicker((prev) => !prev)}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-dashed border-zinc-700 bg-zinc-900/50 px-3 text-xs font-semibold text-emerald-400 hover:border-emerald-500/50"
          >
            <Plus className="h-4 w-4" />
            <span>Add Exercise</span>
          </button>
        </div>

        {/* Inline Add Exercise Picker */}
        {showPicker && (
          <div className="rounded-2xl border border-zinc-700 bg-zinc-900 p-3.5 space-y-3">
            <div className="flex items-center justify-between">
              <p className="text-sm font-semibold text-zinc-100">Add Exercise to Session</p>
              <button
                type="button"
                onClick={() => setShowPicker(false)}
                aria-label="Close exercise picker"
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-zinc-800 text-zinc-300"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="relative">
              <Search className="h-4 w-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={pickerSearch}
                onChange={(e) => setPickerSearch(e.target.value)}
                placeholder="Search exercise..."
                className="w-full h-11 rounded-xl border border-zinc-700 bg-zinc-950 pl-9 pr-3 text-sm text-zinc-100 focus:border-emerald-400 focus:outline-none"
              />
            </div>
            <div className="max-h-56 overflow-y-auto space-y-1.5">
              {filteredPickerExercises.map((ex) => (
                <button
                  key={ex.id}
                  type="button"
                  onClick={() => handleAddExerciseToWorkout(ex)}
                  className="flex w-full min-h-[44px] items-center justify-between rounded-xl border border-zinc-800 bg-zinc-950 px-3 py-2 text-left text-sm text-zinc-200 hover:border-emerald-500/50"
                >
                  <span className="truncate font-medium">{ex.name}</span>
                  <span className="text-xs text-zinc-500 shrink-0 ml-2">
                    {ex.default_rest_seconds}s
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* Active Exercise Logger Card */}
      {selectedExerciseId && (
        <section className="rounded-2xl border border-zinc-800 bg-zinc-900/80 p-4 space-y-4">
          <div className="space-y-2">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <h2 className="text-lg font-bold text-zinc-100">
                  {activePlan?.exercise_name ?? activeCatalogExercise?.name ?? "Exercise"}
                </h2>
                <p className="text-xs text-zinc-400">
                  Target: {activePlan?.recommended_sets ?? 3} sets ×{" "}
                  {activePlan?.target_rep_min ?? 6}–{activePlan?.target_rep_max ?? 10} reps ·
                  Rest {activePlan?.default_rest_seconds ?? activeCatalogExercise?.default_rest_seconds ?? 90}s
                </p>
              </div>
              {(activeProgression || activePlan?.progression_action) && (
                <span
                  className={`shrink-0 rounded-full border px-2.5 py-1 text-[11px] font-semibold ${progressionBadgeClass(
                    activeProgression?.action ??
                      activePlan?.progression_action ??
                      "insufficient_data"
                  )}`}
                >
                  {progressionActionLabel(
                    activeProgression?.action ??
                      activePlan?.progression_action ??
                      "insufficient_data"
                  )}
                </span>
              )}
            </div>

            {(activeProgression?.message || activePlan?.progression_message) && (
              <p className="rounded-xl border border-zinc-800 bg-zinc-950/70 px-3 py-2 text-xs text-zinc-300 leading-relaxed">
                {activeProgression?.message ?? activePlan?.progression_message}
              </p>
            )}

            <FormCuesPanel cues={formCues} />
          </div>

          {/* One-Handed Fast Set Entry Controls */}
          <div className="space-y-3.5 rounded-2xl border border-zinc-800 bg-zinc-950/70 p-3.5">
            {/* Weight Stepper (-2.5 / +2.5 kg) */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Weight (kg)
              </label>
              <div className="grid grid-cols-[auto_1fr_auto] gap-2 items-center">
                <button
                  type="button"
                  onClick={() =>
                    setDraft((prev) => ({
                      ...prev,
                      weight_kg: Math.max(0, Number((prev.weight_kg - 2.5).toFixed(2))),
                    }))
                  }
                  className="h-12 px-3.5 rounded-xl bg-zinc-800 text-sm font-bold text-zinc-100 hover:bg-zinc-700 active:scale-95 transition"
                >
                  -2.5
                </button>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  aria-label="Weight in kilograms"
                  value={draft.weight_kg}
                  onChange={(e) =>
                    setDraft((prev) => ({
                      ...prev,
                      weight_kg: Math.max(0, Number(e.target.value) || 0),
                    }))
                  }
                  className="h-12 w-full rounded-xl border border-zinc-700 bg-zinc-900 text-center text-lg font-bold text-zinc-100 focus:border-emerald-400 focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() =>
                    setDraft((prev) => ({
                      ...prev,
                      weight_kg: Number((prev.weight_kg + 2.5).toFixed(2)),
                    }))
                  }
                  className="h-12 px-3.5 rounded-xl bg-zinc-800 text-sm font-bold text-zinc-100 hover:bg-zinc-700 active:scale-95 transition"
                >
                  +2.5
                </button>
              </div>
            </div>

            {/* Reps Stepper (-1 / +1 rep) */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Reps
              </label>
              <div className="grid grid-cols-[auto_1fr_auto] gap-2 items-center">
                <button
                  type="button"
                  aria-label="Decrease reps"
                  onClick={() =>
                    setDraft((prev) => ({
                      ...prev,
                      reps: Math.max(0, prev.reps - 1),
                    }))
                  }
                  className="inline-flex h-12 w-14 items-center justify-center rounded-xl bg-zinc-800 text-zinc-100 hover:bg-zinc-700 active:scale-95 transition"
                >
                  <Minus className="h-5 w-5" />
                </button>
                <input
                  type="number"
                  min="0"
                  max="100"
                  aria-label="Repetitions"
                  value={draft.reps}
                  onChange={(e) =>
                    setDraft((prev) => ({
                      ...prev,
                      reps: Math.max(0, Math.min(100, Number(e.target.value) || 0)),
                    }))
                  }
                  className="h-12 w-full rounded-xl border border-zinc-700 bg-zinc-900 text-center text-lg font-bold text-zinc-100 focus:border-emerald-400 focus:outline-none"
                />
                <button
                  type="button"
                  aria-label="Increase reps"
                  onClick={() =>
                    setDraft((prev) => ({
                      ...prev,
                      reps: Math.min(100, prev.reps + 1),
                    }))
                  }
                  className="inline-flex h-12 w-14 items-center justify-center rounded-xl bg-zinc-800 text-zinc-100 hover:bg-zinc-700 active:scale-95 transition"
                >
                  <Plus className="h-5 w-5" />
                </button>
              </div>
            </div>

            {/* Set Type Selector */}
            <div className="space-y-1.5">
              <span className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Set Type
              </span>
              <div className="grid grid-cols-4 gap-1.5">
                {ALL_SET_TYPES.map((type) => {
                  const active = draft.set_type === type;
                  return (
                    <button
                      key={type}
                      type="button"
                      onClick={() => setDraft((prev) => ({ ...prev, set_type: type }))}
                      className={`min-h-[44px] rounded-xl text-xs font-semibold border transition ${
                        active
                          ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/50"
                          : "bg-zinc-900 text-zinc-400 border-zinc-800 hover:text-zinc-200"
                      }`}
                    >
                      {formatLabel(type)}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* RPE Selector (6 to 10) */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold uppercase tracking-wider text-zinc-400">
                  RPE (6–10)
                </span>
                <span className="text-zinc-400">RIR {(10 - draft.rpe).toFixed(1)}</span>
              </div>
              <div className="grid grid-cols-4 sm:grid-cols-8 gap-1.5">
                {RPE_OPTIONS.map((value) => {
                  const active = draft.rpe === value;
                  return (
                    <button
                      key={value}
                      type="button"
                      onClick={() => setDraft((prev) => ({ ...prev, rpe: value }))}
                      className={`min-h-[44px] rounded-xl text-xs font-bold border transition ${
                        active
                          ? "bg-emerald-500 text-zinc-950 border-emerald-400"
                          : "bg-zinc-900 text-zinc-300 border-zinc-800 hover:border-zinc-700"
                      }`}
                    >
                      {value}
                    </button>
                  );
                })}
              </div>
            </div>

            <button
              type="button"
              disabled={savingSet}
              onClick={() => void handleLogSet()}
              className="w-full min-h-[52px] rounded-xl bg-emerald-500 text-base font-bold text-zinc-950 hover:bg-emerald-400 disabled:opacity-60 transition flex items-center justify-center gap-2"
            >
              <Check className="h-5 w-5" />
              <span>{savingSet ? "Logging Set..." : "Log Set"}</span>
            </button>
          </div>

          {/* Logged Sets Table for Selected Exercise */}
          <div className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Logged Sets ({setsForActiveExercise.length})
            </h3>
            {setsForActiveExercise.length === 0 ? (
              <p className="text-xs text-zinc-500 py-2">
                No sets logged for this exercise yet. Tap Log Set above to begin.
              </p>
            ) : (
              <div className="space-y-2">
                {setsForActiveExercise.map((item) => {
                  const isEditing = editingSetId === item.id;
                  return (
                    <div
                      key={item.id}
                      className="rounded-xl border border-zinc-800 bg-zinc-950/80 px-3 py-2.5"
                    >
                      {isEditing ? (
                        <div className="flex flex-wrap items-center gap-2">
                          <input
                            type="number"
                            step="0.5"
                            value={editWeight}
                            onChange={(e) => setEditWeight(e.target.value)}
                            aria-label="Edit weight"
                            className="h-11 w-20 rounded-lg border border-zinc-700 bg-zinc-900 px-2 text-sm text-zinc-100"
                          />
                          <input
                            type="number"
                            value={editReps}
                            onChange={(e) => setEditReps(e.target.value)}
                            aria-label="Edit reps"
                            className="h-11 w-16 rounded-lg border border-zinc-700 bg-zinc-900 px-2 text-sm text-zinc-100"
                          />
                          <input
                            type="number"
                            step="0.5"
                            min="1"
                            max="10"
                            value={editRpe}
                            onChange={(e) => setEditRpe(e.target.value)}
                            aria-label="Edit RPE"
                            className="h-11 w-16 rounded-lg border border-zinc-700 bg-zinc-900 px-2 text-sm text-zinc-100"
                          />
                          <button
                            type="button"
                            onClick={() => void handleSaveEditSet(item.id)}
                            className="h-11 px-3 rounded-lg bg-emerald-500 text-xs font-bold text-zinc-950"
                          >
                            Save
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingSetId(null)}
                            className="h-11 px-2.5 rounded-lg bg-zinc-800 text-xs text-zinc-300"
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <div className="flex items-center justify-between gap-2">
                          <div className="min-w-0">
                            <p className="text-sm font-semibold text-zinc-100">
                              #{item.set_order} · {item.weight_kg} kg × {item.reps}
                              {item.rpe !== null ? ` @ RPE ${item.rpe}` : ""}
                            </p>
                            <p className="text-[11px] text-zinc-400">
                              {formatLabel(item.set_type)}
                              {item.set_type !== "warmup" &&
                              Number(item.estimated_1rm) > 0
                                ? ` · e1RM ${item.estimated_1rm} kg`
                                : ""}
                            </p>
                          </div>
                          <div className="flex items-center gap-1 shrink-0">
                            <button
                              type="button"
                              onClick={() => beginEditSet(item)}
                              aria-label={`Edit set ${item.set_order}`}
                              className="inline-flex h-11 w-11 items-center justify-center rounded-xl text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100"
                            >
                              <Edit3 className="h-4 w-4" />
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleDeleteSet(item.id)}
                              aria-label={`Delete set ${item.set_order}`}
                              className="inline-flex h-11 w-11 items-center justify-center rounded-xl text-zinc-400 hover:bg-zinc-800 hover:text-rose-400"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
