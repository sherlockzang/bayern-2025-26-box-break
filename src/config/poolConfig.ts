import type {
  CardDefinition,
  NumberedTier,
  PoolConfigOverrides,
  SeriesId,
  VariantId,
} from '../types/game';

export interface SeriesConfig {
  id: SeriesId;
  name: string;
  englishName: string;
  subsetTag: string;
  description: string;
  accentColor: string;
  isSpecialTheme: boolean;
  weight: number;
}

export interface VariantConfig {
  id: VariantId;
  name: string;
  englishName: string;
  shortLabel: string;
  isSpecial: boolean;
  isNumbered: boolean;
  isAuto: boolean;
  isRelic: boolean;
  printRun?: NumberedTier;
  rarityRank: number;
  standardWeight: number;
  specialSlotWeight: number;
  badgeColor: string;
}

export const SERIES_LIST: SeriesConfig[] = [
  {
    id: 'squad',
    name: '当季球员',
    englishName: '2025–26 First Team',
    subsetTag: 'FIRST SQUAD',
    description: 'Topps 2025–26 拜仁一线队主卡（凯恩高占比领衔），含普通、折射、物料与签字版',
    accentColor: '#DC052D',
    isSpecialTheme: false,
    weight: 1.0,
  },
  {
    id: 'moments',
    name: '比赛纪念',
    englishName: 'Topps NOW Moments',
    subsetTag: 'PITCH PURSUITS',
    description: 'Topps NOW 关键战役纪念卡，记录精确比赛日期、对手、比分与事件',
    accentColor: '#F59E0B',
    isSpecialTheme: true,
    weight: 0.92,
  },
  {
    id: 'duos_team',
    name: '双人卡与队卡',
    englishName: 'Duos & Team',
    subsetTag: 'DIE BAYERN',
    description: '真实同框双人卡、首发阵容合照及全队庆祝瞬间',
    accentColor: '#38BDF8',
    isSpecialTheme: true,
    weight: 0.85,
  },
  {
    id: 'legends',
    name: '拜仁名宿',
    englishName: 'Club Legends',
    subsetTag: 'BONA FIDE LEGENDS',
    description: '拜仁传奇球星与功勋主帅经典影像，可出传奇亲签与物料版',
    accentColor: '#A78BFA',
    isSpecialTheme: true,
    weight: 0.82,
  },
  {
    id: 'culture',
    name: '俱乐部文化',
    englishName: 'Club Culture',
    subsetTag: 'ALLIANZ CULTURE',
    description: '伯尼熊、冠军鹦鹉卡卡杜、赛本纳大街、安联球场与玛利亚广场',
    accentColor: '#34D399',
    isSpecialTheme: true,
    weight: 0.78,
  },
  {
    id: 'trophies',
    name: '冠军捧杯',
    englishName: 'Trophy Lift',
    subsetTag: 'TROPHY LIFT',
    description: '德甲第35冠、德国杯第21冠、超级杯及历代冠军荣耀，主打低编与 1/1 Foilfractor',
    accentColor: '#D8B05B',
    isSpecialTheme: true,
    weight: 0.72,
  },
];

export const SERIES_MAP: Record<SeriesId, SeriesConfig> = Object.fromEntries(
  SERIES_LIST.map((s) => [s.id, s])
) as Record<SeriesId, SeriesConfig>;

