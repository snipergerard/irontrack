import { AlertTriangle, Scale, TrendingUp } from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ApiClientError } from "../api/client";
import { analyticsApi, bodyweightApi, exercisesApi } from "../api/endpoints";
import { ErrorAlert, LoadingSpinner } from "../components/UiPrimitives";
import type {
  AnalyticsRecommendationsResponse,
  BodyweightTrendResponse,
  E1RMHistoryResponse,
  ExerciseResponse,
  WeeklyVolumeResponse,
} from "../types/api";
import {
  formatLabel,
  formatShortDate,
  getTodayIsoDate,
  progressionActionLabel,
  progressionBadgeClass,
} from "../utils/format";

export function AnalyticsPage(): React.JSX.Element {
  const [exercises, setExercises] = useState<ExerciseResponse[]>([]);
  const [selectedExerciseId, setSelectedExerciseId] = useState<string>("");
  const [includeSecondary, setIncludeSecondary] = useState<boolean>(true);
  const [selectedWeekIndex, setSelectedWeekIndex] = useState<number>(0);

  const [e1rmData, setE1rmData] = useState<E1RMHistoryResponse | null>(null);
  const [volumeData, setVolumeData] = useState<WeeklyVolumeResponse | null>(null);
  const [bwTrend, setBwTrend] = useState<BodyweightTrendResponse | null>(null);
  const [recommendations, setRecommendations] =
    useState<AnalyticsRecommendationsResponse | null>(null);

  const [bwDate, setBwDate] = useState<string>(getTodayIsoDate());
  const [bwWeight, setBwWeight] = useState<string>("");
  const [savingBw, setSavingBw] = useState<boolean>(false);

  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadCoreAnalytics = useCallback(async (): Promise<void> => {
    setLoading(true);
    setError(null);
    try {
      const [exerciseList, bwData, recsData] = await Promise.all([
        exercisesApi.list(),
        analyticsApi.bodyweight(90),
        analyticsApi.recommendations(),
      ]);
      setExercises(exerciseList);
      setBwTrend(bwData);
      setRecommendations(recsData);

      if (bwData.latest_weight_kg && !bwWeight) {
        setBwWeight(bwData.latest_weight_kg);
      }

      if (!selectedExerciseId) {
        const firstTracked = recsData.progressions.find((p) => p.sessions_analyzed > 0);
        const defaultId = firstTracked?.exercise_id ?? exerciseList[0]?.id ?? "";
        setSelectedExerciseId(defaultId);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load analytics.");
    } finally {
      setLoading(false);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    void loadCoreAnalytics();
  }, [loadCoreAnalytics]);

  useEffect(() => {
    let active = true;
    async function loadVolume(): Promise<void> {
      try {
        const vol = await analyticsApi.volume(includeSecondary, 8);
        if (active) {
          setVolumeData(vol);
          setSelectedWeekIndex(Math.max(0, vol.weeks.length - 1));
        }
      } catch (err) {
        if (active) {
          setError(err instanceof ApiClientError ? err.message : "Failed to load volume.");
        }
      }
    }
    void loadVolume();
    return () => {
      active = false;
    };
  }, [includeSecondary]);

  useEffect(() => {
    if (!selectedExerciseId) {
      return;
    }
    let active = true;
    async function loadE1RM(): Promise<void> {
      try {
        const res = await analyticsApi.e1rm(selectedExerciseId);
        if (active) {
          setE1rmData(res);
        }
      } catch {
        // Ignore transient selection changes
      }
    }
    void loadE1RM();
    return () => {
      active = false;
    };
  }, [selectedExerciseId]);

  const handleLogBodyweight = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    const numericWeight = Number(bwWeight);
    if (!bwDate || Number.isNaN(numericWeight) || numericWeight < 20 || numericWeight > 400) {
      setError("Enter a valid bodyweight between 20 and 400 kg.");
      return;
    }

    setSavingBw(true);
    setError(null);
    try {
      await bodyweightApi.upsert({
        logged_date: bwDate,
        weight_kg: Number(numericWeight.toFixed(2)),
      });
      const refreshed = await analyticsApi.bodyweight(90);
      setBwTrend(refreshed);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not save bodyweight.");
    } finally {
      setSavingBw(false);
    }
  };

  const e1rmChartRows = useMemo(
    () =>
      (e1rmData?.points ?? []).map((p) => ({
        date: formatShortDate(p.session_date),
        e1rm: Number(p.best_e1rm_kg),
        topSet: `${p.top_weight_kg} kg × ${p.top_reps}`,
      })),
    [e1rmData]
  );

  const selectedWeek = volumeData?.weeks[selectedWeekIndex] ?? null;

  const volumeChartRows = useMemo(() => {
    if (!selectedWeek) {
      return [];
    }
    return Object.entries(selectedWeek.muscle_sets)
      .map(([muscle, sets]) => ({
        muscle: formatLabel(muscle),
        sets: Number(sets),
      }))
      .sort((a, b) => b.sets - a.sets);
  }, [selectedWeek]);

  const bwChartRows = useMemo(
    () =>
      (bwTrend?.points ?? []).map((p) => ({
        date: formatShortDate(p.logged_date),
        daily: Number(p.weight_kg),
        rolling7d: Number(p.rolling_avg_7d),
      })),
    [bwTrend]
  );

  if (loading) {
    return <LoadingSpinner label="Computing strength and bodyweight analytics..." />;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">Analytics</h1>
        <p className="text-sm text-zinc-400">
          Estimated 1RM evolution, effective weekly volume, 7-day bodyweight trend, and deload
          alerts.
        </p>
      </div>

      {error && <ErrorAlert message={error} />}

      {/* 1. Stagnation / Deload Alerts */}
      {recommendations && recommendations.stagnation_alerts.length > 0 && (
        <section className="space-y-2.5">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-amber-400 flex items-center gap-1.5">
            <AlertTriangle className="h-4 w-4" />
            Stagnation & Deload Alerts
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {recommendations.stagnation_alerts.map((alert) => (
              <div
                key={alert.exercise_id}
                className="rounded-2xl border border-amber-500/40 bg-amber-500/10 p-4 space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="font-bold text-amber-200">{alert.exercise_name}</p>
                  <span className="rounded-full bg-amber-500/20 px-2.5 py-0.5 text-[11px] font-semibold text-amber-300">
                    {alert.consecutive_stagnant_weeks}w Plateau
                  </span>
                </div>
                <p className="text-xs text-amber-100/90 leading-relaxed">
                  {alert.deload_suggestion}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 2. Estimated 1RM Evolution Chart */}
      <section className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <TrendingUp className="h-5 w-5 text-emerald-400" />
            <h2 className="text-base font-bold text-zinc-100">Estimated 1RM Evolution</h2>
          </div>
          <select
            aria-label="Select exercise for e1RM chart"
            value={selectedExerciseId}
            onChange={(e) => setSelectedExerciseId(e.target.value)}
            className="h-11 w-full sm:w-64 rounded-xl border border-zinc-700 bg-zinc-950 px-3 text-sm text-zinc-100 focus:border-emerald-400 focus:outline-none"
          >
            {exercises.map((ex) => (
              <option key={ex.id} value={ex.id}>
                {ex.name}
              </option>
            ))}
          </select>
        </div>

        {e1rmChartRows.length === 0 ? (
          <p className="py-10 text-center text-xs text-zinc-500">
            Complete a workout with working sets for this exercise to chart e1RM progression.
          </p>
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={e1rmChartRows} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                <XAxis dataKey="date" stroke="#a1a1aa" fontSize={12} />
                <YAxis stroke="#a1a1aa" fontSize={12} domain={["auto", "auto"]} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#09090b",
                    borderColor: "#27272a",
                    borderRadius: "12px",
                    color: "#f4f4f5",
                    fontSize: "12px",
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="e1rm"
                  name="Best e1RM (kg)"
                  stroke="#34d399"
                  strokeWidth={2.5}
                  dot={{ r: 4, fill: "#34d399" }}
                  activeDot={{ r: 6 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      {/* 3. Weekly Effective Volume per Muscle Group */}
      <section className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-zinc-100">
              Weekly Effective Volume by Muscle
            </h2>
            {selectedWeek && (
              <p className="text-xs text-zinc-400">
                Week of {selectedWeek.week_start} · {selectedWeek.total_effective_sets} total
                effective sets
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 min-h-[44px] cursor-pointer text-xs text-zinc-200">
              <input
                type="checkbox"
                checked={includeSecondary}
                onChange={(e) => setIncludeSecondary(e.target.checked)}
                className="h-5 w-5 rounded accent-emerald-500"
              />
              <span>Include Secondary Muscles</span>
            </label>

            {volumeData && volumeData.weeks.length > 1 && (
              <select
                aria-label="Select week"
                value={selectedWeekIndex}
                onChange={(e) => setSelectedWeekIndex(Number(e.target.value))}
                className="h-11 rounded-xl border border-zinc-700 bg-zinc-950 px-3 text-xs text-zinc-100"
              >
                {volumeData.weeks.map((week, idx) => (
                  <option key={week.week_start} value={idx}>
                    Week {week.week_start}
                  </option>
                ))}
              </select>
            )}
          </div>
        </div>

        {volumeChartRows.length === 0 ? (
          <p className="py-10 text-center text-xs text-zinc-500">
            Log and finish workouts to track effective weekly sets per muscle group.
          </p>
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={volumeChartRows}
                margin={{ top: 8, right: 12, left: -16, bottom: 20 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                <XAxis
                  dataKey="muscle"
                  stroke="#a1a1aa"
                  fontSize={11}
                  angle={-25}
                  textAnchor="end"
                  interval={0}
                />
                <YAxis stroke="#a1a1aa" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#09090b",
                    borderColor: "#27272a",
                    borderRadius: "12px",
                    color: "#f4f4f5",
                    fontSize: "12px",
                  }}
                />
                <Bar
                  dataKey="sets"
                  name="Effective Sets"
                  fill="#34d399"
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      {/* 4. Bodyweight Trend (Daily vs 7-Day Rolling Avg) + Quick Logger */}
      <section className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Scale className="h-5 w-5 text-emerald-400" />
            <h2 className="text-base font-bold text-zinc-100">
              Bodyweight Trend (7-Day Calendar Rolling Avg)
            </h2>
          </div>

          {bwTrend && bwTrend.latest_weight_kg && (
            <div className="flex flex-wrap gap-2 text-xs">
              <span className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1 text-zinc-300">
                Latest: <strong>{bwTrend.latest_weight_kg} kg</strong>
              </span>
              <span className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-emerald-300">
                7d Avg: <strong>{bwTrend.latest_rolling_avg_7d} kg</strong>
              </span>
              {bwTrend.net_weekly_change_kg !== null && (
                <span className="rounded-lg border border-zinc-700 bg-zinc-950 px-2.5 py-1 text-zinc-200">
                  Weekly Delta:{" "}
                  <strong>
                    {Number(bwTrend.net_weekly_change_kg) > 0 ? "+" : ""}
                    {bwTrend.net_weekly_change_kg} kg
                  </strong>
                </span>
              )}
            </div>
          )}
        </div>

        {/* Inline Quick Bodyweight Upsert Form */}
        <form
          onSubmit={(e) => void handleLogBodyweight(e)}
          className="grid grid-cols-1 sm:grid-cols-[1fr_1fr_auto] gap-2.5 rounded-xl border border-zinc-800 bg-zinc-950/70 p-3"
        >
          <input
            type="date"
            aria-label="Weigh-in date"
            required
            value={bwDate}
            onChange={(e) => setBwDate(e.target.value)}
            className="h-11 rounded-xl border border-zinc-700 bg-zinc-900 px-3 text-sm text-zinc-100"
          />
          <input
            type="number"
            step="0.1"
            min="20"
            max="400"
            required
            aria-label="Bodyweight in kg"
            placeholder="Bodyweight (kg), e.g. 78.4"
            value={bwWeight}
            onChange={(e) => setBwWeight(e.target.value)}
            className="h-11 rounded-xl border border-zinc-700 bg-zinc-900 px-3 text-sm text-zinc-100 placeholder:text-zinc-500"
          />
          <button
            type="submit"
            disabled={savingBw}
            className="h-11 rounded-xl bg-emerald-500 px-4 text-sm font-bold text-zinc-950 hover:bg-emerald-400 disabled:opacity-60"
          >
            {savingBw ? "Saving..." : "Log Weight"}
          </button>
        </form>

        {bwChartRows.length === 0 ? (
          <p className="py-8 text-center text-xs text-zinc-500">
            Record your bodyweight above to visualize daily fluctuations vs. your 7-day average.
          </p>
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart
                data={bwChartRows}
                margin={{ top: 8, right: 12, left: -12, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                <XAxis dataKey="date" stroke="#a1a1aa" fontSize={12} />
                <YAxis stroke="#a1a1aa" fontSize={12} domain={["auto", "auto"]} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#09090b",
                    borderColor: "#27272a",
                    borderRadius: "12px",
                    color: "#f4f4f5",
                    fontSize: "12px",
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="daily"
                  name="Daily Weight (kg)"
                  stroke="#38bdf8"
                  strokeOpacity={0.5}
                  strokeDasharray="4 4"
                  dot={{ r: 3.5, fill: "#38bdf8" }}
                />
                <Line
                  type="monotone"
                  dataKey="rolling7d"
                  name="7-Day Rolling Avg (kg)"
                  stroke="#34d399"
                  strokeWidth={2.5}
                  dot={{ r: 4, fill: "#34d399" }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      {/* 5. Active Progression Targets */}
      {recommendations && (
        <section className="space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
            Next-Session Progression Targets ({recommendations.progressions.length})
          </h2>
          {recommendations.progressions.length === 0 ? (
            <p className="rounded-2xl border border-zinc-800 bg-zinc-900/50 p-5 text-xs text-zinc-500">
              Complete workouts or create an active routine to see exercise-by-exercise load
              recommendations.
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {recommendations.progressions.map((item) => (
                <article
                  key={item.exercise_id}
                  className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 space-y-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <h3 className="text-sm font-bold text-zinc-100 truncate">
                        {item.exercise_name}
                      </h3>
                      <p className="text-xs text-zinc-400">
                        Target: {item.target_rep_min}–{item.target_rep_max} reps ·{" "}
                        {item.sessions_analyzed} sessions analyzed
                      </p>
                    </div>
                    <span
                      className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${progressionBadgeClass(
                        item.action
                      )}`}
                    >
                      {progressionActionLabel(item.action)}
                    </span>
                  </div>

                  {item.recommended_weight_kg !== null && (
                    <p className="text-sm font-semibold text-emerald-400">
                      Next: {item.recommended_weight_kg} kg
                      {item.recommended_rep_target !== null
                        ? ` × ${item.recommended_rep_target} reps`
                        : ""}
                    </p>
                  )}
                  <p className="text-xs text-zinc-400 leading-relaxed">{item.message}</p>
                </article>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
