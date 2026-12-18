import pymunk
import design
import game_context
from game_effects import aura
from inventory import InventoryItem


def effect(kind, arbiters=None, card=None):
    game = game_context.game
    r = game.round_instance
    if not r.running:
        return False
    if kind == 'film':
        props = r.state['film']
        if not props or 'film' in props.get('tags', []):
            return False
        copy = InventoryItem.from_catalog(props, card.pos)
        point = r.aim_point
        r.aim_point = r.state.get('film_point')
        try:
            return r.play_card(copy, consume=False, remember=False)
        finally:
            r.aim_point = point
    if kind == 'rewind':
        if not r.ball_launched or not any(b.flags.get('trail') for b in r.active_balls):
            return False
        for ball in r.active_balls:
            trail = ball.flags.get('trail')
            if not trail:
                continue
            _, x, y, vx, vy = trail[0]
            ball.body.position = x, y
            ball.body.velocity = vx, vy
            ball.anchor = None
            trail.clear()
            aura(ball, design.VIOLET, .7)
        game.sound.play('reverse')
    elif kind == 'blast':
        if r.aim_point is None or not r.ball_launched:
            return False
        for ball in r.active_balls:
            v = ball.body.position - pymunk.Vec2d(*r.aim_point)
            if v.length < 220:
                direction = v.normalized() if v.length else pymunk.Vec2d(0, -1)
                ball.body.velocity += direction * (1100 * (1 - v.length / 220))
                aura(ball, design.GOLD)
        r.burst(r.aim_point, 220)
    elif kind == 'freeze':
        if not r.ball_launched or r.active('freeze'):
            return False
        game.sound.play('reverse')
    elif kind == 'bypass':
        for obj in r.field.objects:
            if obj.cooldown > 1 and not obj.disabled:
                obj.cooldown = obj.cooldown_timer = obj.activations = 0
                obj.shape.sensor = obj.config.get('background', False) or obj.config['class'] == 'trap'
                aura(obj)
        game.sound.play('charge')
    else:
        game.sound.play('charge')
    return True
