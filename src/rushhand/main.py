from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from random import Random

import pygame

from rushhand.ai import choose_action
from rushhand.cards import RANK_LABEL, SUIT_COLOR, Card, Suit
from rushhand.combos import classify
from rushhand.config import GameConfig
from rushhand.engine import IllegalMove, apply, new_game, seat_label
from rushhand.state import PassAction, Phase, PlayAction, Seat, SwapAction

WINDOW_W = 1280
WINDOW_H = 720
FPS = 60
CARD_W = 70
CARD_H = 100
HAND_Y = 560
TABLE_Y = 310

BG = (28, 92, 58)
PANEL = (18, 64, 42)
WHITE = (245, 245, 240)
MUTED = (200, 210, 200)
ACCENT = (255, 220, 120)
BTN_BG = (236, 220, 170)
BTN_FG = (40, 30, 20)
BTN_ON = (180, 220, 160)
SELECT_LIFT = 24

Scene = str  # "menu" | "play"


class Button:
    def __init__(self, rect: pygame.Rect, label: str):
        self.rect = rect
        self.label = label

    def draw(
        self,
        surf: pygame.Surface,
        font: pygame.font.Font,
        enabled: bool = True,
        active: bool = False,
    ) -> None:
        if not enabled:
            color = (120, 120, 110)
        elif active:
            color = BTN_ON
        else:
            color = BTN_BG
        pygame.draw.rect(surf, color, self.rect, border_radius=8)
        pygame.draw.rect(surf, BTN_FG, self.rect, width=2, border_radius=8)
        text = font.render(self.label, True, BTN_FG if enabled else (80, 80, 80))
        surf.blit(text, text.get_rect(center=self.rect.center))

    def hit(self, pos: tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)


