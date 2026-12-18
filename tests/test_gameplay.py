from copy import deepcopy
from types import SimpleNamespace
import math
import pickle
import pygame
import pytest
import effects
import save_system
from config import Config
from field import Field
from game_objects import Ball
from inventory import InventoryItem
from utils.misc import choose_items
from card_functions import change_ball_amount, reroll_reset
from object_functions import change_flag


def test_startup_and_draw(game):
    game.round_instance.draw(1 / 180)


@pytest.mark.parametrize('pool,weights,excluded', [
    ([], {'common': {'value': 1}}, []),
    ([{'name': 'a', 'rarity': 'common'}], {'common': {'value': 1}}, ['a']),
    ([{'name': 'a', 'rarity': 'common'}], {'common': {'value': 0}}, []),
    ([{'name': 'a', 'rarity': 'common'}], {}, []),
])
def test_empty_shop_pool(pool, weights, excluded):
    assert choose_items(3, pool, weights, exclude_pool=excluded) == []


def test_shop_exhaustion_and_repetition():
    pool = [{'name': 'a', 'rarity': 'common'}, {'name': 'b', 'rarity': 'rare'}]
    weights = {'common': {'value': 1}, 'rare': {'value': 2}}
    assert len(choose_items(10, pool, weights)) == 2
    assert len(choose_items(10, pool, weights, unique=False)) == 10
    assert len(pool) == 2


def test_catalog_callbacks_exist(game):
    for kind, items in game.config.shop_items.items():
        for item in items:
            for effect in item.get('effects', []):
                name = effect.get('effect')
                if name and name != 'delete_object':  # Field editor handles this marker.
                    assert effects.get_card_function(name) or effects.get_card_function(name, negative=True), (kind, name)
            for functional in item.get('functional', []):
                assert effects.get_functional(functional['name'])
    for kind in game.config.objects_settings.values():
        for obj in kind.values():
            for effect in obj.get('effects', []):
                if effect.get('effect'):
                    assert effects.get_object_function(effect['effect'])
                else:
                    assert effect.get('reactivate') or effect.get('aura') or effect.get('tags')


@pytest.mark.parametrize('index', [0, 12, 13, 14, 20])
def test_endless_score_threshold(game, index):
    config = game.config
    if index < len(config.min_score):
        assert config.score_for_round(index) == config.min_score[index]
    else:
        previous = config.score_for_round(index-1)
        assert config.score_for_round(index) > previous
        assert config.score_for_round(index)/previous == pytest.approx(2.5 + .5 * (index - len(config.min_score)), abs=.01)
        assert config.score_for_round(index) % 50 == 0


def test_default_flags_do_not_change(game):
    game.flags['base_mult'] = 9
    assert game.config.start_flags['base_mult'] == 1


def test_field_objects_do_not_share_definitions(game):
    definition = deepcopy(game.config.objects_settings)
    bumpers = [obj for obj in game.field.objects if obj.shape.type == 'bumper']
    assert bumpers[0].config['pos'] != bumpers[1].config['pos']
    assert game.config.objects_settings == definition
    assert all('pos' not in config for group in definition.values() for config in group.values())


def test_flipper_destruction_removes_all_constraints(game):
    flipper = game.field.left_flipper
    flipper.destroy()
    assert flipper.body not in game.field.space.bodies
    assert not any(c.a is flipper.body or c.b is flipper.body for c in game.field.space.constraints)


def test_ball_activation_preserves_friction(game):
    ball = Ball(game.config.objects_settings['ball']['slimeball'], game.config.ball_start)
    ball.activate(game.field.space)
    assert ball.shape.friction == ball.config['friction']
    ball.remove(game.field.space)


def test_empty_round_with_charge_bonus_finishes(game):
    round_ = game.round_instance
    round_.ball_queue.clear()
    round_.ball_queue_coords.clear()
    game.flags['charge_bonus'] = True
    assert round_.run() == ('round_over', 0)
    assert not round_.running


