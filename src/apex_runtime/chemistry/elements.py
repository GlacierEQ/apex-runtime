from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ElementInfo:
    atomic_number: int
    symbol: str
    name: str
    atomic_weight: float
    valence: int


PERIODIC_TABLE: dict[str, ElementInfo] = {
    "H": ElementInfo(1, "H", "Hydrogen", 1.008, 1),
    "He": ElementInfo(2, "He", "Helium", 4.0026, 0),
    "Li": ElementInfo(3, "Li", "Lithium", 6.94, 1),
    "Be": ElementInfo(4, "Be", "Beryllium", 9.0122, 2),
    "B": ElementInfo(5, "B", "Boron", 10.81, 3),
    "C": ElementInfo(6, "C", "Carbon", 12.011, 4),
    "N": ElementInfo(7, "N", "Nitrogen", 14.007, 3),
    "O": ElementInfo(8, "O", "Oxygen", 15.999, 2),
    "F": ElementInfo(9, "F", "Fluorine", 18.998, 1),
    "Ne": ElementInfo(10, "Ne", "Neon", 20.180, 0),
    "Na": ElementInfo(11, "Na", "Sodium", 22.990, 1),
    "Mg": ElementInfo(12, "Mg", "Magnesium", 24.305, 2),
    "Al": ElementInfo(13, "Al", "Aluminium", 26.982, 3),
    "Si": ElementInfo(14, "Si", "Silicon", 28.085, 4),
    "P": ElementInfo(15, "P", "Phosphorus", 30.974, 5),
    "S": ElementInfo(16, "S", "Sulfur", 32.06, 2),
    "Cl": ElementInfo(17, "Cl", "Chlorine", 35.45, 1),
    "Ar": ElementInfo(18, "Ar", "Argon", 39.948, 0),
    "K": ElementInfo(19, "K", "Potassium", 39.098, 1),
    "Ca": ElementInfo(20, "Ca", "Calcium", 40.078, 2),
    "Cr": ElementInfo(24, "Cr", "Chromium", 51.9961, 3),
    "Mn": ElementInfo(25, "Mn", "Manganese", 54.938044, 2),
    "Fe": ElementInfo(26, "Fe", "Iron", 55.845, 3),
    "Co": ElementInfo(27, "Co", "Cobalt", 58.933194, 2),
    "Ni": ElementInfo(28, "Ni", "Nickel", 58.6934, 2),
    "Cu": ElementInfo(29, "Cu", "Copper", 63.546, 2),
    "Zn": ElementInfo(30, "Zn", "Zinc", 65.38, 2),
    "Br": ElementInfo(35, "Br", "Bromine", 79.904, 1),
    "Ag": ElementInfo(47, "Ag", "Silver", 107.868, 1),
    "Sn": ElementInfo(50, "Sn", "Tin", 118.71, 4),
    "I": ElementInfo(53, "I", "Iodine", 126.90447, 1),
    "Ba": ElementInfo(56, "Ba", "Barium", 137.327, 2),
    "Pt": ElementInfo(78, "Pt", "Platinum", 195.084, 4),
    "Au": ElementInfo(79, "Au", "Gold", 196.967, 3),
    "Hg": ElementInfo(80, "Hg", "Mercury", 200.592, 2),
    "Pb": ElementInfo(82, "Pb", "Lead", 207.2, 2),
    "U": ElementInfo(92, "U", "Uranium", 238.02891, 6),
}


def split_formula_and_charge(formula: str) -> tuple[str, int]:
    cleaned = formula.strip()
    if cleaned == "e-":
        return "", -1
    caret_match = re.match(r"^(.*)\^(\d*)([+-])$", cleaned)
    if caret_match:
        body, mag_str, sign = caret_match.groups()
        mag = int(mag_str) if mag_str else 1
        return body, mag if sign == "+" else -mag
    bare_match = re.match(r"^(.*?)([+-])$", cleaned)
    if bare_match:
        body, sign = bare_match.groups()
        return body, 1 if sign == "+" else -1
    return cleaned, 0


def parse_species_formula(formula: str) -> tuple[dict[str, int], int]:
    body, charge = split_formula_and_charge(formula)
    if not body:
        return {}, charge
    return parse_formula(body), charge


def parse_formula(formula: str) -> dict[str, int]:
    def parse_tokens(segment: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        idx = 0
        n = len(segment)

        while idx < n:
            if segment[idx] in "([":
                bracket_level = 1
                inner_start = idx + 1
                idx += 1
                while idx < n and bracket_level > 0:
                    if segment[idx] in "([":
                        bracket_level += 1
                    elif segment[idx] in ")]":
                        bracket_level -= 1
                    idx += 1
                inner_segment = segment[inner_start : idx - 1]
                sub_counts = parse_tokens(inner_segment)

                match_mult = re.match(r"^(\d+)", segment[idx:])
                mult = 1
                if match_mult:
                    mult = int(match_mult.group(1))
                    idx += len(match_mult.group(1))

                for elem, cnt in sub_counts.items():
                    counts[elem] = counts.get(elem, 0) + cnt * mult
            else:
                elem_match = re.match(r"^([A-Z][a-z]?)(\d*)", segment[idx:])
                if not elem_match:
                    raise ValueError(
                        f"Invalid chemical symbol syntax at: {segment[idx:]}"
                    )
                elem = elem_match.group(1)
                qty_str = elem_match.group(2)
                qty = int(qty_str) if qty_str else 1
                counts[elem] = counts.get(elem, 0) + qty
                idx += len(elem_match.group(0))

        return counts

    clean_formula, _charge = split_formula_and_charge(formula)
    if not clean_formula:
        return {}
    return parse_tokens(clean_formula)


def calculate_molar_mass(formula: str) -> float:
    composition = parse_formula(formula)
    total_mass = 0.0
    for symbol, count in composition.items():
        if symbol not in PERIODIC_TABLE:
            raise KeyError(
                f"Element '{symbol}' not found in standard periodic table registry"
            )
        total_mass += PERIODIC_TABLE[symbol].atomic_weight * count
    return total_mass
