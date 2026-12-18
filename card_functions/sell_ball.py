import game_context


def effect(sell_for, arbiters=None, card=None):
    game = game_context.game
    if game.round_instance is None or not game.round_instance.running:
        return False
    for ball in game.round_instance.active_balls[:]:
        if ball in game.field.balls and len(game.field.balls) == 1:
            continue
        game.round_instance.active_balls.remove(ball)
        if ball in game.field.balls:
            game.field.balls.remove(ball)
            game.config.balls = len(game.field.balls)
        ball.remove(game.field.space)
        game.money += sell_for
        return True
    return False
