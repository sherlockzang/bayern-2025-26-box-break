import React, { useCallback, useEffect, useState } from 'react';
import { BinderView } from './components/BinderView';
import { BoxStageView } from './components/BoxStageView';
import { CardDetailModal } from './components/CardDetailModal';
import { CollectionSwitcherModal } from './components/CollectionSwitcherModal';
import { type ActiveTab, HeaderNav } from './components/HeaderNav';
import { HistoryView } from './components/HistoryView';
import { PoolConfigView } from './components/PoolConfigView';
import { getCollection } from './config/collections';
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
  loadActiveCollectionId,
  loadSaveState,
  parseImportedSaveStrict,
  persistActiveCollectionId,
  persistSaveState,
} from './engine/storage';
import type {
  CollectionId,
  GameSaveState,
  PoolConfigOverrides,
} from './types/game';
import { assetUrl } from './utils/assetUrl';

interface AppVaultState {
  collectionId: CollectionId;
  save: GameSaveState;
}

export const App: React.FC = () => {
  // Single atomic { collectionId, save } state guarantees zero cross-collection overwrite
  const [vault, setVault] = useState<AppVaultState>(() => {
    const initialId = loadActiveCollectionId();
    return {
      collectionId: initialId,
      save: loadSaveState(initialId),
    };
  });
  const [activeTab, setActiveTab] = useState<ActiveTab>('break');
  const [inspectCardNo, setInspectCardNo] = useState<number | null>(null);
  const [isSwitcherOpen, setIsSwitcherOpen] = useState(false);

  const collection = getCollection(vault.collectionId);
  const { save } = vault;

  useEffect(() => {
    persistSaveState(vault.save, vault.collectionId);
  }, [vault]);

  useEffect(() => {
    const theme = save.preferences.theme === 'light' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', theme);
    document.documentElement.setAttribute('data-collection', collection.id);
    document.title = collection.labels.pageTitle;
    const metaTheme = document.querySelector('meta[name="theme-color"]');
    if (metaTheme) {
      metaTheme.setAttribute('content', theme === 'light' ? '#eef1f6' : '#07080c');
    }
    const favicon = document.querySelector('link[rel="icon"]');
    if (favicon) {
      favicon.setAttribute('href', assetUrl(collection.compactCrestAsset ?? collection.crestAsset));
    }
  }, [save.preferences.theme, collection]);

  const config = collection.defaultPoolConfig;
  const remainingPacks =
    config.packsPerBox - save.currentBox.openedPackNumbers.length;
  const uniqueOwned = Object.keys(save.binder).length;

  const handleSwitchCollection = useCallback((nextId: CollectionId) => {
    setInspectCardNo(null);
    setIsSwitcherOpen(false);
    setVault((prev) => {
      if (prev.collectionId === nextId) return prev;
      persistSaveState(prev.save, prev.collectionId);
      persistActiveCollectionId(nextId);
      return {
        collectionId: nextId,
        save: loadSaveState(nextId),
      };
    });
  }, []);

  const handleOpenPack = useCallback((packNumber: number) => {
    setVault((prev) => {
      const col = getCollection(prev.collectionId);
      return {
        ...prev,
        save: openPack(
          prev.save,
          packNumber,
          col.catalog,
          Math.random,
          undefined,
          col.defaultPoolConfig
        ),
      };
    });
  }, []);

  const handleRevealSlot = useCallback((slotIndex: number) => {
    setVault((prev) => {
      const col = getCollection(prev.collectionId);
      const target = prev.save.activePack?.cards[slotIndex];
      if (target && !target.revealed) {
        const rank = col.variantMap[target.variantId].rarityRank;
        playCardFlipSound(prev.save.preferences.soundEnabled, rank);
      }
      return {
        ...prev,
        save: revealCardAt(prev.save, slotIndex, col.variantMap),
      };
    });
  }, []);

  const handleRevealAll = useCallback(() => {
    setVault((prev) => {
      const col = getCollection(prev.collectionId);
      if (prev.save.activePack) {
        const maxRank = Math.max(
          ...prev.save.activePack.cards
            .filter((c) => !c.revealed)
            .map((c) => col.variantMap[c.variantId].rarityRank),
          1
        );
        playCardFlipSound(prev.save.preferences.soundEnabled, maxRank);
      }
      return {
        ...prev,
        save: revealAllInActivePack(prev.save, col.variantMap),
      };
    });
  }, []);

  const handleDismissPack = useCallback(() => {
    setVault((prev) => {
      const col = getCollection(prev.collectionId);
      return {
        ...prev,
        save: dismissActivePack(prev.save, undefined, col.defaultPoolConfig),
      };
    });
  }, []);

  const handleStartNextBox = useCallback(() => {
    setVault((prev) => {
      const col = getCollection(prev.collectionId);
      playPackTearSound(prev.save.preferences.soundEnabled);
      return {
        ...prev,
        save: startNextBox(prev.save, undefined, col.defaultPoolConfig),
      };
    });
  }, []);

  const handleToggleSound = useCallback(() => {
    setVault((prev) => ({
      ...prev,
      save: {
        ...prev.save,
        preferences: {
          ...prev.save.preferences,
          soundEnabled: !prev.save.preferences.soundEnabled,
        },
      },
    }));
  }, []);

  const handleToggleTheme = useCallback(() => {
    setVault((prev) => ({
      ...prev,
      save: {
        ...prev.save,
        preferences: {
          ...prev.save.preferences,
          theme: prev.save.preferences.theme === 'light' ? 'dark' : 'light',
        },
      },
    }));
  }, []);

  const handleUpdateOverrides = useCallback((overrides: PoolConfigOverrides) => {
    setVault((prev) => ({
      ...prev,
      save: {
        ...prev.save,
        poolOverrides: overrides,
      },
    }));
  }, []);

  const handleExportSave = useCallback(() => {
    const blob = new Blob([JSON.stringify(save, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${collection.id}-save-box${save.currentBox.boxNumber}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }, [save, collection.id]);

  const handleImportSave = useCallback(
    (jsonText: string): { ok: boolean; error?: string } => {
      const result = parseImportedSaveStrict(jsonText, vault.collectionId);
      if (!result.save) {
        return { ok: false, error: result.error };
      }
      const imported = result.save;
      setVault((prev) => ({
        ...prev,
        save: imported,
      }));
      return { ok: true };
    },
    [vault.collectionId]
  );

  const handleResetSave = useCallback(() => {
    setVault((prev) => ({
      ...prev,
      save: clearSaveState(prev.collectionId),
    }));
  }, []);

  const inspectedCard =
    inspectCardNo !== null ? collection.catalogMap.get(inspectCardNo) ?? null : null;

  return (
    <>
      <HeaderNav
        collection={collection}
        activeTab={activeTab}
        onTabChange={setActiveTab}
        onOpenSwitcher={() => setIsSwitcherOpen(true)}
        uniqueOwned={uniqueOwned}
        totalCatalog={collection.catalog.length}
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
            key={collection.id}
            collection={collection}
            save={save}
            catalogMap={collection.catalogMap}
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
            key={collection.id}
            collection={collection}
            catalog={collection.catalog}
            binder={save.binder}
            onInspectCard={setInspectCardNo}
          />
        )}

        {activeTab === 'history' && (
          <HistoryView
            key={collection.id}
            collection={collection}
            history={save.history}
            catalogMap={collection.catalogMap}
            onInspectCard={setInspectCardNo}
          />
        )}

        {activeTab === 'config' && (
          <PoolConfigView
            key={collection.id}
            collection={collection}
            save={save}
            catalog={collection.catalog}
            onUpdateOverrides={handleUpdateOverrides}
            onExportSave={handleExportSave}
            onImportSave={handleImportSave}
            onResetSave={handleResetSave}
          />
        )}
      </main>

      <CardDetailModal
        collection={collection}
        card={inspectedCard}
        binderEntry={inspectedCard ? save.binder[inspectedCard.cardNo] : undefined}
        issuedSerials={save.issuedSerials}
        totalCards={collection.catalog.length}
        onNavigateCard={setInspectCardNo}
        onClose={() => setInspectCardNo(null)}
      />

      <CollectionSwitcherModal
        isOpen={isSwitcherOpen}
        activeCollectionId={collection.id}
        activeUniqueOwned={uniqueOwned}
        activeBoxNumber={save.currentBox.boxNumber}
        activeTotalPacksOpened={save.totalPacksOpened}
        onSelectCollection={handleSwitchCollection}
        onClose={() => setIsSwitcherOpen(false)}
      />
    </>
  );
};

export default App;
