import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  Award,
  Box,
  CheckCircle2,
  Eye,
  PackageOpen,
  Sparkles,
  Trophy,
} from 'lucide-react';
import {
  formatSerial,
  getEffectivePoolConfig,
  SERIES_MAP,
  VARIANT_MAP,
} from '../config/poolConfig';
import { isCurrentBoxFinished } from '../engine/packEngine';
import { playPackTearSound } from '../engine/sound';
import type { CardDefinition, GameSaveState } from '../types/game';
import { TradingCard } from './TradingCard';
import { assetUrl } from '../utils/assetUrl';

const CONFETTI_SHARDS = Array.from({ length: 18 }, (_, i) => {
  const angle = (i * 20 - 170) * (Math.PI / 180);
  const dist = 135 + (i % 4) * 34;
  return {
    id: i,
    tx: Math.round(Math.cos(angle) * dist),
    ty: Math.round(Math.sin(angle) * dist - 30),
    rot: (i % 2 === 0 ? 1 : -1) * (140 + i * 24),
    delay: (i % 5) * 30,
    hue: i % 3 === 0 ? '#fde047' : i % 3 === 1 ? '#dc052d' : '#f8fafc',
  };
});

interface BoxStageViewProps {
  save: GameSaveState;
  catalogMap: Map<number, CardDefinition>;
  onOpenPack: (packNumber: number) => void;
  onRevealSlot: (slotIndex: number) => void;
  onRevealAll: () => void;
  onDismissPack: () => void;
  onStartNextBox: () => void;
  onInspectCard: (cardNo: number) => void;
}

