"""Point bonuses are evaluated before copy effects, independently of hand order."""
from collections import Counter
import game_context
import rules
import design
from game_effects import aura


def values(card, kind, args, *, speed=None, first=False, air=0, high=False,
           recoil=False, hits=0, repeat=False, rust_hits=0, prospective=False):
    """Pure card contribution, shared by collision resolution and live readouts."""
    game = game_context.game
    points = 0
    factor = 1
    mult = 0
    match kind:
        case 'flat':
            points = args[0]
        case 'fast' if speed is not None and speed >= args[0]:
            points = args[1]
        case 'slow' if speed is not None and speed <= args[0]:
            points = args[1]
        case 'first' if first:
            points = args[0]
        case 'air':
            points = int(air * args[0])
            if rules.limited(card, 'flight'):
                points = min(points, args[1])
        case 'high' if high:
            factor = args[0]
        case 'recoil' if recoil:
            factor = args[0]
        case 'pockets':
            factor += max(0, game.inventory.max_size - len(game.inventory.items) - int(prospective)) * args[0]
        case 'bang' if hits == args[0] and not repeat:
            factor = args[1]
        case 'factor':
            factor = card.flags['factor']
        case 'broke':
            factor = args[0] if game.money < 0 else args[1] if not game.money else args[2]
        case 'debt' if game.money < 0:
            factor = args[0]
        case 'value':
            points = card.flags['value']
        case 'memory':
            points = card.flags['value']
            if rules.limited(card, 'memory'):
                points = min(points, args[0])
        case 'saved':
            mult = card.flags['value']
        case 'rarities':
            counts = Counter(c.properties['rarity'] for c in game.inventory.items if c.properties['type'] == 'card')
            if prospective:
                counts[card.properties['rarity']] += 1
            mult = args[0] * sum(n == 1 for n in counts.values())
        case 'insurance':
            factor = args[0] ** len(rules.cards('negative'))
        case 'metal':
            points = args[0]
        case 'rust' if rust_hits % args[0] == 0:
            factor = 0
    return points, mult, factor


def effect(kind, *args, arbiters=None, card=None):
    game = game_context.game
    r = game.round_instance
    ball, part = arbiters
    data = r.immediate
    if kind == 'rust' and not data['repeat']:
        card.flags['hits'] += 1
    points, mult, factor = values(
        card, kind, args, speed=ball.body.velocity.length,
        first=ball.flags.get('first_launch'), air=data['air'],
        high=part.body.position.y < game.config.bottom_wall_y / 3,
        recoil=ball.flags.get('recoil'), hits=ball.flags.get('contacts', 0),
        repeat=data['repeat'] or data.get('remote', False), rust_hits=card.flags.get('hits', 0))
    if kind == 'metal':
        aura(ball, design.GOLD, .2)
    if kind == 'bang' and factor != 1:
        r.burst(part.body.position, 125)
    if kind == 'rust' and factor == 0:
        game.sound.play('short')
        aura(part, design.RED)
    if not points and not mult and factor == 1:
        return False
    amp = rules.amplify(card)
    if points:
        bonus = points * (amp if points > 0 else 1)
        data['bonus'] += bonus
        if bonus > 0:
            data['contributions'].append(bonus)
    data['multi'] *= factor
    data['mult_bonus'] += amp * mult
    if kind != 'metal':
        aura(card, design.RED if not factor else design.GOLD if factor != 1 else design.CYAN, .22)
    return True
