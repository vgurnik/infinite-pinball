from pathlib import Path
import json
import pygame
import pytest

import screens
import save_system
from card_functions import sell_ball, split_ball, venture
from inventory import InventoryItem
from sound_engine import SoundEngine


def catalog(game, name):
    return InventoryItem.from_catalog(next(item for group in game.config.shop_items.values()
                                           for item in group if item['name'] == name))


def key(code):
    return pygame.event.Event(pygame.KEYDOWN, key=code)


def events(monkeypatch, *batches):
    iterator = iter(batches)
    monkeypatch.setattr(pygame.event, 'get', lambda: next(iterator))


def test_live_checkpoint_with_physics_and_timed_modifiers(game):
    r = game.round_instance
    r.running = True
    assert r.recharge()
    r.ball_launched = True
    r.score = 724.25
    ball = r.active_balls[0]
    ball.body.position = (163, 209)
    ball.body.velocity = (128, -251)
    assert split_ball.effect()
    for name in ('shield', 'slowmo', 'overload'):
        card = catalog(game, f'card.{name}.name')
        assert card.use()
        r.applied_cards.add_item(card)
    r.advance_effects(.4)
    state = [(b.body.position, b.body.velocity) for b in r.active_balls]
    save_system.save()
    assert save_system.load()
    loaded = game.round_instance
    assert loaded.resuming and loaded.ball_launched
    assert loaded.score == 724.25
    assert [(b.body.position, b.body.velocity) for b in loaded.active_balls] == state
    assert len(loaded.ball_queue) == len(loaded.ball_queue_coords) == 2
    assert loaded.active_balls[0] in game.field.balls
    assert loaded.active_balls[1] not in game.field.balls
    assert not game.field.shield.sensor
    assert game.field.space.gravity.y == 450
    assert game.field.objects[0].shape.elasticity == pytest.approx(2.6)
    assert loaded.applied_cards.items[0].effects[0]['duration'] == pytest.approx(19.6)
    loaded.advance_effects(20)
    assert game.field.shield.sensor
    assert game.field.space.gravity.y == 900
    assert game.field.objects[0].shape.elasticity == pytest.approx(1.3)


def test_shop_pack_and_editor_continue(game):
    game.ui.change_mode('field_modification')
    game.stock_shop()
    game.shop.items.pop(0)
    game.shop.items[0].properties['buy_price'] = 0
    game.reroll_cost = 80
    game.pending_pack = dict(items=game.config.shop_items['card'][1:4], start=[333, 220],
                             amount=2, taken=1, kind='oneof', sprite='card_pack_opening')
    expected = [(i.name, i.properties['buy_price'], i.target_position) for i in game.shop.items]
    save_system.save()
    game.new_run()
    assert save_system.load()
    assert game.ui.mode == 'field_modification'
    assert game.pending_pack['taken'] == 1
    assert game.reroll_cost == 80
    assert [(i.name, i.properties['buy_price'], i.target_position) for i in game.shop.items] == expected


def test_empty_store_stays_empty(game, monkeypatch):
    game.ui.change_mode('shop')
    game.stock_shop()
    game.shop.items.clear()
    save_system.save()
    assert save_system.load()
    events(monkeypatch, [key(pygame.K_RETURN)])
    result, shop = game.shop_screen(game.shop)
    assert result == 'continue' and shop.items == []


def test_repeated_shields(game):
    first, second = [catalog(game, 'card.shield.name') for _ in range(2)]
    assert first.use() and second.use()
    assert first.end_use()
    assert not game.field.shield.sensor
    assert second.end_use()
    assert game.field.shield.sensor


def test_last_permanent_ball_and_split(game):
    game.field.balls = game.field.balls[:1]
    r = game.round_instance
    r.ball_queue = game.field.balls.copy()
    r.running = True
    assert r.recharge()
    assert not sell_ball.effect(250)
    assert not venture.effect(0)
    assert len(game.field.balls) == 1 and game.money == 0
    r.ball_launched = True
    assert split_ball.effect() and sell_ball.effect(250)
    assert r.active_balls == game.field.balls and game.money == 250