def test_last_ball_loss_finishes(game):
    round_ = game.round_instance
    round_.ball_queue = round_.ball_queue[:1]
    round_.ball_queue_coords = round_.ball_queue_coords[:1]
    game.flags['charge_bonus'] = True
    game.callback = lambda event, arbiters=None: setattr(arbiters[0].body, 'position', (300, 900)) if event == 'recharge' else None
    assert round_.run() == ('round_over', 0)
    assert not round_.active_balls


@pytest.mark.parametrize('running', [False, True])
def test_ball_count_effect_keeps_queue_consistent(game, running):
    round_ = game.round_instance
    round_.running = running
    before = len(game.field.balls)
    assert change_ball_amount.effect(2)
    assert len(game.field.balls) == before + 2
    assert len(round_.ball_queue) == len(round_.ball_queue_coords)
    assert change_ball_amount.negative_effect(2)
    assert len(game.field.balls) == before
    assert game.config.balls == before
    assert len(round_.ball_queue) == len(round_.ball_queue_coords)


def test_reroll_reset_uses_modified_start_price(game):
    game.ui.change_mode('shop')
    game.flags['reroll_start_cost'] = 7
    game.reroll_cost = 99
    assert reroll_reset.effect()
    assert game.reroll_cost == 7


@pytest.mark.parametrize('mode,initial,value,expected', [('s', 3, 2, 5), ('m', 3, 2, 6), ('e', 3, 2, 2)])
def test_object_flag_updates(mode, initial, value, expected):
    obj = SimpleNamespace(config={'name': 'target'}, flags={'hits': initial})
    change_flag.effect('target', 'hits', value, mode, arbiters=[obj])
    assert obj.flags['hits'] == expected


def passive_item():
    return InventoryItem({'name': 'test', 'type': 'card', 'price': 10, 'rarity': 'common',
                          'effects': [{'effect': 'change_score_multiplier', 'params': [2, 's']}]})


def test_passive_add_default_applies_instead_of_recalling(game):
    item = passive_item()
    assert item.add()
    assert game.flags['base_mult'] == 3
    assert item.sell()
    assert game.flags['base_mult'] == 1


def test_failed_negative_add_rolls_back_positive_effect(game):
    item = passive_item()
    item.effects.append({'effect': lambda **kwargs: False, 'negative_effect': None, 'params': [],
                         'is_negative': True, 'usage': 'passive', 'trigger': 'use'})
    assert not game.inventory.add_item(item)
    assert not game.inventory.items
    assert game.flags['base_mult'] == 1


def test_remove_missing_item_has_no_effect(game):
    assert not game.inventory.remove_item(passive_item())
    assert game.flags['base_mult'] == 1


def test_inventory_capacity_and_sale(game):
    game.inventory.max_size = 1
    first, second = passive_item(), passive_item()
    assert game.inventory.add_item(first)
    assert first.properties['price'] == 5
    assert not game.inventory.add_item(second)
    assert game.flags['base_mult'] == 3
    assert game.inventory.remove_item(first)
    assert not game.inventory.remove_item(first)
    assert game.flags['base_mult'] == 1


def test_use_item_without_effects():
    assert InventoryItem({'name': 'empty'}).use()


def test_checkpoint_preserves_run_and_is_idempotent(game):
    game.ui.change_mode('shop')
    game.round = 16
    game.score_needed = game.config.score_for_round(16)
    game.money = 123
    game.reroll_cost = 77
    game.config.interest_cap = 456
    item = passive_item()
    assert game.inventory.add_item(item)
    item.flags['custom'] = 4
    item.properties['price'] = 200
    # Use a real catalog item in checkpoint: constructor restores callbacks by name.
    game.field.delete(game.field.objects[0])
    expected_field = [(o.shape.type, o.config['name'], tuple(o.config['pos'])) for o in game.field.objects]
    save_system.save()
    for _ in range(2):
        assert save_system.load()
        assert game.money == 123
        assert game.round == 16
        assert game.score_needed == game.config.score_for_round(16)
        assert game.reroll_cost == 77
        assert game.flags['base_mult'] == 3
        assert game.config.interest_cap == 456
        assert game.inventory.items[0].properties['price'] == 200
        assert game.inventory.items[0].flags['custom'] == 4
        assert [(o.shape.type, o.config['name'], tuple(o.config['pos'])) for o in game.field.objects] == expected_field
        assert game.round_instance.field is game.field
        assert game.round_instance.inventory is game.inventory
        assert game.field.config is game.config


