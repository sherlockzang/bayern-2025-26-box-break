import {
  DEFAULT_POOL_CONFIG,
  getCardNumberedVariants,
  getEffectivePoolConfig,
  VARIANT_MAP,
  type PoolConfig,
  type VariantConfig,
} from '../config/poolConfig';
import type {
  ActivePackState,
  BinderCardEntry,
  CardDefinition,
  CollectionId,
  GameSaveState,
  NumberedTier,
  PackHistoryRecord,
  PulledCard,
  VariantId,
} from '../types/game';

export function serialPoolKey(cardNo: number, variantId: VariantId): string {
  return `${cardNo}:${variantId}`;
}

export function getRemainingSerials(
  issuedSerials: Record<string, number[]>,
  cardNo: number,
  variantId: VariantId,
  printRun: NumberedTier
): number[] {
  const issued = new Set(issuedSerials[serialPoolKey(cardNo, variantId)] ?? []);
  const remaining: number[] = [];
  for (let i = 1; i <= printRun; i += 1) {
    if (!issued.has(i)) {
      remaining.push(i);
    }
  }
  return remaining;
}

export function isCardSpecialHit(
  card: CardDefinition,
  variantId: VariantId,
  variantsMap: Record<VariantId, VariantConfig>
): boolean {
  return card.isSpecialTheme || variantsMap[variantId].isSpecial;
}

function pickWeighted<T>(
  items: Array<{ item: T; weight: number }>,
  rng: () => number
): T {
  const total = items.reduce((sum, entry) => sum + Math.max(0, entry.weight), 0);
  if (total <= 0) {
    return items[0].item;
  }
  let roll = rng() * total;
  for (const entry of items) {
    const w = Math.max(0, entry.weight);
    if (roll < w) {
      return entry.item;
    }
    roll -= w;
  }
  return items[items.length - 1].item;
}

function getEligibleVariantsForCard(
  card: CardDefinition,
  issuedSerials: Record<string, number[]>,
  requireSpecial: boolean,
  useSpecialSlotWeights: boolean,
  variantsMap: Record<VariantId, VariantConfig>
): Array<{ variantId: VariantId; weight: number; printRun?: NumberedTier }> {
  const candidates: Array<{
    variantId: VariantId;
    weight: number;
    printRun?: NumberedTier;
  }> = [];

  // 1. Base variant
  const baseCfg = variantsMap.base;
  if (!requireSpecial || card.isSpecialTheme) {
    const w = useSpecialSlotWeights
      ? baseCfg.specialSlotWeight
      : baseCfg.standardWeight;
    if (w > 0) {
      candidates.push({ variantId: 'base', weight: w });
    }
  }

  // 2. Non-numbered parallels configured for this card
  for (const pId of card.availableParallels) {
    if (pId === 'base') continue;
    const cfg = variantsMap[pId];
    if (!cfg || cfg.isNumbered) continue;
    const w = useSpecialSlotWeights ? cfg.specialSlotWeight : cfg.standardWeight;
    if (w > 0) {
      candidates.push({ variantId: pId, weight: w });
    }
  }

  // 3. Unnumbered Relic & Autograph variants (if card supports them)
  if (card.supportsRelic) {
    const cfg = variantsMap.relic;
    const w = useSpecialSlotWeights ? cfg.specialSlotWeight : cfg.standardWeight;
    if (w > 0) candidates.push({ variantId: 'relic', weight: w });
  }
  if (card.supportsAuto) {
    const cfg = variantsMap.auto;
    const w = useSpecialSlotWeights ? cfg.specialSlotWeight : cfg.standardWeight;
    if (w > 0) candidates.push({ variantId: 'auto', weight: w });
  }

  // 4. Numbered variants (standard numbered, Auto /25, Auto /10, Auto Relic /5, 1/1)
  for (const vCfg of getCardNumberedVariants(card, variantsMap)) {
    const liveCfg = variantsMap[vCfg.id];
    if (!liveCfg || !liveCfg.printRun) continue;
    const remaining = getRemainingSerials(
      issuedSerials,
      card.cardNo,
      liveCfg.id,
      liveCfg.printRun
    );
    if (remaining.length === 0) continue;
    const w = useSpecialSlotWeights
      ? liveCfg.specialSlotWeight
      : liveCfg.standardWeight;
    if (w > 0) {
      candidates.push({
        variantId: liveCfg.id,
        weight: w,
        printRun: liveCfg.printRun,
      });
    }
  }

  // Fallback if weights were configured to 0 on a special slot
  if (candidates.length === 0) {
    if (!requireSpecial || card.isSpecialTheme) {
      candidates.push({ variantId: 'base', weight: 1 });
    } else if (card.availableParallels.length > 0) {
      candidates.push({ variantId: card.availableParallels[0], weight: 1 });
    } else {
      candidates.push({ variantId: 'base', weight: 1 });
    }
  }

  return candidates;
}

