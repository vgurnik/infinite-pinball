from game_objects import Ball
import hardware
import game_context
from game_effects import aura


def effect(ball_name, arbiters=None, card=None):
    game = game_context.game
    if game.round_instance is not None and game.round_instance.running:
        for ball in game.round_instance.active_balls[:]:
            new_ball = Ball(game.config.objects_settings["ball"][ball_name], game.config.ball_start,
                            game.textures.get(game.config.objects_settings["ball"][ball_name]["texture"]))
            game.round_instance.active_balls.remove(ball)
            persistent = ball in game.field.balls
            if persistent:
                game.field.balls.remove(ball)
            ball.remove(game.field.space)
            game.round_instance.active_balls.append(new_ball)
            if persistent:
                game.field.balls.append(new_ball)
            new_ball.activate(game.field.space, ball.body.position)
            new_ball.inherit_flight(ball)
            new_ball.body.velocity = ball.body.velocity
            if game.round_instance.ball_launched:
                hardware.roll(new_ball)
            aura(new_ball)
            return True
    return False