def test_legacy_checkpoint(game):
    with open(game.config.save_path, 'wb') as file:
        pickle.dump({'round': 14, 'flags': {'base_mult': 3}, 'mode': 'shop',
                     'balls': ['object.ball.name'], 'inventory': [], 'field': []}, file)
    assert save_system.load()
    assert game.round == 14
    assert len(game.field.balls) == 1
    assert len(game.field.objects) == len(game.config.board_objects)
    assert game.flags['reroll_start_cost'] == 10


@pytest.mark.parametrize('content', [b'', b'broken pickle', pickle.dumps([])])
def test_corrupt_checkpoint_is_ignored(game, content):
    with open(game.config.save_path, 'wb') as file:
        file.write(content)
    assert not save_system.load()
    with open(game.config.pref_path, 'wb') as file:
        file.write(content)
    save_system.load_pref(game)


def test_preferences_roundtrip(game):
    game.config.lang = 'en'
    game.screen_size = (1234, 777)
    save_system.save_pref()
    game.config.lang = 'ru'
    save_system.load_pref(game)
    assert game.config.lang == 'en'
    assert game.screen_size == (1234, 777)
    assert game.screen_size in game.config.resolutions


def test_real_physics_collisions_and_render(game):
    round_ = game.round_instance
    round_.running = True
    round_.immediate['splash'] = []
    assert round_.recharge()
    ball = round_.active_balls[0]
    ball.body.position = (200, 245)
    ball.body.velocity = (0, 300)
    for step in range(1800):
        game.field.update(1 / 180)
        for obj in game.field.objects:
            obj.update(1 / 180)
        ball.update(1 / 180)
        if step % 180 == 0:
            round_.draw(1 / 180)
        assert all(math.isfinite(v) for v in (*ball.body.position, *ball.body.velocity))
    assert round_.score > 0
    ball.remove(game.field.space)

def test_shop_reroll_and_exit(game, monkeypatch):
    game.money = 1000
    game.ui.change_mode('shop')
    events = iter([[], [pygame.event.Event(pygame.USEREVENT)],
                   [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)]])
    monkeypatch.setattr(pygame.event, 'get', lambda: next(events))
    original = game.ui.handle_event
    monkeypatch.setattr(game.ui, 'handle_event', lambda event: 'reroll' if event.type == pygame.USEREVENT else original(event))
    cost = game.reroll_cost
    result, shop = game.shop_screen()
    assert result == 'continue'
    assert game.money == 1000 - cost
    assert game.reroll_cost == cost * game.config.reroll_next
    assert len(shop.items) == sum(game.config.shop_size)


def test_round_pause_and_return_to_menu(game, monkeypatch):
    import screens
    events = iter([[], [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)]])
    monkeypatch.setattr(pygame.event, 'get', lambda: next(events))
    monkeypatch.setattr(screens, 'overlay_menu', lambda *args: 'ui.button.main')
    assert game.round_instance.run()[0] == 'menu'
    assert not game.round_instance.running
    assert not any(s.collision_type == 1 for s in game.field.space.shapes)


def test_timed_effect_expires_and_restores_physics(game):
    properties = next(item for item in game.config.shop_items['card'] if item['name'] == 'card.slowmo.name')
    card = InventoryItem(properties)
    round_ = game.round_instance
    round_.running = True
    gravity = game.field.space.gravity
    assert card.use()
    assert game.field.space.gravity == gravity * 0.5
    round_.applied_cards.add_item(card)
    round_.advance_effects(21)
    assert game.field.space.gravity == gravity
    assert not round_.applied_cards.items


def test_settings_language_does_not_reset_field(game, monkeypatch):
    import screens
    field, inventory = game.field, game.inventory
    events = iter([[pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(300, 310))],
                   [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)]])
    monkeypatch.setattr(pygame.event, 'get', lambda: next(events))
    screens.settings_menu()
    assert game.field is field
    assert game.inventory is inventory
    assert game.round_instance.ui is game.ui
    assert game.config.lang == 'en'


