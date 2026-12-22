from pathlib import Path

import pygame


def load_image(path: Path, size: tuple[int, int]) -> pygame.Surface:
    image = pygame.image.load(str(path)).convert_alpha()
    return pygame.transform.smoothscale(image, size)


def load_mat(path: Path, size: tuple[int, int]) -> pygame.Surface:
    image = pygame.image.load(str(path)).convert()
    return pygame.transform.smoothscale(image, size)
