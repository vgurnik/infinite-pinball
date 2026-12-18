from hardware import orb


def effect(key, arbiters=None):
    return orb(key, arbiters[0])
