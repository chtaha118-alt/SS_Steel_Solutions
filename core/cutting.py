import re

from core.product_dimensions import UNIT_TO_METRES

_NUMBER = r"([0-9]+(?:\.[0-9]+)?)"


def can_cut(product):
    """Only long sections can be cut from a rod; sheets cannot."""
    return product.get("category") != "Sheet"


def rod_length_m(product):
    """Stock length in metres from the size label, or None if it is not stated.

    Understands "Diameter: 12 mm; Length: 12 m" and "12 mm x 12 m".
    """
    label = product.get("size_label") or ""
    match = (re.search(rf"Length:\s*{_NUMBER}\s*(mm|in|ft|m)\b", label, re.IGNORECASE)
             or re.search(rf"[x\u00d7]\s*{_NUMBER}\s*(ft|m)\s*$", label, re.IGNORECASE))
    if not match:
        return None
    length = float(match.group(1)) * UNIT_TO_METRES[match.group(2).lower()]
    return length if length > 0 else None


def plan_cuts(pieces, rod=12.0, optimise=True):
    """First-fit decreasing if optimise, else cut in the order received."""
    if any(p <= 0 or p > rod + 1e-9 for p in pieces):
        raise ValueError(f"Each piece must be between 0 and {rod:g} m.")
    rods = []
    for p in sorted(pieces, reverse=True) if optimise else pieces:
        fits = [r for r in (rods if optimise else rods[-1:]) if sum(r) + p <= rod + 1e-9]
        if fits:
            fits[0].append(p)
        else:
            rods.append([p])
    return rods
