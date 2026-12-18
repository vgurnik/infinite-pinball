"""Table hardware. Runtime state lives in object flags and the round checkpoint."""
from functools import lru_cache
from itertools import combinations
import math
import random

import pygame
import pymunk

import design
import game_context
import rules
from game_effects import HitEffect, aura
from utils.text import format_number

DIE = (0, .1, .325, .55, .775, 1, 1.2, 1.4, 1.6, 1.8, 2, 2.2, 2.4, 2.6, 2.8, 3, 3.25, 3.5, 3.75, 4, 10)
PRIZES = (('score', 45), ('score', 150), ('score', 350), ('money', 10), ('money', 30),
          ('score', -75), ('money', -10))


def cue(obj, sound, color=design.CYAN):
    game_context.game.sound.play('ws_' + sound)
    aura(obj, color, .32)


def kind(obj):
    return obj.config.get('class')


def nearby(obj, other, radius):
    return obj is not other and obj.body.position.get_distance(other.body.position) <= radius


def ready(obj):
    if obj.disabled or obj.flags.get('spent') or obj.cooldown > .3 or obj.flags.get('rearm'):
        return False
    if kind(obj) == 'trap':
        for ball in game_context.game.round_instance.active_balls:
            capture = ball.flags.get('capture')
            if capture and tuple(capture[1:3]) == tuple(obj.body.position):
                return False
    return True


def reach(obj):
    radius = obj.config.get('range', 0)
    if kind(obj) == 'detonator':
        return min(radius, 40 + obj.flags.get('charge', 0)*20)
    return radius


def safe_targets(field):
    return sorted({obj.config['texture'] for obj in field.objects if obj.shape.type != 'flipper'
                   and kind(obj) != 'safe' and not obj.disabled and not obj.flags.get('spent')})


def set_code(safe, field, reset=False):
    keys = safe_targets(field)
    if not keys:
        safe.flags.update(code=[], progress=0)
    elif reset or not safe.flags.get('code') or not set(safe.flags['code']) <= set(keys):
        safe.flags.update(code=random.choices(keys, k=3), progress=0)


def initialize(field, obj):
    if kind(obj) == 'roulette':
        obj.flags.setdefault('prize', random.randrange(len(PRIZES)))
    if kind(obj) == 'safe':
        set_code(obj, field)


def support(r, target, physical):
    for obj in r.field.objects:
        if not ready(obj):
            continue
        f = obj.flags
        if kind(obj) == 'battery' and f.get('charge') and nearby(obj, target, reach(obj)):
            f['charge'] -= 1
            r.immediate['bonus'] += 95
            cue(obj, 'drain', design.GOLD)
            aura(target, design.GOLD)
        elif physical and kind(obj) == 'safe':
            # Pay the visible code first, even if its final hit broke a glass part.
            code = f.get('code')
            if not code:
                set_code(obj, r.field)
                continue
            if target.config['texture'] != code[f['progress']]:
                if f['progress']:
                    cue(obj, 'miss', design.RED)
                f['progress'] = 0
            else:
                f['progress'] += 1
                if f['progress'] == 3:
                    r.immediate['money'] += 70
                    cue(obj, 'safe', design.GOLD)
                    set_code(obj, r.field, reset=True)
                else:
                    cue(obj, 'lock')
            set_code(obj, r.field)


def prevent_heat(r, target):
    choices = [o for o in r.field.objects if kind(o) == 'fuse' and ready(o) and nearby(o, target, reach(o))]
    if not choices:
        return False
    fuse = min(choices, key=lambda o: o.body.position.get_distance(target.body.position))
    fuse.flags['spent'] = True
    cue(fuse, 'burn', design.RED)
    target.cooldown = target.cooldown_timer = target.activations = 0
    target.shape.sensor = kind(target) in ('trap', 'safe')
    aura(target, design.CYAN)
    return True


