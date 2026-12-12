import { createInitialSave } from './packEngine';
import type { CollectionId, GameSaveState, ThemeMode } from '../types/game';

export const DEFAULT_COLLECTION_ID: CollectionId = 'fcb-2025-26';
export const SAVE_STORAGE_KEY = 'fcb_2526_box_break_v1';
export const ACTIVE_COLLECTION_KEY = 'topps_hub_active_collection_v1';
export const GLOBAL_PREFS_KEY = 'topps_hub_prefs_v1';

export const COLLECTION_STORAGE_KEYS: Record<CollectionId, string> = {
  'fcb-2025-26': SAVE_STORAGE_KEY,
  'f1-2025': 'f1_2025_box_break_v1',
  'f1-2026-tin': 'f1_2026_now_tin_box_break_v1',
};

export interface GlobalPreferences {
  soundEnabled: boolean;
  theme: ThemeMode;
}

export interface CollectionProgressSummary {
  uniqueOwned: number;
  boxNumber: number;
  totalPacksOpened: number;
}

export function isValidCollectionId(value: string | null | undefined): value is CollectionId {
  return value === 'fcb-2025-26' || value === 'f1-2025' || value === 'f1-2026-tin';
}

export function getCollectionStorageKey(collectionId: CollectionId): string {
  return COLLECTION_STORAGE_KEYS[collectionId] ?? SAVE_STORAGE_KEY;
}

export function loadGlobalPrefs(): GlobalPreferences {
  try {
    const raw = window.localStorage.getItem(GLOBAL_PREFS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<GlobalPreferences>;
      return {
        soundEnabled: parsed.soundEnabled ?? true,
        theme: parsed.theme === 'light' ? 'light' : 'dark',
      };
    }
    // Seed smoothly from legacy Bayern save if user already picked Light/Sound settings
    const legacyRaw = window.localStorage.getItem(SAVE_STORAGE_KEY);
    if (legacyRaw) {
      const legacy = JSON.parse(legacyRaw) as Partial<GameSaveState>;
      const seeded: GlobalPreferences = {
        soundEnabled: legacy.preferences?.soundEnabled ?? true,
        theme: legacy.preferences?.theme === 'light' ? 'light' : 'dark',
      };
      persistGlobalPrefs(seeded);
      return seeded;
    }
  } catch {
    // Ignore storage access errors
  }
  return { soundEnabled: true, theme: 'dark' };
}

export function persistGlobalPrefs(prefs: GlobalPreferences): void {
  try {
    window.localStorage.setItem(GLOBAL_PREFS_KEY, JSON.stringify(prefs));
  } catch {
    // Ignore storage quota errors
  }
}

export function loadActiveCollectionId(): CollectionId {
  try {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const urlBox = params.get('box');
      if (urlBox === 'f1-2026-tin' || urlBox === 'f1-2026' || urlBox === 'tin') {
        return 'f1-2026-tin';
      }
      if (urlBox === 'f1' || urlBox === 'f1-2025') return 'f1-2025';
      if (urlBox === 'bayern' || urlBox === 'fcb' || urlBox === 'fcb-2025-26') {
        return 'fcb-2025-26';
      }
      const saved = window.localStorage.getItem(ACTIVE_COLLECTION_KEY);
      if (isValidCollectionId(saved)) {
        return saved;
      }
    }
  } catch {
    // Ignore URL/storage access errors
  }
  return DEFAULT_COLLECTION_ID;
}

export function persistActiveCollectionId(id: CollectionId): void {
  try {
    window.localStorage.setItem(ACTIVE_COLLECTION_KEY, id);
    if (typeof window !== 'undefined' && window.history?.replaceState) {
      const url = new URL(window.location.href);
      url.searchParams.set('box', id);
      window.history.replaceState(null, '', url.toString());
    }
  } catch {
    // Ignore URL/storage errors
  }
}

