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
