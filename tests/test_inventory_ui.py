import random
from copy import deepcopy
from types import SimpleNamespace

import pygame
import pytest

import design
import readouts
import save_system
from inventory import Inventory, InventoryItem
from utils.misc import choose_items


def item(game, key, group='card'):
    spec = next(c for c in game.config.shop_items[group] if c['name'] == f'{group}.{key}.name')
    return InventoryItem.from_catalog(spec)


def hand(game, *keys):
    cards = [item(game, name) for name in keys]
    assert game.inventory.add_bundle(cards)
    game.inventory.update(1)
    return cards


def launch(game):
    r = game.round_instance
    r.running = True
    assert r.recharge()
    r.ball_launched = True
    r.on_launch()
    return r, r.active_balls[0]


def hit(r, index=0):
    ball, part = r.active_balls[0], r.field.objects[index]
    part.update(.35)
    r.collision(SimpleNamespace(shapes=[ball.shape, part.shape]), None, None)


def test_limited_backpack_shop_checkout_and_resume(game, monkeypatch):
    game.money = 2000
    for columns in (2, 3):
        shop = Inventory()
        pack = item(game, 'backpack', 'immediate')
        assert choose_items(1, [pack.properties], game.config.rarities['immediate'])
        pack.target_position = pygame.Vector2(500, 380)
        pack.update(1)
        shop.add_item(pack)
        frames = iter([[pygame.event.Event(t, button=1, pos=pack.rect.center)
                        for t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)],
                       [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)]])
        monkeypatch.setattr(pygame.event, 'get', lambda: next(frames))
        assert game.shop_screen(shop)[0] == 'continue'
        assert save_system.load()
        assert game.inventory.columns == columns
        assert game.inventory.max_size == columns * 5
    assert game.money == 1400
    assert not choose_items(1, [pack.properties], game.config.rarities['immediate'])
    assert not item(game, 'backpack', 'immediate').use()


def test_old_backpack_offer_keeps_price_and_single_slots(game):
    game.inventory.resize(1)
    game.shop = Inventory()
    pack = item(game, 'backpack', 'immediate')
    pack.properties['effects'][0]['params'] = [1]
    pack.properties['buy_price'] = 175
    game.shop.add_item(pack)
    save_system.save()
    assert save_system.load()
    restored = game.shop.items[0]
    assert restored.properties['buy_price'] == 175 and restored.use()
    assert game.inventory.columns == 2 and game.inventory.max_size == 11


def test_translucent_vacancies_and_partial_extra_row(game):
    inv = game.inventory
    assert inv.slot_rects()[0].width > 65
    inv.resize(2, 'columns')
    hand(game, 'cardholder', 'metal', 'amp', 'plus')
    rects = inv.slot_rects()
    assert len(rects) == 17 and len({rect.x for rect in rects}) == 3
    assert all(rect.bottom <= inv.position.y + inv.height for rect in rects)
    surface = pygame.Surface(game.screen.get_size(), pygame.SRCALPHA)
    inv.draw_grid(surface)
    assert 0 < max(pygame.image.tobytes(surface, 'RGBA')[3::4]) < 80
    for column in range(3):
        slots = rects[column::3]
        count = len(inv.items[column::3])
        # Each empty band has a single plus on its central vertical axis.
        samples = (surface.get_at((slots[0].centerx, y)).a
                   for y in range(slots[count-1].bottom, slots[-1].bottom))
        assert sum(alpha > 60 for alpha in samples) == (len(slots)-count)*7


def test_readouts_do_not_trigger_callbacks_or_rng(game):
    game.config.lang = 'ru'
    plus, amp, base, extra, net = hand(game, 'plus', 'amp', 'bonus_mult', 'doubler', 'net')
    state = random.getstate()
    flags = deepcopy(game.flags)
    assert readouts.indicators() == ((75, 2.5, 2), False)
    rule, now = readouts.card_details(plus)
    assert '<up>37.5</>' in rule and not now
    assert '<up>1.5</>' in readouts.card_details(base)[0]
    assert readouts.card_details(net)[1] == '(сейчас: <up>+37.5</>)'
    assert random.getstate() == state and game.flags == flags and not hasattr(amp, 'aura')
    game.inventory.items[:] = [amp, extra, plus, base, net]
    assert '<up>' not in readouts.card_details(plus)[0]
    assert readouts.indicators() == ((50, 2, 2), False)