export function loadSaveState(
  collectionId: CollectionId = DEFAULT_COLLECTION_ID
): GameSaveState {
  const globalPrefs = loadGlobalPrefs();
  const key = getCollectionStorageKey(collectionId);
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) {
      const initial: GameSaveState = {
        ...createInitialSave(undefined, collectionId),
        collectionId,
        preferences: globalPrefs,
      };
      persistSaveState(initial, collectionId);
      return initial;
    }
    const parsed = JSON.parse(raw) as Partial<GameSaveState>;
    if (!parsed || parsed.version !== 1 || !parsed.currentBox) {
      const initial: GameSaveState = {
        ...createInitialSave(undefined, collectionId),
        collectionId,
        preferences: globalPrefs,
      };
      persistSaveState(initial, collectionId);
      return initial;
    }
    return {
      ...createInitialSave(undefined, collectionId),
      ...parsed,
      collectionId,
      preferences: globalPrefs,
      poolOverrides: parsed.poolOverrides ?? {},
      binder: parsed.binder ?? {},
      issuedSerials: parsed.issuedSerials ?? {},
      history: Array.isArray(parsed.history) ? parsed.history : [],
    };
  } catch {
    return {
      ...createInitialSave(undefined, collectionId),
      collectionId,
      preferences: globalPrefs,
    };
  }
}

export function persistSaveState(
  state: GameSaveState,
  collectionId: CollectionId = state.collectionId ?? DEFAULT_COLLECTION_ID
): void {
  const key = getCollectionStorageKey(collectionId);
  try {
    const payload: GameSaveState = {
      ...state,
      collectionId,
    };
    window.localStorage.setItem(key, JSON.stringify(payload));
    persistGlobalPrefs({
      soundEnabled: state.preferences?.soundEnabled ?? true,
      theme: state.preferences?.theme === 'light' ? 'light' : 'dark',
    });
  } catch {
    // Ignore storage quota errors gracefully
  }
}

export function clearSaveState(
  collectionId: CollectionId = DEFAULT_COLLECTION_ID
): GameSaveState {
  const globalPrefs = loadGlobalPrefs();
  const fresh: GameSaveState = {
    ...createInitialSave(undefined, collectionId),
    collectionId,
    preferences: globalPrefs,
  };
  persistSaveState(fresh, collectionId);
  return fresh;
}

export function parseImportedSaveStrict(
  jsonText: string,
  expectedCollectionId: CollectionId = DEFAULT_COLLECTION_ID
): { save: GameSaveState | null; error?: string } {
  try {
    const parsed = JSON.parse(jsonText) as Partial<GameSaveState>;
    if (!parsed || parsed.version !== 1 || !parsed.currentBox || !parsed.binder) {
      return {
        save: null,
        error: '导入失败：文件格式不是有效的队盒存档。',
      };
    }
    if (parsed.collectionId && parsed.collectionId !== expectedCollectionId) {
      return {
        save: null,
        error: '导入失败：该存档属于其他卡盒系列，无法跨卡盒导入。',
      };
    }
    if (!parsed.collectionId && expectedCollectionId !== 'fcb-2025-26') {
      return {
        save: null,
        error: '导入失败：这是早期拜仁卡盒存档，请先切换回拜仁卡盒再导入。',
      };
    }
    const globalPrefs = loadGlobalPrefs();
    return {
      save: {
        ...createInitialSave(undefined, expectedCollectionId),
        ...parsed,
        collectionId: expectedCollectionId,
        preferences: {
          soundEnabled: parsed.preferences?.soundEnabled ?? globalPrefs.soundEnabled,
          theme:
            parsed.preferences?.theme === 'light'
              ? 'light'
              : parsed.preferences?.theme === 'dark'
              ? 'dark'
              : globalPrefs.theme,
        },
        poolOverrides: parsed.poolOverrides ?? {},
      },
    };
  } catch {
    return {
      save: null,
      error: '导入失败：无法解析 JSON 文件。',
    };
  }
}

export function parseImportedSave(
  jsonText: string,
  expectedCollectionId: CollectionId = DEFAULT_COLLECTION_ID
): GameSaveState | null {
  return parseImportedSaveStrict(jsonText, expectedCollectionId).save;
}

export function getCollectionProgressSummary(
  collectionId: CollectionId
): CollectionProgressSummary {
  const key = getCollectionStorageKey(collectionId);
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) {
      return { uniqueOwned: 0, boxNumber: 1, totalPacksOpened: 0 };
    }
    const parsed = JSON.parse(raw) as Partial<GameSaveState>;
    if (!parsed || parsed.version !== 1 || !parsed.currentBox) {
      return { uniqueOwned: 0, boxNumber: 1, totalPacksOpened: 0 };
    }
    return {
      uniqueOwned: parsed.binder ? Object.keys(parsed.binder).length : 0,
      boxNumber: parsed.currentBox.boxNumber ?? 1,
      totalPacksOpened: parsed.totalPacksOpened ?? 0,
    };
  } catch {
    return { uniqueOwned: 0, boxNumber: 1, totalPacksOpened: 0 };
  }
}
