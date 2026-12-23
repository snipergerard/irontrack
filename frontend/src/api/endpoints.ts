import type {
  AnalyticsRecommendationsResponse,
  AuthResponse,
  BodyweightLogResponse,
  BodyweightTrendResponse,
  BodyweightUpsertRequest,
  E1RMHistoryResponse,
  ExerciseCreateRequest,
  ExerciseProgressionResponse,
  ExerciseResponse,
  ExerciseUpdateRequest,
  LoginRequest,
  MuscleGroup,
  PaginatedWorkoutListResponse,
  RegisterRequest,
  RoutineCreateRequest,
  RoutineResponse,
  RoutineUpdateRequest,
  SessionRecommendationResponse,
  UserResponse,
  WeeklyVolumeResponse,
  WorkoutCompleteRequest,
  WorkoutSessionResponse,
  WorkoutSetCreateRequest,
  WorkoutSetResponse,
  WorkoutSetUpdateRequest,
  WorkoutStartRequest,
} from "../types/api";
import { apiClient } from "./client";

export const authApi = {
  register(payload: RegisterRequest): Promise<AuthResponse> {
    return apiClient.request<AuthResponse>("/api/v1/auth/register", {
      method: "POST",
      body: payload,
      auth: false,
    });
  },
  login(payload: LoginRequest): Promise<AuthResponse> {
    return apiClient.request<AuthResponse>("/api/v1/auth/login", {
      method: "POST",
      body: payload,
      auth: false,
    });
  },
  logout(refreshToken: string): Promise<void> {
    return apiClient.request<void>("/api/v1/auth/logout", {
      method: "POST",
      body: { refresh_token: refreshToken },
      auth: false,
    });
  },
  me(): Promise<UserResponse> {
    return apiClient.request<UserResponse>("/api/v1/auth/me");
  },
};

export const exercisesApi = {
  list(params?: {
    muscle_group?: MuscleGroup | "";
    search?: string;
  }): Promise<ExerciseResponse[]> {
    return apiClient.request<ExerciseResponse[]>("/api/v1/exercises", {
      query: {
        muscle_group: params?.muscle_group || undefined,
        search: params?.search?.trim() || undefined,
      },
    });
  },
  create(payload: ExerciseCreateRequest): Promise<ExerciseResponse> {
    return apiClient.request<ExerciseResponse>("/api/v1/exercises", {
      method: "POST",
      body: payload,
    });
  },
  update(id: string, payload: ExerciseUpdateRequest): Promise<ExerciseResponse> {
    return apiClient.request<ExerciseResponse>(`/api/v1/exercises/${id}`, {
      method: "PATCH",
      body: payload,
    });
  },
  remove(id: string): Promise<void> {
    return apiClient.request<void>(`/api/v1/exercises/${id}`, {
      method: "DELETE",
    });
  },
};

export const routinesApi = {
  list(): Promise<RoutineResponse[]> {
    return apiClient.request<RoutineResponse[]>("/api/v1/routines");
  },
  create(payload: RoutineCreateRequest): Promise<RoutineResponse> {
    return apiClient.request<RoutineResponse>("/api/v1/routines", {
      method: "POST",
      body: payload,
    });
  },
  update(id: string, payload: RoutineUpdateRequest): Promise<RoutineResponse> {
    return apiClient.request<RoutineResponse>(`/api/v1/routines/${id}`, {
      method: "PUT",
      body: payload,
    });
  },
  remove(id: string): Promise<void> {
    return apiClient.request<void>(`/api/v1/routines/${id}`, {
      method: "DELETE",
    });
  },
};

