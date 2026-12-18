"""Only these fixtures introduce additional card, repeat and combo definitions."""
import json
from pathlib import Path
from types import SimpleNamespace

import pygame
import pytest

import mechanics
import save_system
import screens
from inventory import InventoryItem
from round import PinballRound


def item(*effects, **attributes):
    return InventoryItem(dict({'name': 'test', 'price': 0, 'type': 'card', 'rarity': 'common',
                               'effects': list(effects)}, **attributes))


def key(code):
    return pygame.event.Event(pygame.KEYDOWN, key=code)


def events(monkeypatch, *batches):
    frames = iter(batches)
    monkeypatch.setattr(pygame.event, 'get', lambda: next(frames))


def launch(game):
    r = game.round_instance
    r.running = True
    assert r.recharge()
    return r


def hit(r, index=0):
    ball, target = r.active_balls[0], r.field.objects[index]
    target.update(.31)
    return r.collision(SimpleNamespace(shapes=[target.shape, ball.shape]), None, None)


def counter(**kwargs):
    return dict(effect='change_card_flag', params=['count', 1, 's'], **kwargs)


def test_tag_dispatch_filters_and_auras(game):
    r = launch(game)
    target = r.field.objects[0]
    target.config['tags'] = ['red']
    target.effects[0]['tags'] = ['payout']
    ball = r.active_balls[0]
    receiver = item(counter(on_tags=['payout'], where={'target': ['red'], 'ball': 'standard'},
                            aura={'at': 'ball'}),
                    counter(trigger='collision', on_tags='hit', where={'self': 'charged'},
                            aura={'at': 'target'}),
                    counter(trigger='effect_applied', on_tags={'any': ['payout', 'blue'], 'none': 'blocked'},
                            aura={'at': 'self'}), tags=['charged'])
    assert game.inventory.add_item(receiver)
    hit(r)
    assert receiver.flags['count'] == 3
    assert all(o.aura for o in (target, receiver, ball))
    assert mechanics.matches(target.tags, ['red', 'bumper', 'bumper_big'])
    assert 'passive' in receiver.tags
    r.draw(.01)
    target.effects[0]['tags'] = ['blocked', 'payout']
    target.config['tags'].clear()
    hit(r)
    assert receiver.flags['count'] == 4


def test_reactivation_not_another_contact_and_resumes(game):
    r = launch(game)
    ball = r.active_balls[0]
    # The repeat rule can be attached directly to an existing ball for this test.
    ball.effects.append(dict(name=None, trigger='collision', effect=None, params=[],
                             cooldown=0, on_tags='hit', reactivate={'every': 3, 'extra': 1}))
    observer = item(counter(trigger='collision', on_tags='repeat'))
    assert game.inventory.add_item(observer)
    hit(r)
    hit(r)
    assert r.score == 100
    save_system.save()
    assert save_system.load()
    r = game.round_instance
    r.running = True
    hit(r)
    assert r.score == 200 and r.streak == 4
    assert game.stats['hits'] == 3 and r.field.objects[0].activations == 3
    assert game.inventory.items[0].flags['count'] == 1
    assert r.active_balls[0].effects[-1]['progress'] == 0
    assert r.field.objects[0].cooldown == .3
    hit(r)
    assert r.score == 250


@pytest.mark.parametrize('reverse', [False, True])
def test_score_order_ball_bonus_additive_and_independent(game, reverse):
    r = launch(game)
    game.flags['base_mult'] = 2
    from card_functions.convert_ball import effect
    assert effect('8ball')
    r.active_balls[0].effects[0]['params'][1] = 1
    cards = [item(dict(effect='multiply_score', params=[n, mode], trigger='collision'))
             for n, mode in [(2, 'm'), (.5, 's'), (3, 'm')]]
    for card in reversed(cards) if reverse else cards:
        assert game.inventory.add_item(card)
    hit(r)
    assert r.score == (50 + 800) * (2 + .5) * 2 * 3
    assert r.hit_effects[0].text == '+850 x 2.5 x 6'