def contact(key, ball, target):
    g = game_context.game
    r = g.round_instance
    data = r.immediate
    f = target.flags
    value = 0
    match key:
        case 'counter':
            f['count'] = (f.get('count', 0)+1) % 4
            value = 45 if f['count'] else 450
        case 'detonator':
            value = 30
            radius = reach(target)
            f['charge'] = 0
            r.burst(target.body.position, radius, sound=False)
            for obj in r.field.objects:
                if (obj not in r.pulsed and obj.shape.type != 'flipper' and kind(obj) != 'safe'
                        and not obj.cooldown and ready(obj) and nearby(obj, target, radius)):
                    r.pulsed.add(obj)
                    r.pulses.append(obj)
        case 'roulette':
            prize = f.get('prize', 0)
            channel, amount = PRIZES[prize]
            if channel == 'money' and amount < 0:
                data[channel] -= min(-amount, max(0, g.money))
            else:
                data[channel] += amount
            f['prize'] = (prize + random.randrange(1, len(PRIZES))) % len(PRIZES)
        case 'vault':
            value = min(400, max(0, int(g.money*.2)))
        case 'glass':
            if f.get('spent'):
                return False
            value = 650
            f['spent'] = True
            r.burst(target.body.position, 62, sound=False)
            r.field.delete(target)
        case 'capacitor':
            value = int(f.get('charge', 0))
            f['charge'] = 0
        case 'pulsar':
            value = -90 if int(f.get('phase', 0)) else 220
        case 'mirror':
            data['reflected'] = r.state.get('last_hit', 0)
        case 'auction':
            step = f.get('step', 0)
            value = 80 << step
            if random.random() < .25:
                data['money'] -= min(5 << step, max(0, g.money))
                f['step'] = 0
                cue(target, 'miss', design.RED)
            else:
                f['step'] = min(4, step+1)
        case 'magnet':
            value = 65
        case 'trap':
            value = 55
            if not data['repeat'] and not data['remote']:
                ball.flags['capture'] = [.7, *target.body.position, target.body.angle]
                ball.anchor = None
                ball.shape.sensor = True
                ball.body.velocity = (0, 0)
                ball.body.position = target.body.position
        case 'fuse':
            value = 15
        case 'battery':
            f['charge'] = min(5, f.get('charge', 0)+1)
        case 'spinner':
            if data['remote']:
                target.body.angular_velocity += 12
    data['score'] += value
    if key == 'roulette' and amount < 0:
        cue(target, 'miss', design.RED)
    else:
        cue(target, key, design.RED if value < 0 else design.GOLD if value >= 200 else design.CYAN)
    return True


def roll(ball):
    if kind(ball) == 'd20' and not ball.flags.get('roll'):
        # A saved lane cannot be rerolled by waiting, reloading or playing another conversion.
        state = game_context.game.round_instance.state
        seed = state['die_seed'] + state['launches']
        ball.flags['roll'] = random.Random(seed).randint(1, 20)
        cue(ball, 'd20', design.VIOLET)


def ball_value(ball, r, air):
    match kind(ball):
        case 'crystal':
            return 0, 4
        case 'ceramic':
            return 0, .7
        case 'd20':
            return 0, DIE[ball.flags['roll']] if ball.flags.get('roll') else 1
        case 'comet':
            return min(320, int(80*air)), 1
        case 'hail':
            return 0, 6 if not r.ball_queue and len(r.active_balls) == 1 else .6
    return 0, 1


def orb(key, ball):
    r = game_context.game.round_instance
    data = r.immediate
    bonus, factor = ball_value(ball, r, data['air'])
    data['bonus'] += bonus
    data['multi'] *= factor
    if key == 'piggy':
        ball.flags['coins'] = ball.flags.get('coins', 0) + 4
        cue(ball, key, design.GOLD)
    elif key == 'comet' and bonus > 65:
        cue(ball, key, design.GOLD)
    elif key == 'hail' and factor > 1:
        cue(ball, key, design.GOLD)
    elif not data['repeat'] and not data['remote']:
        if key == 'chrome' and random.random() < .24:
            r.request_reactivation()
            cue(ball, key)
        elif key == 'crystal' and random.random() < .12:
            ball.flags['shattered'] = True
            r.burst(ball.body.position, 60, sound=False)
            cue(ball, key)
        elif key in ('magnetic','ceramic'):
            cue(ball, key)
    return True


def lose(r, ball):
    for obj in r.field.objects:
        if kind(obj) == 'auction':
            obj.flags['step'] = 0
        elif kind(obj) == 'safe':
            set_code(obj, r.field, reset=True)
    if kind(ball) == 'piggy':
        payout = ball.flags.pop('coins', 0)
        game_context.game.money += payout
        if payout:
            r.hit_effects.append(HitEffect((round(ball.body.position.x)+r.field.position[0], 665),
                                           '+$'+str(payout), design.GOLD))
        r.burst((ball.body.position.x, 665), 65, sound=False)
        cue(ball, 'payout', design.GOLD)
    ball.flags.pop('capture', None)


def integrate_velocity(body, gravity, damping, dt):
    # World gravity can be modified by a boss or time warp even before launch.
    game = game_context.game
    r = game.round_instance
    if r and not r.ball_launched:
        gravity = game.config.gravity
    pymunk.Body.update_velocity(body, gravity, damping, dt)


