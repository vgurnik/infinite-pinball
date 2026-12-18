from types import SimpleNamespace

import pygame
import pytest

import rules
import save_system
import screens
from inventory import InventoryItem
from utils.text import format_card_description, loc


def get(g, name, group='card'):
    definition = next(x for x in g.config.shop_items[group] if x['name'] == f'{group}.{name}.name')
    return InventoryItem.from_catalog(definition)


def give(g, *names):
    result = [get(g, k) for k in names]
    assert g.inventory.add_bundle(result)
    return result


def launch(g):
    r = g.round_instance
    r.running = True
    assert r.recharge()
    r.ball_launched = True
    r.on_launch()
    b = r.active_balls[0]
    b.body.position = (220, 210)
    return r, b


def hit(r, index=0, speed=480):
    b = r.active_balls[0]
    b.body.velocity = (0, speed)
    target = r.field.objects[index]
    target.update(.31)
    before = r.score
    r.collision(SimpleNamespace(shapes=[b.shape, target.shape]), None, None)
    return r.score - before


@pytest.mark.parametrize('name,speed,expected', [
    ('speed', 750, 140), ('speed', 749, 50), ('turtle', 330, 135),
    ('turtle', 331, 50), ('plus', 500, 75), ('pockets', 0, 170),
    ('opener', 350, 115), ('metal', 450, 95), ('dorm', 100, 75)])
def test_shots(game, name, speed, expected):
    give(game, name)
    r, b = launch(game)
    assert hit(r, speed=speed) == pytest.approx(expected)


def test_flipper_time_and_seventh_hit(game):
    give(game, 'bang', 'recoil', 'helium', 'hang')
    r, ball = launch(game)
    hit(r, -1)
    r.state['elapsed'] += .5
    assert hit(r, 6) == (100+20)*3*2.5
    for _ in range(5):
        assert hit(r) == 50
    assert hit(r) == 600
    assert hit(r) == 50
    assert len(r.bursts) == 1
    r.draw(.01)


def test_loan_cost_discount_rebate_and_prices(game):
    credit, debt, coupon, refund = give(game, 'credit', 'bankrupt', 'discount', 'rebate')
    game.stock_shop()
    offer = game.shop.items[0]
    base = offer.properties['price']
    rules.prices()
    assert offer.properties['buy_price'] == round(.8*base)
    assert rules.affordable(300) and not rules.affordable(301)
    r, _ = launch(game)
    assert hit(r) == 100
    rules.purchase(offer)
    price = round(.8*base)
    assert game.money == -price + int(price*.15)
    assert not game.inventory.sell_item(credit)
    assert hit(r) == 200
    game.immediate['$additional'] = []
    game.callback('round_end')
    assert game.immediate['$additional'][0][0] < 0
    game.money = 1
    assert hit(r) == 35
    assert game.inventory.sell_item(coupon)
    assert offer.properties['buy_price'] == base


def test_combo_and_commission(game):
    give(game, 'tips', 'commission')
    r, b = launch(game)
    for _ in range(10):
        hit(r)
    assert game.money == 12*2 + 1
    game.callback('combo', [b], {'sequence'})
    assert game.money == 37


def test_interest_audit_and_dividends(game, monkeypatch):
    div, audit = give(game, 'dividends', 'audit')
    game.money = 199
    assert not game.inventory.sell_item(audit)
    game.money = 500
    game.round_instance.ball_queue.clear()
    monkeypatch.setattr(pygame.event, 'get', lambda: [pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RETURN)])
    screens.round_results_overlay(400, 400)
    assert game.money == 600 and game.flags['base_mult'] == 1
    assert game.inventory.sell_item(audit) and game.money == 400
    screens.round_results_overlay(400, 400)
    assert game.money == 580 and game.flags['base_mult'] == pytest.approx(1.4)


def test_install_destroy_sell_and_negative_conditions(game):
    iron, salvage, rust, warming, fine = give(game, 'iron', 'salvage', 'rust', 'warming', 'print')
    game.stock_shop()
    product = game.shop.items[0]
    assert product.properties['buy_price'] == 2*product.properties['price']
    assert all(not game.inventory.sell_item(c) for c in (rust, warming, fine))
    for _ in range(3):
        part = InventoryItem.from_catalog(game.config.shop_items['buildable'][0], (450, 200))
        part.offset = pygame.Vector2()
        assert game.field.place(part)
        assert game.field.delete(game.field.objects[-1])
        rules.purchase(product)
    assert iron.flags['value'] == 60 and rust.flags['count'] == 3
    assert game.inventory.sell_item(rust) and game.inventory.sell_item(fine)
    assert product.properties['buy_price'] == product.properties['price']
    part = game.inventory.items[-1]
    assert part.properties['type'] == 'buildable'
    before = len(game.inventory.items)
    assert game.inventory.sell_item(part) and len(game.inventory.items) == before-1
    assert iron.flags['value'] == 40
    r, b = launch(game)
    obj = r.field.objects[0]
    for _ in range(20):
        obj.cooldown = obj.cooldown_timer = 0
        obj.activations = 5
        r.advance_effects(.001)
        assert obj.cooldown == 5
    assert game.inventory.sell_item(warming)