def test_combo_unlocks_suffix_and_removal(game):
    r = launch(game)
    game.config.combos['route'] = dict(tags=['pair'], steps=[
        dict(kind='hit', tags='bumper_big'), dict(kind='hit', tags='bumper_small')])
    reward = item(counter(trigger='combo', on_tags=['pair', 'sequence']))
    assert game.inventory.add_item(reward)
    hit(r)
    hit(r, 4)
    assert not reward.flags
    activator = item(combos=['route'])
    assert game.inventory.add_item(activator)
    hit(r)
    assert game.inventory.remove_item(activator)
    assert not r.sequences.history
    assert game.inventory.add_item(activator)
    hit(r, 4)
    assert not reward.flags
    hit(r)
    hit(r)
    hit(r, 4)
    assert reward.flags['count'] == 1
    assert game.inventory.remove_item(activator)
    upgrade = item(dict(effect='unlock_combo', usage='active', params=['route']))
    assert upgrade.use()
    assert not upgrade.use()
    hit(r)
    hit(r, 4)
    assert reward.flags['count'] == 2
    save_system.save()
    assert save_system.load()
    assert game.flags['combos'] == ['route']
    game.new_run()
    assert 'combos' not in game.flags


def test_effect_and_mixed_sequences_with_reload(game):
    r = launch(game)
    definitions = {
        'mixed': dict(steps=[dict(kind='hit', tags='bumper'), dict(kind='effect', tags='bump')]),
        'effects': dict(steps=[dict(kind='effect', tags='bump')]*2)}
    game.config.combos.update(definitions)
    card = item(counter(trigger='combo', on_tags='sequence'), combos=list(definitions))
    assert game.inventory.add_item(card)
    hit(r)
    assert card.flags['count'] == 1
    save_system.save()
    assert save_system.load()
    game.config.combos.update(definitions)
    r = game.round_instance
    r.running = True
    hit(r)
    assert game.inventory.items[0].flags['count'] == 3


def test_grid_neighbors_reordering_tags_and_save(game):
    inv = game.inventory
    assert (inv.rows, inv.columns, inv.max_size) == (5, 1, 5)
    assert item(dict(effect='inventory_size', params=[1, 'columns'], usage='active')).use()
    extension = item(dict(effect='inventory_size', params=[1, 'rows']))
    a = item(counter(trigger='reroll', where={'horizontal': 'red', 'vertical': 'blue'},
                     aura={'at': 'adjacent', 'tags': 'red'}))
    b, c, d = item(tags='red'), item(tags='blue'), item(tags='green')
    assert inv.add_bundle([a, b, c, d, extension])
    assert inv.max_size == 12
    assert inv.find(a, 'adjacent') == [b]  # fill the first column
    inv.move_to(b, 1, 4)
    inv.move_to(d, 1, 4)
    assert inv.cells() == [(0,0), (0,1), (0,2), (1,0), (1,1)]
    assert inv.find(a, 'adjacent') == [c, b]
    assert inv.find(b, 'horizontal') == [a]
    assert inv.find(b, 'vertical') == [d]
    assert inv.find(a, tags='green') == [d]
    game.callback('reroll')
    assert a.flags['count'] == 1 and b.aura and not hasattr(c, 'aura')
    inv.items[1], inv.items[3] = b, c
    inv.recalculate_targets()
    game.callback('reroll')
    assert a.flags['count'] == 1
    save_system.save()
    assert save_system.load()
    inv = game.inventory
    assert inv.columns == 2 and inv.rows == 6 and inv.max_size == 12
    assert inv.find(inv.items[0], 'vertical', 'red') == [inv.items[1]]
    assert inv.find(inv.items[0], 'horizontal', 'blue') == [inv.items[3]]
    assert inv.remove_item(inv.items[2])
    assert inv.max_size == 10


def test_temporary_capacity_does_not_trap_cards(game):
    inv = game.inventory
    temporary = item(dict(effect='inventory_size', usage='active', params=[1, 'columns'], duration=1))
    assert temporary.use()
    game.round_instance.applied_cards.add_item(temporary)
    assert inv.add_bundle([item() for _ in range(10)])
    game.round_instance.advance_effects(1)
    assert len(inv.items) == 10 and inv.max_size == 5
    assert not inv.add_item(item())
    for card in inv.items[:]:
        assert inv.remove_item(card)