export const VARIANT_LIST: VariantConfig[] = [
  {
    id: 'base',
    name: '普通版 Base',
    englishName: 'Topps NOW Base',
    shortLabel: 'BASE',
    isSpecial: false,
    isNumbered: false,
    isAuto: false,
    isRelic: false,
    rarityRank: 1,
    standardWeight: 700,
    specialSlotWeight: 160, // only when card isSpecialTheme
    badgeColor: '#94A3B8',
  },
  {
    id: 'silver_prism',
    name: '银箔折射 Silver',
    englishName: 'Silver Foil Refractor',
    shortLabel: 'SILVER',
    isSpecial: true,
    isNumbered: false,
    isAuto: false,
    isRelic: false,
    rarityRank: 2,
    standardWeight: 130,
    specialSlotWeight: 260,
    badgeColor: '#E2E8F0',
  },
  {
    id: 'red_refractor',
    name: '拜仁红折射 Red',
    englishName: 'Bayern Red Foil',
    shortLabel: 'RED FOIL',
    isSpecial: true,
    isNumbered: false,
    isAuto: false,
    isRelic: false,
    rarityRank: 3,
    standardWeight: 76,
    specialSlotWeight: 185,
    badgeColor: '#EF4444',
  },
  {
    id: 'allianz_diamond',
    name: '冰钻平行 Icy Diamond',
    englishName: 'Icy Diamond Foil',
    shortLabel: 'DIAMOND',
    isSpecial: true,
    isNumbered: false,
    isAuto: false,
    isRelic: false,
    rarityRank: 4,
    standardWeight: 32,
    specialSlotWeight: 95,
    badgeColor: '#38BDF8',
  },
  {
    id: 'relic',
    name: '球衣物料 Relic',
    englishName: 'Match-Worn Relic',
    shortLabel: 'RELIC',
    isSpecial: true,
    isNumbered: false,
    isAuto: false,
    isRelic: true,
    rarityRank: 5,
    standardWeight: 18,
    specialSlotWeight: 82,
    badgeColor: '#FB923C',
  },
  {
    id: 'num_50',
    name: '鎏金带编 /50',
    englishName: 'Topps Gold /50',
    shortLabel: 'GOLD /50',
    isSpecial: true,
    isNumbered: true,
    isAuto: false,
    isRelic: false,
    printRun: 50,
    rarityRank: 6,
    standardWeight: 14,
    specialSlotWeight: 68,
    badgeColor: '#D8B05B',
  },
  {
    id: 'num_25',
    name: '橙箔带编 /25',
    englishName: 'Topps Orange /25',
    shortLabel: 'ORANGE /25',
    isSpecial: true,
    isNumbered: true,
    isAuto: false,
    isRelic: false,
    printRun: 25,
    rarityRank: 7,
    standardWeight: 6,
    specialSlotWeight: 42,
    badgeColor: '#F97316',
  },
  {
    id: 'auto',
    name: '认证签字 Auto',
    englishName: 'Topps Certified Autograph',
    shortLabel: 'AUTO',
    isSpecial: true,
    isNumbered: false,
    isAuto: true,
    isRelic: false,
    rarityRank: 8,
    standardWeight: 8,
    specialSlotWeight: 48,
    badgeColor: '#60A5FA',
  },
  {
    id: 'auto_25',
    name: '橙箔签字 /25',
    englishName: 'Orange Autograph /25',
    shortLabel: 'AUTO /25',
    isSpecial: true,
    isNumbered: true,
    isAuto: true,
    isRelic: false,
    printRun: 25,
    rarityRank: 9,
    standardWeight: 3,
    specialSlotWeight: 22,
    badgeColor: '#38BDF8',
  },
  {
    id: 'num_10',
    name: '黑红带编 /10',
    englishName: 'Black-Red Foil /10',
    shortLabel: 'BLACK /10',
    isSpecial: true,
    isNumbered: true,
    isAuto: false,
    isRelic: false,
    printRun: 10,
    rarityRank: 10,
    standardWeight: 2.2,
    specialSlotWeight: 16,
    badgeColor: '#F59E0B',
  },
  {
    id: 'auto_10',
    name: '黑红签字 /10',
    englishName: 'Black-Red Autograph /10',
    shortLabel: 'AUTO /10',
    isSpecial: true,
    isNumbered: true,
    isAuto: true,
    isRelic: false,
    printRun: 10,
    rarityRank: 11,
    standardWeight: 1.4,
    specialSlotWeight: 11,
    badgeColor: '#C084FC',
  },
  {
    id: 'num_5',
    name: '红宝低编 /5',
    englishName: 'Ruby Foil /5',
    shortLabel: 'RUBY /5',
    isSpecial: true,
    isNumbered: true,
    isAuto: false,
    isRelic: false,
    printRun: 5,
    rarityRank: 12,
    standardWeight: 0.9,
    specialSlotWeight: 7,
    badgeColor: '#F43F5E',
  },
  {
    id: 'auto_relic_5',
    name: '签字物料双特 /5',
    englishName: 'Autograph Patch Relic /5',
    shortLabel: 'AUTO RELIC /5',
    isSpecial: true,
    isNumbered: true,
    isAuto: true,
    isRelic: true,
    printRun: 5,
    rarityRank: 13,
    standardWeight: 0.6,
    specialSlotWeight: 5.5,
    badgeColor: '#FB7185',
  },
  {
    id: 'num_1',
    name: '黑金孤品 1/1',
    englishName: 'Gold Vinyl Foilfractor 1/1',
    shortLabel: '1/1',
    isSpecial: true,
    isNumbered: true,
    isAuto: true,
    isRelic: false,
    printRun: 1,
    rarityRank: 14,
    standardWeight: 0.25,
    specialSlotWeight: 2.5,
    badgeColor: '#FDE047',
  },
];

