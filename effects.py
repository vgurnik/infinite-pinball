from importlib import import_module
import game_context
import mechanics
from game_effects import aura


def get_card_function(name, negative=False):
    if name is None:
        return None
    try:
        card_module = import_module('card_functions.'+name)
    except ModuleNotFoundError:
        return None
    if negative:
        if getattr(card_module, 'negative_effect', None) is None:
            return None
        return card_module.negative_effect
    if getattr(card_module, 'effect', None) is None:
        return None
    return card_module.effect


def get_object_function(name):
    if name is None:
        return None
    try:
        obj_module = import_module('object_functions.'+name)
    except ModuleNotFoundError:
        return None
    return obj_module.effect


def get_functional(name):
    if name is None:
        return None
    try:
        func_module = import_module('functionals.'+name)
    except ModuleNotFoundError:
        return None
    return func_module.evaluate


def call(effect, arbiters=None, card=None, *, owner=None):
    game = game_context.game
    owner = card if card is not None else owner
    if not mechanics.applicable(effect, owner, arbiters, game.inventory):
        return False
    kwargs = {}
    if card is not None:
        kwargs['card'] = card
    if arbiters is not None:
        kwargs['arbiters'] = arbiters
    handler = effect['effect']
    result = handler(*effect['params'], **kwargs) if handler else True
    if result is False:
        return False
    r = game.round_instance
    if 'reactivate' in effect and r and r.can_repeat:
        spec = effect['reactivate']
        effect['progress'] = (effect.get('progress', 0) + 1) % max(1, int(spec.get('every', 1)))
        if not effect['progress']:
            r.request_reactivation(spec.get('extra', 1))
    if 'aura' in effect:
        spec = effect['aura']
        scope = spec.get('at', 'self')
        if scope in ('self', 'ball', 'target', 'objects'):
            targets = mechanics.subjects(scope, owner, arbiters)
        else:
            targets = game.inventory.find(owner, scope, spec.get('tags'))
        for target in targets:
            if mechanics.matches(mechanics.tags(target), spec.get('tags')):
                aura(target, spec.get('color'), spec.get('seconds', .45))
    if handler or effect.get('tags'):
        game.effect_applied(effect, owner, arbiters)
    return result


def recall(effect, arbiters=None, card=None):
    if effect["negative_effect"] is None:
        return True
    e = effect["negative_effect"]
    p = effect["params"]
    if arbiters is not None:
        if card is not None:
            return e(*p, arbiters=arbiters, card=card)
        return e(*p, arbiters=arbiters)
    if card is not None:
        return e(*p, card=card)
    return e(*p)
