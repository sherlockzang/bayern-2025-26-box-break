# CardVault — Topps 多系列典藏卡盒拆卡平台

支持多球队 / 多赛季卡盒共用、完全独立存档的 Topps NOW / Chrome 拆卡网页平台。

- **在线试玩**：https://sherlockzang.github.io/cardvault/
- **三大独立卡盒系列**：
  - **拜仁慕尼黑 2025–26 队盒**（`280` 卡）：`https://sherlockzang.github.io/cardvault/?box=fcb-2025-26`
  - **F1 2026 Topps NOW 典藏铁盒**（`80` 卡）：`https://sherlockzang.github.io/cardvault/?box=f1-2026-tin`
  - **F1 2025 Topps Chrome 75 周年纪念盒**（`60` 卡）：`https://sherlockzang.github.io/cardvault/?box=f1-2025`
- **拆盒机制**：每盒 / 铁盒 10 包 × 5 张，每包保底 ≥ 1 张特卡，逐张翻卡 / 一键翻完整包，支持刷新无损续拆与无限续盒
- **严格隔离存档**：各系列拥有独立的本地图鉴、`issuedSerials` 全球唯一编号池（`/50`、`/25`、`/10`、`/5` 与 `1/1`）、拆包历史与跨盒导入拦截校验

## 本地运行

```bash
npm install
npm run dev
```

## 测试与构建

```bash
npx vitest run
npm run build
```
