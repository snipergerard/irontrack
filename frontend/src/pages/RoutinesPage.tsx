import {
  ClipboardList,
  Edit3,
  Play,
  Plus,
  Trash2,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { ApiClientError } from "../api/client";
import { exercisesApi, routinesApi, workoutsApi } from "../api/endpoints";
import { ErrorAlert, LoadingSpinner } from "../components/UiPrimitives";
import type {
  ExerciseResponse,
  PlannedWorkoutExercise,
  RoutineCreateRequest,
  RoutineDayResponse,
  RoutineResponse,
} from "../types/api";
import { savePlannedExercises } from "../utils/workoutPlanStorage";

interface DraftRoutineExercise {
  exercise_id: string;
  target_sets: number;
  target_rep_min: number;
  target_rep_max: number;
  target_rpe: number;
  rest_seconds: number;
}

interface DraftRoutineDay {
  name: string;
  exercises: DraftRoutineExercise[];
}

export function RoutinesPage(): React.JSX.Element {
  const navigate = useNavigate();
  const [routines, setRoutines] = useState<RoutineResponse[]>([]);
  const [catalog, setCatalog] = useState<ExerciseResponse[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [showForm, setShowForm] = useState<boolean>(false);
  const [editingRoutineId, setEditingRoutineId] = useState<string | null>(null);
  const [name, setName] = useState<string>("");
  const [description, setDescription] = useState<string>("");
  const [days, setDays] = useState<DraftRoutineDay[]>([]);
  const [saving, setSaving] = useState<boolean>(false);
  const [startingDayId, setStartingDayId] = useState<string | null>(null);

  const loadData = useCallback(async (): Promise<void> => {
    setLoading(true);
    setError(null);
    try {
      const [routineList, exerciseList] = await Promise.all([
        routinesApi.list(),
        exercisesApi.list(),
      ]);
      setRoutines(routineList);
      setCatalog(exerciseList);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load routines.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const openCreateForm = (): void => {
    const defaultExId = catalog[0]?.id ?? "";
    setEditingRoutineId(null);
    setName("");
    setDescription("");
    setDays([
      {
        name: "Day 1 - Upper",
        exercises: defaultExId
          ? [
              {
                exercise_id: defaultExId,
                target_sets: 3,
                target_rep_min: 6,
                target_rep_max: 10,
                target_rpe: 8,
                rest_seconds: 120,
              },
            ]
          : [],
      },
    ]);
    setShowForm(true);
  };

  const openEditForm = (routine: RoutineResponse): void => {
    setEditingRoutineId(routine.id);
    setName(routine.name);
    setDescription(routine.description ?? "");
    setDays(
      routine.days.map((day) => ({
        name: day.name,
        exercises: day.exercises.map((ex) => ({
          exercise_id: ex.exercise_id,
          target_sets: ex.target_sets,
          target_rep_min: ex.target_rep_min,
          target_rep_max: ex.target_rep_max,
          target_rpe: ex.target_rpe !== null ? Number(ex.target_rpe) : 8,
          rest_seconds: ex.rest_seconds,
        })),
      }))
    );
    setShowForm(true);
  };

  const addDay = (): void => {
    const defaultExId = catalog[0]?.id ?? "";
    setDays((prev) => [
      ...prev,
      {
        name: `Day ${prev.length + 1}`,
        exercises: defaultExId
          ? [
              {
                exercise_id: defaultExId,
                target_sets: 3,
                target_rep_min: 8,
                target_rep_max: 12,
                target_rpe: 8,
                rest_seconds: 90,
              },
            ]
          : [],
      },
    ]);
  };

  const removeDay = (dayIdx: number): void => {
    setDays((prev) => prev.filter((_, idx) => idx !== dayIdx));
  };

  const addExerciseToDay = (dayIdx: number): void => {
    const defaultExId = catalog[0]?.id ?? "";
    if (!defaultExId) {
      return;
    }
    setDays((prev) =>
      prev.map((day, idx) =>
        idx === dayIdx
          ? {
              ...day,
              exercises: [
                ...day.exercises,
                {
                  exercise_id: defaultExId,
                  target_sets: 3,
                  target_rep_min: 8,
                  target_rep_max: 12,
                  target_rpe: 8,
                  rest_seconds: 90,
                },
              ],
            }
          : day
      )
    );
  };

  const updateExerciseField = <K extends keyof DraftRoutineExercise>(
    dayIdx: number,
    exIdx: number,
    field: K,
    value: DraftRoutineExercise[K]
  ): void => {
    setDays((prev) =>
      prev.map((day, dIdx) =>
        dIdx === dayIdx
          ? {
              ...day,
              exercises: day.exercises.map((ex, eIdx) =>
                eIdx === exIdx ? { ...ex, [field]: value } : ex
              ),
            }
          : day
      )
    );
  };

  const removeExerciseFromDay = (dayIdx: number, exIdx: number): void => {
    setDays((prev) =>
      prev.map((day, dIdx) =>
        dIdx === dayIdx
          ? { ...day, exercises: day.exercises.filter((_, eIdx) => eIdx !== exIdx) }
          : day
      )
    );
  };

  const handleSaveRoutine = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    setError(null);

    if (!name.trim()) {
      setError("Routine name is required.");
      return;
    }
    if (days.length === 0) {
      setError("Add at least one training day.");
      return;
    }

    const payload: RoutineCreateRequest = {
      name: name.trim(),
      description: description.trim() || null,
      is_active: true,
      days: days.map((day, dIdx) => ({
        name: day.name.trim() || `Day ${dIdx + 1}`,
        day_order: dIdx + 1,
        exercises: day.exercises.map((ex, eIdx) => ({
          exercise_id: ex.exercise_id,
          sort_order: eIdx + 1,
          target_sets: Math.max(1, ex.target_sets),
          target_rep_min: Math.max(1, ex.target_rep_min),
          target_rep_max: Math.max(ex.target_rep_min, ex.target_rep_max),
          target_rpe: Math.min(10, Math.max(5, ex.target_rpe)),
          rest_seconds: Math.min(600, Math.max(15, ex.rest_seconds)),
        })),
      })),
    };

    setSaving(true);
    try {
      if (editingRoutineId) {
        await routinesApi.update(editingRoutineId, payload);
      } else {
        await routinesApi.create(payload);
      }
      setShowForm(false);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not save routine.");
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteRoutine = async (routineId: string): Promise<void> => {
    setError(null);
    try {
      await routinesApi.remove(routineId);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not delete routine.");
    }
  };

  const handleStartRoutineDay = async (day: RoutineDayResponse): Promise<void> => {
    setStartingDayId(day.id);
    setError(null);
    try {
      const session = await workoutsApi.start({
        routine_day_id: day.id,
        title: day.name,
      });
      const exMap = new Map(catalog.map((item) => [item.id, item]));
      const planned: PlannedWorkoutExercise[] = day.exercises.map((item) => ({
        exercise_id: item.exercise_id,
        exercise_name: item.exercise_name,
        is_compound: item.is_compound,
        recommended_sets: item.target_sets,
        target_rep_min: item.target_rep_min,
        target_rep_max: item.target_rep_max,
        target_rpe: item.target_rpe !== null ? Number(item.target_rpe) : 8,
        recommended_weight_kg: null,
        default_rest_seconds: item.rest_seconds,
        form_cues: exMap.get(item.exercise_id)?.form_cues ?? [],
      }));
      savePlannedExercises(session.id, planned);
      navigate(`/workouts/${session.id}`, { state: { plannedExercises: planned } });
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not start workout.");
    } finally {
      setStartingDayId(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">Routines</h1>
          <p className="text-sm text-zinc-400">
            Build splits (Push/Pull/Legs, Upper/Lower) and launch sessions in one tap.
          </p>
        </div>
        <button
          type="button"
          onClick={openCreateForm}
          className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-emerald-500 px-4 text-sm font-bold text-zinc-950 hover:bg-emerald-400"
        >
          <Plus className="h-4 w-4" />
          <span>New Routine</span>
        </button>
      </div>

      {error && <ErrorAlert message={error} />}

      {/* Routine Builder Form */}
      {showForm && (
        <form
          onSubmit={(e) => void handleSaveRoutine(e)}
          className="rounded-2xl border border-emerald-500/40 bg-zinc-900 p-4 sm:p-5 space-y-4"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-zinc-100">
              {editingRoutineId ? "Edit Routine" : "Create Routine"}
            </h2>
            <button
              type="button"
              onClick={() => setShowForm(false)}
              aria-label="Close routine form"
              className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-zinc-800 text-zinc-300"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <label htmlFor="routine-name" className="text-xs font-medium text-zinc-400">
                Routine Name
              </label>
              <input
                id="routine-name"
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Upper / Lower 4-Day Split"
                className="w-full h-11 rounded-xl border border-zinc-700 bg-zinc-950 px-3 text-sm text-zinc-100 focus:border-emerald-400 focus:outline-none"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="routine-desc" className="text-xs font-medium text-zinc-400">
                Description (Optional)
              </label>
              <input
                id="routine-desc"
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Hypertrophy & strength progression"
                className="w-full h-11 rounded-xl border border-zinc-700 bg-zinc-950 px-3 text-sm text-zinc-100 focus:border-emerald-400 focus:outline-none"
              />
            </div>
          </div>

          <div className="space-y-3">
            {days.map((day, dIdx) => (
              <div
                key={dIdx}
                className="rounded-xl border border-zinc-800 bg-zinc-950/70 p-3.5 space-y-3"
              >
                <div className="flex items-center gap-2">
                  <input
                    type="text"
                    value={day.name}
                    onChange={(e) =>
                      setDays((prev) =>
                        prev.map((item, idx) =>
                          idx === dIdx ? { ...item, name: e.target.value } : item
                        )
                      )
                    }
                    aria-label={`Day ${dIdx + 1} name`}
                    className="flex-1 min-w-0 h-11 rounded-xl border border-zinc-700 bg-zinc-900 px-3 text-sm font-semibold text-zinc-100"
                  />
                  {days.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removeDay(dIdx)}
                      aria-label={`Remove day ${dIdx + 1}`}
                      className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-zinc-900 text-zinc-400 hover:text-rose-400"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>

                <div className="space-y-2.5">
                  {day.exercises.map((ex, eIdx) => (
                    <div
                      key={eIdx}
                      className="rounded-xl border border-zinc-800 bg-zinc-900/80 p-3 space-y-2.5"
                    >
                      <div className="flex items-center gap-2">
                        <select
                          aria-label={`Exercise ${eIdx + 1}`}
                          value={ex.exercise_id}
                          onChange={(e) =>
                            updateExerciseField(dIdx, eIdx, "exercise_id", e.target.value)
                          }
                          className="flex-1 min-w-0 h-11 rounded-xl border border-zinc-700 bg-zinc-950 px-2.5 text-sm text-zinc-100"
                        >
                          {catalog.map((cat) => (
                            <option key={cat.id} value={cat.id}>
                              {cat.name}
                            </option>
                          ))}
                        </select>
                        <button
                          type="button"
                          onClick={() => removeExerciseFromDay(dIdx, eIdx)}
                          aria-label="Remove exercise"
                          className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-zinc-950 text-zinc-400 hover:text-rose-400"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>

                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                        <label className="text-[11px] text-zinc-400 space-y-1">
                          <span>Sets</span>
                          <input
                            type="number"
                            min={1}
                            max={20}
                            value={ex.target_sets}
                            onChange={(e) =>
                              updateExerciseField(
                                dIdx,
                                eIdx,
                                "target_sets",
                                Number(e.target.value) || 1
                              )
                            }
                            className="w-full h-11 rounded-lg border border-zinc-700 bg-zinc-950 px-2 text-sm text-zinc-100"
                          />
                        </label>
                        <label className="text-[11px] text-zinc-400 space-y-1">
                          <span>Min Reps</span>
                          <input
                            type="number"
                            min={1}
                            max={100}
                            value={ex.target_rep_min}
                            onChange={(e) =>
                              updateExerciseField(
                                dIdx,
                                eIdx,
                                "target_rep_min",
                                Number(e.target.value) || 1
                              )
                            }
                            className="w-full h-11 rounded-lg border border-zinc-700 bg-zinc-950 px-2 text-sm text-zinc-100"
                          />
                        </label>
                        <label className="text-[11px] text-zinc-400 space-y-1">
                          <span>Max Reps</span>
                          <input
                            type="number"
                            min={1}
                            max={100}
                            value={ex.target_rep_max}
                            onChange={(e) =>
                              updateExerciseField(
                                dIdx,
                                eIdx,
                                "target_rep_max",
                                Number(e.target.value) || 1
                              )
                            }
                            className="w-full h-11 rounded-lg border border-zinc-700 bg-zinc-950 px-2 text-sm text-zinc-100"
                          />
                        </label>
                        <label className="text-[11px] text-zinc-400 space-y-1">
                          <span>Target RPE</span>
                          <input
                            type="number"
                            step="0.5"
                            min={5}
                            max={10}
                            value={ex.target_rpe}
                            onChange={(e) =>
                              updateExerciseField(
                                dIdx,
                                eIdx,
                                "target_rpe",
                                Number(e.target.value) || 8
                              )
                            }
                            className="w-full h-11 rounded-lg border border-zinc-700 bg-zinc-950 px-2 text-sm text-zinc-100"
                          />
                        </label>
                      </div>
                    </div>
                  ))}
                </div>

                <button
                  type="button"
                  onClick={() => addExerciseToDay(dIdx)}
                  className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-dashed border-zinc-700 px-3 text-xs font-semibold text-emerald-400 hover:border-emerald-500/50"
                >
                  <Plus className="h-4 w-4" />
                  Add Exercise to Day
                </button>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <button
              type="button"
              onClick={addDay}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-zinc-700 bg-zinc-950 px-3.5 text-xs font-semibold text-zinc-200"
            >
              <Plus className="h-4 w-4" />
              Add Day
            </button>
            <button
              type="submit"
              disabled={saving}
              className="min-h-[44px] rounded-xl bg-emerald-500 px-5 text-sm font-bold text-zinc-950 hover:bg-emerald-400 disabled:opacity-60"
            >
              {saving ? "Saving..." : editingRoutineId ? "Update Routine" : "Save Routine"}
            </button>
          </div>
        </form>
      )}

      {loading && <LoadingSpinner label="Loading routines..." />}

      {!loading && routines.length === 0 && !showForm && (
        <div className="rounded-2xl border border-dashed border-zinc-800 bg-zinc-900/40 p-8 text-center space-y-2">
          <ClipboardList className="h-8 w-8 mx-auto text-zinc-600" />
          <p className="text-sm font-semibold text-zinc-300">No routines created yet</p>
          <p className="text-xs text-zinc-500">
            Create your first split to define target sets, rep ranges, and RPEs.
          </p>
        </div>
      )}

      {!loading && routines.length > 0 && (
        <div className="space-y-4">
          {routines.map((routine) => (
            <article
              key={routine.id}
              className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 space-y-3"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <h2 className="text-lg font-bold text-zinc-100">{routine.name}</h2>
                  {routine.description && (
                    <p className="text-xs text-zinc-400">{routine.description}</p>
                  )}
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <button
                    type="button"
                    onClick={() => openEditForm(routine)}
                    aria-label={`Edit ${routine.name}`}
                    className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-zinc-950 border border-zinc-800 text-zinc-300 hover:border-zinc-700"
                  >
                    <Edit3 className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDeleteRoutine(routine.id)}
                    aria-label={`Delete ${routine.name}`}
                    className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-zinc-950 border border-zinc-800 text-zinc-400 hover:text-rose-400 hover:border-rose-500/40"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>

              <div className="space-y-2.5">
                {routine.days.map((day) => (
                  <div
                    key={day.id}
                    className="rounded-xl border border-zinc-800 bg-zinc-950/70 p-3 space-y-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-sm font-bold text-zinc-200">{day.name}</h3>
                      <button
                        type="button"
                        disabled={startingDayId === day.id}
                        onClick={() => void handleStartRoutineDay(day)}
                        className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl bg-emerald-500/15 border border-emerald-500/40 px-3 text-xs font-bold text-emerald-300 hover:bg-emerald-500/25"
                      >
                        <Play className="h-3.5 w-3.5 fill-current" />
                        <span>Start Workout</span>
                      </button>
                    </div>

                    <ul className="space-y-1.5 text-xs text-zinc-300">
                      {day.exercises.map((ex) => (
                        <li
                          key={ex.id}
                          className="flex flex-wrap items-center justify-between gap-1 border-t border-zinc-800/70 pt-1.5"
                        >
                          <span className="font-medium text-zinc-200">{ex.exercise_name}</span>
                          <span className="text-zinc-400">
                            {ex.target_sets} × {ex.target_rep_min}–{ex.target_rep_max}
                            {ex.target_rpe ? ` @ RPE ${ex.target_rpe}` : ""}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
