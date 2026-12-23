def plan_cuts(pieces, rod=12.0, optimise=True):
    """First-fit decreasing if optimise, else cut in the order received."""
    if any(p <= 0 or p > rod for p in pieces):
        raise ValueError(f"Each piece must be between 0 and {rod} m.")
    rods = []
    for p in sorted(pieces, reverse=True) if optimise else pieces:
        fits = [r for r in (rods if optimise else rods[-1:]) if sum(r) + p <= rod + 1e-9]
        if fits:
            fits[0].append(p)
        else:
            rods.append([p])
    return rods
