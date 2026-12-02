import cardsJson from './cards.json';
import type { CardDefinition } from '../types/game';

export const CARD_CATALOG: CardDefinition[] = cardsJson as CardDefinition[];

export const CATALOG_MAP: Map<number, CardDefinition> = new Map(
  CARD_CATALOG.map((card) => [card.cardNo, card])
);
