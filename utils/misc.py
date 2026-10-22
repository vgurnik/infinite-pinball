import random
from effects import get_functional
import sprites
import json
import pygame
from config import asset_path


def _is_allowed(card):
    """check if the item is allowed to show up in the current game state"""
    _allowed = [{
        "eval": get_functional(functonal["name"]),
        "params": functonal.get("params", [])
    } for functonal in card.get("functional", [])]
    if len(_allowed) == 0:
        return True
    for func in _allowed:
        if not func["eval"](*func["params"]):
            return False
    return True


def choose_items(count, pool, rarity_scoring, unique=True, exclude_pool=None):
    rarity_pools = {rarity: [] for rarity in rarity_scoring}
    for item in pool:
        if item["rarity"] in rarity_scoring and _is_allowed(item) and item["name"] not in (exclude_pool or []):
            rarity_pools[item["rarity"]].append(item)
    for rarity in list(rarity_pools.keys()):
        if len(rarity_pools[rarity]) == 0:
            del rarity_pools[rarity]
    weights = [rarity_scoring[rarity]["value"] for rarity in rarity_pools]
    weights = [sum(weights[:i])/sum(weights) for i in range(1, len(weights)+1)]
    items = []
    for _ in range(count):
        rnd = random.random()
        for i, w in enumerate(weights):
            if rnd <= w:
                rarity = list(rarity_pools.keys())[i]
                break
        items.append(random.choice(rarity_pools[rarity]))
        if unique:
            rarity_pools[rarity].remove(items[-1])
            if len(rarity_pools[rarity]) == 0:
                del rarity_pools[rarity]
                weights = [rarity_scoring[rarity]["value"] for rarity in rarity_pools.keys()]
                if len(weights) == 0:
                    return items
                weights = [sum(weights[:i])/sum(weights) for i in range(1, len(weights)+1)]
    return items


def load_textures(sprite_config):
    # The design manifest replaces every legacy sprite, preserving its public name.
    # Original BMPs remain in assets/textures as historical source material.
    texture = {}
    design_dir = asset_path / 'design'
    with open(design_dir / 'manifest.json', encoding='utf-8') as file:
        design_assets = json.load(file)
    for name, spec in design_assets.items():
        image = pygame.image.load(design_dir / 'textures' / spec['file']).convert_alpha()
        if 'uvs' in spec:
            texture[name] = sprites.AnimatedSprite(image, spec['uvs'], spec['wh'], spec.get('ft', -1))
        else:
            texture[name] = sprites.Sprite(image)
    expected = set(sprite_config['simple']) | set(sprite_config['animated'])
    for section in ('sheet_static', 'sheet_animated'):
        for sheet in sprite_config[section].values():
            expected.update(sheet)
    missing = expected - texture.keys()
    if missing:
        raise ValueError('Design manifest is missing sprites: ' + ', '.join(sorted(missing)))
    return texture
