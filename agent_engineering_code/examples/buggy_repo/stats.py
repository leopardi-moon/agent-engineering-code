"""Small statistics helpers."""


def trailing_mean(xs, w):
    """Return the mean of the last w values ending at each position.

    The window at position i is xs[i-w+1 .. i], shortened at the start.
    """
    out = []
    for i in range(len(xs)):
        window = xs[i:i + w]
        out.append(sum(window) / len(window))
    return out
