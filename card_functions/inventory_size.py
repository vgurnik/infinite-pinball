import game_context


def effect(difference, axis='slots', arbiters=None, card=None):
    return game_context.game.inventory.resize(difference, axis)


def negative_effect(difference, axis='slots', arbiters=None, card=None):
    return game_context.game.inventory.resize(-difference, axis)
