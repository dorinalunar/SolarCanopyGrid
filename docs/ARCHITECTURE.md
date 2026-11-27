# SolarCanopyGrid Geometry & Consensus Specification

## Fixed-Point Arithmetic
- All longitude and latitude values are parsed via regex into exact integer multiples of `FIXED_POINT_UNIT = 10**12` (12 decimal places), eliminating IEEE-754 floating-point divergence across validator nodes.
- Bounding box span is constrained to `(0, 0.02]` degrees (`SCALE // 50`).

## Canonical Polygon Normalization
- Closed rings (`ring[0] == ring[-1]`) with `4..65` vertices are stripped of the duplicate closing vertex, checked for self-intersection and zero area, rotated to the lexicographically smallest vertex, and oriented consistently before SHA-256 hashing.

## Dynamic Programming Rectilinear Decomposition
- Given an `8 x 8` binary interior mask, 2D prefix sums evaluate rectangular block occupancy in `O(1)` time.
- Memoized recursive splitting minimizes `(panel_count, total_perimeter)` across all horizontal and vertical guillotine cuts.
