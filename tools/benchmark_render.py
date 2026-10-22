"""Uncapped CPU render benchmark with isolated saves and a reproducible game scene."""
import os
import sys
import json
import time
import statistics
import argparse
import cProfile
import pstats
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if '--window' not in sys.argv:
    os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['APPDATA'] = str(ROOT / '.design-preview/benchmark')
import pygame
import game_context
from game import PinballGame
from field import Field
from ui import Ui
from round import PinballRound
from inventory import PlayerInventory, InventoryItem

parser = argparse.ArgumentParser()
parser.add_argument('--output', default='.design-preview/benchmark.json')
parser.add_argument('--frames', type=int, default=180)
parser.add_argument('--window', action='store_true')
args = parser.parse_args()
game = PinballGame()
game_context.game = game
game.field, game.ui, game.inventory = Field(), Ui(), PlayerInventory()
game.round_instance = PinballRound()
game.round_instance.recharge()
game.round_instance.score = 250
for name in ('shield_card', 'slowmo', 'goldball_card', 'platinum', 'ticket'):
    props = next(item for item in game.config.shop_items['card'] if item.get('sprite') == name)
    game.inventory.items.append(InventoryItem(props, game.textures[name]))
game.inventory.recalculate_targets()
game.inventory.update(1)
for _ in range(15):
    game.round_instance.draw(0)
samples = []
for i in range(args.frames):
    pygame.event.pump()
    game.field.left_flipper.body.angle = (i % 60 - 30) * .0174533
    start = time.perf_counter()
    game.round_instance.draw(0)
    samples.append((time.perf_counter() - start) * 1000)
result = {'frames': len(samples), 'median_ms': statistics.median(samples),
          'p95_ms': sorted(samples)[int(len(samples)*.95)],
          'mean_ms': statistics.mean(samples), 'cpu_fps': 1000 / statistics.mean(samples),
          'video_driver': pygame.display.get_driver(), 'resolution': game.screen.get_size()}
Path(args.output).write_text(json.dumps(result, indent=2)+'\n')
profile = cProfile.Profile()
profile.enable()
for _ in range(30):
    game.round_instance.draw(0)
profile.disable()
pstats.Stats(profile).sort_stats('cumtime').print_stats(14)
print(json.dumps(result))
pygame.quit()
