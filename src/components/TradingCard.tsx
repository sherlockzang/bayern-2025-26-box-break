import React from 'react';
import type { CollectionDefinition } from '../config/collections';
import { formatSerial } from '../config/poolConfig';
import type { CardDefinition, NumberedTier, VariantId } from '../types/game';
import { assetUrl } from '../utils/assetUrl';

interface ToppsCardFrontProps {
  collection: CollectionDefinition;
  card: CardDefinition;
  variantId: VariantId;
  serialNumber?: number;
  printRun?: NumberedTier;
  isNewCardNo?: boolean;
  compact?: boolean;
  interactive?: boolean;
  onClick?: () => void;
  titleHint?: string;
}

export const ToppsCardFront: React.FC<ToppsCardFrontProps> = ({
  collection,
  card,
  variantId,
  serialNumber,
  printRun,
  isNewCardNo,
  compact = false,
  interactive = true,
  onClick,
  titleHint,
}) => {
  const variant = collection.variantMap[variantId];

  const serialLabel =
    printRun && serialNumber !== undefined
      ? formatSerial(serialNumber, printRun)
      : variant.isSpecial
      ? variant.shortLabel
      : null;

  const showAuto = Boolean(variant.isAuto && card.supportsAuto && card.signaturePath);
  const showRelic = Boolean(variant.isRelic && card.supportsRelic);
  const useGoldInk = variantId === 'num_1' || variantId === 'auto_relic_5';
  const isHeritageGold = card.series === 'legends' || card.series === 'trophies';
  const isTrophyOrOne = card.series === 'trophies' || variantId === 'num_1';
  const isLandscape = card.orientation === 'landscape';
  const isContain = card.photoFit === 'contain';
  const enableTilt = interactive && !compact;

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!enableTilt || e.pointerType !== 'mouse') return;
    const rect = e.currentTarget.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const nx = (e.clientX - rect.left) / rect.width;
    const ny = (e.clientY - rect.top) / rect.height;
    const tiltY = (nx - 0.5) * 14;
    const tiltX = (0.5 - ny) * 14;
    const foilAngle = 105 + nx * 50;
    e.currentTarget.style.setProperty('--tilt-x', `${tiltX.toFixed(2)}deg`);
    e.currentTarget.style.setProperty('--tilt-y', `${tiltY.toFixed(2)}deg`);
    e.currentTarget.style.setProperty('--glare-x', `${(nx * 100).toFixed(1)}%`);
    e.currentTarget.style.setProperty('--glare-y', `${(ny * 100).toFixed(1)}%`);
    e.currentTarget.style.setProperty('--foil-angle', `${foilAngle.toFixed(1)}deg`);
  };

  const handlePointerLeave = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!enableTilt) return;
    e.currentTarget.style.setProperty('--tilt-x', '0deg');
    e.currentTarget.style.setProperty('--tilt-y', '0deg');
    e.currentTarget.style.setProperty('--glare-x', '50%');
    e.currentTarget.style.setProperty('--glare-y', '50%');
    e.currentTarget.style.setProperty('--foil-angle', '118deg');
  };

  return (
    <div
      className={`card-face card-front variant-${variantId} ${isHeritageGold ? 'is-heritage' : ''} ${isLandscape ? 'is-landscape' : ''} ${isContain ? 'is-photo-contain' : ''} ${compact ? 'is-compact' : ''} ${!interactive ? 'is-static' : ''} ${enableTilt ? 'has-tilt' : ''}`}
      data-series={card.series}
      onClick={() => onClick && onClick()}
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      role={onClick ? 'button' : undefined}
      tabIndex={onClick && interactive ? 0 : -1}
      onKeyDown={(e) => {
        if (onClick && interactive && (e.key === 'Enter' || e.key === ' ')) {
          e.preventDefault();
          onClick();
        }
      }}
      title={titleHint}
      aria-label={`${card.code} ${card.title} (${variant.name})`}
    >
      <div className="card-inner-frame">
        <div className="card-photo-viewport">
          <img
            src={assetUrl(card.photoPath)}
            alt={`${card.title} - ${card.subject}`}
            loading="lazy"
            className="card-fullbleed-photo"
            style={{ objectPosition: card.photoPosition || '50% 20%' }}
          />
          <div className="card-bottom-vignette" aria-hidden="true" />
        </div>
        <div className="card-stock-microframe" aria-hidden="true" />
        {variantId !== 'base' && (
          <div className={`foil-overlay foil-${variantId}`} aria-hidden="true" />
        )}
        {interactive && !compact && <div className="card-reveal-sheen" aria-hidden="true" />}
        {enableTilt && <div className="card-glare-layer" aria-hidden="true" />}

        {/* Top Photo Header: Topps Lockup (Left) + Foil Stamp Serial (Right) */}
        <div className="topps-front-header">
          <div className="topps-front-left">
            <img
              src={assetUrl(collection.logoAsset)}
              alt={collection.logoAlt}
              className="topps-front-logo"
            />
            {card.subsetTag && (
              <span className="topps-subset-tag">{card.subsetTag}</span>
            )}
          </div>

          <div className="topps-front-right">
            {card.isRookie && <span className="topps-rookie-badge">RC</span>}
            {serialLabel && (
              <span
                className="topps-foil-stamp"
                style={{ color: variant.badgeColor }}
              >
                {serialLabel}
              </span>
            )}
            {isNewCardNo && <span className="badge-new">NEW</span>}
          </div>
        </div>

        {/* Bottom Hits + Layered White/Team-Color Topps Nameplate */}
        <div className="topps-front-bottom-stack">
          {(showAuto || showRelic) && (
            <div className="topps-hits-row">
              {showAuto && card.signaturePath && (
                <div className={`topps-auto-strip ${useGoldInk ? 'ink-gold' : ''}`}>
                  <img
                    src={assetUrl(card.signaturePath)}
                    alt={`${card.subject} autograph`}
                    className="sig-img"
                  />
                </div>
              )}

              {showRelic && (
                <div className="topps-relic-window">
                  <div className={`relic-swatch relic-${card.relicStyle ?? 'home_red'}`} />
                </div>
              )}
            </div>
          )}

          <div
            className={`topps-now-bar ${isTrophyOrOne ? 'is-gold-bar' : ''}`}
            style={
              card.teamColor
                ? { ['--card-team-color' as string]: card.teamColor }
                : undefined
            }
          >
            <div
              className={`topps-bar-crest-wrap${
                collection.crestShape === 'wide' ? ' is-wide-logo' : ''
              }`}
            >
              <img
                src={assetUrl(collection.compactCrestAsset ?? collection.crestAsset)}
                alt={collection.crestAlt}
                className="topps-bar-crest"
              />
            </div>

            <div className="topps-bar-ribbons">
              <div className="topps-bar-upper">
                <h4 className="topps-headline">{card.title}</h4>
              </div>
              <div className="topps-bar-lower">
                <p className="topps-subline">{card.subtitle}</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

interface TradingCardProps {
  collection: CollectionDefinition;
  card: CardDefinition;
  variantId: VariantId;
  serialNumber?: number;
  printRun?: NumberedTier;
  revealed: boolean;
  isNewCardNo?: boolean;
  onFlip?: () => void;
  onInspect?: () => void;
  compact?: boolean;
  spotlight?: boolean;
}

export const TradingCard: React.FC<TradingCardProps> = ({
  collection,
  card,
  variantId,
  serialNumber,
  printRun,
  revealed,
  isNewCardNo,
  onFlip,
  onInspect,
  compact = false,
  spotlight = false,
}) => {
  const series = collection.seriesMap[card.series];

  const isLandscape = card.orientation === 'landscape';

  return (
    <div
      className={`card-flip-scene ${spotlight ? 'is-spotlight' : ''} ${isLandscape ? 'is-landscape' : ''}`}
      data-series={series.id}
    >
      <div className={`card-flip-inner ${revealed ? 'is-flipped' : ''}`}>
        {/* Authentic Topps Print-Stock Card Back (Unflipped Pack State) */}
        <button
          type="button"
          className="card-face card-back"
          onClick={() => onFlip && onFlip()}
          aria-label={`翻开 ${card.code}`}
        >
          <div className="topps-back-inner">
            <div className="topps-back-header">
              <img
                src={assetUrl(collection.logoAsset)}
                alt={collection.logoAlt}
                className="topps-back-logo"
              />
              <span className="topps-back-season">{collection.labels.brandSubSeason}</span>
            </div>

            <div className="topps-back-center">
              <div
                className={`topps-back-ring${
                  collection.crestShape === 'wide' ? ' is-wide-logo' : ''
                }`}
              >
                <img
                  src={assetUrl(collection.crestAsset)}
                  alt={collection.crestAlt}
                  className="topps-back-crest"
                />
              </div>
              <div className="topps-back-club">{collection.labels.cardBackClub}</div>
              <div className="topps-back-set">{collection.labels.cardBackSet}</div>
            </div>

            <div className="topps-back-footer">
              <span>{collection.labels.cardBackFooterLeft}</span>
              <span>{collection.labels.cardBackFooterRight}</span>
            </div>
          </div>
        </button>

        <ToppsCardFront
          collection={collection}
          card={card}
          variantId={variantId}
          serialNumber={serialNumber}
          printRun={printRun}
          isNewCardNo={isNewCardNo}
          compact={compact}
          interactive={revealed}
          onClick={onInspect}
        />
      </div>
    </div>
  );
};
