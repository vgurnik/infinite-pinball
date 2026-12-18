import game_context
import rules


def effect(difference, mode, arbiters=None, card=None):
    if isinstance(difference, str):
        difference = card.flags.get(difference, 0)
    if mode == 's':
        # Reversible acquisition bonuses are not growth. Adrenaline tracks the
        # exact amount granted so moving or selling a neighbor cannot leak it.
        if card is not None and card in game_context.game.inventory.items:
            nominal = difference
            if rules.stolen(card, difference):
                difference = 0
            else:
                difference *= rules.amplify(card)
            if difference != nominal:
                card.flags['gain_scale'] = difference / nominal
            if 'addition' in card.flags:
                card.flags['_addition'] = difference
            else:
                card.flags['gained'] = card.flags.get('gained', 0) + difference
        game_context.game.flags["base_mult"] += difference
    elif mode == '-s':
        game_context.game.flags["base_mult"] -= difference
    elif mode == 'm':
        game_context.game.flags["base_mult"] *= difference
    return True


def negative_effect(difference, mode, arbiters=None, card=None):
    if isinstance(difference, str):
        difference = card.flags.get(difference, 0)
    if mode == 's':
        game_context.game.flags["base_mult"] -= difference
    elif mode == '-s':
        game_context.game.flags["base_mult"] += difference
    elif mode == 'm':
        game_context.game.flags["base_mult"] /= difference
    return True
