import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'

import pygame
import pytest
import game_context
from game import PinballGame
from field import Field
from ui import Ui
from inventory import PlayerInventory
from round import PinballRound

@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.setenv('APPDATA', str(tmp_path))
    instance = PinballGame()
    monkeypatch.setattr(game_context, 'game', instance)
    instance.field = Field()
    instance.ui = Ui()
    instance.inventory = PlayerInventory()
    instance.round_instance = PinballRound()
    pygame.event.clear()
    yield instance
    pygame.quit()
