from types import SimpleNamespace
import math
import random

import pygame
import pytest

import hardware
import readouts
import rules
import save_system
from card_functions.convert_ball import effect as convert
from card_functions.split_ball import effect as split
from inventory import InventoryItem


def part(game, name):
    return InventoryItem.from_catalog(next(p for p in game.config.shop_items['buildable'] if p['class'] == name))


def place(g, name, x=216, y=195, angle=0):
    item = part(g, name)
    item.pos = pygame.Vector2(g.field.position) + (x, y)
    item.offset = pygame.Vector2()
    g.field.direction = angle
    assert g.field.place(item), (name, x, y)
    g.field.cancel()
    return g.field.objects[-1]


def start(game, orb=None, lane=False):
    r = game.round_instance
    r.running = True
    assert r.recharge()
    if orb:
        assert convert(orb)
    b = r.active_balls[0]
    if not lane:
        b.body.position = (236,95)
        b.body.velocity = (0,450)
        r.update_ramp()
    return r,b


def simulate(r, frames):
    dt = r.config.max_dt
    for _ in range(frames):
        r.update_motion(dt)
        for b in r.active_balls:
            b.update(dt)
            if b.body.velocity.length > b.max_speed:
                b.body.velocity = b.body.velocity.normalized()*b.max_speed
        r.advance_effects(dt)
        r.field.update(dt)
        r.update_ramp()


def hit(r, part):
    part.update(.31)
    before = r.score
    r.collision(SimpleNamespace(shapes=[r.active_balls[0].shape,part.shape]),None,None)
    return r.score - before


def test_counter_and_mirror_do_not_compound(game):
    counter = place(game,'counter')
    mirror = place(game,'mirror',400,190)
    game.flags['base_mult'] = 2
    r,_ = start(game)
    assert [hit(r,counter) for _ in range(4)] == [90,90,90,900]
    assert [hit(r,mirror),hit(r,mirror)] == [900,900]


def test_flight_charge_polarity_and_deposit(game):
    cap = place(game,'capacitor')
    pulse = place(game,'pulsar',400,190)
    vault = place(game,'vault',500,240)
    r,b = start(game,lane=True)
    r.update_motion(12)
    assert cap.flags.get('charge',0) == 0
    b.body.position = (200,100)
    r.update_ramp()
    r.update_motion(1.25)
    assert hit(r,cap) == 75
    assert hit(r,pulse) == -90
    r.update_motion(11)
    assert hit(r,pulse) == 220
    assert hit(r,cap) == 600
    game.money = 5000
    assert hit(r,vault) == 400
    game.money = -20
    assert hit(r,vault) == 0


def test_roulette_and_auction(game,monkeypatch):
    roulette = place(game,'roulette')
    auction = place(game,'auction',400,190)
    r,b = start(game)
    roulette.flags['prize'] = 4
    assert hit(r,roulette) == 0 and game.money == 30
    assert roulette.flags['prize'] != 4
    monkeypatch.setattr(random,'random',lambda:.8)
    assert hit(r,auction) == 80
    monkeypatch.setattr(random,'random',lambda:.1)
    assert hit(r,auction) == 160 and game.money == 20
    assert auction.flags['step'] == 0
    auction.flags['step'] = 4
    r.ball_lost(b)
    assert auction.flags['step'] == 0


def test_wave_is_bounded_and_can_chain(game):
    a = place(game,'detonator')
    b = place(game,'detonator',110,225)
    c = place(game,'counter',91,331)
    r,_ = start(game)
    r.update_motion(7)
    assert hardware.reach(a) == 160
    hit(r,a)
    assert c.flags['count'] == 1
    assert a.activations == b.activations == c.activations == 1
    assert hardware.reach(a) == hardware.reach(b) == 40
    assert not r.pulses


def test_glass_breaks_in_real_callback(game):
    glass = place(game,'glass')
    r,b = start(game)
    simulate(r,40)
    assert r.score == 650 and glass not in game.field.objects
    assert glass.shape not in game.field.space.shapes
    assert all(math.isfinite(x) for x in b.body.velocity)


