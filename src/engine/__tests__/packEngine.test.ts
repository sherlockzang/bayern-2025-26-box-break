import { describe, expect, it } from 'vitest';
import { getEffectivePoolConfig } from '../../config/poolConfig';
import { CARD_CATALOG } from '../../data/catalog';
import type { CardDefinition, NumberedTier, SeriesId, VariantId } from '../../types/game';
import {
  createInitialSave,
  dismissActivePack,
  getBinderCardTotalCount,
  getRemainingSerials,
  isCardSpecialHit,
  isCurrentBoxFinished,
  openPack,
  revealAllInActivePack,
  revealCardAt,
  startNextBox,
} from '../packEngine';

function makeMockCatalog(count = 280): CardDefinition[] {
  const cards: CardDefinition[] = [];
  for (let i = 1; i <= count; i += 1) {
    const series: SeriesId =
      i <= 120
        ? 'squad'
        : i <= 170
        ? 'moments'
        : i <= 200
        ? 'duos_team'
        : i <= 240
        ? 'legends'
        : i <= 258
        ? 'culture'
        : 'trophies';
    const isSpecialTheme = series !== 'squad';
    const numberedTiers: NumberedTier[] =
      series === 'trophies'
        ? [25, 10, 5, 1]
        : [50, 25, 10, 5, 1];
    cards.push({
      cardNo: i,
      code: `FCB-${String(i).padStart(3, '0')}`,
      series,
      title: `Card ${i}`,
      subtitle: `Subtitle ${i}`,
      subject: `Player ${(i % 25) + 1}`,
      description: `Description for card ${i}`,
      photoPath: `/cards/FCB-${String(i).padStart(3, '0')}.jpg`,
      photoSource: {
        provider: 'Wikimedia Commons',
        credit: 'Photographer',
        sourceUrl: 'https://commons.wikimedia.org',
        originPage: 'https://commons.wikimedia.org',
        licenseOrNote: 'CC BY-SA 4.0',
      },
      isSpecialTheme,
      availableParallels: ['silver_prism', 'red_refractor', 'allianz_diamond'],
      numberedTiers,
      baseWeight: 1,
      supportsAuto: series !== 'culture',
      supportsRelic: true,
      signaturePath: series !== 'culture' ? '/signatures/harry-kane.svg' : undefined,
      relicStyle: 'home_red',
    });
  }
  return cards;
}

function makeSeededRng(seed = 42): () => number {
  let s = seed >>> 0;
  return () => {
    s = (1664525 * s + 1013904223) >>> 0;
    return s / 0x100000000;
  };
}

describe('Real 280-card catalog integration', () => {
  it('loads 280 unique cards covering all 6 series and elevated Harry Kane presence', () => {
    expect(CARD_CATALOG).toHaveLength(280);
    const nos = new Set(CARD_CATALOG.map((c) => c.cardNo));
    expect(nos.size).toBe(280);
    const kaneSquad = CARD_CATALOG.filter(
      (c) => c.series === 'squad' && c.subject === 'Harry Kane'
    );
    expect(kaneSquad.length).toBeGreaterThanOrEqual(24);
  });

  it('pulls valid Topps packs from the real 280-card catalog', () => {
    const rng = makeSeededRng(202526);
    const config = getEffectivePoolConfig();
    let save = createInitialSave();
    for (let p = 1; p <= 10; p += 1) {
      save = openPack(save, p, CARD_CATALOG, rng);
      const cards = save.activePack!.cards;
      expect(cards).toHaveLength(5);
      expect(new Set(cards.map((c) => c.cardNo)).size).toBe(5);
      const specialCount = cards.filter((c) => {
        const def = CARD_CATALOG.find((d) => d.cardNo === c.cardNo)!;
        return isCardSpecialHit(def, c.variantId, config.variants);
      }).length;
      expect(specialCount).toBeGreaterThanOrEqual(1);
      save = revealAllInActivePack(save);
      save = dismissActivePack(save);
    }
    expect(isCurrentBoxFinished(save)).toBe(true);
  });
});

