"""Image loading helpers."""

from pathlib import Path

import pygame


def load_image(path: Path, size: tuple[int, int]) -> pygame.Surface:
    """Load an image with transparency and scale it to the given size."""
    image = pygame.image.load(str(path)).convert_alpha()
    return pygame.transform.smoothscale(image, size)


def load_mat(path: Path, size: tuple[int, int]) -> pygame.Surface:
    """Load an opaque table background and scale it to the given size."""
    image = pygame.image.load(str(path)).convert()
    return pygame.transform.smoothscale(image, size)
