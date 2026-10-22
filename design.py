"""Observatory art direction. Cached artwork and resolution-independent UI chrome."""
from functools import lru_cache
import pygame
from config import asset_path, fontfile

INK = (9, 15, 30)
PANEL = (17, 28, 47)
EDGE = (53, 77, 99)
TEXT = (229, 237, 242)
MUTED = (142, 164, 184)
CYAN = (92, 222, 220)
GOLD = (241, 194, 111)
VIOLET = (174, 147, 232)
RED = (235, 119, 139)
RARITY = {'common': MUTED, 'uncommon': CYAN, 'rare': GOLD, 'epic': VIOLET, 'negative': RED}


def font(size):
    return pygame.font.Font(fontfile, size)


@lru_cache(maxsize=256)
def lettering(text, size, color):
    # Cache surfaces, not native Font handles: pygame.quit invalidates the latter.
    return font(size).render(text, True, color)


def reset_resources():
    """Font handles belong to one SDL lifetime; never reuse them after pygame.quit()."""
    backdrop.cache_clear()
    button_texture.cache_clear()
    lettering.cache_clear()


def label(surface, text, pos, size=20, color=TEXT, center=False):
    image = lettering(str(text), size, tuple(color))
    surface.blit(image, image.get_rect(center=pos) if center else pos)


@lru_cache(maxsize=8)
def backdrop(size):
    image = pygame.image.load(asset_path / 'design/source/observatory.png').convert()
    return pygame.transform.smoothscale(image, size)


def background(surface):
    surface.blit(backdrop(surface.get_size()), (0, 0))


def panel(surface, rect, accent=EDGE, radius=14):
    rect = pygame.Rect(rect)
    pygame.draw.rect(surface, (4, 9, 20), rect.move(0, 4), border_radius=radius)
    pygame.draw.rect(surface, PANEL, rect, border_radius=radius)
    pygame.draw.rect(surface, accent, rect, 1, border_radius=radius)
    pygame.draw.line(surface, (37, 53, 73), (rect.x + 15, rect.y + 2), (rect.right - 15, rect.y + 2))


@lru_cache(maxsize=64)
def button_texture(size, accent, hovered, pressed, disabled):
    result = pygame.Surface(size, pygame.SRCALPHA)
    rect = result.get_rect().inflate(-2, -2)
    fill = (35, 54, 72) if hovered else (23, 38, 57)
    if pressed:
        fill = (13, 25, 42)
    if disabled:
        accent, fill = EDGE, (22, 29, 41)
    pygame.draw.rect(result, fill, rect, border_radius=9)
    pygame.draw.rect(result, accent, rect, 2 if hovered else 1, border_radius=9)
    pygame.draw.line(result, accent, (12, size[1] - 5), (size[0] - 12, size[1] - 5))
    return result


def shop_chrome(surface):
    from utils.text import loc
    for rect, key, accent in [((340, 125, 330, 205), 'design.components', CYAN),
                               ((700, 125, 530, 205), 'design.cards', VIOLET),
                               ((340, 365, 330, 205), 'design.upgrades', GOLD),
                               ((700, 365, 530, 205), 'design.packs', CYAN)]:
        panel(surface, rect)
        label(surface, loc(key), (rect[0] + 16, rect[1] - 28), 19, accent)


def menu_chrome(surface, title, main=False):
    background(surface)
    if main:
        # The orbital insignia is deliberately geometric so it stays crisp at every resolution.
        pygame.draw.ellipse(surface, EDGE, (504, 49, 272, 88), 1)
        pygame.draw.ellipse(surface, CYAN, (553, 36, 174, 114), 2)
        pygame.draw.circle(surface, GOLD, (722, 92), 7)
        label(surface, 'INFINITE PINBALL', (640, 181), 58, TEXT, True)
        from utils.text import loc
        label(surface, loc('design.subtitle'), (640, 225), 21, MUTED, True)
    else:
        label(surface, title, (640, 165), 42, TEXT, True)
    if main:
        panel(surface, (435, 267, 410, 255))
    from utils.text import loc
    label(surface, loc('design.menu_hint'), (640, 667), 17, MUTED, True)
