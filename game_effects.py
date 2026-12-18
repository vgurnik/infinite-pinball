import pygame
import design
from utils.text import multiline, loc, format_card_description
import utils.textures
from config import fontfile
import game_context


def aura(subject, color=None, seconds=.45):
    """Attach the pulse to the entity, so it follows movement, scaling and reordering."""
    subject.aura = (color or design.CYAN, pygame.time.get_ticks(), max(1, seconds * 1000))


def draw_aura(subject, surface):
    pulse = getattr(subject, 'aura', None)
    if not pulse:
        return
    color, start, duration = pulse
    phase = (pygame.time.get_ticks() - start) / duration
    if phase >= 1:
        subject.aura = None
        return
    pad = 3 + round(phase * 9)
    width = max(1, round(4 * (1 - phase)))
    if hasattr(subject, 'rect'):
        pygame.draw.rect(surface, color, subject.rect.inflate(2 * pad, 2 * pad), width, 5)
    else:
        pygame.draw.circle(surface, color, subject.body.position, subject.radius + pad, width)


class ContextWindow:
    def __init__(self, pos=(0, 0), item=None, visible=False):
        self.x, self.y = pos
        self.item = item
        self.visible = visible
        self.mode = 'text'

    def update(self, pos, mode, item):
        self.x, self.y = pos
        self.x += 10
        self.mode = mode
        self.item = item

    def set_visibility(self, visibility):
        self.visible = visibility

    def draw(self, surface):
        if not self.visible:
            return
        blocks = []
        if self.mode == 'description':
            description = format_card_description(loc(self.item.properties['description']),
                                                  self.item.effects, self.item.flags)
            blocks = [(loc(self.item.name), design.GOLD), (description, design.TEXT),
                      ('$' + str(self.item.properties['price']), design.GOLD)]
            rarity = self.item.properties.get('rarity')
            if rarity:
                spec = game_context.game.config.rarities[self.item.properties['type']][rarity]
                blocks.append((loc(spec['name']), design.RARITY.get(rarity, design.MUTED)))
        elif self.mode == 'sell':
            key = 'ui.text.sell+' if self.item >= 0 else 'ui.text.sell-'
            blocks = [(loc(key).format(abs(self.item)), design.GOLD)]
        else:
            blocks = [(loc(self.item), design.TEXT)]
        images = [design.lines(text, 22, color) for text, color in blocks]
        width = max(image.get_width() for image in images) + 20
        height = sum(image.get_height() for image in images) + 12 + 6 * len(images)
        x = max(0, min(self.x, surface.get_width() - width))
        y = max(0, min(self.y, surface.get_height() - height))
        design.panel(surface, (x, y, width, height), design.CYAN)
        offset = y + 9
        for image in images:
            surface.blit(image, (x + (width - image.get_width()) // 2, offset))
            offset += image.get_height() + 6


class BaseEffect:
    def __init__(self, pos, lifetime=1.0, image=None):
        self.x, self.y = pos
        self.lifetime = lifetime
        self.age = 0.0
        self.image = image
        self.rect = self.image.get_rect(center=(self.x, self.y)) if image is not None else pygame.Rect((0, 0), (0, 0))

    def is_dead(self):
        return self.age >= self.lifetime

    def update(self, dt):
        self.age += dt

    def draw(self, surface):
        alpha = max(0, int(255 * (1 - self.age / self.lifetime)))
        self.image.set_alpha(alpha)
        surface.blit(self.image, (self.rect.x, self.rect.y))


class HitEffect(BaseEffect):
    def __init__(self, pos, text, color, lifetime=1.0):
        super().__init__(pos, lifetime)
        self.text = text
        self.color = color
        self.image = design.lettering(self.text, 24, tuple(self.color)).copy()
        self.rect = self.image.get_rect(center=(self.x, self.y))

    def update(self, dt):
        self.age += dt
        self.y -= 30 * dt
        self.rect.center = (self.x, self.y)

class DisappearingItem(BaseEffect):
    def __init__(self, original_item, lifetime=1.0):
        super().__init__(original_item.pos, lifetime)
        self.item = original_item

    def draw(self, surface):
        alpha = max(0, int(255 * (1 - self.age / self.lifetime)))
        new_surface = pygame.Surface(self.item.card_size, pygame.SRCALPHA)
        new_surface.set_alpha(alpha)
        rect = pygame.Rect(0, 0, self.item.rect.width, self.item.rect.height)
        if self.item.sprite:
            self.item.sprite.draw(new_surface, rect.topleft, rect.size)
        else:
            # Draw a simple card background.
            match self.item.properties["type"]:
                case "immediate":
                    color = (255, 100, 100)
                case "buildable":
                    color = (100, 100, 255)
                case "pack":
                    color = (100, 255, 100)
                case _:
                    color = design.PANEL
            pygame.draw.rect(new_surface, color, rect)
            pygame.draw.rect(new_surface, design.EDGE, rect, 2)
            # Draw the item name centered at the top of the card.
            font = pygame.font.Font(fontfile, 20)
            text_surface = font.render(loc(self.item.name), False, design.TEXT)
            new_surface.blit(text_surface, ((rect.width - text_surface.get_width()) / 2, 5))
        surface.blit(new_surface, self.item.rect.topleft)


class AnimatedEffect:

    def __init__(self, display, screen_size):
        self.display = display
        self.screen_size = screen_size

    def start(self, screen, sprite, pos, size):
        clock = pygame.time.Clock()
        sprite.set_frame(0)
        frame = screen.copy()
        while True:
            dt = clock.tick(game_context.game.config.fps) / 1000
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    game_context.game.quit()
                if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                    return
            frame.blit(screen, (0, 0))
            if sprite.update(dt, end_stop=True):
                break
            sprite.draw(frame, pos, size)
            utils.textures.display_screen(frame)
