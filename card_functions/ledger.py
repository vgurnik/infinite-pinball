import math
import design
import game_context
import rules
from game_effects import aura


def effect(action, *args, arbiters=None, card=None):
    game = game_context.game
    f = card.flags
    match action:
        case 'tips':
            game.money += args[0]
            game.round_instance.immediate.setdefault('hits', []).append((f"+${args[0]}", design.GOLD))
        case 'rebate':
            if arbiters[0] is card:
                return False
            refund = int(arbiters[0].properties['buy_price'] * args[0])
            if not refund:
                return False
            game.money += refund
        case 'dividend':
            units, f['bank'] = divmod(f['bank'] + game.immediate['paid_interest'], args[0])
            if not units:
                return False
            growth = units * args[1]
            if not rules.stolen(card, growth):
                gain = growth * rules.amplify(card)
                game.flags['base_mult'] += gain
                f['gained'] = f.get('gained', 0) + gain
                if gain != growth:
                    f['gain_scale'] = gain / growth
        case 'inflate':
            increase = f['factor'] * (args[0] - 1)
            if not rules.stolen(card, increase):
                f['factor'] += increase
            game.flags['price_scale'] = game.flags.get('price_scale', 1) * args[1]
            game.sound.play('tick')
        case 'cut':
            earned = max(0, game.round_instance.immediate['earned'])
            due, f['bank'] = divmod(round(f['bank'] + earned * args[0], 6), args[1])
            if not due:
                return False
            paid = int(min(due, args[2]) if rules.limited(card, 'commission') else due)
            game.money += paid
            game.round_instance.immediate['hits'].append((f"+${paid}", design.GOLD))
        case 'debt' if game.money < 0:
            game.immediate['$additional'].append([-math.ceil(-game.money * args[0]), 'design.debt'])
        case _:
            return False
    if action in ('cut', 'tips', 'rebate', 'dividend'):
        game.sound.play('tick')
    aura(card, design.GOLD)
    return True