def test_previews_and_placement_do_not_leak_shapes(game):
    properties = next(item for item in game.config.shop_items['buildable'] if item['object_type'] == 'bumper')
    item = InventoryItem(properties, init_pos=(450, 200))
    item.offset = pygame.Vector2(0, 0)
    field = game.field
    shape_count = len(field.space.shapes)
    definitions = deepcopy(game.config.objects_settings)
    field.hovered_item = item
    for _ in range(10):
        field.draw()
        assert len(field.space.shapes) == shape_count + 1
    assert field.place(item)
    assert len(field.space.shapes) == shape_count + 1
    assert game.config.objects_settings == definitions
    assert not field.place(item)  # Occupied by the newly placed object.
    assert field.delete(field.objects[-1])
    assert len(field.space.shapes) == shape_count


def test_flipper_replacement_does_not_leak_constraints(game):
    properties = next(item for item in game.config.shop_items['buildable'] if item['object_type'] == 'flipper')
    pos = pygame.Vector2(game.config.left_flipper_pos) + game.field.position
    item = InventoryItem(properties, init_pos=pos)
    item.offset = pygame.Vector2(0, 0)
    count = len(game.field.space.constraints)
    for _ in range(5):
        assert game.field.place(item)
        assert len(game.field.space.constraints) == count
    assert not game.field.delete(game.field.left_flipper)


def test_placement_too_close_to_wall_is_rejected(game):
    properties = next(item for item in game.config.shop_items['buildable'] if item['object_type'] == 'bumper')
    item = InventoryItem(properties, init_pos=pygame.Vector2(game.config.field_pos) + (20, 200))
    item.offset = pygame.Vector2(0, 0)
    assert not game.field.place(item)


def test_loaded_ui_uses_current_config(game):
    save_system.save()
    assert save_system.load()
    assert game.ui.config is game.config
    assert game.inventory.config is game.config

@pytest.mark.parametrize('size,point,expected', [
    ((1280, 720), (640, 360), (640, 360)),
    ((1024, 768), (0, 96), (0, 0)),
    ((1024, 768), (1024, 672), (1280, 720)),
    ((1600, 720), (160, 0), (0, 0)),
    ((1600, 720), (1440, 720), (1280, 720)),
])
def test_mouse_coordinates_match_letterboxed_render(size, point, expected, monkeypatch):
    from utils.textures import mouse_scale
    monkeypatch.setattr(pygame.display, 'get_window_size', lambda: size)
    assert mouse_scale(point) == pytest.approx(expected)


def test_effect_signatures_match_catalog(game):
    import inspect
    for items in game.config.shop_items.values():
        for item in items:
            for definition in item.get('effects', []):
                for negative in (False, True):
                    callback = effects.get_card_function(definition.get('effect'), negative=negative)
                    if callback:
                        inspect.signature(callback).bind(*definition.get('params', []), arbiters=[], card=None)
    for group in game.config.objects_settings.values():
        for obj in group.values():
            for definition in obj.get('effects', []):
                if not definition.get('effect'):
                    continue
                callback = effects.get_object_function(definition['effect'])
                inspect.signature(callback).bind(*definition.get('params', []), arbiters=[])


def test_every_ball_type_in_real_physics(game):
    round_ = game.round_instance
    round_.running = True
    round_.immediate['splash'] = []
    for name, definition in game.config.objects_settings['ball'].items():
        ball = Ball(definition, (200, 240), game.textures.get(definition['texture']))
        ball.activate(game.field.space)
        ball.body.velocity = (0, 300)
        for _ in range(360):
            game.field.update(1 / 180)
            for obj in game.field.objects:
                obj.update(1 / 180)
            ball.update(1 / 180)
            assert all(math.isfinite(v) for v in (*ball.body.position, *ball.body.velocity)), name
        ball.remove(game.field.space)


def test_checkpoint_preserves_buildables_and_object_effects(game):
    properties = next(item for item in game.config.shop_items['buildable'] if item['object_type'] == 'bumper')
    definition = game.config.objects_settings[properties['object_type']][properties['class']]
    item = InventoryItem(properties, game.textures['buildable_pack'], for_buildable=game.textures[definition['texture']])
    assert game.inventory.add_item(item)
    obj = game.field.objects[0]
    obj.effects.append({'name': 'bump', 'effect': effects.get_object_function('bump'),
                        'params': [2, 's'], 'trigger': 'collision', 'cooldown': 0.3})
    save_system.save()
    assert save_system.load()
    assert game.field.objects[0].effects[-1]['name'] == 'bump'
    assert callable(game.field.objects[0].effects[-1]['effect'])
    game.inventory.draw(game.screen)


