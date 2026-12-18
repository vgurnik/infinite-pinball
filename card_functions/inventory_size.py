import game_context


def effect(difference, axis='slots', limit=None, arbiters=None, card=None):
    inv = game_context.game.inventory
    if limit is not None and getattr(inv, axis) + difference > limit:
        return False
    return inv.resize(difference, axis)


def negative_effect(difference, axis='slots', limit=None, arbiters=None, card=None):
    return game_context.game.inventory.resize(-difference, axis)