def test_fuse_and_battery(game):
    fuse = place(game,'fuse')
    battery = place(game,'battery',108,267)
    target = game.field.objects[0]
    r,_ = start(game)
    hit(r,battery)
    assert hit(r,target) == 145 and battery.flags['charge'] == 0
    target.activations = 10
    r.advance_effects(.01)
    assert fuse.flags['spent'] and not target.cooldown
    assert hit(r,fuse) == 0 and fuse in r.field.objects
    target.activations = 10
    r.advance_effects(.01)
    assert target.cooldown > 1


def test_safe_progress_and_reset(game):
    safe = place(game,'safe')
    r,b = start(game)
    big,small = r.field.objects[0],r.field.objects[4]
    safe.flags['code'] = [big.config['texture']]*3
    hit(r,big)
    assert safe.flags['progress'] == 1
    hit(r,small)
    assert safe.flags['progress'] == 0
    for _ in range(3):
        hit(r,big)
    assert game.money == 70 and safe.shape.sensor
    assert safe.flags['progress'] == 0
    r.draw(.01)


def test_trap_captures_saves_and_releases(game):
    trap = place(game,'trap',angle=math.pi)
    r,b = start(game)
    simulate(r,48)
    assert b.flags['capture'] and b.shape.sensor and b.body.position == trap.body.position
    save_system.save()
    assert save_system.load()
    r = game.round_instance
    b = r.active_balls[0]
    simulate(r,113)
    assert 'capture' not in b.flags and not b.shape.sensor
    assert b.body.velocity.x < -700
    assert r.field.objects[-1].body.angle == pytest.approx(math.pi)


def test_spinner_struck_off_center_rotates_and_pays(game):
    space = game.field.space
    count = len(space.constraints)
    rail = place(game,'spinner')
    r,b = start(game)
    b.body.position = (239,95)
    b.body.velocity = (0,830)
    simulate(r,28)
    assert abs(rail.body.angular_velocity) > 2
    b.body.position = (570,500)
    b.body.velocity = (0,0)
    rail.body.angular_velocity = 27
    before = r.score
    simulate(r,60)
    assert r.score-before >= 60
    assert rail.body.position.get_distance((216,195)) < .1
    assert game.field.delete(rail) and len(space.constraints) == count


@pytest.mark.parametrize('name', ['trap','spinner'])
@pytest.mark.parametrize('cancel', [True,False])
def test_directional_editor(game,monkeypatch,name,cancel):
    inv = game.inventory
    item = part(game,name)
    assert inv.add_item(item)
    inv.update(1)
    inv.chosen_item = 0
    pos = (566,195)
    aim = (566,100)
    def click(p):
        return pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=p)
    esc = pygame.event.Event(pygame.KEYDOWN,key=pygame.K_ESCAPE)
    frames = iter([[click(pos)],[pygame.event.Event(pygame.MOUSEMOTION,pos=aim)],
                   [esc if cancel else click(aim)],[pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RETURN)]])
    before = len(game.field.space.shapes)
    monkeypatch.setattr(pygame.event,'get',lambda: next(frames))
    assert game.field_modification_screen() == 'continue'
    assert not game.field.placement and game.field.hovered_object is None
    assert len(game.field.space.shapes) == before + int(not cancel)
    assert (item in inv.items) == cancel
    if not cancel:
        obj = game.field.objects[-1]
        assert obj.body.position == (216,195)
        assert obj.body.angle == pytest.approx(-math.pi/2)


def test_lane_immunity_and_d20_real_launch(game):
    for name in ('rubber','oil','metal','draft','gyro'):
        assert game.inventory.add_item(InventoryItem.from_catalog(next(
            s for s in game.config.shop_items['card'] if s['name']==f'card.{name}.name')))
    r,b = start(game,'d20',lane=True)
    simulate(r,540)
    assert not r.ball_launched and 'roll' not in b.flags
    r.draw(.01)
    assert len(hardware._faces) == 20
    assert b.body.velocity.length < 1 and b.body.mass == 1 and b.shape.friction == .9
    b.body.apply_impulse_at_world_point((0,-2000),b.body.position)
    for _ in range(300):
        simulate(r,1)
        if r.ball_launched:
            break
        assert 'roll' not in b.flags
    assert r.ball_launched
    roll = b.flags['roll']
    assert 1 <= roll <= 20
    assert split()
    assert r.active_balls[1].flags['roll'] == roll
    save_system.save()
    assert save_system.load()
    r = game.round_instance
    r.update_ramp()
    assert r.active_balls[0].flags['roll'] == roll
    assert hit(r,r.field.objects[0]) == pytest.approx(95*hardware.DIE[roll])


