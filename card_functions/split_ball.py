from game_objects import Ball
import game_context


def effect(arbiters=None, card=None):
    game = game_context.game
    if game.round_instance is not None and game.round_instance.running and game.round_instance.ball_launched:
        for ball in game.round_instance.active_balls:
            game.round_instance.active_balls.append(Ball(ball.config, ball.body.position, ball.sprite))
            game.round_instance.active_balls[-1].activate(game.field.space)
            twin = game.round_instance.active_balls[-1]
            twin.flags.update(first_launch=ball.flags.get('first_launch', False),
                              last_touch=game.round_instance.state['elapsed'])
            if ball.flags.get('roll'):
                twin.flags['roll'] = ball.flags['roll']
            twin.body.velocity = ball.body.velocity.rotated(0.35) + (100, -60)
            ball.body.velocity = ball.body.velocity.rotated(-0.35) - (100, 0)
            return True
    return False
