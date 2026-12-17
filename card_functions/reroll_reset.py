import game_context


def effect(arbiters=None, card=None):
    game = game_context.game
    if game.ui.mode != "shop":
        return False
    game.reroll_cost = game.flags['reroll_start_cost']
    return True