def test_die_values(game):
    r,b = start(game,'d20')
    assert all(a<b for a,b in zip(hardware.DIE,hardware.DIE[1:]))
    for n,value in [(1,.1),(5,1),(10,2),(15,3),(19,4),(20,10)]:
        b.flags['roll'] = n
        assert readouts.live_values()[0][2] == value
        assert hit(r,r.field.objects[0]) == 50*value


@pytest.mark.parametrize('key,expected', [('ceramic',35),('chrome',100),('crystal',200),
                                           ('piggy',50),('comet',210),('hail',30)])
def test_orb_effects(game,monkeypatch,key,expected):
    r,b = start(game,key)
    r.state['elapsed'] += 2
    target = r.field.objects[0]
    monkeypatch.setattr(random,'random',lambda:0)
    assert hit(r,target) == expected
    assert target.activations == (0 if key == 'ceramic' else 1)
    if key == 'piggy':
        r.ball_lost(b)
        assert game.money == 4 and 'coins' not in b.flags
    if key == 'hail':
        r.ball_queue.clear()
        assert hit(r,target) == 300
    if key == 'crystal':
        assert b.flags['shattered'] and b in game.field.balls
        assert hit(r,target) == 0


def test_magnet_materials_weight_and_repulsion(game):
    magnet = place(game,'magnet')
    r,b = start(game)
    def force(b):
        b.body.position = (153,195)
        b.body.velocity = (0,0)
        hardware.magnets(r,b,.05)
        return b.body.velocity.x
    pull = force(b)
    assert 0 < pull < .05*900
    b.body.mass = 2
    assert force(b) == pytest.approx(pull/2)
    assert convert('ceramic')
    assert force(r.active_balls[0]) == 0
    assert convert('magnetic')
    b = r.active_balls[0]
    assert force(b) < 0
    assert game.field.delete(magnet)
    place(game,'counter')
    assert force(b) > 0
    assert split()
    r.active_balls[1].body.position = (195,195)
    assert force(b) < 0


def test_inventory_columns_arbitrary_drag_and_full_height(game):
    inv = game.inventory
    inv.resize(2,'columns')
    items = [part(game,'counter') for _ in range(7)]
    assert inv.add_bundle(items)
    assert inv.layout() == [5,2,0]
    inv.update(1)
    def drag(card,col):
        pos = card.rect.center
        end = (int(inv.column_center(col)),640)
        inv.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=pos))
        inv.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP,button=1,pos=end))
        inv.update(1)
    drag(items[1],2)
    drag(items[2],2)
    assert inv.layout() == [3,2,2]
    assert inv.items[-2:] == items[1:3]
    assert items[4].rect.bottom == inv.position.y+inv.height
    assert rules.neighbor(items[1],-1) is items[5]
    save_system.save()
    assert save_system.load()
    assert game.inventory.layout() == [3,2,2]
    assert game.inventory.free_cell() == (0,3)


def test_die_cannot_be_rerolled_from_lane_checkpoint(game):
    r,b = start(game,'d20',lane=True)
    save_system.save()
    b.body.position = (490,70)
    r.update_ramp()
    result = b.flags['roll']
    assert save_system.load()
    r = game.round_instance
    b = r.active_balls[0]
    assert 'roll' not in b.flags
    simulate(r,80)
    for _ in range(40):
        random.random()
    b.body.position = (490,70)
    r.update_ramp()
    assert b.flags['roll'] == result


def test_new_sounds_and_original_table_accents(game):
    for group in game.config.objects_settings.values():
        for spec in group.values():
            if 'sound' in spec:
                assert len(game.sound.sounds[spec['sound']]) == 2
    for name in ('counter detonator roulette vault glass capacitor pulsar mirror auction magnet '
                 'trap fuse battery spinner safe crystal ceramic d20 magnetic chrome piggy comet hail').split():
        assert len(game.sound.sounds['ws_'+name]) == 2


def test_gravity_modifier_begins_off_ramp(game):
    r,b = start(game,lane=True)
    game.field.space.gravity = (0,450)
    simulate(r,1)
    assert b.body.velocity.y == pytest.approx(5)
    b.body.position = (400,50)
    b.body.velocity = (0,0)
    r.update_ramp()
    simulate(r,1)
    assert b.body.velocity.y == pytest.approx(2.5)