describe('packEngine', () => {
  const catalog = makeMockCatalog(280);

  it('starts with Box #1 and 10 unopened packs', () => {
    const save = createInitialSave();
    expect(save.currentBox.boxNumber).toBe(1);
    expect(save.currentBox.openedPackNumbers).toEqual([]);
    expect(save.activePack).toBeNull();
  });

  it('enforces 5 distinct cardNos, >= 1 special card per pack, and global serial uniqueness over 2,000 packs', () => {
    const rng = makeSeededRng(202526);
    const config = getEffectivePoolConfig();
    let save = createInitialSave();
    const seenSerials = new Set<string>();

    for (let boxIdx = 0; boxIdx < 200; boxIdx += 1) {
      for (let packNo = 1; packNo <= 10; packNo += 1) {
        save = openPack(save, packNo, catalog, rng);
        expect(save.activePack).not.toBeNull();
        const cards = save.activePack!.cards;
        expect(cards).toHaveLength(5);

        const cardNos = new Set(cards.map((c) => c.cardNo));
        expect(cardNos.size).toBe(5);

        const specialHits = cards.filter((c) => {
          const def = catalog.find((d) => d.cardNo === c.cardNo)!;
          return isCardSpecialHit(def, c.variantId, config.variants);
        });
        expect(specialHits.length).toBeGreaterThanOrEqual(1);

        for (const c of cards) {
          const def = catalog.find((d) => d.cardNo === c.cardNo)!;
          const vCfg = config.variants[c.variantId];
          if (vCfg.isAuto && c.variantId !== 'num_1') {
            expect(def.supportsAuto).toBe(true);
          }
          if (vCfg.isRelic) {
            expect(def.supportsRelic).toBe(true);
          }
          if (c.printRun && c.serialNumber !== undefined) {
            expect(c.serialNumber).toBeGreaterThanOrEqual(1);
            expect(c.serialNumber).toBeLessThanOrEqual(c.printRun);
            const key = `${c.cardNo}:${c.variantId}:${c.serialNumber}`;
            expect(seenSerials.has(key)).toBe(false);
            seenSerials.add(key);
          }
        }

        save = revealAllInActivePack(save);
        save = dismissActivePack(save);
      }
      save = startNextBox(save);
    }

    expect(save.totalPacksOpened).toBe(2000);
    expect(save.totalCardsPulled).toBe(10000);
  });

  it('supports mid-pack refresh without double-deducting packs or double-counting binder cards', () => {
    const rng = makeSeededRng(99);
    let save = createInitialSave();

    save = openPack(save, 1, catalog, rng);
    expect(save.currentBox.openedPackNumbers).toEqual([1]);
    expect(save.totalPacksOpened).toBe(1);

    save = revealCardAt(save, 0);
    save = revealCardAt(save, 1);

    const blockedOpen = openPack(save, 2, catalog, rng);
    expect(blockedOpen.currentBox.openedPackNumbers).toEqual([1]);
    expect(blockedOpen.totalPacksOpened).toBe(1);

    const reloaded = JSON.parse(JSON.stringify(save));
    const afterReReveal = revealCardAt(reloaded, 0);
    expect(afterReReveal.totalCardsPulled).toBe(2);

    let resumed = revealCardAt(reloaded, 2);
    resumed = revealCardAt(resumed, 3);
    resumed = revealCardAt(resumed, 4);
    expect(resumed.totalCardsPulled).toBe(5);
    expect(Object.keys(resumed.binder)).toHaveLength(5);
  });

  it('never re-issues exhausted numbered tiers and falls back cleanly', () => {
    const smallCatalog = catalog.slice(0, 5);
    let save = createInitialSave();
    const exhaustedVariants: Array<[VariantId, NumberedTier]> = [
      ['num_1', 1],
      ['num_5', 5],
      ['auto_relic_5', 5],
    ];
    for (const c of smallCatalog) {
      for (const [vId, pr] of exhaustedVariants) {
        save.issuedSerials[`${c.cardNo}:${vId}`] = Array.from(
          { length: pr },
          (_, i) => i + 1
        );
      }
    }

    const rng = makeSeededRng(777);
    for (let i = 0; i < 30; i += 1) {
      const packNo = (i % 10) + 1;
      if (i > 0 && i % 10 === 0) {
        save = startNextBox(save);
      }
      save = openPack(save, packNo, smallCatalog, rng);
      for (const pulled of save.activePack!.cards) {
        expect(pulled.variantId).not.toBe('num_1');
        expect(pulled.variantId).not.toBe('num_5');
        expect(pulled.variantId).not.toBe('auto_relic_5');
      }
      save = revealAllInActivePack(save);
      save = dismissActivePack(save);
    }

    for (const c of smallCatalog) {
      expect(getRemainingSerials(save.issuedSerials, c.cardNo, 'num_1', 1)).toEqual([]);
      expect(getRemainingSerials(save.issuedSerials, c.cardNo, 'num_5', 5)).toEqual([]);
      expect(
        getRemainingSerials(save.issuedSerials, c.cardNo, 'auto_relic_5', 5)
      ).toEqual([]);
    }
  });

  it('counts duplicate base cards while preserving individual serials for numbered copies', () => {
    let save = createInitialSave();
    const cardNo = 9;

    save = {
      ...save,
      activePack: {
        boxNumber: 1,
        packNumber: 1,
        openedAt: '2026-01-01T00:00:00Z',
        cards: [
          {
            instanceId: 'i1',
            cardNo,
            variantId: 'base',
            revealed: false,
            committedToBinder: false,
            isNewCardNo: true,
            isNewVariant: true,
            boxNumber: 1,
            packNumber: 1,
            pulledAt: '2026-01-01T00:00:00Z',
          },
          {
            instanceId: 'i2',
            cardNo,
            variantId: 'base',
            revealed: false,
            committedToBinder: false,
            isNewCardNo: false,
            isNewVariant: false,
            boxNumber: 1,
            packNumber: 1,
            pulledAt: '2026-01-01T00:00:00Z',
          },
          {
            instanceId: 'i3',
            cardNo,
            variantId: 'auto_25',
            printRun: 25,
            serialNumber: 3,
            revealed: false,
            committedToBinder: false,
            isNewCardNo: false,
            isNewVariant: true,
            boxNumber: 1,
            packNumber: 1,
            pulledAt: '2026-01-01T00:00:00Z',
          },
          {
            instanceId: 'i4',
            cardNo,
            variantId: 'auto_25',
            printRun: 25,
            serialNumber: 18,
            revealed: false,
            committedToBinder: false,
            isNewCardNo: false,
            isNewVariant: false,
            boxNumber: 1,
            packNumber: 1,
            pulledAt: '2026-01-01T00:00:00Z',
          },
        ],
      },
    };

    save = revealAllInActivePack(save);
    const entry = save.binder[cardNo];
    expect(entry.baseCount).toBe(2);
    expect(entry.numberedCopies.map((n) => n.serialNumber)).toEqual([3, 18]);
    expect(getBinderCardTotalCount(entry)).toBe(4);
    expect(Object.keys(save.binder)).toHaveLength(1);
  });

  it('completes Box #1 after 10 packs and unlocks Box #2', () => {
    const rng = makeSeededRng(123);
    let save = createInitialSave();
    for (let p = 1; p <= 10; p += 1) {
      save = openPack(save, p, catalog, rng);
      save = revealAllInActivePack(save);
      save = dismissActivePack(save);
    }
    expect(isCurrentBoxFinished(save)).toBe(true);
    expect(save.boxesCompleted).toBe(1);

    save = startNextBox(save);
    expect(save.currentBox.boxNumber).toBe(2);
    expect(save.currentBox.openedPackNumbers).toEqual([]);
    expect(save.history).toHaveLength(10);
  });
});
