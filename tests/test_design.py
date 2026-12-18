"""Art coverage checks: every purchasable item must have a real texture."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame
import pytest
import game_context
from game import PinballGame
from utils.text import loc


@pytest.fixture
def design_game(tmp_path, monkeypatch):
    monkeypatch.setenv('APPDATA', str(tmp_path))
    instance = PinballGame()
    monkeypatch.setattr(game_context, 'game', instance)
    yield instance
    pygame.quit()


def test_catalog_has_art_and_localized_names(design_game):
    game = design_game
    for lang in ('ru', 'en'):
        game.config.lang = lang
        for group, items in game.config.shop_items.items():
            for item in items:
                if group != 'buildable':
                    assert item.get('sprite') in game.textures, item['name']
                assert loc(item['name']) != item['name'], (lang, item['name'])


def test_design_animation_frames_and_ball_transparency(design_game):
    game = design_game
    for name in ('card_pack_opening', 'object_pack_opening', 'epic_pack_opening', 'spring'):
        assert len(game.textures[name].sprites) == 7
    for name in ('ball', 'goldball', 'slimeball', 'luckyball', '8ball', '1up'):
        texture = game.textures[name].texture
        assert texture.get_at((0, 0)).a == 0
        assert texture.get_at(texture.get_rect().center).a == 255


def test_original_atlas_dimensions_and_shared_card_storage(design_game, monkeypatch):
    import json
    from config import asset_path
    from utils.misc import load_textures
    calls = []
    original = pygame.image.load
    def load(path):
        calls.append(str(path))
        return original(path)
    monkeypatch.setattr(pygame.image, 'load', load)
    config = json.loads((asset_path / 'config/sprites.json').read_text())
    textures = load_textures(config)
    assert len(calls) == len(set(calls))
    for filename, size in [('cards', (540, 480)), ('packs', (540, 360)),
                           ('balls', (32, 48)), ('field', (340, 360))]:
        assert original(asset_path / 'textures' / (filename + '.bmp')).get_size() == size
    for name in config['sheet_static']['cards']:
        assert textures[name].texture.get_size() == (60, 80)
        assert textures[name].texture.get_abs_parent().get_size() == (540, 480)


def test_sleeve_transparency_and_special_card_silhouettes(design_game):
    textures = design_game.textures
    assert 0 < textures['buildable_pack'].texture.get_at((30, 40)).a < 80
    for name in ('wrench', 'ticket', 'platinum', 'backpack'):
        assert textures[name].texture.get_at((0, 0)).a == 0
    # The bank card floats without a standard card-shaped backing.
    assert textures['platinum'].texture.get_at((30, 5)).a == 0
    assert textures['platinum'].texture.get_at((30, 40)).a == 255


def test_warm_render_does_not_recreate_fonts(design_game, monkeypatch):
    from field import Field
    from ui import Ui
    from inventory import PlayerInventory, InventoryItem
    from round import PinballRound
    import design
    game = design_game
    game.field, game.ui, game.inventory = Field(), Ui(), PlayerInventory()
    game.round_instance = PinballRound()
    for item in game.config.shop_items['card'][:5]:
        game.inventory.items.append(InventoryItem(item, game.textures[item['sprite']]))
    game.inventory.update(1)
    game.round_instance.draw(0)
    def unexpected_font(*args):
        raise AssertionError('Font created inside a warmed-up frame')
    monkeypatch.setattr(design, 'font', unexpected_font)
    for _ in range(3):
        game.round_instance.draw(0)


def test_pack_reveal_starts_after_tear_animation(design_game, monkeypatch):
    from field import Field
    from ui import Ui
    from inventory import PlayerInventory, PackInventory
    from round import PinballRound
    import screens
    game = design_game
    game.field, game.ui, game.inventory = Field(), Ui(), PlayerInventory()
    game.round_instance = PinballRound()
    phases = []
    monkeypatch.setattr(screens.AnimatedEffect, 'start', lambda *args: phases.append('tear'))
    original_draw = PackInventory.draw
    def draw(self, surface):
        phases.append('cards')
        original_draw(self, surface)
    monkeypatch.setattr(PackInventory, 'draw', draw)
    events = iter([[], [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)]])
    monkeypatch.setattr(pygame.event, 'get', lambda: next(events))
    monkeypatch.setattr(screens, 'display_screen', lambda surface: None)
    result = screens.open_pack(game.config.shop_items['card'][:2], pygame.Vector2(800, 380),
                               'oneof', 1, game.textures['card_pack_opening'])
    assert result == 'skip'
    assert phases[0] == 'tear'
    assert 'cards' in phases[1:]