def test_drag_then_rotate(game,monkeypatch):
    item = part(game,'trap')
    assert game.inventory.add_item(item)
    game.inventory.update(1)
    destination = (566,195)
    frames = iter([
        [pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=item.rect.center),
         pygame.event.Event(pygame.MOUSEMOTION,pos=destination)],
        [pygame.event.Event(pygame.MOUSEBUTTONUP,button=1,pos=destination)],
        [pygame.event.Event(pygame.MOUSEMOTION,pos=(466,195))],
        [pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=(466,195))],
        [pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RETURN)]])
    monkeypatch.setattr(pygame.event,'get',lambda: next(frames))
    assert game.field_modification_screen() == 'continue'
    assert not game.inventory.items and not game.field.placement
    assert game.field.objects[-1].body.angle == pytest.approx(math.pi)


def test_safe_accepts_a_final_glass_symbol(game):
    glass = place(game,'glass')
    safe = place(game,'safe',400,190)
    safe.flags.update(code=['bumper','bumper','ws_glass'],progress=2)
    r,_ = start(game)
    hit(r,glass)
    assert game.money == 70 and safe.flags['progress'] == 0
    assert 'ws_glass' not in safe.flags['code']


def test_shattered_ball_leaves_round_but_not_stock(game,monkeypatch):
    game.flags['backup'] = True
    r,b = start(game,'crystal')
    r.ball_queue.clear()
    r.ball_queue_coords.clear()
    monkeypatch.setattr(random,'random',lambda:0)
    hit(r,r.field.objects[0])
    r.active_balls.remove(b)
    b.remove(r.field.space)
    r.ball_lost(b)
    assert not r.ball_queue and b in game.field.balls
    r.prepare_ball(b)
    assert not b.flags.get('shattered')


def test_flipper_heat_threshold_and_recovery(game):
    r,_ = start(game)
    pad = game.field.left_flipper
    contact = SimpleNamespace(shapes=[r.active_balls[0].shape, pad.shape])
    for _ in range(12):
        r.collision(contact, None, None)
        r.advance_effects(.01)
    assert not pad.cooldown and pad.activations == pad.heat_limit == 12
    r.collision(contact, None, None)
    r.advance_effects(.001)
    assert pad.shape.sensor and pad.cooldown == 1
    r.advance_effects(.99)
    assert pad.shape.sensor
    r.advance_effects(.01)
    assert not pad.shape.sensor and not pad.cooldown
    r.boss = 'heat'
    r.advance_effects(.01)
    assert pad.heat_limit == 2*r.field.objects[0].heat_limit == 8


def test_trap_lockout_starts_at_release_and_survives_reload(game):
    trap = place(game,'trap')
    r,b = start(game)
    hit(r,trap)
    simulate(r,127)
    assert 'capture' not in b.flags and trap.flags['rearm'] > 1.98
    save_system.save()
    assert save_system.load()
    r = game.round_instance
    trap = r.field.objects[-1]
    r.advance_effects(1.6)
    assert hit(r,trap) == 0
    assert 'capture' not in r.active_balls[0].flags
    r.advance_effects(.11)
    assert hit(r,trap) == 55


def test_safe_progress_survives_resume_only(game):
    safe = place(game,'safe')
    r,b = start(game)
    safe.flags['progress'] = 2
    save_system.save()
    assert save_system.load()
    r = game.round_instance
    safe = r.field.objects[-1]
    r.start_challenge(resuming=True)
    assert safe.flags['progress'] == 2
    r.ball_lost(r.active_balls[0])
    assert safe.flags['progress'] == 0
    safe.flags['progress'] = 1
    r.start_challenge()
    assert safe.flags['progress'] == 0


def test_roulette_can_lose_points_or_money_without_new_debt(game):
    wheel = place(game,'roulette')
    r,_ = start(game)
    wheel.flags['prize'] = hardware.PRIZES.index(('score',-75))
    assert hit(r,wheel) == -75
    assert wheel.aura[0] == hardware.design.RED
    for cash,remaining in [(19,9),(3,0),(-5,-5)]:
        game.money = cash
        wheel.flags['prize'] = hardware.PRIZES.index(('money',-10))
        hit(r,wheel)
        assert game.money == remaining
