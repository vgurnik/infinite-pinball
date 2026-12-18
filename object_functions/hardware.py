from hardware import contact


def effect(key, arbiters=None):
    return contact(key, *arbiters)
