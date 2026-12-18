import game_context


def effect(difference, mode, arbiters=None, card=None):
    game = game_context.game
    balls = [ball.config["name"] for ball in game.field.balls]
    if len(balls) != len(set(balls)):
        return False
    if mode == 's':
        game.round_instance.immediate["mult_bonus"] += difference
    elif mode == 'm':
        game.round_instance.immediate["multi"] *= difference
    return True
