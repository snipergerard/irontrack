import { Edit3, Lock, Plus, Search, Timer, Trash2, X } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiClientError } from "../api/client";
import { exercisesApi } from "../api/endpoints";
import { FormCuesPanel } from "../components/FormCuesPanel";
import { ErrorAlert, LoadingSpinner } from "../components/UiPrimitives";
import {
  ALL_EQUIPMENT_TYPES,
  ALL_MUSCLE_GROUPS,
  type EquipmentType,
  type ExerciseResponse,
  type MuscleGroup,
} from "../types/api";
import { formatLabel } from "../utils/format";

export function ExercisesPage(): React.JSX.Element {
  const [exercises, setExercises] = useState<ExerciseResponse[]>([]);
  const [search, setSearch] = useState<string>("");
  const [muscleFilter, setMuscleFilter] = useState<MuscleGroup | "">("");
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [showForm, setShowForm] = useState<boolean>(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [name, setName] = useState<string>("");
  const [equipment, setEquipment] = useState<EquipmentType>("barbell");
  const [isCompound, setIsCompound] = useState<boolean>(true);
  const [primaryMuscle, setPrimaryMuscle] = useState<MuscleGroup>("chest");
  const [secondaryMuscles, setSecondaryMuscles] = useState<MuscleGroup[]>([]);
  const [restSeconds, setRestSeconds] = useState<number>(120);
  const [cuesText, setCuesText] = useState<string>("");
  const [saving, setSaving] = useState<boolean>(false);

  const loadExercises = useCallback(async (): Promise<void> => {
    setLoading(true);
    setError(null);
    try {
      const data = await exercisesApi.list({
        muscle_group: muscleFilter,
        search,
      });
      setExercises(data);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load exercises.");
    } finally {
      setLoading(false);
    }
  }, [muscleFilter, search]);

  useEffect(() => {
    const handle = window.setTimeout(() => {
      void loadExercises();
    }, 150);
    return () => window.clearTimeout(handle);
  }, [loadExercises]);

  const openCreateForm = (): void => {
    setEditingId(null);
    setName("");
    setEquipment("barbell");
    setIsCompound(true);
    setPrimaryMuscle("chest");
    setSecondaryMuscles([]);
    setRestSeconds(120);
    setCuesText("");
    setShowForm(true);
  };

  const openEditForm = (ex: ExerciseResponse): void => {
    const primary =
      ex.muscle_groups.find((m) => m.role === "primary")?.muscle_group ?? "chest";
    const secondary = ex.muscle_groups
      .filter((m) => m.role === "secondary")
      .map((m) => m.muscle_group);

    setEditingId(ex.id);
    setName(ex.name);
    setEquipment(ex.equipment);
    setIsCompound(ex.is_compound);
    setPrimaryMuscle(primary);
    setSecondaryMuscles(secondary);
    setRestSeconds(ex.default_rest_seconds);
    setCuesText(ex.form_cues.join("\n"));
    setShowForm(true);
  };

  const toggleSecondary = (muscle: MuscleGroup): void => {
    if (muscle === primaryMuscle) {
      return;
    }
    setSecondaryMuscles((prev) =>
      prev.includes(muscle) ? prev.filter((m) => m !== muscle) : [...prev, muscle]
    );
  };

  const handleSave = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    setError(null);
    const parsedCues = cuesText
      .split("\n")
      .map((line) => line.trim())
      .filter((line) => line.length > 0);

    setSaving(true);
    try {
      const payload = {
        name: name.trim(),
        equipment,
        is_compound: isCompound,
        default_increment_kg: isCompound ? 2.5 : 2.5,
        default_rest_seconds: Math.min(300, Math.max(30, restSeconds)),
        form_cues: parsedCues,
        primary_muscle: primaryMuscle,
        secondary_muscles: secondaryMuscles.filter((m) => m !== primaryMuscle),
      };

      if (editingId) {
        await exercisesApi.update(editingId, payload);
      } else {
        await exercisesApi.create(payload);
      }
      setShowForm(false);
      await loadExercises();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not save exercise.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string): Promise<void> => {
    setError(null);
    try {
      await exercisesApi.remove(id);
      await loadExercises();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not delete exercise.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">Exercise Catalog</h1>
          <p className="text-sm text-zinc-400">
            Browse 30+ seeded exercises with form cues or add your own custom lifts.
          </p>
        </div>
        <button
          type="button"
          onClick={openCreateForm}
          className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-emerald-500 px-4 text-sm font-bold text-zinc-950 hover:bg-emerald-400"
        >
          <Plus className="h-4 w-4" />
          <span>Custom Exercise</span>
        </button>
      </div>

      {/* Search & Muscle Filter */}
      <section className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        <div className="relative">
          <Search className="h-4 w-4 text-zinc-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search exercises..."
            aria-label="Search exercises"
            className="w-full h-12 rounded-xl border border-zinc-800 bg-zinc-900 pl-10 pr-3 text-sm text-zinc-100 placeholder:text-zinc-500 focus:border-emerald-400 focus:outline-none"
          />
        </div>
        <select
          aria-label="Filter by muscle group"
          value={muscleFilter}
          onChange={(e) => setMuscleFilter(e.target.value as MuscleGroup | "")}
          className="w-full h-12 rounded-xl border border-zinc-800 bg-zinc-900 px-3.5 text-sm text-zinc-100 focus:border-emerald-400 focus:outline-none"
        >
          <option value="">All Muscle Groups</option>
          {ALL_MUSCLE_GROUPS.map((muscle) => (
            <option key={muscle} value={muscle}>
              {formatLabel(muscle)}
            </option>
          ))}
        </select>
      </section>

      {error && <ErrorAlert message={error} />}

      {/* Custom Exercise Form */}
      {showForm && (
        <form
          onSubmit={(e) => void handleSave(e)}
          className="rounded-2xl border border-emerald-500/40 bg-zinc-900 p-4 sm:p-5 space-y-4"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-zinc-100">
              {editingId ? "Edit Custom Exercise" : "Create Custom Exercise"}
            </h2>
            <button
              type="button"
              onClick={() => setShowForm(false)}
              aria-label="Close exercise form"
              className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-zinc-800 text-zinc-300"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <label className="space-y-1 text-xs text-zinc-400">
              <span>Name</span>
              <input
                type="text"
                required
                minLength={2}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Weighted Chin-Up"
                className="w-full h-11 rounded-xl border border-zinc-700 bg-zinc-950 px-3 text-sm text-zinc-100"
              />
            </label>

            <label className="space-y-1 text-xs text-zinc-400">
              <span>Equipment</span>
              <select
                value={equipment}
                onChange={(e) => setEquipment(e.target.value as EquipmentType)}
                className="w-full h-11 rounded-xl border border-zinc-700 bg-zinc-950 px-3 text-sm text-zinc-100"
              >
                {ALL_EQUIPMENT_TYPES.map((item) => (
                  <option key={item} value={item}>
                    {formatLabel(item)}
                  </option>
                ))}
              </select>
            </label>

            <label className="space-y-1 text-xs text-zinc-400">
              <span>Primary Muscle (1.0x)</span>
              <select
                value={primaryMuscle}
                onChange={(e) => setPrimaryMuscle(e.target.value as MuscleGroup)}
                className="w-full h-11 rounded-xl border border-zinc-700 bg-zinc-950 px-3 text-sm text-zinc-100"
              >
                {ALL_MUSCLE_GROUPS.map((m) => (
                  <option key={m} value={m}>
                    {formatLabel(m)}
                  </option>
                ))}
              </select>
            </label>

            <label className="space-y-1 text-xs text-zinc-400">
              <span>Default Rest (30–300 seconds)</span>
              <input
                type="number"
                min={30}
                max={300}
                value={restSeconds}
                onChange={(e) => setRestSeconds(Number(e.target.value) || 90)}
                className="w-full h-11 rounded-xl border border-zinc-700 bg-zinc-950 px-3 text-sm text-zinc-100"
              />
            </label>
          </div>

          <label className="flex items-center gap-2.5 min-h-[44px] cursor-pointer">
            <input
              type="checkbox"
              checked={isCompound}
              onChange={(e) => setIsCompound(e.target.checked)}
              className="h-5 w-5 rounded accent-emerald-500"
            />
            <span className="text-sm text-zinc-200">
              Compound Exercise (eligible for stagnation/deload detection)
            </span>
          </label>

          <div className="space-y-1.5">
            <span className="text-xs text-zinc-400">Secondary Muscles (0.5x, optional)</span>
            <div className="flex flex-wrap gap-1.5">
              {ALL_MUSCLE_GROUPS.filter((m) => m !== primaryMuscle).map((muscle) => {
                const active = secondaryMuscles.includes(muscle);
                return (
                  <button
                    key={muscle}
                    type="button"
                    onClick={() => toggleSecondary(muscle)}
                    className={`min-h-[38px] px-2.5 rounded-lg text-xs font-medium border ${
                      active
                        ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/50"
                        : "bg-zinc-950 text-zinc-400 border-zinc-800"
                    }`}
                  >
                    {formatLabel(muscle)}
                  </button>
                );
              })}
            </div>
          </div>

          <label className="block space-y-1 text-xs text-zinc-400">
            <span>Form Cues (one cue per line)</span>
            <textarea
              rows={3}
              value={cuesText}
              onChange={(e) => setCuesText(e.target.value)}
              placeholder={"Brace core firmly.\nControl the eccentric for 2 seconds."}
              className="w-full rounded-xl border border-zinc-700 bg-zinc-950 p-3 text-sm text-zinc-100"
            />
          </label>

          <button
            type="submit"
            disabled={saving}
            className="w-full sm:w-auto min-h-[44px] rounded-xl bg-emerald-500 px-5 text-sm font-bold text-zinc-950 hover:bg-emerald-400 disabled:opacity-60"
          >
            {saving ? "Saving..." : editingId ? "Update Exercise" : "Save Custom Exercise"}
          </button>
        </form>
      )}

      {loading && <LoadingSpinner label="Loading exercise catalog..." />}

      {!loading && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {exercises.map((ex) => (
            <article
              key={ex.id}
              className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 space-y-3"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0 space-y-1">
                  <h2 className="text-base font-bold text-zinc-100">{ex.name}</h2>
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span className="rounded-md bg-zinc-800 px-2 py-0.5 text-zinc-300">
                      {formatLabel(ex.equipment)}
                    </span>
                    <span className="rounded-md bg-zinc-800 px-2 py-0.5 text-zinc-400">
                      {ex.is_compound ? "Compound" : "Isolation"}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-md bg-zinc-800 px-2 py-0.5 text-zinc-300">
                      <Timer className="h-3 w-3 text-emerald-400" />
                      {ex.default_rest_seconds}s
                    </span>
                  </div>
                </div>

                {ex.is_global ? (
                  <span
                    title="Global catalog exercises are read-only"
                    className="shrink-0 inline-flex items-center gap-1 rounded-full border border-zinc-700 bg-zinc-950 px-2.5 py-1 text-[11px] font-medium text-zinc-400"
                  >
                    <Lock className="h-3 w-3" />
                    Global
                  </span>
                ) : (
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      onClick={() => openEditForm(ex)}
                      aria-label={`Edit ${ex.name}`}
                      className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-zinc-800 bg-zinc-950 text-zinc-300 hover:border-zinc-700"
                    >
                      <Edit3 className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDelete(ex.id)}
                      aria-label={`Delete ${ex.name}`}
                      className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-zinc-800 bg-zinc-950 text-zinc-400 hover:text-rose-400"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                )}
              </div>

              <div className="flex flex-wrap gap-1.5">
                {ex.muscle_groups.map((m) => (
                  <span
                    key={`${ex.id}-${m.muscle_group}`}
                    className={`rounded-lg px-2 py-0.5 text-[11px] font-medium border ${
                      m.role === "primary"
                        ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                        : "bg-zinc-950 text-zinc-400 border-zinc-800"
                    }`}
                  >
                    {formatLabel(m.muscle_group)} ({m.role === "primary" ? "1.0x" : "0.5x"})
                  </span>
                ))}
              </div>

              <FormCuesPanel cues={ex.form_cues} />
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