def test_checkpoint_write_failure_keeps_previous_save(game, monkeypatch):
    save_system.save()
    with open(game.config.save_path, 'rb') as file:
        before = file.read()
    def fail_replace(*args):
        raise OSError('simulated disk failure')
    monkeypatch.setattr(save_system.os, 'replace', fail_replace)
    game.money = 10000
    with pytest.raises(OSError):
        save_system.save()
    with open(game.config.save_path, 'rb') as file:
        assert file.read() == before

@pytest.mark.parametrize('event', [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q),
                                  pygame.event.Event(pygame.KEYDOWN, key=pygame.K_e),
                                  pygame.event.Event(pygame.MOUSEWHEEL, y=1),
                                  pygame.event.Event(pygame.MOUSEWHEEL, y=-1)])
def test_selecting_empty_inventory_does_not_crash(game, event):
    assert game.inventory.handle_event(event) is None
    assert game.inventory.chosen_item is None


def test_duplicator_without_active_card_returns_false(game):
    from card_functions import dupe_activate
    properties = next(item for item in game.config.shop_items['card']
                      if any(e.get('effect') == 'dupe_activate' for e in item.get('effects', [])))
    card = InventoryItem(properties)
    assert game.inventory.add_item(card)
    assert not dupe_activate.effect(card=card)


@pytest.mark.parametrize('operation', ['sell', 'convert', 'venture_win', 'venture_lose'])
def test_card_effects_on_temporary_multiball(game, operation):
    from card_functions import split_ball, sell_ball, convert_ball, venture
    round_ = game.round_instance
    round_.running = True
    round_.ball_launched = True
    assert round_.recharge()
    round_.ball_launched = True
    assert split_ball.effect()
    temporary = round_.active_balls[-1]
    permanent = round_.active_balls[0]
    permanent.remove(game.field.space)
    round_.active_balls.remove(permanent)
    assert temporary not in game.field.balls
    persistent_count = len(game.field.balls)
    if operation == 'sell':
        assert sell_ball.effect(10)
        assert game.money == 10
    elif operation == 'convert':
        assert convert_ball.effect('golden_ball')
    elif operation == 'venture_win':
        assert venture.effect(1)
    else:
        assert venture.effect(0)
    assert len(game.field.balls) == persistent_count


def test_selection_resets_when_last_card_removed(game):
    item = passive_item()
    assert game.inventory.add_item(item)
    game.inventory.chosen_item = 0
    assert game.inventory.remove_item(item)
    assert game.inventory.chosen_item is None

@pytest.mark.parametrize('button,pos', [(1,(640,0)), (1,(640,710)), (3,(640,300))])
def test_settings_ignore_clicks_outside_rows_and_secondary_buttons(game, monkeypatch, button, pos):
    import screens
    events = iter([[pygame.event.Event(pygame.MOUSEMOTION, pos=(640,300))],
                   [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button, pos=pos)],
                   [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)]])
    monkeypatch.setattr(pygame.event,'get',lambda:next(events))
    screens.settings_menu()
    assert game.config.lang == 'ru'
    assert game.screen_size == (1280,720)


def test_rejected_fullscreen_falls_back_to_window(game, monkeypatch):
    from utils.textures import create_display
    calls=[]
    sentinel=object()
    def set_mode(size, flags=0):
        calls.append((size,flags))
        if flags & pygame.FULLSCREEN:
            raise pygame.error('ChangeDisplaySettingsEx() failed: DISP_CHANGE_FAILED')
        return sentinel
    monkeypatch.setattr(pygame.display,'set_mode',set_mode)
    game.config.fullscreen=True
    assert create_display(game.config,(1152,864)) is sentinel
    assert not game.config.fullscreen
    assert calls == [((1152,864),pygame.FULLSCREEN),((1152,864),0)]
