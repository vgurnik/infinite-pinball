import rules


def effect(flag, difference, mode, arbiters=None, card=None):
    if mode == 's':
        if flag == 'addition':
            difference = card.flags.pop('_addition', difference)
        if flag == 'mult' and rules.stolen(card, difference):
            return True
        if flag not in card.flags:
            card.flags[flag] = 0
        card.flags[flag] += difference
    elif mode == 'm':
        if flag not in card.flags:
            card.flags[flag] = 1
        card.flags[flag] *= difference
    elif mode == 'e':
        if flag == 'addition':
            card.flags.pop('gain_scale', None)
        card.flags[flag] = difference
    return True