export const BoxStageView: React.FC<BoxStageViewProps> = ({
  save,
  catalogMap,
  onOpenPack,
  onRevealSlot,
  onRevealAll,
  onDismissPack,
  onStartNextBox,
  onInspectCard,
}) => {
  const config = getEffectivePoolConfig(save.poolOverrides);
  const packsPerBox = config.packsPerBox;
  const openedSet = new Set(save.currentBox.openedPackNumbers);
  const remainingPacks = packsPerBox - openedSet.size;
  const nextPackNumber = Array.from({ length: packsPerBox }, (_, i) => i + 1).find(
    (p) => !openedSet.has(p)
  );

  const boxFinished = isCurrentBoxFinished(save);
  const boxHistory = save.history.filter(
    (h) => h.boxNumber === save.currentBox.boxNumber
  );

  // Sequential one-by-one spotlight index (0..4), or 5 = full 5-card pack review
  const [spotlightIndex, setSpotlightIndex] = useState<number>(0);
  const [rippingPackNo, setRippingPackNo] = useState<number | null>(null);
  const ripTimerRef = useRef<number | null>(null);

  const finishPackRip = useCallback(
    (packNo: number) => {
      if (ripTimerRef.current !== null) {
        window.clearTimeout(ripTimerRef.current);
        ripTimerRef.current = null;
      }
      setRippingPackNo(null);
      onOpenPack(packNo);
    },
    [onOpenPack]
  );

  const startPackRip = useCallback(
    (packNo: number) => {
      if (rippingPackNo !== null) return;
      playPackTearSound(save.preferences.soundEnabled);
      const reducedMotion =
        typeof window !== 'undefined' &&
        window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
      if (reducedMotion) {
        onOpenPack(packNo);
        return;
      }
      setRippingPackNo(packNo);
      ripTimerRef.current = window.setTimeout(() => {
        finishPackRip(packNo);
      }, 820);
    },
    [rippingPackNo, save.preferences.soundEnabled, onOpenPack, finishPackRip]
  );

  useEffect(() => {
    return () => {
      if (ripTimerRef.current !== null) {
        window.clearTimeout(ripTimerRef.current);
      }
    };
  }, []);

  // Sync spotlight on initial load / reload / new pack opened
  const activePackKey = save.activePack
    ? `${save.activePack.boxNumber}-${save.activePack.packNumber}`
    : null;

  useEffect(() => {
    if (!save.activePack) {
      setSpotlightIndex(0);
      return;
    }
    const firstUnrevealed = save.activePack.cards.findIndex((c) => !c.revealed);
    setSpotlightIndex(firstUnrevealed === -1 ? save.activePack.cards.length : firstUnrevealed);
  }, [activePackKey]);

  const allRevealedInActive = save.activePack
    ? save.activePack.cards.every((c) => c.revealed)
    : false;
  const activeCardCount = save.activePack?.cards.length ?? 0;
  const isReviewModeActive =
    Boolean(save.activePack) && allRevealedInActive && spotlightIndex >= activeCardCount;

  useEffect(() => {
    const activePack = save.activePack;
    if (!activePack || isReviewModeActive) return;
    const packCards = activePack.cards;
    const idx = Math.min(spotlightIndex, packCards.length - 1);
    const current = packCards[idx];
    const onKeyDown = (e: KeyboardEvent) => {
      if (document.querySelector('[role="dialog"]')) return;
      const targetEl = e.target as HTMLElement | null;
      const tag = targetEl?.tagName ?? '';
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag) || targetEl?.isContentEditable) return;

      if (e.key === 'ArrowRight') {
        e.preventDefault();
        setSpotlightIndex((prev) => Math.min(packCards.length - 1, prev + 1));
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        setSpotlightIndex((prev) => Math.max(0, prev - 1));
      } else if (e.key === ' ' || e.key === 'Enter') {
        if (tag === 'BUTTON' || tag === 'A') return;
        e.preventDefault();
        if (!current.revealed) {
          onRevealSlot(idx);
        } else {
          const nextUnrev = packCards.findIndex((c, i) => i > idx && !c.revealed);
          if (nextUnrev !== -1) {
            setSpotlightIndex(nextUnrev);
          } else if (idx + 1 < packCards.length && !packCards[idx + 1].revealed) {
            setSpotlightIndex(idx + 1);
          } else {
            setSpotlightIndex(packCards.length);
          }
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [save.activePack, isReviewModeActive, spotlightIndex, onRevealSlot]);

  // Active pack sequential spotlight & review
  if (save.activePack) {
    const { boxNumber, packNumber, cards } = save.activePack;
    const revealedCount = cards.filter((c) => c.revealed).length;
    const allRevealed = revealedCount === cards.length;
    const isFinalPackInBox = openedSet.size >= packsPerBox;
    const isReviewMode = allRevealed && spotlightIndex >= cards.length;

    if (!isReviewMode) {
      const idx = Math.min(spotlightIndex, cards.length - 1);
      const currentPulled = cards[idx];
      const def = catalogMap.get(currentPulled.cardNo);
      const vCfg = VARIANT_MAP[currentPulled.variantId];
      const nextUnrevealedAfterCurrent = cards.findIndex(
        (c, i) => i > idx && !c.revealed
      );

      const getHitCallout = () => {
        if (!currentPulled.revealed || vCfg.rarityRank < 4) return null;
        if (currentPulled.variantId === 'num_1') return '1/1 FOILFRACTOR HIT!';
        if (currentPulled.variantId === 'auto_relic_5') return 'CERTIFIED AUTOGRAPH & RELIC /5 HIT!';
        if (vCfg.isAuto && currentPulled.printRun) return `TOPPS CERTIFIED AUTOGRAPH /${currentPulled.printRun}!`;
        if (vCfg.isAuto) return 'TOPPS CERTIFIED AUTOGRAPH!';
        if (vCfg.isRelic) return 'MATCH-WORN RELIC HIT!';
        if (vCfg.isNumbered && currentPulled.serialNumber && currentPulled.printRun) {
          return `LIMITED NUMBERED ${formatSerial(currentPulled.serialNumber, currentPulled.printRun)}!`;
        }
        return 'ICY DIAMOND PARALLEL!';
      };

      const hitCallout = getHitCallout();
      const hitAuraClass = currentPulled.revealed
        ? vCfg.rarityRank >= 8
          ? 'hit-aura-tier-high'
          : vCfg.rarityRank >= 4
          ? 'hit-aura-tier-mid'
          : ''
        : '';
      const showHitShockwave = currentPulled.revealed && vCfg.rarityRank >= 4;
      const showMajorConfetti =
        currentPulled.revealed &&
        (vCfg.isAuto || vCfg.isRelic || currentPulled.printRun === 1 || vCfg.rarityRank >= 8);

      const handleNextCard = () => {
        if (nextUnrevealedAfterCurrent !== -1) {
          setSpotlightIndex(nextUnrevealedAfterCurrent);
        } else if (idx + 1 < cards.length && !cards[idx + 1].revealed) {
          setSpotlightIndex(idx + 1);
        } else {
          setSpotlightIndex(cards.length);
        }
      };

      const handleRevealAllClick = () => {
        onRevealAll();
        setSpotlightIndex(cards.length);
      };

      return (
        <div className="rip-stage">
          <div className="rip-header">
            <div className="rip-header-meta">
              <div className="rip-header-kicker">
                <span className="rip-header-brand-prefix">TOPPS TEAM SET · </span>
                第 {boxNumber} 盒 · 第 {packNumber} 包
              </div>
              <h2 className="rip-header-title">
                第 {idx + 1} / {cards.length} 张<span className="rip-header-substage"> · 逐张揭晓</span>
              </h2>
              <p className={`rip-sub-hint ${!currentPulled.revealed ? 'is-unrevealed' : ''}`}>
                {currentPulled.revealed
                  ? `${def?.title ?? ''} · ${vCfg.name}${
                      currentPulled.serialNumber && currentPulled.printRun
                        ? ` (${formatSerial(currentPulled.serialNumber, currentPulled.printRun)})`
                        : ''
                    }`
                  : '点击卡面翻开当前卡片'}
              </p>
            </div>

            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', flexShrink: 0 }}>
              <button
                type="button"
                className="btn-secondary rip-reveal-all-btn"
                onClick={handleRevealAllClick}
              >
                <Eye size={15} />
                <span>一键翻完整包</span>
              </button>
            </div>
          </div>

          {/* Single-Card Center Spotlight */}
          <div className="spotlight-stage">
            {hitCallout && (
              <div
                className="spotlight-hit-banner variant-accent"
                data-variant={currentPulled.variantId}
                style={{
                  ['--v-accent' as string]: vCfg.badgeColor,
                  borderColor: `${vCfg.badgeColor}66`,
                  background: `${vCfg.badgeColor}18`,
                }}
              >
                <Sparkles size={14} />
                <span>{hitCallout}</span>
              </div>
            )}

            <div className={`spotlight-stack-wrap ${hitAuraClass}`}>
              {showHitShockwave && (
                <div
                  key={`wave-${currentPulled.instanceId}`}
                  className="hit-shockwave-ring"
                  style={{ ['--hit-color' as string]: vCfg.badgeColor }}
                  aria-hidden="true"
                />
              )}
              {showMajorConfetti && (
                <div
                  key={`confetti-${currentPulled.instanceId}`}
                  className="hit-confetti-burst"
                  aria-hidden="true"
                >
                  {CONFETTI_SHARDS.map((shard) => (
                    <span
                      key={shard.id}
                      className="hit-confetti-shard"
                      style={{
                        ['--tx' as string]: `${shard.tx}px`,
                        ['--ty' as string]: `${shard.ty}px`,
                        ['--rot' as string]: `${shard.rot}deg`,
                        ['--delay' as string]: `${shard.delay}ms`,
                        background: shard.hue,
                      }}
                    />
                  ))}
                </div>
              )}
              {idx < cards.length - 1 && (
                <>
                  <div className="stack-shadow-card stack-back-2" />
                  <div className="stack-shadow-card stack-back-1" />
                </>
              )}
              {def && (
                <div key={`deal-${currentPulled.instanceId}`} className="spotlight-card-deal">
                  <TradingCard
                    key={currentPulled.instanceId}
                    card={def}
                    variantId={currentPulled.variantId}
                    serialNumber={currentPulled.serialNumber}
                    printRun={currentPulled.printRun}
                    revealed={currentPulled.revealed}
                    isNewCardNo={currentPulled.revealed && currentPulled.isNewCardNo}
                    onFlip={() => onRevealSlot(idx)}
                    onInspect={() => onInspectCard(def.cardNo)}
                    spotlight
                  />
                </div>
              )}
            </div>

            <div className="spotlight-controls">
              {!currentPulled.revealed ? (
                <button
                  type="button"
                  className="btn-primary"
                  onClick={() => onRevealSlot(idx)}
                >
                  <span>翻开第 {idx + 1} 张</span>
                </button>
              ) : (
                <>
                  {def && (
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => onInspectCard(def.cardNo)}
                    >
                      <span>查看详情 / 卡背</span>
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn-gold"
                    onClick={handleNextCard}
                  >
                    <span>
                      {allRevealed
                        ? '查看本包 5 张总览'
                        : `下一张 (${idx + 2}/${cards.length})`}
                    </span>
                    <ArrowRight size={17} />
                  </button>
                </>
              )}
            </div>
            <div className="spotlight-kbd-hint">
              快捷键：空格翻卡 / 下一张 · ← → 切换卡位
            </div>

            {/* Pack Slot Progress Strip */}
            <div className="spotlight-strip">
              {cards.map((slotCard, sIdx) => {
                const sDef = catalogMap.get(slotCard.cardNo);
                const sVar = VARIANT_MAP[slotCard.variantId];
                const isCurrent = sIdx === idx;
                return (
                  <button
                    key={slotCard.instanceId}
                    type="button"
                    className={`spotlight-thumb-slot ${isCurrent ? 'is-current' : ''} ${
                      slotCard.revealed ? 'is-revealed' : ''
                    }`}
                    onClick={() => setSpotlightIndex(sIdx)}
                    title={slotCard.revealed && sDef ? sDef.title : `第 ${sIdx + 1} 张`}
                  >
                    {slotCard.revealed && sDef ? (
                      <>
                        <img
                          src={assetUrl(sDef.photoPath)}
                          alt={sDef.title}
                          style={{ objectPosition: sDef.photoPosition || '50% 20%' }}
                        />
                        <span
                          className="slot-mini-tag"
                          style={{ color: sVar.badgeColor }}
                        >
                          {slotCard.serialNumber && slotCard.printRun
                            ? formatSerial(slotCard.serialNumber, slotCard.printRun)
                            : sVar.shortLabel}
                        </span>
                      </>
                    ) : (
                      <div className="slot-unflipped-mini">
                        <img src={assetUrl('/assets/fcb-crest.png')} alt="" />
                        <span>#{sIdx + 1}</span>
                      </div>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      );
    }

    // Full 5-card Pack Review after all 5 cards are revealed
    const newCardsInPack = cards.filter((c) => c.isNewCardNo).length;
    const specialHitsInPack = cards.filter((c) => c.variantId !== 'base').length;

    return (
      <div className="rip-stage">
        <div className="rip-header rip-review-header">
          <div>
            <div
              className="rip-review-kicker"
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '0.78rem',
                color: 'var(--champ-gold)',
                letterSpacing: '0.08em',
              }}
            >
              TOPPS TEAM SET · 第 {boxNumber} 盒 · 第 {packNumber} 包
            </div>
            <h2
              className="rip-review-title"
              style={{ margin: '4px 0 2px', fontSize: '1.45rem' }}
            >
              本包 5 张卡总览
            </h2>
            <p
              className="rip-review-desc"
              style={{ margin: 0, fontSize: '0.86rem', color: 'var(--text-secondary)' }}
            >
              已全部收入卡册，点击任意卡面可翻转查看卡背介绍与工艺效果。
            </p>
          </div>

          <button
            type="button"
            className="btn-primary rip-review-cta"
            onClick={onDismissPack}
          >
            <span>
              {isFinalPackInBox
                ? `完成第 ${boxNumber} 盒，查看收获`
                : `收下本包，拆第 ${nextPackNumber ?? packNumber + 1} 包`}
            </span>
            <ArrowRight size={17} />
          </button>
        </div>

        <div className="rip-cards-row">
          {cards.map((pulled, rIdx) => {
            const def = catalogMap.get(pulled.cardNo);
            if (!def) return null;
            return (
              <div
                key={pulled.instanceId}
                className="rip-review-item"
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '8px',
                  ['--stagger-i' as string]: rIdx,
                }}
              >
                <TradingCard
                  card={def}
                  variantId={pulled.variantId}
                  serialNumber={pulled.serialNumber}
                  printRun={pulled.printRun}
                  revealed={true}
                  isNewCardNo={pulled.isNewCardNo}
                  onInspect={() => onInspectCard(def.cardNo)}
                />
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    fontSize: '0.73rem',
                    color: 'var(--text-secondary)',
                    padding: '0 4px',
                  }}
                >
                  <span>
                    {pulled.isNewCardNo ? (
                      <strong style={{ color: 'var(--status-success)' }}>首次入册</strong>
                    ) : (
                      <span>重复收藏</span>
                    )}
                  </span>
                  <button
                    type="button"
                    style={{ color: 'var(--champ-gold)', fontWeight: 600 }}
                    onClick={() => onInspectCard(def.cardNo)}
                  >
                    卡背与详情 →
                  </button>
                </div>
              </div>
            );
          })}

          <div
            className="rip-review-item rip-next-pack-slot"
            style={{ ['--stagger-i' as string]: cards.length }}
          >
            <button
              type="button"
              className="rip-next-pack-card"
              onClick={onDismissPack}
            >
              <div className="rip-next-pack-watermark" aria-hidden="true" />
              <div className="rip-next-pack-top">
                <img
                  src={assetUrl('/assets/topps-now-logo.svg')}
                  alt="topps NOW"
                  className="rip-next-pack-logo"
                />
                <span className="rip-next-pack-badge">
                  PACK #{String(packNumber).padStart(2, '0')}
                </span>
              </div>

              <div className="rip-next-pack-center">
                <img
                  src={assetUrl('/assets/fcb-crest.png')}
                  alt="FC Bayern"
                  className="rip-next-pack-crest"
                />
                <span className="rip-next-pack-kicker">PACK COMPLETE</span>
                <strong className="rip-next-pack-title">本包战果</strong>
                <div className="rip-next-pack-stats">
                  <span className="is-new">新入册 {newCardsInPack}/5</span>
                  <span className="is-hit">特卡 {specialHitsInPack} 张</span>
                </div>
              </div>

              <div className="rip-next-pack-btn-bar">
                <span>
                  {isFinalPackInBox
                    ? '查看本盒收获'
                    : `拆第 ${nextPackNumber ?? packNumber + 1} 包`}
                </span>
                <ArrowRight size={15} />
              </div>
            </button>

            <div className="rip-next-pack-footer">
              <span>
                第 {boxNumber} 盒 · {isFinalPackInBox ? '本盒已完' : `剩 ${remainingPacks} 包`}
              </span>
              <button
                type="button"
                className="rip-next-pack-link"
                onClick={onDismissPack}
              >
                {isFinalPackInBox ? '本盒战报 →' : '继续拆包 →'}
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Completed Box Summary
  if (boxFinished) {
    const allBoxCards = boxHistory.flatMap((p) =>
      p.cards.map((c) => ({ ...c, packNumber: p.packNumber }))
    );
    const numberedHits = allBoxCards.filter((c) => c.serialNumber !== undefined);
    const autoOrRelicHits = allBoxCards.filter(
      (c) => VARIANT_MAP[c.variantId].isAuto || VARIANT_MAP[c.variantId].isRelic
    );
    const parallelHits = allBoxCards.filter(
      (c) =>
        c.variantId !== 'base' &&
        c.serialNumber === undefined &&
        !VARIANT_MAP[c.variantId].isAuto &&
        !VARIANT_MAP[c.variantId].isRelic
    );
    const uniqueInBox = new Set(allBoxCards.map((c) => c.cardNo)).size;
    const majorHits = allBoxCards.filter(
      (c) =>
        c.serialNumber !== undefined ||
        VARIANT_MAP[c.variantId].isAuto ||
        VARIANT_MAP[c.variantId].isRelic
    );

    return (
      <div className="panel-card">
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: '16px',
            flexWrap: 'wrap',
            paddingBottom: '20px',
            borderBottom: '1px solid var(--border-subtle)',
            marginBottom: '20px',
          }}
        >
          <div>
            <div className="box-hero-kicker">TOPPS HOBBY BOX COMPLETE</div>
            <h2 style={{ margin: '6px 0 4px', fontSize: '1.65rem', display: 'flex', alignItems: 'center', gap: '10px' }}>
              <Trophy size={24} color="#D8B05B" />
              第 {save.currentBox.boxNumber} 盒已全部拆完！
            </h2>
            <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
              10 包共 {allBoxCards.length} 张卡已收入卡册：{uniqueInBox} 个独立卡号 · {autoOrRelicHits.length} 张签字/物料特卡 · {numberedHits.length} 张带编卡 · {parallelHits.length} 张折射平行卡。
            </p>
          </div>
          <button type="button" className="btn-gold" onClick={onStartNextBox}>
            <PackageOpen size={18} />
            <span>开启第 {save.currentBox.boxNumber + 1} 盒</span>
          </button>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '12px', marginBottom: '22px' }}>
          <div className="detail-section">
            <h4>签字与球衣物料</h4>
            <div style={{ fontSize: '1.6rem', fontWeight: 800, fontFamily: 'var(--font-mono)', color: '#60A5FA' }}>
              {autoOrRelicHits.length} 张
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '4px' }}>
              Topps Certified Autograph & Match-Worn Relic
            </div>
          </div>

          <div className="detail-section">
            <h4>带编限量卡</h4>
            <div style={{ fontSize: '1.6rem', fontWeight: 800, fontFamily: 'var(--font-mono)', color: 'var(--champ-gold)' }}>
              {numberedHits.length} 张
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '4px' }}>
              {numberedHits.length > 0
                ? numberedHits
                    .slice(0, 3)
                    .map((h) => {
                      const def = catalogMap.get(h.cardNo);
                      return `${def?.subject ?? h.cardNo} (${formatSerial(h.serialNumber!, h.printRun!)})`;
                    })
                    .join(' · ')
                : '本盒未出带编，下一盒继续追逐'}
            </div>
          </div>

          <div className="detail-section">
            <h4>全图鉴进度</h4>
            <div style={{ fontSize: '1.6rem', fontWeight: 800, fontFamily: 'var(--font-mono)', color: 'var(--status-success)' }}>
              {Object.keys(save.binder).length} / 280
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '4px' }}>
              累计已拆 {save.totalPacksOpened} 包 · 共 {save.totalCardsPulled} 张卡
            </div>
          </div>
        </div>

        {majorHits.length > 0 && (
          <div style={{ marginBottom: '18px' }}>
            <h3 style={{ margin: '0 0 12px', fontSize: '1rem' }}>本盒重磅 Hit 明细</h3>
            <div className="history-pack-grid">
              {majorHits.map((h) => {
                const def = catalogMap.get(h.cardNo);
                if (!def) return null;
                const variant = VARIANT_MAP[h.variantId];
                return (
                  <button
                    key={h.instanceId}
                    type="button"
                    className="history-mini-card"
                    onClick={() => onInspectCard(def.cardNo)}
                  >
                    <img
                      src={assetUrl(def.photoPath)}
                      alt={def.title}
                      className="history-mini-thumb"
                      style={{ objectPosition: def.photoPosition || '50% 20%' }}
                    />
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', color: variant.badgeColor, fontWeight: 700 }}>
                        {h.serialNumber ? formatSerial(h.serialNumber, h.printRun!) : variant.shortLabel} · 第{h.packNumber}包
                      </div>
                      <div style={{ fontSize: '0.82rem', fontWeight: 700, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        {def.title}
                      </div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
                        {def.code} · {SERIES_MAP[def.series].name}
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>
    );
  }

  const currentBoxAllCards = boxHistory.flatMap((p) =>
    p.cards.map((c) => ({ ...c, packNumber: p.packNumber }))
  );
  const currentBoxHits = currentBoxAllCards
    .filter((c) => c.variantId !== 'base')
    .sort((a, b) => VARIANT_MAP[b.variantId].rarityRank - VARIANT_MAP[a.variantId].rarityRank)
    .slice(0, 8);

  const boxStaticFoilCount = currentBoxAllCards.filter((c) => {
    const v = VARIANT_MAP[c.variantId];
    return v.isSpecial && !v.isNumbered && !v.isAuto && !v.isRelic;
  }).length;
  const boxNumberedCount = currentBoxAllCards.filter(
    (c) => VARIANT_MAP[c.variantId].isNumbered
  ).length;
  const boxAutoRelicCount = currentBoxAllCards.filter(
    (c) => VARIANT_MAP[c.variantId].isAuto || VARIANT_MAP[c.variantId].isRelic
  ).length;
  const boxOneOfOneCount = currentBoxAllCards.filter(
    (c) => c.printRun === 1
  ).length;

  const RAINBOW_LADDER = [
    { label: 'BASE', color: '#94A3B8' },
    { label: 'STATIC', color: '#CBD5E1' },
    { label: 'RED', color: '#EF4444' },
    { label: 'HALO', color: '#38BDF8' },
    { label: '/50', color: '#D8B05B' },
    { label: '/25', color: '#F97316' },
    { label: '/10', color: '#F59E0B' },
    { label: '/5', color: '#F43F5E' },
    { label: '1/1', color: '#FDE047' },
  ];

  return (
    <>
      {rippingPackNo !== null && (
        <div
          className="pack-rip-overlay"
          onClick={() => finishPackRip(rippingPackNo)}
          role="button"
          tabIndex={0}
          aria-label={`正在撕开第 ${rippingPackNo} 包，点击跳过`}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ' || e.key === 'Escape') {
              e.preventDefault();
              finishPackRip(rippingPackNo);
            }
          }}
        >
          <div className="pack-rip-stage">
            <div className="rip-light-burst" aria-hidden="true" />
            <div className="rip-foil-cap" aria-hidden="true">
              <div className="pack-crimp-top" />
              <div className="rip-cap-band">PACK {String(rippingPackNo).padStart(2, '0')} · TOPPS SEAL</div>
            </div>
            <div className="rip-laser-seam" aria-hidden="true" />
            <div className="rip-foil-body">
              <div className="pack-foil-seam" aria-hidden="true" />
              <div className="rip-foil-center">
                <img src={assetUrl('/assets/fcb-crest.png')} alt="" className="rip-foil-crest" />
                <img src={assetUrl('/assets/topps-now-logo.svg')} alt="topps NOW" className="rip-foil-logo" />
                <div className="rip-foil-sub">2025–26 FC BAYERN TEAM SET</div>
              </div>
              <div className="rip-foil-footer">5 CARDS PER PACK</div>
              <div className="pack-crimp-bottom" />
            </div>
            <div className="pack-rip-skip-hint">正在拆开第 {rippingPackNo} 包 · 点击可立即揭晓</div>
          </div>
        </div>
      )}

      <div className="box-dashboard">
      <aside className="box-panel">
        <div className="box-visual-hero">
          <div className="box-hero-glint" aria-hidden="true" />
          <div className="box-hero-watermark" aria-hidden="true" />
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px', position: 'relative', zIndex: 1 }}>
            <img src={assetUrl('/assets/topps-now-logo.svg')} alt="topps NOW" style={{ height: '24px', filter: 'drop-shadow(0 2px 6px rgba(0,0,0,0.5))' }} />
            <img src={assetUrl('/assets/fcb-crest.png')} alt="FC Bayern" style={{ width: '36px', height: '36px', filter: 'drop-shadow(0 2px 8px rgba(0,0,0,0.55))' }} />
          </div>
          <div className="box-hero-seal" style={{ position: 'relative', zIndex: 1 }}>OFFICIAL TEAM SET · HOBBY</div>
          <div className="box-hero-kicker" style={{ position: 'relative', zIndex: 1 }}>2025–26 FC BAYERN HOBBY BOX</div>
          <h2 className="box-hero-title" style={{ position: 'relative', zIndex: 1 }}>BOX #{String(save.currentBox.boxNumber).padStart(2, '0')} · 第 {save.currentBox.boxNumber} 盒</h2>
          <p className="box-hero-sub" style={{ position: 'relative', zIndex: 1 }}>
            10 包 × 5 张 · Static Silver / Halo 冰钻折射 · 认证签字与 1/1 Foilfractor。
          </p>

          <div className="box-progress-bar" style={{ position: 'relative', zIndex: 1 }}>
            <div
              className="box-progress-fill"
              style={{ width: `${(openedSet.size / packsPerBox) * 100}%` }}
            />
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.78rem', color: 'rgba(244,245,248,0.82)', position: 'relative', zIndex: 1 }}>
            <span>已拆 {openedSet.size} / {packsPerBox} 包</span>
            <strong style={{ color: '#fde047' }}>剩余 {remainingPacks} 包</strong>
          </div>
        </div>

        {nextPackNumber !== undefined && (
          <button
            type="button"
            className="btn-primary"
            style={{ width: '100%', marginBottom: '16px' }}
            disabled={rippingPackNo !== null}
            onClick={() => startPackRip(nextPackNumber)}
          >
            <PackageOpen size={18} />
            <span>拆开第 {nextPackNumber} 包</span>
          </button>
        )}

        <div className="detail-section" style={{ marginBottom: '14px' }}>
          <h4>INSIDE THIS BOX · 本盒出货追踪</h4>
          <div className="box-hit-tracker-grid">
            <div className="box-hit-stat">
              <span>STATIC / FOIL</span>
              <strong style={{ color: '#38BDF8' }}>{boxStaticFoilCount}</strong>
            </div>
            <div className="box-hit-stat">
              <span>NUMBERED</span>
              <strong className="variant-accent" data-variant="num_50" style={{ ['--v-accent' as string]: '#D8B05B' }}>{boxNumberedCount}</strong>
            </div>
            <div className="box-hit-stat">
              <span>AUTO / RELIC</span>
              <strong style={{ color: '#60A5FA' }}>{boxAutoRelicCount}</strong>
            </div>
            <div className="box-hit-stat">
              <span>1/1 CHASE</span>
              <strong className="variant-accent" data-variant="num_1" style={{ ['--v-accent' as string]: boxOneOfOneCount > 0 ? '#FDE047' : 'var(--status-success)' }}>
                {boxOneOfOneCount > 0 ? boxOneOfOneCount : 'LIVE'}
              </strong>
            </div>
          </div>
          <div className="rainbow-guide-strip" aria-label="平行版本彩虹阶梯">
            {RAINBOW_LADDER.map((tier) => (
              <span
                key={tier.label}
                className="rainbow-guide-pill"
                style={{ ['--tier-dot' as string]: tier.color }}
              >
                <i className="rainbow-guide-dot" aria-hidden="true" />
                {tier.label}
              </span>
            ))}
          </div>
        </div>

        <div className="detail-section" style={{ marginBottom: '14px' }}>
          <h4>盒内配置</h4>
          <ul style={{ margin: 0, paddingLeft: '18px', fontSize: '0.8rem', color: 'var(--text-secondary)', lineHeight: 1.65 }}>
            <li>280 张独立基础卡号 · First Squad / Pitch Pursuits / Die Bayern</li>
            <li>每包保底 ≥ {config.minSpecialCardsPerPack} 张特卡（Static / Halo 折射）</li>
            <li>限量编号：<code style={{ color: 'var(--champ-gold)' }}>/50 /25 /10 /5 1/1</code></li>
          </ul>
        </div>

        <div className="detail-section">
          <h4>本盒已出特卡</h4>
          {currentBoxHits.length === 0 ? (
            <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              点击卡包托盘中的任意未拆卡包即可开包
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {currentBoxHits.map((hit) => {
                const def = catalogMap.get(hit.cardNo);
                if (!def) return null;
                const v = VARIANT_MAP[hit.variantId];
                return (
                  <button
                    key={hit.instanceId}
                    type="button"
                    className="history-mini-card"
                    style={{ width: '100%' }}
                    onClick={() => onInspectCard(def.cardNo)}
                  >
                    <img
                      src={assetUrl(def.photoPath)}
                      alt={def.title}
                      className="history-mini-thumb"
                      style={{ objectPosition: def.photoPosition || '50% 20%' }}
                    />
                    <div style={{ minWidth: 0, flex: 1 }}>
                      <div style={{ fontSize: '0.78rem', fontWeight: 700, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        {def.title}
                      </div>
                      <div
                        className="variant-accent"
                        data-variant={v.id}
                        style={{ fontSize: '0.71rem', ['--v-accent' as string]: v.badgeColor, fontFamily: 'var(--font-mono)' }}
                      >
                        {hit.serialNumber ? `${v.shortLabel} (${formatSerial(hit.serialNumber, hit.printRun!)})` : v.name} · 第{hit.packNumber}包
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </aside>

      <section className="pack-tray-section">
        <div className="tray-header">
          <div>
            <h3 style={{ margin: 0, fontSize: '1.2rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Box size={20} color="#DC052D" />
              盒内卡包托盘（10 包）
            </h3>
            <p style={{ margin: '4px 0 0', fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
              点击任意未拆铝箔包，逐张揭晓本包 5 张卡片。
            </p>
          </div>
          <div className="tag-chip">
            <Sparkles size={14} color="#D8B05B" />
            <span>累计已完成 {save.boxesCompleted} 盒</span>
          </div>
        </div>

        <div className="tray-grid">
          {Array.from({ length: packsPerBox }, (_, i) => i + 1).map((packNo) => {
            const isOpened = openedSet.has(packNo);
            const record = boxHistory.find((h) => h.packNumber === packNo);
            const bestCard = record?.cards[record.cards.length - 1];
            const bestVariant = bestCard ? VARIANT_MAP[bestCard.variantId] : null;

            return (
              <button
                key={packNo}
                type="button"
                disabled={isOpened || rippingPackNo !== null}
                className={`foil-pack ${isOpened ? 'opened' : ''} ${rippingPackNo === packNo ? 'is-ripping' : ''}`}
                onClick={() => startPackRip(packNo)}
              >
                <div className="pack-crimp-top" />
                {!isOpened && <div className="pack-foil-seam" aria-hidden="true" />}
                <div className="pack-body-content">
                  <div className="pack-top-row">
                    <div className="pack-num-label">PACK {String(packNo).padStart(2, '0')}</div>
                    {!isOpened && (
                      <img src={assetUrl('/assets/fcb-crest.png')} alt="" className="pack-mini-crest" />
                    )}
                  </div>
                  <div className="pack-center-brand">
                    {!isOpened ? (
                      <>
                        <img
                          src={assetUrl('/assets/topps-now-logo.svg')}
                          alt="TOPPS NOW"
                          className="pack-topps-logo"
                        />
                        <div className="pack-series-tag">FC BAYERN 25–26</div>
                      </>
                    ) : (
                      <div className="pack-opened-mark">
                        <div className="pack-title-center">OPENED</div>
                        <span className="pack-opened-sub">
                          <CheckCircle2 size={12} color="var(--status-success)" /> 已拆开
                        </span>
                      </div>
                    )}
                  </div>
                </div>

                <div className="pack-status-foot">
                  {isOpened && bestCard && bestVariant ? (
                    <span
                      className="variant-accent"
                      data-variant={bestVariant.id}
                      style={{ ['--v-accent' as string]: bestVariant.badgeColor, fontFamily: 'var(--font-mono)' }}
                    >
                      <Award size={11} style={{ verticalAlign: 'middle', marginRight: 3 }} />
                      {bestCard.serialNumber && bestCard.printRun
                        ? formatSerial(bestCard.serialNumber, bestCard.printRun)
                        : bestVariant.id === 'base'
                        ? SERIES_MAP[catalogMap.get(bestCard.cardNo)?.series ?? 'squad'].name
                        : bestVariant.shortLabel}
                    </span>
                  ) : (
                    <span className="pack-tap-cta">5 CARDS · 撕开铝箔包</span>
                  )}
                </div>
                <div className="pack-crimp-bottom" />
              </button>
            );
          })}
        </div>
      </section>
    </div>
    </>
  );
};