def test_pack_sale_opens_slot_and_claims_card(game, monkeypatch):
    game.ui.change_mode('shop')
    game.inventory.max_size = 1
    assert game.inventory.add_item(catalog(game, 'card.shield.name'))
    game.inventory.chosen_item = 0
    monkeypatch.setattr(screens.AnimatedEffect, 'start', lambda *args: None)
    events(monkeypatch, [key(pygame.K_TAB)], [
        pygame.event.Event(t, pos=(710, 300), button=1)
        for t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)])
    result = screens.open_pack([catalog(game, 'card.ticket.name').properties],
                               pygame.Vector2(710, 300), 'oneof', 1, game.textures['card_pack_opening'])
    assert result == 'continue' and game.money == 30
    assert game.inventory.collect_names() == ['card.ticket.name']


def test_locked_curse_cannot_corrupt_capacity(game):
    curse = catalog(game, 'card.brittle.name')
    before = game.inventory.max_size
    assert game.inventory.add_item(curse)
    for _ in range(3):
        assert not game.inventory.remove_item(curse)
        assert game.inventory.max_size == before+1
    game.callback('cooldown', [game.field.objects[0]])
    assert game.inventory.remove_item(curse)
    assert game.inventory.max_size == before


def test_round_end_cashback_once(game, monkeypatch):
    card = catalog(game, 'card.cashback.name')
    assert game.inventory.add_item(card)
    game.round_instance.ball_queue.clear()
    events(monkeypatch, [key(pygame.K_RETURN)])
    assert screens.round_results_overlay(500,500) == 'win'
    assert game.money == game.config.base_award + 50
    assert save_system.load() and game.ui.mode == 'results'
    assert game.money == game.config.base_award + 50


def test_full_cycle_win_to_shop_and_back(game, monkeypatch):
    # Exercise score/finish, payoff, shop and a second round, then resume after pause.
    game.round_instance.score = game.score_needed
    events(monkeypatch, [], [key(pygame.K_RETURN)], [key(pygame.K_RETURN)],
           [key(pygame.K_RETURN)], [key(pygame.K_ESCAPE)])
    monkeypatch.setattr(screens, 'overlay_menu', lambda *args: 'ui.button.main')
    game.play_run()
    assert game.round == 1
    assert save_system.load()
    assert game.round_instance.resuming and game.round_instance.score == 0
    assert len(game.round_instance.active_balls) == 1
    assert len(game.round_instance.ball_queue) == 2
    assert game.shop is None


def test_audio_fallback_and_preferences(game, monkeypatch):
    assert game.sound.music and len(game.sound.sounds['tmpchime']) > 1
    game.config.music_volume = 0
    game.config.sfx_volume = 20
    save_system.save_pref()
    game.config.music_volume = 100
    save_system.load_pref(game)
    assert game.config.music_volume == 0 and game.config.sfx_volume == 20
    monkeypatch.setattr(pygame.mixer, 'get_init', lambda: None)
    quiet = SoundEngine(game.config)
    quiet.play('tmpchime')
    quiet.apply(game.config)


def test_failed_auto_save_retries_and_warns(game, monkeypatch):
    original = save_system.os.replace
    def failure(*args):
        raise OSError('disk error')
    monkeypatch.setattr(save_system.os, 'replace', failure)
    save_system.checkpoint()
    assert game.save_failed
    monkeypatch.setattr(save_system.os, 'replace', original)
    save_system.checkpoint()
    assert not game.save_failed and save_system.load()


def test_malformed_nested_data_does_not_replace_session(game):
    save_system.save()
    path = Path(game.config.save_path)
    data = json.loads(path.read_bytes())
    data['field'][0]['class'] = 'missing'
    path.write_text(json.dumps(data))
    field = game.field
    assert not save_system.load() and game.field is field


def test_catalog_modes_and_shapes(game):
    wrench = catalog(game, 'card.wrench.name')
    assert not wrench.usable('round') and not wrench.usable('shop')
    assert wrench.usable('field_modification')
    for item in game.config.shop_items['immediate']:
        texture = game.textures[item['sprite']].texture
        assert texture.get_at((1,1)).a == 0
    for lang in game.config.langs:
        game.config.lang = lang
        context = game.inventory.context
        for items in game.config.shop_items.values():
            for item in items:
                context.update((1260,690), 'description', InventoryItem.from_catalog(item))
                context.set_visibility(True)
                context.draw(game.screen)

