import { DailyLog, MealEntry, FoodTemplate, JournalEntry, TimeseriesResponse, UserGoal } from './types';

export type MacroEstimate =
  | { type: 'complete'; calories: number; protein_grams: number }
  | { type: 'handoff'; reason: string };

let authToken: string | null = null;

export function setAuthToken(token: string | null) {
  authToken = token;
}

function authHeaders(): Record<string, string> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (authToken) headers['Authorization'] = `Bearer ${authToken}`;
  return headers;
}

function baseHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  if (authToken) headers['Authorization'] = `Bearer ${authToken}`;
  return headers;
}

export const api = {
  async getJournalEntries(startDate?: string, endDate?: string, limit?: number): Promise<JournalEntry[]> {
    const params = new URLSearchParams();
    if (startDate) params.set('start_date', startDate);
    if (endDate) params.set('end_date', endDate);
    if (limit) params.set('limit', String(limit));
    const qs = params.toString() ? `?${params.toString()}` : '';

    const res = await fetch(`/api/journal${qs}`, { headers: baseHeaders() });
    if (!res.ok) throw new Error('Failed to fetch journal entries');
    return res.json();
  },

  async getDailyLog(date: string): Promise<DailyLog> {
    const res = await fetch(`/api/logs/${date}`, { headers: baseHeaders() });
    if (!res.ok) throw new Error(`Failed to fetch daily log for ${date}`);
    return res.json();
  },

  async updateEnergyJournal(date: string, energyJournal: string): Promise<DailyLog> {
    const res = await fetch(`/api/logs/${date}/energy-journal`, {
      method: 'PUT',
      headers: authHeaders(),
      body: JSON.stringify({ energy_journal: energyJournal }),
    });
    if (!res.ok) throw new Error('Failed to save energy journal');
    return res.json();
  },

  async addMealEntry(
    date: string,
    entry: { name: string; calories: number; protein: number; grams?: number | null; template_id?: string | null },
    saveAsTemplate: boolean = false
  ): Promise<DailyLog> {
    const res = await fetch(`/api/logs/${date}/entries?save_as_template=${saveAsTemplate}`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify(entry),
    });
    if (!res.ok) throw new Error('Failed to add meal entry');
    return res.json();
  },

  async estimateMacros(query: string): Promise<MacroEstimate> {
    const res = await fetch('/api/macros/estimate', {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ query }),
    });
    if (!res.ok) throw new Error(`Macro estimate failed: ${res.status}`);
    return res.json();
  },

  async updateMealEntry(
    id: string,
    update: { name?: string; calories?: number; protein?: number }
  ): Promise<MealEntry> {
    const res = await fetch(`/api/entries/${id}`, {
      method: 'PUT',
      headers: authHeaders(),
      body: JSON.stringify(update),
    });
    if (!res.ok) throw new Error('Failed to update meal entry');
    return res.json();
  },

  async deleteMealEntry(id: string): Promise<{ message: string; id: string }> {
    const res = await fetch(`/api/entries/${id}`, { method: 'DELETE', headers: baseHeaders() });
    if (!res.ok) throw new Error('Failed to delete meal entry');
    return res.json();
  },

  async getTimeseries(startDate?: string, endDate?: string): Promise<TimeseriesResponse> {
    const params = new URLSearchParams();
    if (startDate) params.set('start_date', startDate);
    if (endDate) params.set('end_date', endDate);
    const qs = params.toString() ? `?${params.toString()}` : '';
    const res = await fetch(`/api/analytics/timeseries${qs}`, { headers: baseHeaders() });
    if (!res.ok) throw new Error('Failed to fetch timeseries analytics');
    return res.json();
  },

  async getTemplates(): Promise<FoodTemplate[]> {
    const res = await fetch('/api/templates', { headers: baseHeaders() });
    if (!res.ok) throw new Error('Failed to fetch food templates');
    return res.json();
  },

  async createTemplate(template: {
    name: string;
    default_calories: number;
    default_protein: number;
    default_grams?: number;
    category?: string;
  }): Promise<FoodTemplate> {
    const res = await fetch('/api/templates', {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify(template),
    });
    if (!res.ok) throw new Error('Failed to create food template');
    return res.json();
  },

  async updateTemplate(
    id: string,
    template: {
      name: string;
      default_calories: number;
      default_protein: number;
      default_grams?: number | null;
      category?: string;
    }
  ): Promise<FoodTemplate> {
    const res = await fetch(`/api/templates/${id}`, {
      method: 'PUT',
      headers: authHeaders(),
      body: JSON.stringify(template),
    });
    if (!res.ok) throw new Error('Failed to update food template');
    return res.json();
  },

  async deleteTemplate(id: string): Promise<void> {
    const res = await fetch(`/api/templates/${id}`, { method: 'DELETE', headers: baseHeaders() });
    if (!res.ok) throw new Error('Failed to delete template');
  },

  async getUserGoals(userId: string): Promise<UserGoal[]> {
    const res = await fetch(`/api/users/${userId}/goals`, { headers: baseHeaders() });
    if (!res.ok) throw new Error('Failed to fetch user goals');
    return res.json();
  },

  async createUserGoal(
    userId: string,
    goal: {
      calorie_goal: number;
      protein_goal: number;
      start_date: string;
      end_date?: string | null;
      notes?: string | null;
    }
  ): Promise<UserGoal> {
    const res = await fetch(`/api/users/${userId}/goals`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify(goal),
    });
    if (!res.ok) throw new Error('Failed to create user goal');
    return res.json();
  },

  async deleteUserGoal(goalId: string): Promise<void> {
    const res = await fetch(`/api/goals/${goalId}`, { method: 'DELETE', headers: baseHeaders() });
    if (!res.ok) throw new Error('Failed to delete goal');
  },

  async updateUsername(username: string): Promise<void> {
    const res = await fetch('/api/me', {
      method: 'PUT',
      headers: authHeaders(),
      body: JSON.stringify({ username }),
    });
    if (!res.ok) throw new Error('Failed to update username');
  },
};