@pytest.mark.parametrize('boss', ['heat', 'maintenance', 'gravity'])
def test_challenge_lifecycle(game, boss):
    game.round, game.boss = 2, boss
    game.round_instance = PinballRound()
    r = launch(game)
    r.start_challenge()
    assert not any(obj.disabled for obj in game.field.objects)
    r.on_launch()
    r.on_launch()
    save_system.save()
    assert save_system.load()
    r = game.round_instance
    r.start_challenge(resuming=True)
    assert r.boss == boss
    assert game.field.space.gravity.y == pytest.approx(1215 if boss == 'gravity' else 900)
    disabled = [o for o in game.field.objects if o.disabled]
    assert len(disabled) == (2 if boss == 'maintenance' else 0)
    for obj in disabled:
        obj.update(1)
        assert obj.shape.type != 'flipper' and obj.shape.sensor
        assert not hit(r, game.field.objects.index(obj))
    obj = next(o for o in game.field.objects if not o.disabled)
    obj.activations = 5
    obj.update(.01)
    assert bool(obj.cooldown) == (boss == 'heat')
    r.draw(0)
    r.end_challenge()
    assert all(not o.disabled and o.heat_limit == (12 if o.shape.type == "flipper" else 6) for o in game.field.objects)
    assert game.field.space.gravity.y == pytest.approx(900)


def test_progression_and_boss_schedule(game, monkeypatch):
    cfg = game.config
    assert len(cfg.min_score) == 15
    assert [cfg.score_for_round(i) for i in range(14, 20)] == [
        1_000_000, 2_500_000, 7_500_000, 26_250_000, 105_000_000, 472_500_000]
    assert [cfg.award_for_round(i) for i in range(14, 20)] == [500, 250, 250, 300, 300, 350]
    monkeypatch.setattr(game, 'shop_screen', lambda shop: ('menu', shop))
    monkeypatch.setattr(screens, 'ticket_screen', lambda: 'endless')
    for num in range(2, 22):
        game.ui.change_mode('results')
        game.play_run()
        assert (game.boss in cfg.bosses) == (num % 3 == 0)
        assert game.score_needed == cfg.score_for_round(num-1)


@pytest.mark.parametrize('claim', [False, True])
def test_victory_resume_once_and_choice(game, monkeypatch, claim):
    game.round = 14
    game.score_needed = game.round_instance.score = 1_000_000
    game.round_instance.ball_queue.clear()
    events(monkeypatch, [key(pygame.K_RETURN)])
    assert screens.round_results_overlay(1_000_000, 1_000_000) == 'win'
    assert save_system.load()
    assert game.money == 500 and game.stats['score'] == 1_000_000
    action = [key(pygame.K_DOWN)] if claim else []
    events(monkeypatch, action + [key(pygame.K_RETURN)], [key(pygame.K_ESCAPE)])
    monkeypatch.setattr(screens, 'overlay_menu', lambda *args: 'ui.button.main')
    game.play_run()
    assert save_system.load() == (not claim)
    assert game.money == 500
    if not claim:
        assert game.round == 15 and game.ui.mode == 'shop' and game.score_needed == 2_500_000


def test_tutorial_preference_and_replay(game, monkeypatch):
    assert not game.tutorial_seen
    events(monkeypatch, [key(pygame.K_DOWN), key(pygame.K_RETURN)])
    screens.offer_tutorial()
    save_system.load_pref(game)
    assert game.tutorial_seen and not game.tutorial_pending
    events(monkeypatch, [key(pygame.K_RETURN)])
    screens.offer_tutorial()
    events(monkeypatch, *[[key(pygame.K_RETURN)]]*3)
    assert screens.tutorial('round') and not screens.tutorial('round')
    save_system.load_pref(game)
    assert game.tutorial_pending == ['shop', 'field_modification', 'boss']
    events(monkeypatch, [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(635, 460))],
           *[[key(pygame.K_RETURN)]]*7, [key(pygame.K_ESCAPE)])
    screens.settings_menu()
    assert not game.tutorial_pending