function makeInstanceId(
  boxNumber: number,
  packNumber: number,
  slotIndex: number,
  rng: () => number
): string {
  const rand = Math.floor(rng() * 0xffffff)
    .toString(36)
    .padStart(4, '0');
  return `b${boxNumber}-p${packNumber}-s${slotIndex}-${rand}`;
}

export function createInitialSave(
  nowIso = new Date().toISOString(),
  collectionId?: CollectionId
): GameSaveState {
  return {
    version: 1,
    ...(collectionId ? { collectionId } : {}),
    currentBox: {
      boxNumber: 1,
      startedAt: nowIso,
      openedPackNumbers: [],
    },
    activePack: null,
    binder: {},
    issuedSerials: {},
    history: [],
    boxesCompleted: 0,
    totalPacksOpened: 0,
    totalCardsPulled: 0,
    preferences: {
      soundEnabled: true,
      theme: 'dark',
    },
    poolOverrides: {},
  };
}

export function isCurrentBoxFinished(
  state: GameSaveState,
  packsPerBox = DEFAULT_POOL_CONFIG.packsPerBox
): boolean {
  return (
    state.activePack === null &&
    state.currentBox.openedPackNumbers.length >= packsPerBox
  );
}

/**
 * Opens a pack (1..10) in the current box.
 * Pre-determines all distinct base card numbers, variants, and unique serial numbers
 * BEFORE the user flips any card, reserving serials immediately.
 */
