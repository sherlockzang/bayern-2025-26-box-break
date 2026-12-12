export type CollectionId = 'fcb-2025-26' | 'f1-2025' | 'f1-2026-tin';

export type SeriesId =
  | 'squad'
  | 'moments'
  | 'duos_team'
  | 'legends'
  | 'culture'
  | 'trophies';

export type VariantId =
  | 'base'
  | 'silver_prism'
  | 'red_refractor'
  | 'allianz_diamond'
  | 'relic'
  | 'num_50'
  | 'num_25'
  | 'auto'
  | 'auto_25'
  | 'num_10'
  | 'auto_10'
  | 'num_5'
  | 'auto_relic_5'
  | 'num_1';

export type NumberedTier = 50 | 25 | 10 | 5 | 1;

export type RelicStyle =
  | 'home_red'
  | 'away_white'
  | 'gold_patch'
  | 'captain_band'
  | 'suit_red'
  | 'suit_papaya'
  | 'suit_teal'
  | 'suit_blue'
  | 'suit_gold'
  | 'suit_silver'
  | 'carbon_weave';

export type ThemeMode = 'dark' | 'light';

export interface PhotoSourceInfo {
  provider: string;
  credit: string;
  sourceUrl: string;
  originPage: string;
  licenseOrNote: string;
}

export interface MatchMeta {
  date: string;
  competition: string;
  opponent: string;
  score: string;
  event: string;
}

export interface LegendMeta {
  era: string;
  position: string;
  honors: string;
  matchDate?: string;
  opponent?: string;
  score?: string;
}

export interface TrophyMeta {
  competition: string;
  season: string;
  liftDate: string;
  venue: string;
}

export interface CardDefinition {
  cardNo: number; // 1..280
  code: string; // e.g. FCB-001
  series: SeriesId;
  title: string;
  subtitle: string;
  subject: string;
  description: string;
  jerseyNo?: number;
  position?: string;
  players?: string[];
  photoPath: string;
  photoPosition?: string;
  orientation?: 'portrait' | 'landscape';
  photoFit?: 'cover' | 'contain';
  photoSource: PhotoSourceInfo;
  isSpecialTheme: boolean;
  availableParallels: VariantId[];
  numberedTiers: NumberedTier[];
  baseWeight: number;
  supportsAuto?: boolean;
  supportsRelic?: boolean;
  signaturePath?: string;
  relicStyle?: RelicStyle;
  teamColor?: string;
  isRookie?: boolean;
  subsetTag?: string;
  matchMeta?: MatchMeta;
  legendMeta?: LegendMeta;
  trophyMeta?: TrophyMeta;
}

export interface PulledCard {
  instanceId: string;
  cardNo: number;
  variantId: VariantId;
  printRun?: NumberedTier;
  serialNumber?: number; // 1..printRun
  revealed: boolean;
  committedToBinder: boolean;
  isNewCardNo: boolean;
  isNewVariant: boolean;
  boxNumber: number;
  packNumber: number;
  pulledAt: string;
}

export interface ActivePackState {
  boxNumber: number;
  packNumber: number;
  openedAt: string;
  cards: PulledCard[];
}

export interface BoxState {
  boxNumber: number;
  startedAt: string;
  completedAt?: string;
  openedPackNumbers: number[]; // 1..10
}

export interface NumberedCopyRecord {
  instanceId: string;
  serialNumber: number;
  printRun: NumberedTier;
  variantId: VariantId;
  boxNumber: number;
  packNumber: number;
  pulledAt: string;
}

export interface CardPullLog {
  instanceId: string;
  variantId: VariantId;
  serialNumber?: number;
  printRun?: NumberedTier;
  boxNumber: number;
  packNumber: number;
  pulledAt: string;
}

export interface BinderCardEntry {
  cardNo: number;
  baseCount: number;
  parallelCounts: Record<string, number>;
  numberedCopies: NumberedCopyRecord[];
  pullLogs: CardPullLog[];
}

export interface PackHistoryCardEntry {
  instanceId: string;
  cardNo: number;
  variantId: VariantId;
  serialNumber?: number;
  printRun?: NumberedTier;
  revealed: boolean;
}

export interface PackHistoryRecord {
  id: string;
  boxNumber: number;
  packNumber: number;
  openedAt: string;
  cards: PackHistoryCardEntry[];
}

export interface PoolConfigOverrides {
  minSpecialCardsPerPack?: number;
  variantWeightsStandard?: Partial<Record<VariantId, number>>;
  variantWeightsSpecialSlot?: Partial<Record<VariantId, number>>;
  seriesWeights?: Partial<Record<SeriesId, number>>;
}

export interface GameSaveState {
  version: 1;
  collectionId?: CollectionId;
  currentBox: BoxState;
  activePack: ActivePackState | null;
  binder: Record<number, BinderCardEntry>;
  /**
   * Key format: `${cardNo}:${variantId}` (e.g. `1:num_25`, `1:auto_25`, `1:auto_relic_5`, `1:num_1`),
   * value is sorted array of issued serial numbers (1..printRun).
   */
  issuedSerials: Record<string, number[]>;
  history: PackHistoryRecord[];
  boxesCompleted: number;
  totalPacksOpened: number;
  totalCardsPulled: number;
  preferences: {
    soundEnabled: boolean;
    theme: ThemeMode;
  };
  poolOverrides: PoolConfigOverrides;
}
