"""Tags, event filters and per-round sequence matching. No catalog content here."""


def labels(value):
    return {value} if isinstance(value, str) else set(value or ())


def tags(subject):
    if subject is None:
        return set()
    if isinstance(subject, dict):
        data = subject
    elif hasattr(subject, 'properties'):
        data = subject.properties
    else:
        data = getattr(subject, 'config', {})
        if not isinstance(data, dict):
            return set()
    result = labels(data.get('tags'))
    for key in ('type', 'name', 'class', 'object_type', 'rarity', 'usage'):
        if data.get(key):
            result.add(data[key])
    if hasattr(subject, 'shape'):
        result.update(('object', subject.shape.type))
    if data.get('type') == 'card' and not data.get('effects'):
        result.add('passive')
    if hasattr(subject, 'effects'):
        for effect in subject.effects:
            if effect.get('usage'):
                result.add(effect['usage'])
    return result


def matches(actual, required):
    if not isinstance(required, dict):
        return labels(required) <= actual
    any_of = labels(required.get('any'))
    return (labels(required.get('all')) <= actual and
            (not any_of or bool(actual & any_of)) and
            not actual & labels(required.get('none')))


def subjects(scope, owner, arbiters):
    if scope == 'self':
        return [owner] if owner is not None else []
    objects = [o for o in arbiters or () if hasattr(o, 'shape')]
    if scope == 'ball':
        return [o for o in objects if o.shape.type == 'ball']
    if scope == 'target':
        return [o for o in objects if o.shape.type != 'ball']
    return objects


def applicable(effect, owner, arbiters, inventory):
    for scope, query in effect.get('where', {}).items():
        if scope in ('self', 'ball', 'target', 'objects'):
            if not any(matches(tags(o), query) for o in subjects(scope, owner, arbiters)):
                return False
        elif not inventory.find(owner, scope, query):
            return False
    return True


class Sequences:
    """Track only events from channels used by each enabled sequence."""
    def __init__(self, game):
        self.game = game
        self.history = {}
        self.dispatching = False

    def enabled(self):
        names = set(self.game.flags.get('combos', []))
        for item in self.game.inventory.items:
            names.update(labels(item.properties.get('combos')))
        return names & self.game.config.combos.keys()

    def prune(self):
        for name in self.history.keys() - self.enabled():
            del self.history[name]

    def feed(self, channel, event_tags, arbiters):
        if self.dispatching or not self.game.config.combos:
            return
        self.prune()
        for name in sorted(self.enabled()):
            spec = self.game.config.combos[name]
            steps = spec['steps']
            if not any(step['kind'] == channel for step in steps):
                continue
            events = self.history.setdefault(name, [])
            events.append((channel, sorted(event_tags)))
            del events[:-len(steps)]
            if len(events) != len(steps) or not all(
                    kind == step['kind'] and matches(set(seen), step.get('tags'))
                    for (kind, seen), step in zip(events, steps)):
                continue
            self.dispatching = True
            try:
                self.game.callback('combo', arbiters, {name, 'sequence'} | labels(spec.get('tags')))
            finally:
                self.dispatching = False