def draw_suit(surf: pygame.Surface, suit: Suit, cx: int, cy: int, size: int, color: pygame.Color) -> None:
    s = max(size, 8)
    if suit is Suit.DIAMOND:
        points = [(cx, cy - s), (cx + int(s * 0.65), cy), (cx, cy + s), (cx - int(s * 0.65), cy)]
        pygame.draw.polygon(surf, color, points)
    elif suit is Suit.HEART:
        pygame.draw.circle(surf, color, (cx - s // 2, cy - s // 5), max(s // 2, 3))
        pygame.draw.circle(surf, color, (cx + s // 2, cy - s // 5), max(s // 2, 3))
        pygame.draw.polygon(
            surf,
            color,
            [(cx - s, cy - s // 8), (cx + s, cy - s // 8), (cx, cy + s)],
        )
    elif suit is Suit.SPADE:
        pygame.draw.polygon(
            surf,
            color,
            [
                (cx, cy - s),
                (cx + int(s * 0.85), cy + int(s * 0.15)),
                (cx, cy + int(s * 0.35)),
                (cx - int(s * 0.85), cy + int(s * 0.15)),
            ],
        )
        stem_w = max(2, s // 4)
        pygame.draw.polygon(
            surf,
            color,
            [
                (cx - stem_w, cy + int(s * 0.2)),
                (cx + stem_w, cy + int(s * 0.2)),
                (cx + stem_w + 1, cy + s),
                (cx - stem_w - 1, cy + s),
            ],
        )
    elif suit is Suit.CLUB:
        r = max(3, s // 2 - 1)
        pygame.draw.circle(surf, color, (cx, cy - r), r)
        pygame.draw.circle(surf, color, (cx - r - 1, cy + r // 2), r)
        pygame.draw.circle(surf, color, (cx + r + 1, cy + r // 2), r)
        stem_w = max(2, s // 4)
        pygame.draw.rect(surf, color, (cx - stem_w, cy + r // 2, stem_w * 2, s // 2 + 2))


def card_face(card: Card, font: pygame.font.Font, small: pygame.font.Font) -> pygame.Surface:
    surf = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
    pygame.draw.rect(surf, WHITE, surf.get_rect(), border_radius=8)
    pygame.draw.rect(surf, (30, 30, 30), surf.get_rect(), width=2, border_radius=8)
    color = pygame.Color(SUIT_COLOR[card.suit])
    rank_text = RANK_LABEL[card.rank]

    if card.suit is Suit.JOKER:
        text = font.render(rank_text, True, color)
        surf.blit(text, text.get_rect(center=(CARD_W // 2, CARD_H // 2)))
        return surf

    text = font.render(rank_text, True, color)
    surf.blit(text, (8, 4))
    draw_suit(surf, card.suit, 24, 52, 14, color)
    cue = {"D": "方", "C": "梅", "H": "红", "S": "黑"}[card.suit.value]
    cue_surf = small.render(cue, True, color)
    surf.blit(cue_surf, (8, CARD_H - cue_surf.get_height() - 6))
    tiny = small.render(rank_text, True, color)
    surf.blit(tiny, (CARD_W - tiny.get_width() - 6, CARD_H - tiny.get_height() - 6))
    return surf


def card_back() -> pygame.Surface:
    surf = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
    pygame.draw.rect(surf, (40, 70, 140), surf.get_rect(), border_radius=8)
    pygame.draw.rect(surf, (220, 220, 240), surf.get_rect(), width=2, border_radius=8)
    pygame.draw.rect(surf, (70, 100, 170), (10, 10, CARD_W - 20, CARD_H - 20), border_radius=4)
    return surf


def hand_layout(n: int, y: int, center_x: int | None = None, max_width: int | None = None) -> list[pygame.Rect]:
    if n <= 0:
        return []
    cx = center_x if center_x is not None else WINDOW_W // 2
    width = max_width if max_width is not None else WINDOW_W - 80
    usable = width - CARD_W
    step = min(CARD_W - 8, usable // max(n - 1, 1)) if n > 1 else 0
    total = CARD_W + step * (n - 1)
    x0 = cx - total // 2
    return [pygame.Rect(x0 + i * step, y, CARD_W, CARD_H) for i in range(n)]


def opponent_seats(config: GameConfig) -> list[Seat]:
    return [s for s in config.seats if s != config.human_seat]


def main() -> None:
    pygame.init()
    pygame.display.set_caption("Rushhand")
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("microsoftyahei,segoeui,simhei,arial", 22)
    big = pygame.font.SysFont("microsoftyahei,segoeui,simhei,arial", 36, bold=True)
    small = pygame.font.SysFont("microsoftyahei,segoeui,simhei,arial", 16)

    rng = Random()
    scene: Scene = "menu"
    menu_players = 3
    menu_swap = True
    config = GameConfig(num_players=3, swap_enabled=True)
    state = new_game(config, rng)

    selected: set[Card] = set()
    status_extra = ""
    ai_delay_ms = 0
    back_img = card_back()

    # Menu buttons
    btn_p2 = Button(pygame.Rect(WINDOW_W // 2 - 200, 260, 160, 48), "双人")
    btn_p3 = Button(pygame.Rect(WINDOW_W // 2 + 40, 260, 160, 48), "三人 FFA")
    btn_swap = Button(pygame.Rect(WINDOW_W // 2 - 100, 340, 200, 48), "换牌：开")
    btn_start = Button(pygame.Rect(WINDOW_W // 2 - 100, 430, 200, 56), "开始游戏")

    # Play buttons
    btn_confirm = Button(pygame.Rect(WINDOW_W - 220, HAND_Y - 60, 180, 44), "确认换牌")
    btn_play = Button(pygame.Rect(WINDOW_W - 220, HAND_Y - 60, 180, 44), "出牌")
    btn_pass = Button(pygame.Rect(WINDOW_W - 220, HAND_Y - 120, 180, 44), "过")
    btn_restart = Button(pygame.Rect(WINDOW_W - 300, 14, 130, 42), "再来一局")
    btn_menu = Button(pygame.Rect(WINDOW_W - 160, 14, 140, 42), "返回菜单")

    def apply_ai_swaps() -> None:
        nonlocal state
        if state.phase is not Phase.SWAP:
            return
        for seat in state.config.seats:
            if seat == state.config.human_seat:
                continue
            if state.swap_offers[seat] is None:
                state = apply(state, seat, choose_action(state, seat), rng)

    def start_game() -> None:
        nonlocal config, state, scene, status_extra, ai_delay_ms
        config = GameConfig(num_players=menu_players, swap_enabled=menu_swap)
        state = new_game(config, rng)
        apply_ai_swaps()
        selected.clear()
        status_extra = ""
        ai_delay_ms = 450 if state.phase is Phase.PLAY and state.current != config.human_seat else 0
        scene = "play"
        btn_confirm.label = f"确认换牌({config.swap_count})"
        btn_swap.label = f"换牌：{'开' if menu_swap else '关'}"

    def restart_round() -> None:
        nonlocal state, status_extra, ai_delay_ms
        state = new_game(config, rng)
        apply_ai_swaps()
        selected.clear()
        status_extra = ""
        ai_delay_ms = 450 if state.phase is Phase.PLAY and state.current != config.human_seat else 0

    def go_menu() -> None:
        nonlocal scene, status_extra
        scene = "menu"
        selected.clear()
        status_extra = ""

    def wants_restart(event: pygame.event.Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_r, pygame.K_F5):
            return True
        if event.type == pygame.TEXTINPUT and event.text.lower() == "r":
            return True
        return False

    def after_human_move() -> None:
        nonlocal ai_delay_ms
        if state.phase is Phase.PLAY and state.current != config.human_seat:
            ai_delay_ms = 450

    running = True
    while running:
        dt = clock.tick(FPS)
        human = config.human_seat

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            if scene == "menu":
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    pos = event.pos
                    if btn_p2.hit(pos):
                        menu_players = 2
                    elif btn_p3.hit(pos):
                        menu_players = 3
                    elif btn_swap.hit(pos):
                        menu_swap = not menu_swap
                        btn_swap.label = f"换牌：{'开' if menu_swap else '关'}"
                    elif btn_start.hit(pos):
                        start_game()
                continue

            # play scene
            if wants_restart(event):
                restart_round()
                continue
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                go_menu()
                continue
            if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
                continue

            pos = event.pos
            if btn_menu.hit(pos):
                go_menu()
                continue
            if btn_restart.hit(pos):
                restart_round()
                continue

            hand = state.hands[human]
            rects = hand_layout(len(hand), HAND_Y)
            clicked = None
            for card, rect in reversed(list(zip(hand, rects, strict=True))):
                r = rect.move(0, -SELECT_LIFT if card in selected else 0)
                if r.collidepoint(pos):
                    clicked = card
                    break
            if clicked is not None and state.phase is not Phase.END:
                if clicked in selected:
                    selected.discard(clicked)
                else:
                    selected.add(clicked)
                continue

            if state.phase is Phase.SWAP and btn_confirm.hit(pos):
                need = config.swap_count
                if len(selected) != need:
                    status_extra = f"请正好选择 {need} 张"
                else:
                    try:
                        state = apply(state, human, SwapAction(tuple(selected)), rng)
                        selected.clear()
                        status_extra = ""
                        after_human_move()
                    except IllegalMove as exc:
                        status_extra = str(exc)
            elif state.phase is Phase.PLAY and state.current == human:
                if btn_play.hit(pos):
                    if not selected:
                        status_extra = "请先选牌"
                    else:
                        combo = classify(list(selected))
                        if combo is None:
                            status_extra = "选中的牌不能组成合法牌型"
                        else:
                            try:
                                state = apply(state, human, PlayAction(combo), rng)
                                selected.clear()
                                status_extra = ""
                                after_human_move()
                            except IllegalMove as exc:
                                status_extra = str(exc)
                elif btn_pass.hit(pos):
                    try:
                        state = apply(state, human, PassAction(), rng)
                        selected.clear()
                        status_extra = ""
                        after_human_move()
                    except IllegalMove as exc:
                        status_extra = str(exc)

        # AI turns
        if scene == "play" and state.phase is Phase.PLAY and state.winner is None:
            if state.current != human:
                if ai_delay_ms > 0:
                    ai_delay_ms -= dt
                else:
                    seat = state.current
                    state = apply(state, seat, choose_action(state, seat), rng)
                    if state.phase is Phase.PLAY and state.current != human:
                        ai_delay_ms = 350
                    selected.clear()

        # Draw
        screen.fill(BG)

        if scene == "menu":
            pygame.draw.rect(screen, PANEL, (0, 0, WINDOW_W, 70))
            title = big.render("Rushhand", True, WHITE)
            screen.blit(title, title.get_rect(center=(WINDOW_W // 2, 36)))
            sub = font.render("跑得快 · 自由混战", True, MUTED)
            screen.blit(sub, sub.get_rect(center=(WINDOW_W // 2, 180)))

            hint = font.render("人数", True, MUTED)
            screen.blit(hint, hint.get_rect(center=(WINDOW_W // 2, 230)))
            btn_p2.draw(screen, font, active=menu_players == 2)
            btn_p3.draw(screen, font, active=menu_players == 3)
            btn_swap.draw(screen, font, active=menu_swap)
            detail = small.render(
                f"全副 54 张 · {'各 18' if menu_players == 3 else '各 27'}"
                + (f" · 换{3 if menu_players == 3 else 5}张顺时针" if menu_swap else " · 不换牌"),
                True,
                MUTED,
            )
            screen.blit(detail, detail.get_rect(center=(WINDOW_W // 2, 400)))
            btn_start.draw(screen, font)
            pygame.display.flip()
            continue

        # Play HUD
        pygame.draw.rect(screen, PANEL, (0, 0, WINDOW_W, 70))
        title = big.render("Rushhand", True, WHITE)
        screen.blit(title, (24, 14))
        mode = small.render(
            f"{'三人' if config.num_players == 3 else '双人'}"
            + (" · 换牌" if config.swap_enabled else ""),
            True,
            MUTED,
        )
        screen.blit(mode, (200, 12))
        msg = font.render(state.message, True, WHITE)
        screen.blit(msg, (200, 34))
        if status_extra:
            screen.blit(font.render(status_extra, True, ACCENT), (520, 34))

        btn_restart.draw(screen, font)
        btn_menu.draw(screen, font)

        # Opponents
        opps = opponent_seats(config)
        if len(opps) == 1:
            positions = [(WINDOW_W // 2, 100)]
        else:
            positions = [(WINDOW_W // 4, 100), (3 * WINDOW_W // 4, 100)]

        for seat, (cx, cy) in zip(opps, positions, strict=False):
            n = len(state.hands[seat])
            active = state.phase is Phase.PLAY and state.current == seat
            label_color = ACCENT if active else MUTED
            name = seat_label(state, seat)
            tag = f"{name} · {n} 张" + (" · 出牌中" if active else "")
            lab = font.render(tag, True, label_color)
            screen.blit(lab, lab.get_rect(center=(cx, cy - 18)))
            if active:
                pygame.draw.circle(screen, ACCENT, (cx - lab.get_width() // 2 - 14, cy - 18), 6)
            backs = hand_layout(min(n, 18), cy, center_x=cx, max_width=420)
            for rect in backs:
                screen.blit(back_img, rect.topleft)

        # Table
        table_label = font.render("桌面", True, MUTED)
        screen.blit(table_label, (24, TABLE_Y - 36))
        if state.table is not None:
            cards = list(state.table.cards)
            rects = hand_layout(len(cards), TABLE_Y, max_width=700)
            for card, rect in zip(cards, rects, strict=True):
                screen.blit(card_face(card, font, small), rect.topleft)
            owner = (
                seat_label(state, state.table_owner)
                if state.table_owner is not None
                else "?"
            )
            kind = small.render(f"{state.table.kind.value} · {owner}", True, MUTED)
            screen.blit(kind, kind.get_rect(center=(WINDOW_W // 2, TABLE_Y + CARD_H + 12)))
        else:
            hint = font.render("（空 · 自由出牌）", True, MUTED)
            screen.blit(hint, hint.get_rect(center=(WINDOW_W // 2, TABLE_Y + 40)))

        # Human hand
        hand = state.hands[human]
        human_active = (
            (state.phase is Phase.PLAY and state.current == human)
            or state.phase is Phase.SWAP
        )
        you = font.render(
            "你" + (" · 行动中" if human_active and state.phase is Phase.PLAY else ""),
            True,
            ACCENT if human_active else MUTED,
        )
        screen.blit(you, (24, HAND_Y - 36))
        rects = hand_layout(len(hand), HAND_Y)
        for card, rect in zip(hand, rects, strict=True):
            y_off = -SELECT_LIFT if card in selected else 0
            screen.blit(card_face(card, font, small), (rect.x, rect.y + y_off))

        need = config.swap_count
        if state.phase is Phase.SWAP:
            sel_info = small.render(
                f"已选 {len(selected)}/{need} · 传给下家",
                True,
                ACCENT if len(selected) == need else MUTED,
            )
        else:
            sel_info = small.render(f"已选 {len(selected)} 张", True, MUTED)
        screen.blit(sel_info, (24, HAND_Y - 18))

        if state.phase is Phase.SWAP:
            btn_confirm.draw(screen, font, enabled=len(selected) == need)
        elif state.phase is Phase.PLAY and state.current == human:
            btn_play.draw(screen, font, enabled=bool(selected))
            btn_pass.draw(screen, font, enabled=state.table is not None)

        if state.phase is Phase.END:
            overlay = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 130))
            screen.blit(overlay, (0, 0))
            end = big.render(state.message, True, WHITE)
            screen.blit(end, end.get_rect(center=(WINDOW_W // 2, WINDOW_H // 2 - 30)))
            tip = font.render("再来一局 / 返回菜单 / F5", True, MUTED)
            screen.blit(tip, tip.get_rect(center=(WINDOW_W // 2, WINDOW_H // 2 + 20)))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
