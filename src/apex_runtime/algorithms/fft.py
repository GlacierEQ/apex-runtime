from __future__ import annotations

import cmath
import math
from collections.abc import Sequence


def next_power_of_two(value: int) -> int:
    if value <= 1:
        return 1
    return 1 << (value - 1).bit_length()


def cooley_tukey_fft(signal: Sequence[complex], inverse: bool = False) -> list[complex]:
    size = len(signal)
    if size <= 1:
        return list(signal)
    if (size & (size - 1)) != 0:
        raise ValueError(f"Signal length must be a power of two, got {size}")

    transformed = list(signal)
    bits = (size - 1).bit_length()

    for i in range(size):
        rev = 0
        temp = i
        for _ in range(bits):
            rev = (rev << 1) | (temp & 1)
            temp >>= 1
        if i < rev:
            transformed[i], transformed[rev] = transformed[rev], transformed[i]

    angle_sign = 2.0 * math.pi if inverse else -2.0 * math.pi
    length = 2
    while length <= size:
        half_len = length // 2
        theta = angle_sign / length
        step_twiddle = cmath.rect(1.0, theta)
        for i in range(0, size, length):
            current_twiddle = 1.0 + 0.0j
            for j in range(half_len):
                u = transformed[i + j]
                v = transformed[i + j + half_len] * current_twiddle
                transformed[i + j] = u + v
                transformed[i + j + half_len] = u - v
                current_twiddle *= step_twiddle
        length <<= 1

    if inverse:
        transformed = [x / size for x in transformed]

    return transformed


def multiply_polynomials(
    poly_a: Sequence[float], poly_b: Sequence[float]
) -> list[float]:
    if not poly_a or not poly_b:
        return []

    target_degree = len(poly_a) + len(poly_b) - 1
    padded_size = next_power_of_two(target_degree)

    complex_a = [complex(x) for x in poly_a] + [0.0j] * (padded_size - len(poly_a))
    complex_b = [complex(x) for x in poly_b] + [0.0j] * (padded_size - len(poly_b))

    spectrum_a = cooley_tukey_fft(complex_a, inverse=False)
    spectrum_b = cooley_tukey_fft(complex_b, inverse=False)

    spectrum_product = [a * b for a, b in zip(spectrum_a, spectrum_b, strict=True)]
    convolved = cooley_tukey_fft(spectrum_product, inverse=True)

    return [x.real for x in convolved[:target_degree]]


def multiply_integer_polynomials(
    poly_a: Sequence[int], poly_b: Sequence[int]
) -> list[int]:
    float_res = multiply_polynomials(
        [float(x) for x in poly_a], [float(x) for x in poly_b]
    )
    return [round(x) for x in float_res]