def magnets(r, ball, dt):
    if 'metal' not in ball.tags:
        return
    magnetic = kind(ball) == 'magnetic'
    pull = push = pymunk.Vec2d(0, 0)
    for obj in r.field.objects + (r.active_balls if magnetic else []):
        if obj is ball or not ready(obj) or obj.flags.get('capture'):
            continue
        repel = kind(obj) in ('magnet','magnetic')
        if obj.shape.type == 'ball' and not repel:
            continue
        if not (magnetic and 'metal' in obj.tags or kind(obj) == 'magnet'):
            continue
        offset = obj.body.position - ball.body.position
        d = offset.length
        radius = obj.config.get('range',145) if kind(obj) == 'magnet' else 145
        if 0 < d < radius:
            direction = offset.normalized() * (1-d/radius)**2
            if magnetic and repel:
                push -= 4500*direction
            else:
                pull += 1040*direction
    if pull.length or push.length:
        # Cap net pull below gravity, including light balls and overlapping fields.
        mass = ball.body.mass
        limit = .8 * r.field.space.gravity.length * mass
        force = pull.normalized()*min(pull.length,limit) + push.normalized()*min(push.length,3600)
        ball.body.velocity += force * (dt/mass)


def hold(ball, dt):
    timer, x, y, angle = ball.flags['capture']
    ball.body.position = (x,y)
    ball.body.velocity = (0,0)
    ball.shape.sensor = True
    ball.flags['capture'][0] -= dt
    if timer <= dt:
        ball.flags.pop('capture')
        # Round.advance_effects ticks every device later in this same physics step.
        for obj in game_context.game.field.objects:
            if kind(obj) == 'trap' and obj.body.position == (x, y):
                obj.flags['rearm'] = 2 + dt
                break
        ball.shape.sensor = False
        ball.anchor = None
        ball.body.velocity = pymunk.Vec2d(830,0).rotated(angle)
        cue(ball,'release')


def tick(r, dt):
    flying = any(not b.flags.get('capture') and not b.flags.get('shattered') for b in r.active_balls)
    for obj in r.field.objects:
        if not ready(obj):
            if kind(obj) == 'spinner':
                obj.body.angular_velocity = 0
                obj.flags['previous'] = obj.body.angle
            continue
        f = obj.flags
        key = kind(obj)
        if key == 'spinner':
            speed = obj.body.angular_velocity
            obj.body.angular_velocity = max(-40, min(40, speed*math.exp(-1.35*dt)))
            angle = obj.body.angle
            f['turn'] = f.get('turn', 0) + angle - f.get('previous',angle)
            f['previous'] = angle
            if abs(f['turn']) >= math.tau:
                f['turn'] -= math.copysign(math.tau,f['turn'])
                earned = (60 + min(180, int(abs(speed)*6))) * rules.base_multiplier()
                r.score += earned
                r.hit_effects.append(HitEffect(obj.body.position + r.field.position, '+'+format_number(earned), design.GOLD))
                cue(obj, 'turn', design.GOLD)
        elif flying:
            if key == 'detonator':
                f['charge'] = min(6, f.get('charge',0)+dt)
            elif key == 'capacitor':
                f['charge'] = min(600, f.get('charge',0)+60*dt)
            elif key == 'pulsar':
                f['phase'] = (f.get('phase',0)+dt) % 2


def tail(ball, surface):
    g = game_context.game
    r = g.round_instance
    if kind(ball) != 'comet' or not r or ball not in r.active_balls or not r.ball_launched:
        return
    power = min(1, (r.state['elapsed'] - ball.flags.get('last_touch',0))/4)
    for i in range(round(16*power),0,-1):
        p = ball.body.position - ball.body.velocity.normalized() * (i*4)
        width = 12-i//2
        color = design.RED if i>7 else design.GOLD if i>3 else design.TEXT
        pygame.draw.rect(surface,color,(round(p.x-width/2),round(p.y-width/2),width,width))


# Vertices of a regular icosahedron. Only exposed faces are rasterized.
_phi = (1 + math.sqrt(5)) / 2
_vertices = [pygame.Vector3(*v) for a in (-1,1) for b in (-_phi,_phi)
             for v in [(0,a,b), (a,b,0), (b,0,a)]]
_faces = [(i,j,k) for i,j,k in combinations(range(12),3)
          if all(_vertices[p].distance_to(_vertices[q]) < 2.01
                 for p,q in ((i,j),(i,k),(k,j)))]


