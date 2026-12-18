import game_context


def unique_balls():
    balls = [ball.config['name'] for ball in game_context.game.field.balls]
    return len(balls) == len(set(balls))


def effect(difference, mode, arbiters=None, card=None):
    game = game_context.game
    if not unique_balls():
        return False
    if mode == 's':
        game.round_instance.immediate["mult_bonus"] += difference
    elif mode == 'm':
        game.round_instance.immediate["multi"] *= difference
    return True
