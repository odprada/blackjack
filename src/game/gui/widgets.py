"""Clickable buttons."""

import pygame

from .config import (
    BUTTON_DISABLED,
    BUTTON_GOLD,
    BUTTON_PALETTES,
    BUTTON_SHADOW,
    BUTTON_TEXT_COLOR,
    BUTTON_TEXT_DISABLED,
)
from .layout import Layout


class Button:
    """A button that triggers a named action."""
    def __init__(self, action: str, label: str, rect: pygame.Rect, layout: Layout) -> None:
        """Store the action, label, position and layout."""
        self.action: str = action
        self.label: str = label
        self.rect: pygame.Rect = rect
        self.layout: Layout = layout

    def draw(self, screen: pygame.Surface, font: pygame.font.Font, mouse_pos: tuple[int, int], mouse_down: bool, enabled: bool) -> None:
        """Draw the button in its enabled, hovered or pressed state."""
        L = self.layout
        hover = enabled and self.rect.collidepoint(mouse_pos)
        pressed = hover and mouse_down
        action = self.action.split(":", 1)[0]
        base: tuple[int, ...]
        highlight: tuple[int, ...]
        shade: tuple[int, ...]
        base, highlight, shade = BUTTON_PALETTES.get(action, BUTTON_PALETTES["default"])
        if not enabled:
            base = BUTTON_DISABLED
            highlight = (62, 70, 59)
            shade = (34, 42, 35)
            text_color = BUTTON_TEXT_DISABLED
        else:
            text_color = BUTTON_TEXT_COLOR
            if hover:
                base = tuple(min(255, c + 12) for c in base)
                highlight = tuple(min(255, c + 12) for c in highlight)

        face = self.rect.move(0, L.button_press if pressed else 0)
        shadow = self.rect.move(0, L.button_depth)
        pygame.draw.rect(screen, BUTTON_SHADOW, shadow, border_radius=L.button_radius + 3)
        pygame.draw.rect(screen, BUTTON_GOLD, face.inflate(3, 3), border_radius=L.button_radius + 3)
        pygame.draw.rect(screen, shade, face, border_radius=L.button_radius)

        inner = face.inflate(-4, -4)
        if inner.width > 0 and inner.height > 0:
            gradient = pygame.Surface(inner.size, pygame.SRCALPHA)
            for y in range(inner.height):
                t = y / max(1, inner.height - 1)
                color = tuple(round(highlight[i] * (1 - t) + base[i] * t) for i in range(3))
                pygame.draw.line(gradient, (*color, 255), (0, y), (inner.width, y))
            screen.blit(gradient, inner.topleft)
            pygame.draw.rect(screen, tuple(min(255, c + 22) for c in highlight),
                             inner, width=1, border_radius=max(2, L.button_radius - 3))

        text = font.render(self.label, True, text_color)
        screen.blit(text, text.get_rect(center=face.center))