def test_inflation_memory_trojan_and_insurance(game):
    inflation, trojan, box, insurance, rust = give(game, 'inflation','trojan','box','insurance','rust')
    r, b = launch(game)
    for _ in range(3):
        assert hit(r) == 100
    assert hit(r) == 0
    game.callback('round_end')
    assert game.flags['price_scale'] == 1.1 and inflation.flags['factor'] == 1
    assert box.flags['value'] == 5 and trojan.flags['value'] == .25
    assert hit(r) == pytest.approx(55*1.25*2)
    assert game.inventory.sell_item(trojan)
    game.callback('round_end')
    assert inflation.flags['factor'] == 1.25


def test_growth_and_stealing_do_not_leak_base_mult(game):
    adrenal, trojan, streak = give(game, 'adrenaline','trojan','streaker')
    r, ball = launch(game)
    hit(r)
    assert trojan.flags['value'] == .01 and adrenal.flags['addition'] == 0
    before = r.score
    game.callback('ball_lost', [ball])
    assert game.flags['base_mult'] == 1 and r.score == pytest.approx(before*.9)
    assert streak.flags['value'] == 0
    assert game.inventory.sell_item(trojan)
    hit(r)
    assert game.flags['base_mult'] == 1.01
    assert game.inventory.sell_item(adrenal) and game.flags['base_mult'] == 1


def test_neural_net_never_copies_itself_and_amp_moves(game):
    amp, flat, net, fast = give(game, 'amp', 'plus', 'net', 'speed')
    r, _ = launch(game)
    assert hit(r, speed=800) == 50 + 37.5*2 + 90
    game.inventory.items[:] = [flat, net, fast, amp]
    assert hit(r, speed=800) == 50 + 25*2 + 135


def test_timed_replays_and_film_live_save(game):
    watch, tee, shield, film = give(game, 'watch', 'tee', 'shield', 'film')
    r, _ = launch(game)
    assert not r.play_card(film)
    assert r.play_card(shield)
    for _ in range(4):
        hit(r)
    assert shield.effects[0]['duration'] == pytest.approx(20/3+2)
    r.advance_effects(9)
    assert r.applied_cards.items[0].flags['cycles'] == 1
    save_system.save()
    assert save_system.load()
    r = game.round_instance
    r.running = True
    assert r.play_card(game.inventory.items[-1])
    assert game.field.shield_count == 2
    for _ in range(3):
        r.advance_effects(7)
    assert game.field.shield.sensor and not r.applied_cards.items


def test_bypass_and_ticket(game):
    hang, box, cut, override, ticket = give(game,'hang','box','commission','override','ticket')
    r, b = launch(game)
    box.flags['value'] = 100000
    r.state['elapsed'] = 8
    assert hit(r) == 510
    assert r.play_card(override)
    r.state['elapsed'] += 8
    assert hit(r) == 100370 and game.money > 30
    game.money = 5000
    assert r.play_card(ticket)
    assert game.money == 10000
    r.advance_effects(13)
    assert hit(r) == 350


def test_temporal_cards_and_targeting(game):
    freeze, rewind, blast = give(game,'freeze','rewind_time','blast')
    r, b = launch(game)
    b.body.velocity = (500,0)
    r.update_motion(.05)
    b.body.position = (350, 300)
    r.update_motion(.05)
    assert r.play_card(rewind)
    assert b.body.position == (220,210)
    assert r.play_card(freeze)
    assert r.active('freeze')
    r.aiming = blast
    assert r.handle_target(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    assert blast in game.inventory.items
    click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(570,340))
    assert r.handle_target(click)
    assert b.body.velocity.y > 0 and not r.active('freeze')
    r.aiming = blast
    assert r.handle_target(click)
    assert b.body.velocity.y < 500 and blast not in game.inventory.items and r.bursts


def test_motion_and_hardware(game):
    metal, oil, gyro, draft, rubber = give(game,'metal','oil','gyro','draft','rubber')
    for key in ('cooling','fuse','backup','feeder'):
        assert get(game, key, 'immediate').use()
    r, b = launch(game)
    assert r.play_card(gyro)
    r.state['wind'] = 0
    b.body.velocity = (0,700)
    r.update_motion(.01)
    assert b.body.mass == 1.5 and b.shape.friction == 0
    assert b.body.velocity.y < 700 and abs(b.body.velocity.x) == 250
    part = game.field.objects[0]
    part.activations = 8
    r.advance_effects(.01)
    assert not part.cooldown
    part.activations += 1
    r.advance_effects(.01)
    assert part.cooldown == .35 and r.state['fuse']
    for i in range(2):
        r.ball_queue.clear()
        r.ball_queue_coords.clear()
        r.active_balls.pop().remove(game.field.space)
        r.ball_lost(b)
        if i == 0:
            assert r.recharge() and r.state['auto'] > 0
            r.update_motion(.81)
            assert b.body.velocity.y < 0
        else:
            assert not r.recharge()


