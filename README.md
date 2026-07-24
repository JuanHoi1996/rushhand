# Rushhand

Two/three-player 跑得快-style shedding game (FFA). Full **54-card** deck, Level-1 heuristic AI, optional clockwise card swap, simple menu.

## Rules (MVP)

- Full **54** cards (jokers included). Rank: `3 < … < A < 2 < 小王 < 大王`.
- **3 players**: 18 each. **2 players**: 27 each.
- Combos: single, pair, triple, straight (≥5, no 2/jokers), consecutive pairs (≥3), bomb, rocket.
- Optional swap: 3 cards (3p) or 5 cards (2p), passed **clockwise** to the next seat.
- `♦3` leads (else random). Pass allowed; trick clears after `n-1` consecutive passes.
- First to empty their hand wins (FFA).

## Install

```powershell
cd rushhand
uv sync --extra dev
```

## Run

```powershell
uv run -m rushhand.main
# or
uv run rushhand
```

## Menu

- **双人 / 三人 FFA**
- **换牌：开/关**
- **开始游戏**

## In-game controls

- Click cards to select / deselect
- **确认换牌** / **出牌** / **过**
- **再来一局** or **F5** / **R**
- **返回菜单** or **Esc**

## Tests

```powershell
uv run pytest
```
