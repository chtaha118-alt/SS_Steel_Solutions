"""Dimension fields shared by product entry and the weight calculator."""

TYPES = {
    "Sheet": ("Sheet", [("length_mm", "Length", "mm"), ("width_mm", "Width", "mm"),
                        ("thickness_mm", "Thickness", "mm")]),
    "round_bar shaft": ("Round bar shaft", [("diameter_mm", "Diameter", "mm"),
                                             ("length_m", "Length", "m")]),
    "rebar": ("Rebar", [("diameter_mm", "Diameter", "mm"), ("length_m", "Length", "m")]),
    "square_bar": ("Square bar", [("side_mm", "Side", "mm"), ("length_m", "Length", "m")]),
    "flat_bar": ("Flat bar", [("width_mm", "Width", "mm"), ("thickness_mm", "Thickness", "mm"),
                              ("length_m", "Length", "m")]),
    "angle": ("Angle", [("leg1_mm", "Leg 1", "mm"), ("leg2_mm", "Leg 2", "mm"),
                        ("thickness_mm", "Thickness", "mm"), ("length_m", "Length", "m")]),
    "I beam": ("I beam", [("kg_per_metre", "Weight per metre", "kg/m"),
                          ("length_m", "Length", "m")]),
    "H beam": ("H beam", [("kg_per_metre", "Weight per metre", "kg/m"),
                          ("length_m", "Length", "m")]),
}
