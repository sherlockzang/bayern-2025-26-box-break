import React, { useCallback, useEffect, useState } from 'react';
import { BinderView } from './components/BinderView';
import { BoxStageView } from './components/BoxStageView';
import { CardDetailModal } from './components/CardDetailModal';
import { type ActiveTab, HeaderNav } from './components/HeaderNav';
import { HistoryView } from './components/HistoryView';
import { PoolConfigView } from './components/PoolConfigView';
import { getEffectivePoolConfig, VARIANT_MAP } from './config/poolConfig';
import { CARD_CATALOG, CATALOG_MAP } from './data/catalog';
import {
  dismissActivePack,
  openPack,
  revealAllInActivePack,
  revealCardAt,
  startNextBox,
} from './engine/packEngine';
import { playCardFlipSound, playPackTearSound } from './engine/sound';
import {
  clearSaveState,
  loadSaveState,
  parseImportedSave,
  persistSaveState,
} from './engine/storage';
import type { GameSaveState, PoolConfigOverrides } from './types/game';

export const App: React.FC = () => {
  const [save, setSave] = useState<GameSaveState>(() => loadSaveState());
  const [activeTab, setActiveTab] = useState<ActiveTab>('break');
  const [inspectCardNo, setInspectCardNo] = useState<number | null>(null);

  useEffect(() => {
    persistSaveState(save);
  }, [save]);

  useEffect(() => {
    const theme = save.preferences.theme === 'light' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', theme);
    const metaTheme = document.querySelector('meta[name="theme-color"]');
    if (metaTheme) {
      metaTheme.setAttribute('content', theme === 'light' ? '#eef1f6' : '#07080c');
    }
  }, [save.preferences.theme]);

  const config = getEffectivePoolConfig(save.poolOverrides);
  const remainingPacks =
    config.packsPerBox - save.currentBox.openedPackNumbers.length;
  const uniqueOwned = Object.keys(save.binder).length;

  const handleOpenPack = useCallback(
    (packNumber: number) => {
      setSave((prev) => openPack(prev, packNumber, CARD_CATALOG));
    },
    []
  );

  const handleRevealSlot = useCallback(
    (slotIndex: number) => {
      setSave((prev) => {
        const target = prev.activePack?.cards[slotIndex];
        if (target && !target.revealed) {
          const rank = VARIANT_MAP[target.variantId].rarityRank;
          playCardFlipSound(prev.preferences.soundEnabled, rank);
        }
        return revealCardAt(prev, slotIndex);
      });
    },
    []
  );

  const handleRevealAll = useCallback(() => {
    setSave((prev) => {
      if (prev.activePack) {
        const maxRank = Math.max(
          ...prev.activePack.cards
            .filter((c) => !c.revealed)
            .map((c) => VARIANT_MAP[c.variantId].rarityRank),
          1
        );
        playCardFlipSound(prev.preferences.soundEnabled, maxRank);
      }
      return revealAllInActivePack(prev);
    });
  }, []);

  const handleDismissPack = useCallback(() => {
    setSave((prev) => dismissActivePack(prev));
  }, []);

  const handleStartNextBox = useCallback(() => {
    playPackTearSound(save.preferences.soundEnabled);
    setSave((prev) => startNextBox(prev));
  }, [save.preferences.soundEnabled]);

  const handleToggleSound = useCallback(() => {
    setSave((prev) => ({
      ...prev,
      preferences: {
        ...prev.preferences,
        soundEnabled: !prev.preferences.soundEnabled,
      },
    }));
  }, []);

  const handleToggleTheme = useCallback(() => {
    setSave((prev) => ({
      ...prev,
      preferences: {
        ...prev.preferences,
        theme: prev.preferences.theme === 'light' ? 'dark' : 'light',
      },
    }));
  }, []);

  const handleUpdateOverrides = useCallback((overrides: PoolConfigOverrides) => {
    setSave((prev) => ({
      ...prev,
      poolOverrides: overrides,
    }));
  }, []);

  const handleExportSave = useCallback(() => {
    const blob = new Blob([JSON.stringify(save, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `fcb-2025-26-save-box${save.currentBox.boxNumber}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }, [save]);

  const handleImportSave = useCallback((jsonText: string): boolean => {
    const imported = parseImportedSave(jsonText);
    if (!imported) return false;
    setSave(imported);
    return true;
  }, []);

  const handleResetSave = useCallback(() => {
    const fresh = clearSaveState();
    setSave(fresh);
  }, []);

  const inspectedCard =
    inspectCardNo !== null ? CATALOG_MAP.get(inspectCardNo) ?? null : null;

  return (
    <>
      <HeaderNav
        activeTab={activeTab}
        onTabChange={setActiveTab}
        uniqueOwned={uniqueOwned}
        totalCatalog={CARD_CATALOG.length}
        currentBoxNumber={save.currentBox.boxNumber}
        remainingPacks={remainingPacks}
        soundEnabled={save.preferences.soundEnabled}
        onToggleSound={handleToggleSound}
        theme={save.preferences.theme}
        onToggleTheme={handleToggleTheme}
      />

      <main className="main-container">
        {activeTab === 'break' && (
          <BoxStageView
            save={save}
            catalogMap={CATALOG_MAP}
            onOpenPack={handleOpenPack}
            onRevealSlot={handleRevealSlot}
            onRevealAll={handleRevealAll}
            onDismissPack={handleDismissPack}
            onStartNextBox={handleStartNextBox}
            onInspectCard={setInspectCardNo}
          />
        )}

        {activeTab === 'binder' && (
          <BinderView
            catalog={CARD_CATALOG}
            binder={save.binder}
            onInspectCard={setInspectCardNo}
          />
        )}

        {activeTab === 'history' && (
          <HistoryView
            history={save.history}
            catalogMap={CATALOG_MAP}
            onInspectCard={setInspectCardNo}
          />
        )}

        {activeTab === 'config' && (
          <PoolConfigView
            save={save}
            catalog={CARD_CATALOG}
            onUpdateOverrides={handleUpdateOverrides}
            onExportSave={handleExportSave}
            onImportSave={handleImportSave}
            onResetSave={handleResetSave}
          />
        )}
      </main>

      <CardDetailModal
        card={inspectedCard}
        binderEntry={inspectedCard ? save.binder[inspectedCard.cardNo] : undefined}
        issuedSerials={save.issuedSerials}
        totalCards={CARD_CATALOG.length}
        onNavigateCard={setInspectCardNo}
        onClose={() => setInspectCardNo(null)}
      />
    </>
  );
};

export default App;
