import game_context


def effect(coefficient, cap, arbiters=None, card=None):
    game = game_context.game
    delta = game.money * (coefficient - 1)
    if card and 'cap:cash' in card.tags and game.round_instance.active('bypass'):
        game.money += delta
    else:
        game.money += min(delta, cap)
    return True