def test_actual_hit_and_expiry(game):
    hand(game, 'plus', 'adrenaline', 'doubler', 'boost')
    r, ball = launch(game)
    from card_functions.convert_ball import effect
    assert effect('8ball')
    r.active_balls[0].effects[0]['params'][1] = 1
    hit(r)
    values, recent = readouts.indicators()
    assert recent and values == pytest.approx((825, 1.01, 20))
    assert r.score == pytest.approx((50+values[0])*values[1]*values[2])
    r.advance_effects(.66)
    assert readouts.indicators() == ((25, 1.01, 2), False)


def test_colored_growth_speed_and_removal(game):
    game.config.lang = 'ru'
    speed, amp, streak, trojan = hand(game, 'speed', 'amp', 'streaker', 'trojan')
    r, ball = launch(game)
    ball.body.velocity = (0, 751)
    assert readouts.card_details(speed)[1] == '(сейчас: <up>+135</>)'
    ball.body.velocity = (0, 100)
    assert readouts.card_details(speed)[1] == '(сейчас: +0)'
    assert '<down>0</>' in readouts.card_details(streak)[0]
    hit(r)
    assert readouts.card_details(trojan)[1] == '(сейчас: <up>+0.04</>)'
    assert game.inventory.remove_item(trojan)
    hit(r)
    assert readouts.card_details(streak)[1] == '(сейчас: <up>+0.06</>)'


def test_timed_details_and_limit_override(game):
    tee, bonus, override, ticket, box = hand(game, 'tee', 'bonus', 'override', 'ticket', 'box')
    r, _ = launch(game)
    assert '<up>3 x 5</>' in readouts.card_details(bonus)[0]
    assert r.play_card(bonus)
    assert r.play_card(override)
    r.advance_effects(.5)
    rule, now = readouts.card_details(bonus)
    assert '3 x 5' in rule and '4.5' in now and '1/3' in now
    assert '<up>∞</>' in readouts.card_details(ticket)[0]
    assert '<up>∞</>' in readouts.card_details(box)[0]
    assert readouts.indicators()[0][2] == 5


def test_riff_pulse_on_flipper_and_scoring_contact(game, monkeypatch):
    metal, = hand(game, 'metal')
    r, _ = launch(game)
    calls = []
    monkeypatch.setattr(game.sound, 'play', lambda key, *args: calls.append(key))
    for index in (-1, 0):
        metal.aura = None
        hit(r, index)
        assert metal.aura_style == 'riff' and metal.aura[0] == design.RED
        game.inventory.draw(game.screen)
    assert calls.count('riff') == 2


def test_localized_readouts_render_every_offer(game):
    hand(game, 'amp', 'tee', 'audit')
    for lang in ('ru', 'en'):
        game.config.lang = lang
        for group in game.config.shop_items.values():
            for spec in group:
                card = InventoryItem.from_catalog(spec)
                for text in readouts.card_details(card):
                    assert '#[' not in text and '&[' not in text
                    assert design.lines(text, 22).get_width() < game.screen.get_width()-20


def test_effective_growth_and_nonretroactive_gains(game):
    game.config.lang = 'ru'
    adrenaline, amp, iron = hand(game, 'adrenaline', 'amp', 'iron')
    r, _ = launch(game)
    hit(r)
    assert '<up>+0.015</>' in readouts.card_details(adrenaline)[1]
    assert '<up>30</>' in readouts.card_details(iron)[0]
    game.callback('installed')
    rule, now = readouts.card_details(iron)
    assert '<down>30</>' in rule and '<up>+30</>' in now
    assert game.inventory.remove_item(amp)
    assert '<up>+0.015</>' in readouts.card_details(adrenaline)[1]
    assert readouts.card_details(iron)[1] == '(сейчас: +20)'
    game.callback('recharge')
    assert readouts.card_details(adrenaline)[1] == '(сейчас: +0)'


def test_shop_previews_first_free_slot(game):
    hand(game, 'amp')
    offer = item(game, 'plus')
    assert '<up>37.5</>' in readouts.card_details(offer)[0]
    pockets = item(game, 'pockets')
    before = readouts.card_details(pockets)
    assert game.inventory.add_item(pockets)
    assert before == readouts.card_details(pockets)
