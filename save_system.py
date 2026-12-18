"""Atomic run snapshots. Only plain values cross the persistence boundary."""
import json
import math
import os
import pickle
import random
import time
import tempfile
from pathlib import Path

import effects
import game_context
from config import Config
from field import Field
from game_objects import Ball
from inventory import Inventory, InventoryItem, PlayerInventory

RUN_CONFIG = ('balls', 'base_award', 'extra_award_per_order', 'extra_award_per_ball',
              'charge_bonus', 'interest_rate', 'interest_cap', 'reroll_next',
              'inventory_size', 'shop_size', 'rarities')


class LegacyReader(pickle.Unpickler):
    def find_class(self, module, name):
        raise pickle.UnpicklingError('Only plain data is supported')


def _read(path):
    try:
        if Path(path).stat().st_size > 4_000_000:
            return None
        with open(path, 'rb') as file:
            data = LegacyReader(file).load() if file.peek(1)[:1] == b'\x80' else json.load(file)
        return data if isinstance(data, dict) else None
    except (OSError, EOFError, pickle.UnpicklingError, ValueError, TypeError, RecursionError, OverflowError):
        return None


def _write(path, data):
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf8', delete=False,
                                     dir=Path(path).parent, suffix='.tmp') as file:
        temporary = Path(file.name)
        json.dump(data, file, allow_nan=False, separators=(',', ':'))
    try:
        # Windows scanners sometimes keep a new file open for a few milliseconds.
        for delay in (.01, .04, .1, None):
            try:
                os.replace(temporary, path)
                return
            except PermissionError:
                if delay is None:
                    raise
                time.sleep(delay)
    finally:
        temporary.unlink(missing_ok=True)


def checkpoint(delete=False):
    """Keep playing on storage failure and surface it until a write succeeds."""
    game = game_context.game
    try:
        save(delete)
        game.save_failed = False
    except OSError:
        game.save_failed = True


def save_pref():
    game = game_context.game
    _write(game.config.pref_path, {
        'tutorial_seen': game.tutorial_seen, 'tutorial_pending': game.tutorial_pending,
        'lang': game.config.lang, 'res': game.screen_size,
        'fs': game.config.fullscreen, 'debug': game.debug_mode,
        'music_volume': game.config.music_volume, 'sfx_volume': game.config.sfx_volume,
    })


def load_pref(game):
    pref = _read(game.config.pref_path) or {}
    config = game.config
    game.tutorial_seen = bool(pref.get('tutorial_seen'))
    game.tutorial_pending = [stage for stage in ('round', 'shop', 'field_modification', 'boss')
                             if isinstance(pref.get('tutorial_pending'), list) and stage in pref['tutorial_pending']]
    if pref.get('lang') in config.langs:
        config.lang = pref['lang']
    res = pref.get('res')
    if (isinstance(res, (tuple, list)) and len(res) == 2
            and all(type(v) is int and 240 <= v <= 8192 for v in res)):
        game.screen_size = tuple(res)
        if game.screen_size not in config.resolutions:
            config.resolutions.append(game.screen_size)
    config.fullscreen = bool(pref.get('fs', config.fullscreen))
    game.debug_mode = bool(pref.get('debug', game.debug_mode))
    for key in ('music_volume', 'sfx_volume'):
        if type(pref.get(key)) is int and 0 <= pref[key] <= 100:
            setattr(config, key, pref[key])


def _state(obj):
    return dict(flags=obj.flags, effects=[
        {k: v for k, v in e.items() if k not in ('effect', 'negative_effect')} for e in obj.effects
    ])


def _item(item):
    return dict(_state(item), properties=item.properties, pos=tuple(item.target_position),
                active=item.active, duration=item.duration)


def _restore_item(data):
    props = data['properties']
    item = InventoryItem.from_catalog(props, data.get('pos', (0, 0)))
    item.properties.update(props)
    item.flags = data['flags']
    for effect, state in zip(item.effects, data['effects']):
        effect.update({k: v for k, v in state.items() if k not in ('effect', 'negative_effect')})
    item.active = data.get('active', False)
    item.duration = data.get('duration', 0)
    return item


def _physical(obj):
    b = obj.body
    return dict(_state(obj), name=obj.config['name'], pos=tuple(b.position), velocity=tuple(b.velocity),
                angle=b.angle, spin=b.angular_velocity, cooldown=obj.cooldown, timer=obj.cooldown_timer,
                disabled=obj.disabled, hits=obj.activations, elapsed=obj.activations_dt_accum, elasticity=obj.shape.elasticity)