export const VARIANT_MAP: Record<VariantId, VariantConfig> = Object.fromEntries(
  VARIANT_LIST.map((v) => [v.id, v])
) as Record<VariantId, VariantConfig>;

export const NUMBERED_VARIANT_LIST: VariantConfig[] = VARIANT_LIST.filter(
  (v) => v.isNumbered && v.printRun !== undefined
);

export const NUMBERED_TIER_TO_VARIANT: Record<NumberedTier, VariantId> = {
  50: 'num_50',
  25: 'num_25',
  10: 'num_10',
  5: 'num_5',
  1: 'num_1',
};

export interface PoolConfig {
  totalUniqueCards: number;
  packsPerBox: number;
  cardsPerPack: number;
  minSpecialCardsPerPack: number;
  series: Record<SeriesId, SeriesConfig>;
  variants: Record<VariantId, VariantConfig>;
}

export const DEFAULT_POOL_CONFIG: PoolConfig = {
  totalUniqueCards: 280,
  packsPerBox: 10,
  cardsPerPack: 5,
  minSpecialCardsPerPack: 1,
  series: SERIES_MAP,
  variants: VARIANT_MAP,
};

export function getEffectivePoolConfig(
  overrides?: PoolConfigOverrides,
  baseConfig: PoolConfig = DEFAULT_POOL_CONFIG
): PoolConfig {
  if (!overrides) return baseConfig;

  const series = { ...baseConfig.series };
  if (overrides.seriesWeights) {
    for (const key of Object.keys(overrides.seriesWeights) as SeriesId[]) {
      const w = overrides.seriesWeights[key];
      if (typeof w === 'number' && w > 0) {
        series[key] = { ...series[key], weight: w };
      }
    }
  }

  const variants = { ...baseConfig.variants };
  if (overrides.variantWeightsStandard) {
    for (const key of Object.keys(overrides.variantWeightsStandard) as VariantId[]) {
      const w = overrides.variantWeightsStandard[key];
      if (typeof w === 'number' && w >= 0) {
        variants[key] = { ...variants[key], standardWeight: w };
      }
    }
  }
  if (overrides.variantWeightsSpecialSlot) {
    for (const key of Object.keys(overrides.variantWeightsSpecialSlot) as VariantId[]) {
      const w = overrides.variantWeightsSpecialSlot[key];
      if (typeof w === 'number' && w >= 0) {
        variants[key] = { ...variants[key], specialSlotWeight: w };
      }
    }
  }

  const minSpecial =
    typeof overrides.minSpecialCardsPerPack === 'number'
      ? Math.max(
          1,
          Math.min(baseConfig.cardsPerPack, Math.round(overrides.minSpecialCardsPerPack))
        )
      : baseConfig.minSpecialCardsPerPack;

  return {
    ...baseConfig,
    minSpecialCardsPerPack: minSpecial,
    series,
    variants,
  };
}

export function formatSerial(serialNumber: number, printRun: NumberedTier): string {
  if (printRun === 1) return '1/1';
  const width = printRun >= 100 ? 3 : 2;
  return `${String(serialNumber).padStart(width, '0')}/${printRun}`;
}

export function formatCardCode(cardNo: number): string {
  return `FCB-${String(cardNo).padStart(3, '0')}`;
}

export function getCardNumberedVariants(
  card: CardDefinition,
  variantMap: Record<VariantId, VariantConfig> = VARIANT_MAP
): VariantConfig[] {
  const out: VariantConfig[] = [];
  for (const tier of card.numberedTiers) {
    const baseVar = variantMap[NUMBERED_TIER_TO_VARIANT[tier]];
    if (baseVar) out.push(baseVar);
    if (tier === 25 && card.supportsAuto) out.push(variantMap.auto_25);
    if (tier === 10 && card.supportsAuto) out.push(variantMap.auto_10);
    if (tier === 5 && card.supportsAuto && card.supportsRelic) {
      out.push(variantMap.auto_relic_5);
    }
  }
  return out;
}

export function getTotalNumberedCapacityByVariant(
  cards: CardDefinition[],
  numberedVariantList: VariantConfig[] = NUMBERED_VARIANT_LIST,
  variantMap: Record<VariantId, VariantConfig> = VARIANT_MAP
): Record<string, number> {
  const totals: Record<string, number> = {};
  for (const v of numberedVariantList) {
    totals[v.id] = 0;
  }
  for (const c of cards) {
    for (const v of getCardNumberedVariants(c, variantMap)) {
      if (v.printRun) {
        totals[v.id] = (totals[v.id] ?? 0) + v.printRun;
      }
    }
  }
  return totals;
}
