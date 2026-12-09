import { createInitialSave } from './packEngine';
import type { GameSaveState } from '../types/game';

export const SAVE_STORAGE_KEY = 'fcb_2526_box_break_v1';

export function loadSaveState(): GameSaveState {
  try {
    const raw = window.localStorage.getItem(SAVE_STORAGE_KEY);
    if (!raw) {
      const initial = createInitialSave();
      persistSaveState(initial);
      return initial;
    }
    const parsed = JSON.parse(raw) as Partial<GameSaveState>;
    if (!parsed || parsed.version !== 1 || !parsed.currentBox) {
      const initial = createInitialSave();
      persistSaveState(initial);
      return initial;
    }
    return {
      ...createInitialSave(),
      ...parsed,
      preferences: {
        soundEnabled: parsed.preferences?.soundEnabled ?? true,
        theme: parsed.preferences?.theme === 'light' ? 'light' : 'dark',
      },
      poolOverrides: parsed.poolOverrides ?? {},
      binder: parsed.binder ?? {},
      issuedSerials: parsed.issuedSerials ?? {},
      history: Array.isArray(parsed.history) ? parsed.history : [],
    };
  } catch {
    return createInitialSave();
  }
}

export function persistSaveState(state: GameSaveState): void {
  try {
    window.localStorage.setItem(SAVE_STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Ignore storage quota errors gracefully
  }
}

export function clearSaveState(): GameSaveState {
  const fresh = createInitialSave();
  persistSaveState(fresh);
  return fresh;
}

export function parseImportedSave(jsonText: string): GameSaveState | null {
  try {
    const parsed = JSON.parse(jsonText) as Partial<GameSaveState>;
    if (!parsed || parsed.version !== 1 || !parsed.currentBox || !parsed.binder) {
      return null;
    }
    return {
      ...createInitialSave(),
      ...parsed,
      preferences: {
        soundEnabled: parsed.preferences?.soundEnabled ?? true,
        theme: parsed.preferences?.theme === 'light' ? 'light' : 'dark',
      },
      poolOverrides: parsed.poolOverrides ?? {},
    };
  } catch {
    return null;
  }
}
