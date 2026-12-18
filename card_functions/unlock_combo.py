import game_context


def effect(name, arbiters=None, card=None):
    game = game_context.game
    unlocked = game.flags.setdefault('combos', [])
    if name not in game.config.combos or name in unlocked:
        return False
    unlocked.append(name)
    return True


def negative_effect(name, arbiters=None, card=None):
    game = game_context.game
    game.flags['combos'].remove(name)
    game.round_instance.sequences.prune()
    return True
