import React from 'react';
import {
  BookOpen,
  History,
  PackageOpen,
  SlidersHorizontal,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { assetUrl } from '../utils/assetUrl';

export type ActiveTab = 'break' | 'binder' | 'history' | 'config';

interface HeaderNavProps {
  activeTab: ActiveTab;
  onTabChange: (tab: ActiveTab) => void;
  uniqueOwned: number;
  totalCatalog: number;
  currentBoxNumber: number;
  remainingPacks: number;
  soundEnabled: boolean;
  onToggleSound: () => void;
}

export const HeaderNav: React.FC<HeaderNavProps> = ({
  activeTab,
  onTabChange,
  uniqueOwned,
  totalCatalog,
  currentBoxNumber,
  remainingPacks,
  soundEnabled,
  onToggleSound,
}) => {
  return (
    <header className="top-header">
      <div className="header-inner">
        <div className="brand-block">
          <img
            src={assetUrl('/assets/fcb-crest.png')}
            alt="FC Bayern München"
            className="club-crest-img"
          />
          <div className="brand-titles">
            <h1>
              拜仁慕尼黑队盒拆卡
              <span className="season-tag">2025–26</span>
            </h1>
            <div className="brand-sub">
              <img
                src={assetUrl('/assets/topps-now-logo.svg')}
                alt="topps NOW"
                className="header-topps-pill"
              />
              <span className="brand-sub-divider" aria-hidden="true" />
              <span>FC BAYERN 2025–26<span className="brand-sub-team"> TEAM SET</span></span>
            </div>
          </div>
        </div>

        <nav className="nav-tabs" aria-label="主导航">
          <button
            type="button"
            className={`nav-tab ${activeTab === 'break' ? 'active' : ''}`}
            onClick={() => onTabChange('break')}
          >
            <PackageOpen size={16} />
            <span>拆盒台</span>
            <span className="nav-pill">
              第{currentBoxNumber}盒 · 剩{remainingPacks}包
            </span>
          </button>

          <button
            type="button"
            className={`nav-tab ${activeTab === 'binder' ? 'active' : ''}`}
            onClick={() => onTabChange('binder')}
          >
            <BookOpen size={16} />
            <span>卡册图鉴</span>
            <span className="nav-pill">
              {uniqueOwned}/{totalCatalog}
            </span>
          </button>

          <button
            type="button"
            className={`nav-tab ${activeTab === 'history' ? 'active' : ''}`}
            onClick={() => onTabChange('history')}
          >
            <History size={16} />
            <span>拆包记录</span>
          </button>

          <button
            type="button"
            className={`nav-tab ${activeTab === 'config' ? 'active' : ''}`}
            onClick={() => onTabChange('config')}
          >
            <SlidersHorizontal size={16} />
            <span>卡池存档</span>
          </button>
        </nav>

        <div className="header-actions">
          <div className="stat-chip" title="独立卡号收集进度">
            <span className="stat-chip-label">图鉴收集</span>
            <strong>
              {uniqueOwned} / {totalCatalog}
            </strong>
          </div>
          <button
            type="button"
            className="icon-btn"
            onClick={onToggleSound}
            title={soundEnabled ? '关闭音效' : '开启音效'}
            aria-label={soundEnabled ? '关闭音效' : '开启音效'}
          >
            {soundEnabled ? <Volume2 size={17} /> : <VolumeX size={17} />}
          </button>
        </div>
      </div>
    </header>
  );
};
