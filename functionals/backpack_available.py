import game_context


def evaluate():
    return game_context.game.inventory.columns < 3