def test_pack_filters_animation_and_tooltips(game):
    game.stock_shop()
    game.shop.items.clear()
    for name in ('pool','secret','clearance'):
        pack = get(game,name,'pack')
        picks = game.pack_contents(pack.properties)
        assert len({p['name'] for p in picks}) == 3
        assert len(game.textures[pack.properties['sprite']+'_opening'].sprites) == 7
        if name == 'pool':
            assert all(p['effects'][0]['effect']=='convert_ball' for p in picks)
        if name == 'clearance':
            assert all(p['price'] == 0 for p in picks)
            assert game.inventory.add_bundle([InventoryItem.from_catalog(p) for p in picks])
            assert all(c.properties['price']==0 for c in game.inventory.items)
    for lang in game.config.langs:
        game.config.lang=lang
        assert '20%' in format_card_description(loc('card.discount.description'), [], {})
        assert '30%' in format_card_description(loc('object.lucky.description'), [], {})


def test_riffs_do_not_repeat(game):
    assert len(game.sound.sounds['riff']) == 5
    for _ in range(20):
        before = game.sound.last.get('riff')
        game.sound.play('riff', 'effects')
        assert game.sound.last['riff'] != before


def test_motion_real_contacts_and_live_resume(game):
    give(game, 'rubber', 'metal', 'oil', 'draft', 'speed')
    game.boss = 'maintenance'
    r, ball = launch(game)
    ball.body.position = (200, 245)
    ball.body.velocity = (0, 420)
    dt = game.config.max_dt
    for _ in range(90):
        r.update_motion(dt)
        r.advance_effects(dt)
        game.field.update(dt)
    assert r.score > 0 and 'riff' in game.sound.last
    expected = r.state.copy()
    trail = ball.flags['trail']
    assert len(trail) > 3
    save_system.save()
    assert save_system.load()
    r = game.round_instance
    assert r.state == expected and r.active_balls[0].flags['trail'] == trail
    r.update_motion(dt)
    assert r.active_balls[0].body.mass == 1.5


def test_shop_boss_arrival_and_tip_once(game, monkeypatch):
    game.round = 2
    game.boss = 'heat'
    game.tutorial_pending = ['boss']
    timer = iter([100, 800])
    monkeypatch.setattr(pygame.time, 'get_ticks', lambda: next(timer, 1000))
    key = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
    frames = iter([[], [key], [key]])
    monkeypatch.setattr(pygame.event, 'get', lambda: next(frames))
    assert game.shop_screen()[0] == 'continue'
    assert 'alarm' in game.sound.last and not game.tutorial_pending
    save_system.load_pref(game)
    assert not game.tutorial_pending


def test_checkout_through_real_shop_and_reload(game, monkeypatch):
    from inventory import Inventory
    give(game, 'discount','rebate','credit')
    shop = Inventory()
    item = get(game,'plus')
    item.target_position = pygame.Vector2(800, 140)
    item.update(1)
    shop.add_item(item)
    frames = iter([[pygame.event.Event(kind, button=1, pos=item.rect.center)
                    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)],
                   [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)]])
    monkeypatch.setattr(pygame.event,'get',lambda: next(frames))
    assert game.shop_screen(shop)[0] == 'continue'
    assert game.money == -48+7
    assert save_system.load()
    assert game.money == -41 and not game.shop.items
    assert game.inventory.items[-1].name == 'card.plus.name'


def test_amplifier_recalculates_without_mutating_base(game):
    amp, base, extra = give(game, 'amp', 'bonus_mult', 'opener')
    assert rules.base_multiplier() == 2.5
    game.inventory.items[:] = [base, extra, amp]
    assert rules.base_multiplier() == 2
    assert game.inventory.sell_item(base)
    assert rules.base_multiplier() == game.flags['base_mult'] == 1


def test_film_recalls_blast_location_after_load(game):
    blast, film = give(game, 'blast', 'film')
    r, ball = launch(game)
    r.aim_point = (220,230)
    assert r.play_card(blast)
    assert ball.body.velocity.y < 0
    save_system.save()
    assert save_system.load()
    r = game.round_instance
    r.running = True
    assert r.play_card(game.inventory.items[0])
    assert len(r.bursts) == 1 and r.bursts[0][0] == (220,230)


def test_second_launch_no_opening_bonus(game):
    give(game, 'opener')
    r, ball = launch(game)
    assert hit(r) == 115
    r.active_balls.remove(ball)
    ball.remove(game.field.space)
    r.ball_lost(ball)
    assert r.recharge()
    r.on_launch()
    assert hit(r) == 50
