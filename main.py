import os
import sys
import tempfile


def smoke_test():
    """Exercise the packaged resources, dynamic modules, render and save round trip."""
    os.environ.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
    import pygame
    import effects
    import save_system
    import game_context
    from game import PinballGame
    with tempfile.TemporaryDirectory() as directory:
        os.environ['APPDATA'] = directory
        game = game_context.game = PinballGame()
        game.new_run()
        assert game.sound.music and game.sound.sounds['tmpchime']
        assert len(game.sound.sounds['ws_vault']) == 2
        assert 'ws_trap' in game.textures and 'ws_d20_card' in game.textures
        for collection in game.config.shop_items.values():
            for item in collection:
                for spec in item.get('effects', []):
                    name = spec.get('effect')
                    if name and name != 'delete_object':
                        assert effects.get_card_function(name) or effects.get_card_function(name, negative=True), name
                for rule in item.get('functional', []):
                    assert effects.get_functional(rule['name'])
        for group in game.config.objects_settings.values():
            for obj in group.values():
                for spec in obj.get('effects', []):
                    if spec.get('effect'):
                        assert effects.get_object_function(spec['effect'])
        r = game.round_instance
        r.running = True
        r.recharge()
        ball = r.active_balls[0]
        ball.body.position = (200, 245)
        ball.body.velocity = (0, 300)
        for _ in range(30):
            game.field.update(game.config.max_dt)
        assert r.score > 0
        r.draw(.01)
        save_system.save()
        assert save_system.load() and game.round_instance.score == r.score
        from card_functions.convert_ball import effect as convert
        r = game.round_instance
        r.running = True
        assert convert('d20')
        r.draw(.01)
        r.update_ramp()
        assert 1 <= r.active_balls[0].flags['roll'] <= 20
        pygame.quit()


if __name__ == "__main__":
    if '--smoke-test' in sys.argv:
        smoke_test()
    else:
        import game_context
        from game import PinballGame
        game_context.game = PinballGame()
        game_context.game.run()
