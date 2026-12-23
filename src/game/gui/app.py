"""Window setup and the main loop."""

import ctypes
import sys

import pygame

from .config import CAPTION, FPS
from .game import Game
from .layout import Layout, choose_scale

import logging

logger = logging.getLogger(__name__)


def main() -> None:
    """Open the window and run the game until it is closed."""
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    logger.info("Starting Blackjack")

    pygame.init()
    arrow_cursor = pygame.cursors.Cursor(pygame.SYSTEM_CURSOR_ARROW)
    hand_cursor = pygame.cursors.Cursor(pygame.SYSTEM_CURSOR_HAND)
    current_cursor = arrow_cursor
    pygame.mouse.set_cursor(arrow_cursor)
    layout = Layout(choose_scale())
    screen = pygame.display.set_mode(layout.window)
    pygame.display.set_caption(CAPTION)
    clock = pygame.time.Clock()
    game = Game(layout)
    running = True

    while running:
        now = pygame.time.get_ticks()
        for event in pygame.event.get():
            action = None
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for button in game.buttons():
                    if button.rect.collidepoint(event.pos):
                        action = button.action
            elif event.type == pygame.KEYDOWN:
                action = game.key_actions().get(event.key)
            if action in game.enabled_actions():
                game.handle(action, now)

        game.update(now)
        mouse_pos = pygame.mouse.get_pos()
        enabled = game.enabled_actions()

        hovering = any(
            button.rect.collidepoint(mouse_pos) and button.action in enabled
            for button in game.buttons()
        )

        new_cursor = hand_cursor if hovering else arrow_cursor

        if new_cursor != current_cursor:
            pygame.mouse.set_cursor(new_cursor)
        current_cursor = new_cursor
        game.draw(screen, pygame.mouse.get_pos(), pygame.mouse.get_pressed()[0], now)
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()