def test_legacy_checkpoint_keeps_goal_and_inventory(game):
    save_system.save()
    path = Path(game.config.save_path)
    data = json.loads(path.read_bytes())
    for name in ('grid', 'boss', 'stats'):
        del data[name]
    data.update(version=3, score_needed=500, inventory_size=7)
    path.write_text(json.dumps(data))
    assert save_system.load()
    assert game.score_needed == 500 and game.inventory.max_size == 7
    assert game.inventory.columns == 1


def test_shop_tooltip_last(game, monkeypatch):
    import design
    from game_effects import ContextWindow
    calls = []
    original = design.label
    def track(surface, text, *args, **kwargs):
        if text.startswith('$ '):
            calls.append('price')
        if text == screens.loc('design.sell'):
            calls.append('bin')
        original(surface, text, *args, **kwargs)
    monkeypatch.setattr(design, 'label', track)
    monkeypatch.setattr(ContextWindow, 'draw', lambda *_: calls.append('tooltip'))
    events(monkeypatch, [], [key(pygame.K_RETURN)])
    game.shop_screen()
    assert 'price' in calls and 'bin' in calls
    assert calls[-3:] == ['tooltip'] * 3 and calls.count('tooltip') == 3


def test_original_catalog_acquire_play_and_serialize(game):
    for group in ('card', 'buildable', 'immediate'):
        for props in game.config.shop_items[group]:
            game.new_run()
            game.ui.change_mode('shop')
            card = InventoryItem.from_catalog(props)
            if group == 'immediate':
                assert card.use(), card.name
            else:
                assert game.inventory.add_item(card), card.name
                game.stock_shop()
                if card.usable('shop'):
                    assert card.use(), card.name
                    assert game.inventory.remove_item(card)
                elif group == 'card':
                    game.ui.change_mode('round')
                    r = launch(game)
                    game.callback('round_start', game.field.objects + r.active_balls)
                    r.ball_launched = True
                    if card.usable('round'):
                        if 'film' in card.tags:
                            r.state['film'] = game.config.shop_items['card'][0]
                        if 'rewind' in card.tags:
                            r.update_motion(.05)
                        if 'aim' in card.tags:
                            r.aim_point = pygame.Vector2(300, 240)
                        assert card.use(), card.name
                        assert game.inventory.remove_item(card), card.name
                        if card.duration:
                            r.applied_cards.add_item(card)
                    if r.active_balls:
                        hit(r)
                        lost = r.active_balls.pop(0)
                        lost.remove(game.field.space)
                        game.callback('ball_lost', [lost])
                    r.advance_effects(.1)
            game.inventory.update(1)
            game.inventory.draw(game.screen)
            save_system.save()
            assert save_system.load(), card.name


def test_catalog_addition_multiplier_and_expiry(game):
    def take(name):
        props = next(p for p in game.config.shop_items['card'] if p['name'] == f'card.{name}.name')
        card = InventoryItem.from_catalog(props)
        assert game.inventory.add_item(card)
        return card
    base = take('bonus_mult')
    take('doubler')
    active = take('bonus')
    r = launch(game)
    assert active.use() and game.inventory.remove_item(active)
    r.applied_cards.add_item(active)
    hit(r)
    assert r.score == 50 * 2 * 2 * 5
    r.advance_effects(16)
    assert game.inventory.remove_item(base)
    hit(r)
    assert r.score == 1100


def test_disabled_and_cooling_hits_do_not_advance_rules(game):
    r = launch(game)
    card = item(counter(trigger='collision', on_tags='hit'))
    assert game.inventory.add_item(card)
    hit(r)
    arb = SimpleNamespace(shapes=[r.active_balls[0].shape, game.field.objects[0].shape])
    r.collision(arb, None, None)
    game.field.objects[0].disabled = True
    assert not r.collision(arb, None, None)
    assert card.flags['count'] == 1 and game.stats['hits'] == 1


def test_endless_loss_has_final_ticket_and_no_save(game, monkeypatch):
    game.round = 16
    game.score_needed = game.config.score_for_round(game.round)
    save_system.save()
    events(monkeypatch, [key(pygame.K_RETURN)], [key(pygame.K_RETURN)])
    assert screens.round_results_overlay(3000, game.score_needed) == 'lose'
    assert not save_system.load()
