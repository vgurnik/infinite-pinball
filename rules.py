"""Shared queries for shop costs, hand positions and tagged modifiers."""
import game_context
import design
from game_effects import aura


def cards(tag):
    return [card for card in game_context.game.inventory.items if tag in card.tags]


def neighbor(card, direction):
    inv = game_context.game.inventory
    if card not in inv.items:
        return None
    cells = inv.cells()
    col,row = cells[inv.items.index(card)]
    dst = (col+direction,row) if inv.columns > 1 else (col,row+direction)
    if dst in cells:
        return inv.items[cells.index(dst)]
    return None


def amplify(card, *, flash=True, prospective=False):
    amps = game_context.game.inventory.find(card, 'adjacent', 'amp', prospective=prospective)
    if flash:
        for amp in amps:
            aura(amp, design.VIOLET, .22)
    return 1 + sum(item.properties.get('boost', 0) for item in amps)


def thief(card):
    receiver = neighbor(card, 1)
    return receiver if receiver and 'trojan' in receiver.tags else None


def stolen(card, increase):
    receiver = thief(card)
    if increase <= 0 or receiver is None:
        return False
    receiver.flags['value'] = round(receiver.flags['value'] + increase, 6)
    aura(receiver, design.RED)
    return True


def base_multiplier():
    game = game_context.game
    value = game.flags['base_mult']
    for amp in cards('amp'):
        for neighbor_card in game.inventory.find(amp, 'adjacent'):
            for effect in neighbor_card.effects:
                if (effect['name'] == 'change_score_multiplier' and effect['trigger'] == 'use'
                        and effect['usage'] == 'passive' and effect['params'][1] == 's'):
                    value += effect['params'][0] * amp.properties['boost']
    return value


def credit_limit():
    return sum(c.properties['credit'] for c in cards('credit'))


def affordable(cost):
    return cost <= game_context.game.money + credit_limit()


def prices():
    game = game_context.game
    if not game.shop:
        return
    scale = game.flags.get('price_scale', 1) * 2 ** len(cards('markup'))
    for c in cards('discount'):
        scale *= 1 - c.properties['discount']
    for item in game.shop.items:
        p = item.properties
        base = p.setdefault('shelf_price', p['buy_price'])
        p['buy_price'] = round(base * scale)


def purchase(item):
    game = game_context.game
    game.money -= item.properties['buy_price']
    for modifier in cards('discount') + cards('credit') + cards('markup'):
        if modifier is not item and ('credit' not in modifier.tags or game.money < 0):
            aura(modifier, design.RED if 'markup' in modifier.tags else design.GOLD)
    if item.properties['type'] == 'immediate':
        game.sound.play('charge')
    else:
        aura(item)
    game.callback('purchase', [item], item.tags)
    prices()


def limited(card, name):
    return 'cap:' + name in card.tags and not game_context.game.round_instance.active('bypass')
