import {
  Activity,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Play,
  Plus,
  Trash2,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiClientError } from "../api/client";
import { routinesApi, workoutsApi } from "../api/endpoints";
import { ErrorAlert, LoadingSpinner } from "../components/UiPrimitives";
import type {
  PaginatedWorkoutListResponse,
  PlannedWorkoutExercise,
  RoutineDayResponse,
  RoutineResponse,
} from "../types/api";
import { formatDateTime } from "../utils/format";
import { savePlannedExercises } from "../utils/workoutPlanStorage";

const PAGE_SIZE = 10;

export function WorkoutsPage(): React.JSX.Element {
  const navigate = useNavigate();
  const [history, setHistory] = useState<PaginatedWorkoutListResponse | null>(null);
  const [routines, setRoutines] = useState<RoutineResponse[]>([]);
  const [offset, setOffset] = useState<number>(0);
  const [loading, setLoading] = useState<boolean>(true);
  const [starting, setStarting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async (): Promise<void> => {
    setLoading(true);
    setError(null);
    try {
      const [workoutsData, routinesData] = await Promise.all([
        workoutsApi.list(PAGE_SIZE, offset),
        routinesApi.list(),
      ]);
      setHistory(workoutsData);
      setRoutines(routinesData);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(err.message);
      } else {
        setError("Failed to load workouts history.");
      }
    } finally {
      setLoading(false);
    }
  }, [offset]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const startFreestyle = async (): Promise<void> => {
    setStarting(true);
    setError(null);
    try {
      const session = await workoutsApi.start({ title: "Freestyle Workout" });
      navigate(`/workouts/${session.id}`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not start workout.");
    } finally {
      setStarting(false);
    }
  };

  const startFromRoutineDay = async (day: RoutineDayResponse): Promise<void> => {
    setStarting(true);
    setError(null);
    try {
      const session = await workoutsApi.start({
        routine_day_id: day.id,
        title: day.name,
      });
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
        form_cues: [],
      }));
      savePlannedExercises(session.id, planned);
      navigate(`/workouts/${session.id}`, { state: { plannedExercises: planned } });
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not start routine workout.");
    } finally {
      setStarting(false);
    }
  };

  const handleDeleteSession = async (sessionId: string): Promise<void> => {
    try {
      await workoutsApi.remove(sessionId);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not delete workout.");
    }
  };

  const total = history?.total ?? 0;
  const hasPrev = offset > 0;
  const hasNext = offset + PAGE_SIZE < total;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">Workouts</h1>
          <p className="text-sm text-zinc-400">
            Start a new gym session or review your completed logs.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void startFreestyle()}
          disabled={starting}
          className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-emerald-500 px-4 text-sm font-bold text-zinc-950 hover:bg-emerald-400 disabled:opacity-60"
        >
          <Plus className="h-4 w-4" />
          <span>Start Freestyle</span>
        </button>
      </div>

      {error && <ErrorAlert message={error} />}

      {/* Quick Start from Active Routines */}
      {routines.length > 0 && (
        <section className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
            Quick Start From Routine
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {routines
              .filter((r) => r.is_active)
              .flatMap((routine) =>
                routine.days.map((day) => (
                  <button
                    key={day.id}
                    type="button"
                    disabled={starting}
                    onClick={() => void startFromRoutineDay(day)}
                    className="flex min-h-[52px] items-center justify-between gap-3 rounded-xl border border-zinc-800 bg-zinc-950 px-3.5 py-2.5 text-left hover:border-emerald-500/40 transition"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-zinc-100 truncate">
                        {day.name}
                      </p>
                      <p className="text-xs text-zinc-400 truncate">
                        {routine.name} · {day.exercises.length} exercises
                      </p>
                    </div>
                    <Play className="h-4 w-4 shrink-0 text-emerald-400" />
                  </button>
                ))
              )}
          </div>
        </section>
      )}

      {loading && <LoadingSpinner label="Loading workout history..." />}

      {!loading && history && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Session History ({total})
            </h2>
          </div>

          {history.items.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-zinc-800 bg-zinc-900/40 p-8 text-center space-y-2">
              <Activity className="h-8 w-8 mx-auto text-zinc-600" />
              <p className="text-sm font-semibold text-zinc-300">No workouts logged yet</p>
              <p className="text-xs text-zinc-500">
                Start from Today&apos;s recommendation or kick off a freestyle session above.
              </p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {history.items.map((session) => {
                const isDone = session.completed_at !== null;
                const workingSets = session.sets.filter((s) => s.set_type !== "warmup").length;
                return (
                  <div
                    key={session.id}
                    className="flex items-center justify-between gap-3 rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4"
                  >
                    <Link
                      to={`/workouts/${session.id}`}
                      className="flex-1 min-w-0 space-y-1"
                    >
                      <div className="flex items-center gap-2">
                        <p className="text-base font-bold text-zinc-100 truncate">
                          {session.title}
                        </p>
                        {isDone ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">
                            <CheckCircle2 className="h-3 w-3" />
                            Done
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2 py-0.5 text-[11px] font-semibold text-amber-300">
                            <Clock className="h-3 w-3" />
                            Active
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-zinc-400">
                        {formatDateTime(session.started_at)} · {workingSets} effective sets (
                        {session.sets.length} total)
                      </p>
                    </Link>

                    <div className="flex items-center gap-1.5 shrink-0">
                      <Link
                        to={`/workouts/${session.id}`}
                        className="inline-flex min-h-[44px] items-center rounded-xl border border-zinc-700 bg-zinc-950 px-3 text-xs font-semibold text-zinc-200 hover:border-emerald-500/50"
                      >
                        {isDone ? "View" : "Resume"}
                      </Link>
                      <button
                        type="button"
                        onClick={() => void handleDeleteSession(session.id)}
                        aria-label={`Delete ${session.title}`}
                        className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-zinc-800 bg-zinc-950 text-zinc-400 hover:text-rose-400 hover:border-rose-500/40"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {total > PAGE_SIZE && (
            <div className="flex items-center justify-between pt-2">
              <button
                type="button"
                disabled={!hasPrev}
                onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
                className="inline-flex min-h-[44px] items-center gap-1 rounded-xl border border-zinc-800 bg-zinc-900 px-3.5 text-sm font-medium text-zinc-200 disabled:opacity-40"
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </button>
              <span className="text-xs text-zinc-400">
                Showing {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} of {total}
              </span>
              <button
                type="button"
                disabled={!hasNext}
                onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
                className="inline-flex min-h-[44px] items-center gap-1 rounded-xl border border-zinc-800 bg-zinc-900 px-3.5 text-sm font-medium text-zinc-200 disabled:opacity-40"
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
