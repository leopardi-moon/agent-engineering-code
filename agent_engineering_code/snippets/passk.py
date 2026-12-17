def pass_at_k(n: int, c: int, k: int) -> float:
    """P(some of k trials pass); c of n passed."""
    return 1 - comb(n - c, k) / comb(n, k)


def pass_hat_k(n: int, c: int, k: int) -> float:
    """P(all k trials succeed); c of n passed."""
    return comb(c, k) / comb(n, k)
