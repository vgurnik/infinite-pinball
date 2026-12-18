import game_context


def effect(arbiters=None, card=None):
    field = game_context.game.field
    field.shield_count += 1
    field.shield.sensor = False
    return True


def negative_effect(arbiters=None, card=None):
    field = game_context.game.field
    field.shield_count = max(0, field.shield_count - 1)
    field.shield.sensor = not field.shield_count
    return True
