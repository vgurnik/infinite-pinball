import game_context


def effect(score, money, arbiters=None):
    game = game_context.game
    game.round_instance.immediate["score"] += score
    game.round_instance.immediate["money"] += money
    target = next((o for o in arbiters or [] if o.shape.type == 'bumper'), None)
    if target and target.config['class'] in ('bumper_big','bumper_small','bouncy_coin'):
        game.sound.play(target.config.get('sound','tmpchime'))
