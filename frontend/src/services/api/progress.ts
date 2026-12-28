import { apiClient } from './client';

export interface DailyMetricPoint {
  date: string;
  score: number;
  focus_minutes: number;
  distraction_minutes: number;
  tasks_completed: number;
}

export interface ProductivityTrendResponse {
  average_score: number;
  total_completed_tasks: number;
  total_focus_hours: number;
  range_days: number;
  history: DailyMetricPoint[];
  estimation_accuracy_percentage: number;
  peak_focus_time: string;
}

export const progressApi = {
  getProductivityTrends: (days: number = 30) =>
    apiClient<ProductivityTrendResponse>(`/progress/productivity?days=${days}`),
};
