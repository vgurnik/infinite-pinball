"""Read-only scoring and tooltip data. Rendering cannot trigger effects or spend RNG."""

import game_context
import rules
import hardware
from card_functions import collector, shot
from utils.text import format_card_description, format_number, loc


def number(value):
    if abs(value) >= 1e6:
        return format_number(value, 6)
    return f'{value:.4f}'.rstrip('0').rstrip('.') or '0'


def signed(value):
    return ('+' if value >= 0 else '') + number(value)


def flight():
    g = game_context.game
    r = g.round_instance
    if g.ui.mode not in ('round', 'round_finishable') or not r.active_balls:
        return {}
    ball = r.active_balls[0]
    f = ball.flags
    return dict(speed=ball.body.velocity.length if r.ball_launched else None,
                first=f.get('first_launch'), hits=f.get('contacts', 0)+1,
                air=max(0, r.state['elapsed']-f.get('last_touch', 0)) if r.ball_launched else 0,
                high=r.ball_launched and ball.body.position.y < g.config.bottom_wall_y/3,
                recoil=f.get('recoil', False))


def contribution(card, e, context, amp):
    kind, *args = e['params']
    points, mult, factor = shot.values(card, kind, args, **context, rust_hits=card.flags.get('hits', 0)+1)
    return points * (amp if points > 0 else 1), mult * amp, factor


def live_values():
    g = game_context.game
    r = g.round_instance
    hand = g.inventory.items
    applied = r.applied_cards.items if g.ui.mode in ('round', 'round_finishable') else []
    context = flight()
    points, base, factor = 0, rules.base_multiplier(), 1
    if context and r.ball_launched:
        extra, multiplier = hardware.ball_value(r.active_balls[0], r, context['air'])
        points += extra
        factor *= multiplier
    additions, copies = [], []
    for card in hand + applied:
        amp = rules.amplify(card, flash=False)
        for e in card.effects:
            if e['usage'] == 'active' and (not card.active or not e['duration']):
                continue
            if e['name'] == 'growth':
                if e['params'][0] == 'climb':
                    base += card.flags['value'] * amp
                elif e['params'][0] == 'copy':
                    copies.append(amp)
            elif e['trigger'] == 'collision':
                if e['name'] == 'shot':
                    p, m, x = contribution(card, e, context, amp)
                    if p > 0:
                        additions.append(p)
                    points += p
                    base += m
                    factor *= x
                elif e['name'] in ('multiply_score', 'collector'):
                    if e['name'] == 'collector' and not collector.unique_balls():
                        continue
                    v, mode = e['params']
                    v = card.flags.get(v, 0) if isinstance(v, str) else v
                    if mode == 's':
                        base += v
                    elif mode == 'm':
                        factor *= v
    copied = min(additions, default=0)
    return (points + copied * sum(copies), base, factor), copied


def indicators():
    g = game_context.game
    r = g.round_instance
    if (g.ui.mode in ('round', 'round_finishable') and r.readout_time > 0
            and r.readout_hand == g.inventory.items + r.applied_cards.items):
        return r.readout, True
    return live_values()[0], False


def tinted(text, scale):
    if scale == 1:
        return text
    return ('<up>' if scale > 1 else '<down>') + text + '</>'