def _restore_object(obj, state):
    obj.flags = state['flags']
    obj.effects = [dict(e, effect=effects.get_object_function(e['name'])) for e in state['effects']]
    obj.shape.elasticity = state['elasticity']
    if 'velocity' in state:
        obj.body.position = tuple(state['pos'])
        obj.body.velocity = tuple(state['velocity'])
        obj.body.angle = state['angle']
        obj.body.angular_velocity = state['spin']
        obj.cooldown, obj.cooldown_timer = state['cooldown'], state['timer']
        obj.activations, obj.activations_dt_accum = state['hits'], state['elapsed']
        obj.disabled = state.get('disabled', False)
        obj.update(0)
        if obj.shape.type == 'ball' and obj.flags.get('capture'):
            obj.shape.sensor = True


def _round_snapshot(r):
    # Queue and live balls share identities with the permanent stock, except split balls.
    def snapshot(ball):
        return dict(_physical(ball), index=r.field.balls.index(ball) if ball in r.field.balls else None)
    return dict(devices=r.state, history=r.sequences.history, score=r.score, streak=r.streak, streak_time=r.streak_time, launched=r.ball_launched, indicators=r.launch_indicators,
                gravity=tuple(r.field.space.gravity), shields=r.field.shield_count,
                gate=r.field.ramp_gate.sensor, ramp=r.field.ramp_recline.sensor,
                queue=[snapshot(b) for b in r.ball_queue], active=[snapshot(b) for b in r.active_balls],
                applied=[_item(c) for c in r.applied_cards.items])


def _ball(game, name):
    definition = next(d for d in game.config.objects_settings['ball'].values() if d['name'] == name)
    return Ball(definition, game.config.ball_start, game.textures[definition['texture']])


def _restore_round(game, state):
    r = game.round_instance
    f = game.field
    r.resuming = True
    r.state.update(state.get('devices', {}))
    r.sequences.history = state.get('history', {})
    r.score, r.ball_launched = state['score'], state['launched']
    r.launch_indicators = state['indicators']
    r.streak, r.streak_time = state.get('streak',0), state.get('streak_time',0)
    f.space.gravity = tuple(state['gravity'])
    f.shield_count = state['shields']
    f.shield.sensor = not f.shield_count
    f.ramp_gate.sensor, f.ramp_recline.sensor = state['gate'], state['ramp']
    r.ball_queue.clear()
    r.ball_queue_coords.clear()
    for key, target in [('active', r.active_balls), ('queue', r.ball_queue)]:
        for record in state[key]:
            index = record['index']
            ball = f.balls[index] if index is not None else _ball(game, record['name'])
            if ball in r.active_balls or ball in r.ball_queue:
                raise ValueError('Duplicate ball')
            if key == 'active':
                ball.activate(f.space)
            else:
                r.ball_queue_coords.append(record['pos'][1])
            _restore_object(ball, record)
            target.append(ball)
    for card in state['applied']:
        r.applied_cards.add_item(_restore_item(card))


def save(delete=False):
    game = game_context.game
    if delete:
        Path(game.config.save_path).unlink(missing_ok=True)
        return
    board = []
    for obj in game.field.objects:
        kind = obj.shape.type
        key = next(k for k, d in game.config.objects_settings[kind].items() if d['name'] == obj.config['name'])
        board.append({'type': kind, 'class': key, 'pos': obj.config['pos'],
                      'is_left': getattr(obj, 'is_left', False), 'angle': obj.body.angle, 'state': _physical(obj)})
    r = game.round_instance
    _write(game.config.save_path, {
        'boss': game.boss, 'stats': game.stats,
        'columns': game.inventory.layout(),
        'grid': [game.inventory.rows, game.inventory.columns, game.inventory.extra_slots],
        'version': 4, 'round': game.round, 'money': game.money, 'flags': game.flags, 'mode': game.ui.mode,
        'score_needed': game.score_needed, 'reroll_cost': game.reroll_cost,
        'config': {key: getattr(game.config, key) for key in RUN_CONFIG},
        'inventory_size': game.inventory.max_size, 'inventory': [_item(i) for i in game.inventory.items],
        'balls': [ball.config['name'] for ball in game.field.balls], 'field': board,
        'stock': [_physical(ball) for ball in game.field.balls],
        'shop': None if game.shop is None else [_item(i) for i in game.shop.items],
        'pack': game.pending_pack, 'last_score': r.score,
        'live': _round_snapshot(r) if r.running or r.resuming else None,
    })


