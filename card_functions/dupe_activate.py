from inventory import InventoryItem
import game_context


def effect(arbiters=None, card=None):
    game = game_context.game
    for item in game.inventory.items:
        if item.usable('round'):
            duplicate = InventoryItem(item.properties, item.sprite, init_pos=(item.pos.x+20, item.pos.y))
            if game.round_instance.play_card(duplicate, consume=False, remember=False):
                return True
    return False
