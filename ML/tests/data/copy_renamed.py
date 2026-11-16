def mean_score(values):
    s = 0
    n = 0
    for v in values:
        if v >= 1:
            s += v
            n += 1
    if n == 0:
        return -1
    return s / n


def get_max(values):
    top = None
    for v in values:
        if top is None or v > top:
            top = v
    return top


def letter(points):
    if points >= 85:
        return "A"
    elif points >= 75:
        return "B"
    elif points >= 65:
        return "C"
    return "D"