def load():
    game = game_context.game
    data = _read(game.config.save_path)
    if not data:
        return False
    old = vars(game).copy()
    try:
        _restore(game, data)
        return True
    except (ValueError, TypeError, IndexError, KeyError, AttributeError, StopIteration,
            AssertionError, OverflowError, ImportError, ZeroDivisionError):
        vars(game).update(old)
        return False


def _restore(game, data):
    from ui import Ui
    from round import PinballRound
    version = data.get('version', 1)
    if version not in (1, 2, 3, 4) or type(data['round']) is not int or not 0 <= data['round'] <= 10000:
        raise ValueError('Invalid checkpoint')
    game.config = Config(game.config)
    game.round = data['round']
    game.money = data.get('money', 0)
    game.stats = dict(hits=0, best=0, score=0)
    game.stats.update(data.get('stats', {}))
    game.boss = data.get('boss')
    if version < 4 and (game.round + 1) % 3 == 0 and not data.get('live'):
        game.boss = random.choice(game.config.bosses)
    game.score_needed = data.get('score_needed') or game.config.score_for_round(game.round)
    game.flags = game.config.start_flags.copy()
    game.reroll_cost = data.get('reroll_cost', game.flags['reroll_start_cost'])
    if version >= 2:
        for key in RUN_CONFIG:
            if key in data['config']:
                setattr(game.config, key, data['config'][key])
    if not (0 <= game.config.balls <= 1000 and game.score_needed > 0 and
            all(math.isfinite(v) for v in (game.money, game.reroll_cost, game.score_needed))):
        raise ValueError('Invalid run values')
    game.ui = Ui()
    game.ui.change_mode(data.get('mode', 'round'))
    board = data['field'] if version >= 2 else None
    game.field = Field(board_objects=board)
    if board is not None:
        if not (game.field.left_flipper and game.field.right_flipper):
            raise ValueError('Incomplete table')
        for obj, record in zip(game.field.objects, board):
            _restore_object(obj, record.get('state', record))
    game.inventory = PlayerInventory()
    if 'grid' in data:
        rows, columns, extra = data['grid']
        if not all(type(v) is int for v in (rows, columns, extra)) or min(rows, columns) < 1:
            raise ValueError('Invalid grid')
        game.inventory.rows, game.inventory.columns, game.inventory.extra_slots = rows, columns, extra
    else:
        game.inventory.max_size = data.get('inventory_size', game.config.inventory_size)
    if version >= 2:
        inv = game.inventory
        inv.items = [_restore_item(record) for record in data['inventory']]
        if 'columns' in data:
            lengths = data['columns']
            if (len(lengths) != inv.columns or any(type(n) is not int or n < 0 for n in lengths)
                    or sum(lengths) != len(inv.items)):
                raise ValueError('Invalid column layout')
            inv.column_counts = lengths
        elif inv.columns > 1:
            # Preserve the physical neighbors of legacy row-major hands.
            stacks = [inv.items[c::inv.columns] for c in range(inv.columns)]
            inv.items = [item for stack in stacks for item in stack]
            inv.column_counts = list(map(len, stacks))
    else:
        for name in data.get('inventory', []):
            for kind in ('card', 'buildable'):
                for item in game.config.shop_items[kind]:
                    if item['name'] == name:
                        game.inventory.add_item(InventoryItem.from_catalog(item))
    game.inventory.recalculate_targets()
    game.inventory.update(1)
    game.flags.update(data.get('flags', {}))
    if data.get('balls'):
        game.field.balls = [_ball(game, name) for name in data['balls']]
    for ball, record in zip(game.field.balls, data.get('stock', [])):
        _restore_object(ball, record)
    game.config.balls = len(game.field.balls)
    game.round_instance = PinballRound()
    game.round_instance.score = data.get('last_score', 0)
    if data.get('live'):
        _restore_round(game, data['live'])
    game.shop = None
    if data.get('shop') is not None:
        game.shop = Inventory()
        for record in data['shop']:
            # Older shops stored a one-slot backpack. Preserve the offer price and position.
            if record['properties']['name'] == 'immediate.backpack.name':
                if game.inventory.columns >= 3:
                    continue
                spec = next(p for p in game.config.shop_items['immediate'] if p['sprite'] == 'backpack')
                props = dict(record['properties'], effects=spec['effects'], functional=spec['functional'])
                offer = InventoryItem.from_catalog(props, record['pos'])
                offer.properties.update(props)
                game.shop.items.append(offer)
            else:
                game.shop.items.append(_restore_item(record))
    game.pending_pack = data.get('pack')
