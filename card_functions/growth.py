import random
import game_context
import design
import rules
from game_effects import aura


def effect(action, *args, arbiters=None, card=None):
    game = game_context.game
    r = game.round_instance
    data = r.immediate
    f = card.flags
    match action:
        case 'solder':
            f['value'] += args[0]
        case 'climb':
            if not rules.stolen(card, args[0]):
                f['value'] = round(f['value'] + args[0], 6)
            data['mult_bonus'] += f['value'] * rules.amplify(card)
        case 'drop':
            f['value'] = 0
            r.score = round(r.score - max(0, r.score) * args[0], 6)
            game.sound.play('short')
        case 'record':
            f['best'] = max(f['best'], data['earned'])
            return True
        case 'read':
            f['value'] = int(f['best'] * args[0])
            f['best'] = 0
        case 'copy':
            if not data['contributions']:
                return False
            data['bonus'] += min(data['contributions']) * rules.amplify(card)
        case 'extend':
            f['count'] += 1
            timed = [c for c in r.applied_cards.items if any(e['duration'] > 0 for e in c.effects)]
            if f['count'] % args[0] or not timed:
                return False
            target = min(timed, key=lambda c: max(e['duration'] for e in c.effects))
            for e in target.effects:
                if e['duration'] > 0:
                    e['duration'] += args[1]
            target.flags['extended'] = True
            target.duration = max(target.duration, max(e['duration'] for e in target.effects))
            aura(target, design.GOLD)
            game.sound.play('tick')
        case 'salvage':
            from inventory import InventoryItem
            if len(game.inventory.items) >= game.inventory.max_size:
                return False
            part = InventoryItem.from_catalog(random.choice(game.config.shop_items['buildable']), card.pos)
            if not game.inventory.add_item(part):
                return False
            aura(part, design.GOLD)
            game.sound.play('install')
        case 'count':
            if arbiters and arbiters[0] is card:
                return False
            f['count'] += 1
        case _:
            return False
    aura(card, design.VIOLET)
    return True