export function openPack(
  state: GameSaveState,
  packNumber: number,
  catalog: CardDefinition[],
  rng: () => number = Math.random,
  nowIso = new Date().toISOString(),
  basePoolConfig: PoolConfig = DEFAULT_POOL_CONFIG
): GameSaveState {
  if (state.activePack !== null) {
    return state;
  }

  const config = getEffectivePoolConfig(state.poolOverrides, basePoolConfig);
  if (packNumber < 1 || packNumber > config.packsPerBox) {
    return state;
  }
  if (state.currentBox.openedPackNumbers.includes(packNumber)) {
    return state;
  }

  const nextIssuedSerials: Record<string, number[]> = {};
  for (const [k, arr] of Object.entries(state.issuedSerials)) {
    nextIssuedSerials[k] = [...arr];
  }

  const chosenCardNos = new Set<number>();
  const pulledSlots: PulledCard[] = [];
  let specialCount = 0;

  for (let slot = 0; slot < config.cardsPerPack; slot += 1) {
    const slotsRemainingAfterThis = config.cardsPerPack - 1 - slot;
    const mustGuaranteeSpecial =
      specialCount + slotsRemainingAfterThis < config.minSpecialCardsPerPack;

    const availableCards = catalog.filter((c) => {
      if (chosenCardNos.has(c.cardNo)) return false;
      if (!mustGuaranteeSpecial) return true;
      const eligible = getEligibleVariantsForCard(
        c,
        nextIssuedSerials,
        true,
        true,
        config.variants
      );
      return eligible.some(
        (v) => c.isSpecialTheme || config.variants[v.variantId].isSpecial
      );
    });

    const poolCards =
      availableCards.length > 0
        ? availableCards
        : catalog.filter((c) => !chosenCardNos.has(c.cardNo));

    const pickedCard = pickWeighted(
      poolCards.map((c) => ({
        item: c,
        weight: c.baseWeight * config.series[c.series].weight,
      })),
      rng
    );
    chosenCardNos.add(pickedCard.cardNo);

    const eligibleVariants = getEligibleVariantsForCard(
      pickedCard,
      nextIssuedSerials,
      mustGuaranteeSpecial,
      mustGuaranteeSpecial || slot === config.cardsPerPack - 1,
      config.variants
    );

    const pickedVariant = pickWeighted(
      eligibleVariants.map((v) => ({ item: v, weight: v.weight })),
      rng
    );

    let serialNumber: number | undefined;
    let printRun: NumberedTier | undefined;

    if (pickedVariant.printRun) {
      printRun = pickedVariant.printRun;
      const remaining = getRemainingSerials(
        nextIssuedSerials,
        pickedCard.cardNo,
        pickedVariant.variantId,
        printRun
      );
      if (remaining.length > 0) {
        const idx = Math.floor(rng() * remaining.length);
        serialNumber = remaining[idx];
        const key = serialPoolKey(pickedCard.cardNo, pickedVariant.variantId);
        nextIssuedSerials[key] = [...(nextIssuedSerials[key] ?? []), serialNumber].sort(
          (a, b) => a - b
        );
      }
    }

    if (
      isCardSpecialHit(pickedCard, pickedVariant.variantId, config.variants)
    ) {
      specialCount += 1;
    }

    const existingEntry = state.binder[pickedCard.cardNo];
    const isNewCardNo = !existingEntry;
    const isNewVariant = checkIsNewVariant(
      existingEntry,
      pickedVariant.variantId,
      config.variants
    );

    pulledSlots.push({
      instanceId: makeInstanceId(
        state.currentBox.boxNumber,
        packNumber,
        slot,
        rng
      ),
      cardNo: pickedCard.cardNo,
      variantId: pickedVariant.variantId,
      printRun,
      serialNumber,
      revealed: false,
      committedToBinder: false,
      isNewCardNo,
      isNewVariant,
      boxNumber: state.currentBox.boxNumber,
      packNumber,
      pulledAt: nowIso,
    });
  }

  // Place biggest hit at slot 4 (last card in pack)
  pulledSlots.sort((a, b) => {
    const rankA =
      config.variants[a.variantId].rarityRank +
      (catalog.find((c) => c.cardNo === a.cardNo)?.isSpecialTheme ? 0.5 : 0);
    const rankB =
      config.variants[b.variantId].rarityRank +
      (catalog.find((c) => c.cardNo === b.cardNo)?.isSpecialTheme ? 0.5 : 0);
    return rankA - rankB;
  });

  const activePack: ActivePackState = {
    boxNumber: state.currentBox.boxNumber,
    packNumber,
    openedAt: nowIso,
    cards: pulledSlots,
  };

  const historyRecord: PackHistoryRecord = {
    id: `box-${state.currentBox.boxNumber}-pack-${packNumber}`,
    boxNumber: state.currentBox.boxNumber,
    packNumber,
    openedAt: nowIso,
    cards: pulledSlots.map((c) => ({
      instanceId: c.instanceId,
      cardNo: c.cardNo,
      variantId: c.variantId,
      serialNumber: c.serialNumber,
      printRun: c.printRun,
      revealed: false,
    })),
  };

  return {
    ...state,
    currentBox: {
      ...state.currentBox,
      openedPackNumbers: [...state.currentBox.openedPackNumbers, packNumber].sort(
        (a, b) => a - b
      ),
    },
    activePack,
    issuedSerials: nextIssuedSerials,
    history: [historyRecord, ...state.history],
    totalPacksOpened: state.totalPacksOpened + 1,
  };
}

function checkIsNewVariant(
  entry: BinderCardEntry | undefined,
  variantId: VariantId,
  variantMap: Record<VariantId, VariantConfig> = VARIANT_MAP
): boolean {
  if (!entry) return true;
  if (variantId === 'base') return entry.baseCount === 0;
  const cfg = variantMap[variantId];
  if (cfg?.isNumbered) {
    return !entry.numberedCopies.some((c) => c.variantId === variantId);
  }
  return (entry.parallelCounts[variantId] ?? 0) === 0;
}

function commitCardToBinder(
  binder: Record<number, BinderCardEntry>,
  card: PulledCard
): Record<number, BinderCardEntry> {
  const prev = binder[card.cardNo] ?? {
    cardNo: card.cardNo,
    baseCount: 0,
    parallelCounts: {},
    numberedCopies: [],
    pullLogs: [],
  };

  if (prev.pullLogs.some((log) => log.instanceId === card.instanceId)) {
    return binder;
  }

  let baseCount = prev.baseCount;
  const parallelCounts = { ...prev.parallelCounts };
  const numberedCopies = [...prev.numberedCopies];

  if (card.variantId === 'base') {
    baseCount += 1;
  } else if (card.printRun && card.serialNumber !== undefined) {
    numberedCopies.push({
      instanceId: card.instanceId,
      serialNumber: card.serialNumber,
      printRun: card.printRun,
      variantId: card.variantId,
      boxNumber: card.boxNumber,
      packNumber: card.packNumber,
      pulledAt: card.pulledAt,
    });
    numberedCopies.sort((a, b) => {
      if (a.printRun !== b.printRun) return a.printRun - b.printRun;
      return a.serialNumber - b.serialNumber;
    });
  } else {
    parallelCounts[card.variantId] = (parallelCounts[card.variantId] ?? 0) + 1;
  }

  const nextEntry: BinderCardEntry = {
    cardNo: card.cardNo,
    baseCount,
    parallelCounts,
    numberedCopies,
    pullLogs: [
      {
        instanceId: card.instanceId,
        variantId: card.variantId,
        serialNumber: card.serialNumber,
        printRun: card.printRun,
        boxNumber: card.boxNumber,
        packNumber: card.packNumber,
        pulledAt: card.pulledAt,
      },
      ...prev.pullLogs,
    ],
  };

  return {
    ...binder,
    [card.cardNo]: nextEntry,
  };
}

