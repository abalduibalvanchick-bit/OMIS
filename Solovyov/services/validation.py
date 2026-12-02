from math import isfinite


def _number(value, minimum=0):
    if not isfinite(value) or value < minimum:
        raise ValueError(f"Значение должно быть не меньше {minimum}.")
    return value
