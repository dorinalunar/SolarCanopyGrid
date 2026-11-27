# SolarCanopyGrid

**Deterministic rooftop footprint rasterization and rectilinear solar array partitioning Intelligent Contract on GenLayer.**

`SolarCanopyGrid` fetches authoritative NYC building footprint polygons (`MultiPolygon` GeoJSON) by Building Identification Number (`BIN`), validates simple polygon topology in fixed-point integer arithmetic (`10^12` micro-degrees), rasterizes strictly interior cells on an `8 x 8` grid, and solves an exact dynamic-programming partition minimizing panel count and perimeter.

## Live Deployment (GenLayer Studio Dev — Chain ID 61997)

- **Contract Address:** `0xE9Da2A3A897A42609FA6Cc56520c3BAE7ecB87e6`
- **GenLayer Studio Dev:** [Import Contract](https://studio-dev.genlayer.com/?import-contract=0xE9Da2A3A897A42609FA6Cc56520c3BAE7ecB87e6)
- **Explorer:** [View on Explorer](https://explorer-studio-dev.genlayer.com/address/0xE9Da2A3A897A42609FA6Cc56520c3BAE7ecB87e6)
- **Contract SHA-256:** `e25b370799dc011004cca8740263e84668b67cdcefb775ddffc52dae0d83bc22`

## Architecture & Pipeline

1. **Authoritative Footprint Retrieval (`register_building_canopy`)**
   - Queries NYC Open Data (`5zhs-2jue.json`) inside a consensus-verified non-deterministic block (`gl.vm.run_nondet_unsafe`) with strict duplicate-key rejection and payload size bounds (`<= 16 KB`).
2. **Fixed-Point Geometric Validation (`parse_scaled_degree`, `verify_simple_polygon`, `canonicalize_building_ring`)**
   - Converts decimal coordinates into exact `10^12` scaled integers, verifies closed non-self-intersecting rings with non-zero signed area, and normalizes vertex winding and start anchor for deterministic `geometry_sha256` hashing.
3. **Interior Grid Rasterization & DP Partitioning (`discretize_footprint_grid`, `optimize_rectilinear_layout`)**
   - Identifies grid cells strictly enclosed inside the polygon boundary without edge crossings, then applies 2D prefix-sum dynamic programming to decompose active cells into minimal-count, minimal-perimeter rectangular solar sub-arrays.
4. **On-Chain Query Interface (`get_building_canopy`, `get_survey_stats`)**
   - Exposes canonical JSON layouts, bounding boxes, interior bitmaps, and cumulative surveyed building counts.

## Repository Layout

```text
SolarCanopyGrid/
├── .github/workflows/ci.yml      # Ruff lint + pytest CI pipeline
├── contracts/
│   └── SolarCanopyGrid.py        # GenLayer Intelligent Contract
├── docs/
│   └── ARCHITECTURE.md           # Fixed-point geometry & DP solver specification
├── fixtures/
│   └── sample_footprint.json     # Sample NYC BIN GeoJSON fixture
├── scripts/
│   └── verify_integrity.py       # AST & SHA-256 verification helper
├── tests/
│   └── test_solar_canopy_grid.py # Unit tests for geometry, DP solver & contract storage
├── README.md
├── STUDIO_DEV_DEPLOY.md
├── pyproject.toml
└── requirements-dev.txt
```

## Quick Verification

```bash
pip install -r requirements-dev.txt
ruff check contracts/ tests/ scripts/
pytest -v
python scripts/verify_integrity.py
```
