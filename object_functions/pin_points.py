import game_context


def effect(mult, arbiters=None):
    game = game_context.game
    for arb in arbiters:
        if arb.config["name"] == "object.pinpoint.name":
            arb.flags["sprite"] = 1 - arb.flags["sprite"]
    number = 0
    all_hit = True
    for obj in game.field.objects:
        if obj.config["name"] == "object.pinpoint.name":
            number += 1
            if obj.flags["sprite"] == 0:
                all_hit = False
                break
    if all_hit and number > 1:
        game.round_instance.immediate["bonus"] += number * mult
        for obj in game.field.objects:
            if obj.config["name"] == "object.pinpoint.name":
                obj.flags["sprite"] = 0
        return True
    if all_hit:
        game.round_instance.immediate["bonus"] += mult // 10
        return True
    return True  # Toggling a pin consumes its cooldown even without a payout.
