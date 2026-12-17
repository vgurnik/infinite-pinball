"""Run checkpoints. Active rounds resume from their beginning, as before."""
import os
import pickle
from copy import deepcopy
from field import Field
from inventory import PlayerInventory, InventoryItem
import game_context
import game_objects
import effects

# Values changed by cards and permanent upgrades during a run.
RUN_CONFIG = (
    'balls', 'base_award', 'extra_award_per_order', 'extra_award_per_ball',
    'charge_bonus', 'interest_rate', 'interest_cap', 'reroll_next',
    'inventory_size', 'shop_size', 'rarities', 'shop_items', 'objects_settings',
)


def _read(path):
    try:
        with open(path, 'rb') as file:
            data = pickle.load(file)
        return data if isinstance(data, dict) else None
    except (OSError, EOFError, pickle.UnpicklingError, ValueError, TypeError):
        return None


def _write(path, data):
    # A failed/interrupted write must not destroy the previous checkpoint.
    temporary = str(path) + '.tmp'
    with open(temporary, 'wb') as file:
        pickle.dump(data, file)
    os.replace(temporary, path)


def save_pref():
    game = game_context.game
    _write(game.config.pref_path, {
        'lang': game.config.lang, 'res': game.screen_size,
        'fs': game.config.fullscreen, 'debug': game.debug_mode,
    })


def load_pref(game):
    pref = _read(game.config.pref_path)
    if pref is None:
        return
    lang = pref.get('lang', game.config.lang)
    if lang in game.config.langs:
        game.config.lang = lang
    resolution = pref.get('res', game.screen_size)
    if (isinstance(resolution, (tuple, list)) and len(resolution) == 2
            and all(isinstance(value, int) and value > 0 for value in resolution)):
        game.screen_size = tuple(resolution)
        if game.screen_size not in game.config.resolutions:
            game.config.resolutions.append(game.screen_size)
    game.config.fullscreen = bool(pref.get('fs', game.config.fullscreen))
    game.debug_mode = bool(pref.get('debug', game.debug_mode))


def _effect_state(effects):
    return [{key: deepcopy(value) for key, value in effect.items()
             if key not in ('effect', 'negative_effect')} for effect in effects]


def save(delete=False):
    game = game_context.game
    if delete:
        try:
            os.remove(game.config.save_path)
        except FileNotFoundError:
            pass
        return
    field = []
    for obj in game.field.objects:
        kind = obj.shape.type
        class_name = next(name for name, config in game.config.objects_settings[kind].items()
                          if config['name'] == obj.config['name'])
        field.append({
            'type': kind, 'class': class_name, 'pos': tuple(obj.config['pos']),
            'is_left': getattr(obj, 'is_left', False),
            'flags': obj.flags, 'effects': _effect_state(obj.effects),
            'elasticity': obj.shape.elasticity,
        })
    _write(game.config.save_path, {
        'version': 2, 'round': game.round, 'money': game.money,
        'flags': game.flags, 'mode': game.ui.mode,
        'score_needed': game.score_needed, 'reroll_cost': game.reroll_cost,
        'config': {key: getattr(game.config, key) for key in RUN_CONFIG},
        'inventory_size': game.inventory.max_size,
        'inventory': [{'properties': item.properties, 'flags': item.flags,
                       'effects': _effect_state(item.effects)} for item in game.inventory.items],
        'balls': [ball.config['name'] for ball in game.field.balls], 'field': field,
    })


def load():
    game = game_context.game
    data = _read(game.config.save_path)
    if data is None:
        return False
    round_number = data.get('round', 0)
    if not isinstance(round_number, int) or round_number < 0:
        return False
    # Start from clean defaults even when returning to the menu repeatedly.
    from config import Config
    game.config = Config(game.config)
    modern = data.get('version') == 2
    if modern:
        for key in RUN_CONFIG:
            if key in data.get('config', {}):
                setattr(game.config, key, data['config'][key])
    game.round = round_number
    game.money = data.get('money', 0)
    game.flags = game.config.start_flags.copy()
    game.score_needed = data.get('score_needed', game.config.score_for_round(game.round))
    from ui import Ui
    game.ui = Ui()
    game.ui.change_mode(data.get('mode', 'round'))
    board = data.get('field')
    game.field = Field(board_objects=board if modern else None)
    if modern:
        for obj, state in zip(game.field.objects, board):
            obj.flags = state['flags']
            obj.shape.elasticity = state['elasticity']
            obj.effects = [dict(saved, effect=effects.get_object_function(saved['name']))
                           for saved in state['effects']]
    game.inventory = PlayerInventory()
    if modern:
        game.inventory.max_size = data.get('inventory_size', game.config.inventory_size)
    for saved in data.get('inventory', []):
        if modern:
            properties = saved['properties']
        else:
            properties = next((item for kind in ('card', 'buildable')
                               for item in game.config.shop_items[kind] if item['name'] == saved), None)
            if properties is None:
                continue
        buildable = None
        sprite = game.textures.get(properties.get('sprite'))
        if properties['type'] == 'buildable':
            definition = game.config.objects_settings[properties['object_type']][properties['class']]
            buildable = game.textures.get(definition['texture'])
            sprite = game.textures.get('buildable_pack')
        item = InventoryItem(properties, sprite, for_buildable=buildable)
        if modern:
            item.properties = deepcopy(properties)
            item.flags = saved['flags']
            for effect, state in zip(item.effects, saved['effects']):
                effect.update(state)
            # Effects are already represented in the saved run state.
            game.inventory.items.append(item)
        else:
            game.inventory.add_item(item)
    game.inventory.recalculate_targets()
    game.flags.update(data.get('flags', {}))
    game.reroll_cost = data.get('reroll_cost', game.flags['reroll_start_cost'])
    game.field.balls.clear()
    for ball_name in data.get('balls', []):
        definition = next((config for config in game.config.objects_settings['ball'].values()
                           if config['name'] == ball_name), None)
        if definition is not None:
            game.field.balls.append(game_objects.Ball(definition, game.config.ball_start,
                                                       game.textures.get(definition['texture'])))
    from round import PinballRound
    game.round_instance = PinballRound()
    return True