export function revealCardAt(
  state: GameSaveState,
  slotIndex: number,
  variantMap: Record<VariantId, VariantConfig> = VARIANT_MAP
): GameSaveState {
  if (!state.activePack) return state;
  const target = state.activePack.cards[slotIndex];
  if (!target) return state;
  if (target.revealed && target.committedToBinder) return state;

  const isNewCardNo = !state.binder[target.cardNo];
  const isNewVariant = checkIsNewVariant(
    state.binder[target.cardNo],
    target.variantId,
    variantMap
  );

  const updatedCard: PulledCard = {
    ...target,
    revealed: true,
    committedToBinder: true,
    isNewCardNo,
    isNewVariant,
  };

  const nextCards = state.activePack.cards.map((c, idx) =>
    idx === slotIndex ? updatedCard : c
  );

  const nextBinder = !target.committedToBinder
    ? commitCardToBinder(state.binder, updatedCard)
    : state.binder;

  const nextTotalCards = !target.committedToBinder
    ? state.totalCardsPulled + 1
    : state.totalCardsPulled;

  const historyId = `box-${state.activePack.boxNumber}-pack-${state.activePack.packNumber}`;
  const nextHistory = state.history.map((rec) => {
    if (rec.id !== historyId) return rec;
    return {
      ...rec,
      cards: rec.cards.map((hc) =>
        hc.instanceId === target.instanceId ? { ...hc, revealed: true } : hc
      ),
    };
  });

  return {
    ...state,
    activePack: {
      ...state.activePack,
      cards: nextCards,
    },
    binder: nextBinder,
    history: nextHistory,
    totalCardsPulled: nextTotalCards,
  };
}

export function revealAllInActivePack(
  state: GameSaveState,
  variantMap: Record<VariantId, VariantConfig> = VARIANT_MAP
): GameSaveState {
  if (!state.activePack) return state;
  let next = state;
  for (let i = 0; i < state.activePack.cards.length; i += 1) {
    next = revealCardAt(next, i, variantMap);
  }
  return next;
}

export function dismissActivePack(
  state: GameSaveState,
  nowIso = new Date().toISOString(),
  basePoolConfig: PoolConfig = DEFAULT_POOL_CONFIG
): GameSaveState {
  if (!state.activePack) return state;
  const allRevealed = state.activePack.cards.every((c) => c.revealed);
  if (!allRevealed) return state;

  const config = getEffectivePoolConfig(state.poolOverrides, basePoolConfig);
  const boxComplete =
    state.currentBox.openedPackNumbers.length >= config.packsPerBox;

  return {
    ...state,
    activePack: null,
    currentBox: boxComplete
      ? { ...state.currentBox, completedAt: state.currentBox.completedAt ?? nowIso }
      : state.currentBox,
    boxesCompleted: boxComplete ? state.boxesCompleted + 1 : state.boxesCompleted,
  };
}

export function startNextBox(
  state: GameSaveState,
  nowIso = new Date().toISOString(),
  basePoolConfig: PoolConfig = DEFAULT_POOL_CONFIG
): GameSaveState {
  const config = getEffectivePoolConfig(state.poolOverrides, basePoolConfig);
  if (state.activePack !== null) return state;
  if (state.currentBox.openedPackNumbers.length < config.packsPerBox) {
    return state;
  }

  return {
    ...state,
    currentBox: {
      boxNumber: state.currentBox.boxNumber + 1,
      startedAt: nowIso,
      openedPackNumbers: [],
    },
  };
}

export function getBinderCardTotalCount(entry?: BinderCardEntry): number {
  if (!entry) return 0;
  const parallels = Object.values(entry.parallelCounts).reduce(
    (sum, n) => sum + n,
    0
  );
  return entry.baseCount + parallels + entry.numberedCopies.length;
}