def test_buy_install_and_restore(game, monkeypatch):
    from inventory import Inventory
    game.round = 1
    game.money = 200
    shop = Inventory()
    item = catalog(game, 'object.bumper.name')
    item.target_position = pygame.Vector2(450, 160)
    item.update(1)
    shop.add_item(item)
    events(monkeypatch, [pygame.event.Event(t, pos=(510, 240), button=1)
                         for t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)], [key(pygame.K_RETURN)])
    result, _ = game.shop_screen(shop)
    assert result == 'continue' and not shop.items
    assert game.inventory.items == [item] and game.money == 125
    game.inventory.update(1)
    events(monkeypatch, [pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=item.rect.center, button=1),
                         pygame.event.Event(pygame.MOUSEMOTION, pos=(450,250)),
                         pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(450,250), button=1)],
           [key(pygame.K_RETURN)])
    assert game.field_modification_screen() == 'continue'
    assert save_system.load()
    assert not game.inventory.items and game.money == 125
    assert game.field.objects[-1].body.position == (100,250)


def test_timers_run_only_in_simulation(game):
    r = game.round_instance
    shield = catalog(game, 'card.shield.name')
    assert shield.use() and r.applied_cards.add_item(shield)
    r.draw(.4)
    r.draw(.5)
    assert shield.effects[0]['duration'] == 20
    r.advance_effects(.25)
    assert shield.effects[0]['duration'] == 19.75


@pytest.mark.parametrize('index', [0,-1])
def test_stalled_ball_loses_support_without_a_kick(game,index):
    r = game.round_instance
    r.recharge()
    ball = r.active_balls[0]
    part = game.field.objects[index]
    ball.body.position = part.body.position - (0, 45 if index == 0 else 21)
    for _ in range(32):
        r.unstick(ball, .1)
    r.advance_effects(.01)
    assert part.cooldown == (1 if index == -1 else 5) and part.shape.sensor
    assert ball.body.velocity.length == 0
    game.field.update(game.config.max_dt)
    assert ball.body.velocity.y > 0


def test_first_shop_has_affordable_part(game):
    game.round = 1
    game.money = game.config.base_award
    for _ in range(50):
        game.stock_shop()
        assert any(i.properties['type'] == 'buildable' and i.properties['buy_price'] <= game.money
                   for i in game.shop.items)


def test_no_free_pack_rollback(game):
    game.inventory.max_size = 1
    offer = catalog(game, 'card.bonus_mult.name')
    price = offer.properties['price']
    assert not game.inventory.add_bundle([offer, catalog(game, 'card.shield.name')])
    assert game.flags['base_mult'] == 1
    assert not game.inventory.items and offer.properties['price'] == price


def test_every_pack_has_opening_and_reward(game):
    game.stock_shop()
    for pack in game.config.shop_items['pack']:
        assert game.textures[pack['sprite']+'_opening']
        contents = game.pack_contents(pack)
        if pack['kind'] == 'all':
            assert [i['rarity'] for i in contents] == ['epic','negative']
        else:
            assert len(contents) == pack['amount'][1]


@pytest.mark.parametrize('challenge', [None, 'heat', 'maintenance', 'gravity'])
def test_natural_launch_and_score(game, monkeypatch, challenge):
    from collections import defaultdict
    r = game.round_instance
    r.boss = game.boss = challenge
    if challenge == 'maintenance':
        # Keep the physics path deterministic while removing one real part.
        monkeypatch.setattr('round.random.choice', lambda candidates: candidates[0])

    class Clock:
        def tick(self, *args):
            return 12
        def get_fps(self):
            return 83

    def controls():
        keys = defaultdict(bool)
        for ball in r.active_balls:
            x,y = ball.body.position
            if 545 < y < 675 and x < 596 and ball.body.velocity.y >= 0:
                keys[pygame.K_LEFT if x < 300 else pygame.K_RIGHT] = True
        return keys

    frames = iter(range(10000))
    def read():
        next(frames)
        if game.ui.mode == 'round_finishable':
            return [key(pygame.K_RETURN)]
        if not r.ball_launched:
            if not r.launch_key_down:
                return [key(pygame.K_SPACE)]
            if r.launch_charge >= game.config.launch_max_impulse:
                return [pygame.event.Event(pygame.KEYUP, key=pygame.K_SPACE)]
        return []

    monkeypatch.setattr(pygame.time,'Clock', Clock)
    monkeypatch.setattr(pygame.key,'get_pressed', controls)
    monkeypatch.setattr(pygame.event,'get',read)
    monkeypatch.setattr(r, 'draw',lambda dt: None)
    outcome,score = r.run()
    assert outcome == 'round_over' and score > 0
