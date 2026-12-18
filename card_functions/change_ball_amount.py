from game_objects import Ball
import game_context


def effect(difference, arbiters=None, card=None):
    game = game_context.game
    round_ = game.round_instance
    for _ in range(difference):
        ball = Ball(game.config.objects_settings['ball']['standard'], game.config.ball_start,
                    game.textures.get(game.config.objects_settings['ball']['standard']['texture']))
        game.field.balls.append(ball)
        if round_ is not None and round_.running:
            round_.ball_queue.append(ball)
            round_.ball_queue_coords.append(game.config.ball_queue_lower_y)
    game.config.balls += difference
    return True


def negative_effect(difference, arbiters=None, card=None):
    game = game_context.game
    round_ = game.round_instance
    running = round_ is not None and round_.running
    candidates = round_.ball_queue if running else game.field.balls
    candidates = [b for b in reversed(game.field.balls) if b in candidates]
    if len(candidates) < difference or len(game.field.balls) <= difference:
        return False
    for _ in range(difference):
        ball = candidates.pop(0)
        if running:
            index = round_.ball_queue.index(ball)
            round_.ball_queue.pop(index)
            round_.ball_queue_coords.pop(index)
        game.field.balls.remove(ball)
    game.config.balls -= difference
    return True