export const workoutsApi = {
  list(limit = 10, offset = 0): Promise<PaginatedWorkoutListResponse> {
    return apiClient.request<PaginatedWorkoutListResponse>("/api/v1/workouts", {
      query: { limit, offset },
    });
  },
  get(sessionId: string): Promise<WorkoutSessionResponse> {
    return apiClient.request<WorkoutSessionResponse>(`/api/v1/workouts/${sessionId}`);
  },
  start(payload: WorkoutStartRequest): Promise<WorkoutSessionResponse> {
    return apiClient.request<WorkoutSessionResponse>("/api/v1/workouts", {
      method: "POST",
      body: payload,
    });
  },
  complete(
    sessionId: string,
    payload: WorkoutCompleteRequest = {}
  ): Promise<WorkoutSessionResponse> {
    return apiClient.request<WorkoutSessionResponse>(
      `/api/v1/workouts/${sessionId}/complete`,
      {
        method: "POST",
        body: payload,
      }
    );
  },
  remove(sessionId: string): Promise<void> {
    return apiClient.request<void>(`/api/v1/workouts/${sessionId}`, {
      method: "DELETE",
    });
  },
  addSet(
    sessionId: string,
    payload: WorkoutSetCreateRequest
  ): Promise<WorkoutSetResponse> {
    return apiClient.request<WorkoutSetResponse>(`/api/v1/workouts/${sessionId}/sets`, {
      method: "POST",
      body: payload,
    });
  },
  updateSet(
    sessionId: string,
    setId: string,
    payload: WorkoutSetUpdateRequest
  ): Promise<WorkoutSetResponse> {
    return apiClient.request<WorkoutSetResponse>(
      `/api/v1/workouts/${sessionId}/sets/${setId}`,
      {
        method: "PATCH",
        body: payload,
      }
    );
  },
  deleteSet(sessionId: string, setId: string): Promise<void> {
    return apiClient.request<void>(`/api/v1/workouts/${sessionId}/sets/${setId}`, {
      method: "DELETE",
    });
  },
};

export const bodyweightApi = {
  list(): Promise<BodyweightLogResponse[]> {
    return apiClient.request<BodyweightLogResponse[]>("/api/v1/bodyweight");
  },
  upsert(payload: BodyweightUpsertRequest): Promise<BodyweightLogResponse> {
    return apiClient.request<BodyweightLogResponse>("/api/v1/bodyweight", {
      method: "POST",
      body: payload,
    });
  },
  remove(logId: string): Promise<void> {
    return apiClient.request<void>(`/api/v1/bodyweight/${logId}`, {
      method: "DELETE",
    });
  },
};

export const analyticsApi = {
  e1rm(exerciseId: string): Promise<E1RMHistoryResponse> {
    return apiClient.request<E1RMHistoryResponse>(`/api/v1/analytics/e1rm/${exerciseId}`);
  },
  volume(includeSecondary: boolean, weeks = 8): Promise<WeeklyVolumeResponse> {
    return apiClient.request<WeeklyVolumeResponse>("/api/v1/analytics/volume", {
      query: { include_secondary: includeSecondary, weeks },
    });
  },
  bodyweight(days = 90): Promise<BodyweightTrendResponse> {
    return apiClient.request<BodyweightTrendResponse>("/api/v1/analytics/bodyweight", {
      query: { days },
    });
  },
  progression(exerciseId: string): Promise<ExerciseProgressionResponse> {
    return apiClient.request<ExerciseProgressionResponse>(
      `/api/v1/analytics/progression/${exerciseId}`
    );
  },
  recommendations(): Promise<AnalyticsRecommendationsResponse> {
    return apiClient.request<AnalyticsRecommendationsResponse>(
      "/api/v1/analytics/recommendations"
    );
  },
};

export const recommendationsApi = {
  session(params: {
    available_minutes: number;
    weekly_set_target?: number;
    include_secondary: boolean;
    focus_muscles?: MuscleGroup[];
  }): Promise<SessionRecommendationResponse> {
    return apiClient.request<SessionRecommendationResponse>(
      "/api/v1/recommendations/session",
      {
        query: {
          available_minutes: params.available_minutes,
          weekly_set_target: params.weekly_set_target ?? 12,
          include_secondary: params.include_secondary,
          focus_muscles:
            params.focus_muscles && params.focus_muscles.length > 0
              ? params.focus_muscles
              : undefined,
        },
      }
    );
  },
};