@lru_cache(maxsize=60)
def rolling_die(step):
    tile = pygame.Surface((32,32),pygame.SRCALPHA)
    points = [v.rotate_x(6*step).rotate_y(12*step)*7.9 for v in _vertices]
    for i,j,k in _faces:
        a,b,c = points[i],points[j],points[k]
        normal = (a+b+c).normalize()
        if normal.z < 0:
            continue
        light = min(1, max(0, .35+.65*normal.dot((-0.45,-0.6,0.65))))
        color = tuple(int(x+(y-x)*light) for x,y in zip(design.INK,design.VIOLET))
        xy = [(round(16+p.x),round(16+p.y)) for p in (a,b,c)]
        pygame.draw.polygon(tile,color,xy)
        pygame.draw.polygon(tile,design.TEXT if light > .8 else design.VIOLET,xy,1)
    return tile


def face(ball, surface):
    if kind(ball) != 'd20':
        return False
    r = game_context.game.round_instance
    live = r and ball in r.active_balls
    x,y = ball.body.position
    if live and not r.ball_launched:
        step = pygame.time.get_ticks()//32
        surface.blit(rolling_die(step%60), (round(x)-16,round(y)-16))
        value = 1 + (step//2*7 % 20)
        color = design.TEXT
    else:
        ball.sprite.draw(surface,(x-15,y-15),(30,30))
        value = ball.flags.get('roll', '?') if live else '?'
        color = design.GOLD if value == 20 else design.TEXT
    pygame.draw.rect(surface, design.INK, (x-8,y-7,16,15))
    design.label(surface, str(value), (round(x),round(y)), 16, color, True)
    return True


def halo(obj, surface, preview=False):
    radius = round(reach(obj))
    if not radius or obj.disabled or obj.flags.get('spent'):
        return
    color = design.GOLD if kind(obj) == 'fuse' else design.RED if kind(obj)=='detonator' else design.CYAN
    ring = ring_image(radius, color, preview)
    surface.blit(ring, ring.get_rect(center=obj.body.position))


@lru_cache(maxsize=160)
def ring_image(radius, color, preview):
    image = pygame.Surface((radius*2+2,)*2,pygame.SRCALPHA)
    center = (radius+1,)*2
    if preview:
        pygame.draw.circle(image, (*color,16),center,radius)
    pygame.draw.circle(image,(*color,160 if preview else 33),center,radius,2 if preview else 1)
    return image


def panel(obj, screen):
    key, f = kind(obj), obj.flags
    x,y = map(round, obj.body.position)
    color = design.TEXT
    size = 16
    if key == 'counter':
        n = f.get('count',0)
        text = str(4-n)
        color = [(114,225,129), design.CYAN, design.GOLD, (255,100,98)][n]
        size = 22
    elif key == 'roulette':
        channel, amount = PRIZES[f.get('prize',0)]
        text = ('-' if amount < 0 else '') + ('$' if channel == 'money' else '') + str(abs(amount))
        color = design.RED if amount < 0 else design.GOLD if channel == 'money' else design.TEXT
        size = 14 if len(text) > 3 else 16
    elif key == 'capacitor':
        level = int(f.get('charge',0))
        pygame.draw.rect(screen,design.INK,(x-15,y+9,30,4))
        pygame.draw.rect(screen,design.CYAN,(x-15,y+9,round(level/20),4))
        text = str(level)
    elif key == 'pulsar':
        negative = int(f.get('phase',0))
        text = '-' if negative else '+'
        color = design.RED if negative else design.CYAN
        size = 22
    elif key == 'auction':
        step = f.get('step',0)
        text = '$'+str(5 << step)
        color = design.GOLD
        y += 12
    elif key == 'battery':
        for i in range(5):
            pygame.draw.rect(screen, design.CYAN if i < f.get('charge',0) else design.EDGE,
                             (x-7,y+9-4*i,14,3))
        return
    elif key == 'fuse' and f.get('spent'):
        text = 'X'
        color = design.RED
    elif key == 'safe':
        for index, name in enumerate(f.get('code',())):
            cx = x + (index-1)*19
            pygame.draw.rect(screen, design.INK, (cx-9,y-11,18,22))
            sprite = game_context.game.textures[name]
            sprite.draw(screen, (cx-8,y-8), (16,16))
            if index < f['progress']:
                pygame.draw.rect(screen,design.CYAN,(cx-9,y-11,18,22),2)
                pygame.draw.lines(screen,design.TEXT,False,[(cx-4,y),(cx,y+4),(cx+6,y-5)],2)
        return
    else:
        return
    image = design.lettering(text,size,color)
    rect = image.get_rect(center=(x,y))
    pygame.draw.rect(screen,design.INK,rect.inflate(4,0),border_radius=3)
    screen.blit(image,rect)
