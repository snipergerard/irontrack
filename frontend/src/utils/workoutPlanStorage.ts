import type { PlannedWorkoutExercise } from "../types/api";

const STORAGE_PREFIX = "irontrack_workout_plan_";

export function savePlannedExercises(
  sessionId: string,
  exercises: PlannedWorkoutExercise[]
): void {
  try {
    window.sessionStorage.setItem(
      `${STORAGE_PREFIX}${sessionId}`,
      JSON.stringify(exercises)
    );
  } catch {
    // Ignore storage quota errors
  }
}

export function loadPlannedExercises(sessionId: string): PlannedWorkoutExercise[] {
  try {
    const raw = window.sessionStorage.getItem(`${STORAGE_PREFIX}${sessionId}`);
    if (!raw) {
      return [];
    }
    const parsed = JSON.parse(raw) as PlannedWorkoutExercise[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}
