"""Render real game screens with isolated saves for visual review (no desktop needed)."""
import os
import sys
import random
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['APPDATA'] = str(ROOT / '.design-preview')
import pygame
import game_context
import game as game_module
import screens
from game import PinballGame
from field import Field
from ui import Ui
from round import PinballRound
from inventory import PlayerInventory, InventoryItem
import design

OUT = ROOT / 'docs/design'
OUT.mkdir(parents=True, exist_ok=True)


class Captured(Exception):
    pass


def capture(name):
    def draw(surface):
        pygame.image.save(surface, OUT / (name + '.png'))
        raise Captured()
    return draw


game = PinballGame()
random.seed(22)
if game.screen_size not in game.config.resolutions:
    game.config.resolutions.append(game.screen_size)
game_context.game = game
game.config.lang = 'ru'
game.field = Field()
game.ui = Ui()
game.inventory = PlayerInventory()
game.round_instance = PinballRound()
game.money = 350
for key in ('shield_card', 'slowmo', 'goldball_card'):
    item = next(item for item in game.config.shop_items['card'] if item.get('sprite') == key)
    game.inventory.add_item(InventoryItem(item, game.textures[key]))

for lang in ('ru','en'):
    game.config.lang = lang
    game.ui = Ui()
    game.round_instance.ui = game.ui
    game.ui.mode = 'round'
    game.round_instance.recharge()
    game.round_instance.score = 250
    game.inventory.update(1)
    import round as round_module
    round_module.display_screen = capture('table-' + lang)
    try:
        game.round_instance.draw(0)
    except Captured:
        pass
    game_module.display_screen = capture('shop-' + lang)
    try:
        game.shop_screen()
    except Captured:
        pass
    screens.display_screen = capture('menu-' + lang)
    try:
        screens.overlay_menu(game.screen, 'ui.text.main', ['ui.button.start','ui.button.settings','ui.button.exit'])
    except Captured:
        pass
    screens.display_screen = capture('settings-' + lang)
    try:
        screens.settings_menu()
    except Captured:
        pass

surface = pygame.Surface((1280, 1190))
design.background(surface)
for i, item in enumerate(game.config.shop_items['card'] + game.config.shop_items['immediate']):
    card = InventoryItem(item, game.textures.get(item.get('sprite')), (15 + i % 10 * 126, 15 + i // 10 * 194))
    card.draw(surface)
pygame.image.save(surface, OUT / 'cards.png')
storyboard = pygame.Surface((1280, 900))
design.background(storyboard)
for row, name in enumerate(('card_pack_opening','object_pack_opening','epic_pack_opening')):
    for frame, sprite in enumerate(game.textures[name].sprites):
        rect = pygame.Rect(10 + frame*180, row*300 + 22, 120, 180)
        sprite.draw(storyboard, rect.topleft, rect.size)
        design.label(storyboard, str(frame+1), (rect.centerx, rect.bottom+18), 18, design.MUTED, True)
pygame.image.save(storyboard, OUT / 'packs-opening.png')
pygame.quit()
print(f'Previews saved to {OUT}')