def card_details(card):
    """Format the rule and a separate live value, without dispatching callbacks."""
    g = game_context.game
    r = g.round_instance
    props, flags = card.properties, card.flags
    text = loc(props['description'])
    effects = card.effects
    if props.get('type') != 'card':
        return format_card_description(text, effects, flags), ''
    key = card.name.removeprefix('card.').removesuffix('.name')
    held = card in g.inventory.items
    applied = card in r.applied_cards.items
    prospective = not held and not applied
    amp = rules.amplify(card, flash=False, prospective=prospective)
    growth = 0 if rules.thief(card) else 1
    current = ''
    for e in effects:
        name, params = e['name'], e['params']

        def replace(index, value, scale):
            nonlocal text
            text = text.replace(f'#[{name}.{index}]', tinted(value, scale))

        def adjust(index, scale):
            if scale != 1:
                replace(index, number(params[index] * scale), scale)

        if name == 'shot':
            kind = params[0]
            ctx = dict(flight(), prospective=prospective)
            p, m, x = contribution(card, e, ctx, amp)
            if kind in ('fast', 'slow'):
                adjust(2, amp)
            elif kind in ('flat', 'metal', 'first', 'air', 'rarities'):
                adjust(1, amp)
            if kind in ('air', 'memory'):
                index = 2 if kind == 'air' else 1
                if rules.limited(card, 'flight' if kind == 'air' else 'memory'):
                    adjust(index, amp)
                else:
                    replace(index, '∞', 2)
            if kind in ('first', 'air', 'fast', 'slow', 'memory', 'value'):
                current = tinted(signed(p), amp if p > 0 else 1)
            elif kind in ('saved', 'rarities'):
                modified = m and (kind == 'saved' or amp > 1 or m > params[1])
                current = tinted(signed(m), 2 if modified else 1)
            elif kind not in ('flat', 'metal', 'rust'):
                current = tinted('x' + number(x), x if kind == 'insurance' else 1)
                if kind == 'bang':
                    done = min(params[1], max(0, ctx.get('hits', 1)-1))
                    current += f' · {done}/{params[1]}'
        elif name == 'growth':
            if params[0] == 'solder':
                # Only the positive portion of the stored score can be amplified.
                value = flags['value']
                delta = params[1]
                extra = (max(0, value + delta) - max(0, value)) * (amp - 1)
                index = 'sale' if delta < 0 else 1
                replace(index, number(abs(delta + extra)), 1 + extra)
            elif params[0] == 'climb':
                adjust(1, growth * amp)
                current = tinted(signed(flags['value'] * amp), amp if flags['value'] else 1)
            elif params[0] == 'copy':
                copied = live_values()[1] * amp
                current = tinted(signed(copied), 2 if copied else 1)
            elif params[0] == 'extend':
                current = f"{flags['count'] % params[1]}/{params[1]}"
        elif name == 'change_score_multiplier' and params[1] == 's':
            adjust(0, amp if e['trigger'] == 'use' else amp * growth)
        elif name == 'change_card_flag' and params[0] == 'mult' and params[2] == 's' and params[1] > 0:
            adjust(1, growth)
        elif name == 'ledger':
            if params[0] == 'inflate':
                replace(1, number((params[1]-1)*100*growth) + '%', growth)
            elif params[0] == 'dividend':
                adjust(2, amp * growth)
                gained = tinted(signed(flags.get('gained', 0)), flags.get('gain_scale', 1))
                current = f"{gained} · ${number(flags['bank'])}/{params[1]}"
            elif params[0] == 'cut':
                current = f"{number(flags['bank'])}/{params[2]}"
                if not rules.limited(card, 'commission'):
                    replace(3, '∞', 2)
        elif name == 'double_money' and key == 'ticket':
            money = g.money * (params[0]-1)
            if rules.limited(card, 'cash'):
                money = min(money, params[1])
            else:
                replace(1, '∞', 2)
            current = tinted(('-$' if money < 0 else '+$') + number(abs(money)), 2 if money > params[1] else 1)
        elif name == 'cashback':
            price = props['price']
            if not held and price > 1:
                price //= 2
            current = tinted('$' + number(price * params[0]), 0 if not price else 1)
        elif name == 'collector':
            current = 'x' + number(params[0] if collector.unique_balls() else 1)
        if e['duration'] > 0 and e['usage'] == 'active':
            original = next((v['duration'] for v in props['effects']
                             if v['effect'] == name and v.get('duration', 0) > 0), e['duration'])
            split = 'cycles' in flags if applied else bool(rules.cards('triple'))
            if split:
                replace('duration', '3 x ' + number(original / 3), 2)
            elif applied:
                replace('duration', number(original), 1)
            if applied:
                seconds = f"{e['duration']:.1f}" + loc('design.seconds')
                if split:
                    seconds += f" · {3-flags['cycles']}/3"
                current = tinted(seconds, 2 if split or flags.get('extended') else 1)

    if key in ('peak', 'devil', 'boost'):
        current = 'x' + number(flags['mult'])
    elif key in ('adrenaline', 'useful'):
        amount = flags.get('addition', flags.get('gained', 0))
        current = tinted(signed(amount), flags.get('gain_scale', 1))
    elif key == 'brittle':
        current = f"{min(1, flags['broken'])}/1"
    elif props.get('unlock_at'):
        target = props['unlock_at']
        current = f"{min(flags['count'], target)}/{target}"
        if key == 'rust':
            current += f" · {flags['hits'] % 4}/4"
    elif key == 'pro_mode':
        current = f"{number(r.score)}/{number(g.score_needed * (2 if held else 4))}"
    elif key == 'film':
        previous = r.state.get('film')
        current = loc(previous['name']) if previous and g.ui.mode.startswith('round') else '-'
    elif key == 'dupe':
        current = next((loc(c.name) for c in g.inventory.items if c.usable('round')), '-')
    elif key in ('platinum', 'bank_dep'):
        if rules.cards('audit'):
            current = tinted('$0', 0)
            for e in effects:
                token = '#[' + e['name'] + '.0]'
                text = text.replace(token, tinted('0', 0))
        else:
            rate, cap = g.config.interest_rate, g.config.interest_cap
            current = f"{number(rate*100)}% · ${number(cap)}"
    elif key == 'ball_loan':
        balls = len(r.ball_queue) + int(bool(r.active_balls) and not r.ball_launched)
        if not g.ui.mode.startswith('round') or not r.running:
            balls = len(g.field.balls)
        current = '$' + number(balls * effects[0]['params'][0])
    return format_card_description(text, effects, flags), loc('design.now').format(current) if current else ''
