import random
from effects import get_functional
import sprites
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
    """Load each category atlas once, retaining the original pixel UV coordinates."""
    texture = {}
    atlases = {}
    def atlas(filename):
        if filename not in atlases:
            atlases[filename] = pygame.image.load(asset_path / 'textures' / filename).convert_alpha()
        return atlases[filename]
    for name in sprite_config['simple']:
        texture[name] = sprites.Sprite(atlas(name + '.bmp'))
    for name, spec in sprite_config['animated'].items():
        texture[name] = sprites.AnimatedSprite(atlas(spec['file']), spec['uvs'], spec['wh'], spec.get('ft', -1))
    for sheet_name in sprite_config['spritesheets']:
        image = atlas(sheet_name + '.bmp')
        for name, (uv, wh) in sprite_config['sheet_static'].get(sheet_name, {}).items():
            texture[name] = sprites.Sprite(image, uv, wh)
        for name, spec in sprite_config['sheet_animated'].get(sheet_name, {}).items():
            texture[name] = sprites.AnimatedSprite(image, spec['uvs'], spec['wh'], spec.get('ft', -1))
    return texture
