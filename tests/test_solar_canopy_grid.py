import importlib.util
import json
import sys
import types
from pathlib import Path


def _load_contract_module():
    gl_mod = types.ModuleType("genlayer")

    class _UserError(Exception):
        pass

    class _Return:
        def __init__(self, calldata):
            self.calldata = calldata

    class _TreeMap(dict):
        def __class_getitem__(cls, _item):
            return cls

    class _Contract:
        pass

    class _Public:
        @staticmethod
        def view(fn):
            return fn

        @staticmethod
        def write(fn):
            return fn

    gl_mod.gl = gl_mod
    gl_mod.Contract = _Contract
    gl_mod.TreeMap = _TreeMap
    gl_mod.u256 = int
    gl_mod.public = _Public()
    gl_mod.vm = types.SimpleNamespace(
        UserError=_UserError,
        Return=_Return,
        run_nondet_unsafe=lambda sample, _verify: sample(),
    )
    gl_mod.nondet = types.SimpleNamespace(
        web=types.SimpleNamespace(get=lambda _url: None),
    )

    sys.modules["genlayer"] = gl_mod

    contract_path = Path(__file__).resolve().parent.parent / "contracts" / "SolarCanopyGrid.py"
    spec = importlib.util.spec_from_file_location("solar_canopy_grid", contract_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, gl_mod


mod, gl = _load_contract_module()


def _new_contract():
    instance = mod.SolarCanopyGrid()
    instance.canopy_layouts = {}
    return instance


def test_fixed_point_coordinate_parsing():
    assert mod.parse_scaled_degree("-74.0135", 180) == -74_013_500_000_000
    assert mod.parse_scaled_degree("40.7039", 90) == 40_703_900_000_000
    assert mod.parse_scaled_degree(0, 90) == 0


def test_rectangular_raster_and_dp_partition():
    fixture_path = Path(__file__).resolve().parent.parent / "fixtures" / "sample_footprint.json"
    sample_data = json.loads(fixture_path.read_text(encoding="utf-8"), parse_float=str)
    ring = mod.canonicalize_building_ring(sample_data, 1001005)
    assert len(ring) == 4

    bounds, rows = mod.discretize_footprint_grid(ring)
    assert len(bounds) == 4
    assert rows[0] == "0" * 8 and rows[-1] == "0" * 8
    assert rows[1] == "01111110"

    count, perimeter, tiles = mod.optimize_rectilinear_layout(rows)
    assert count == 1
    assert perimeter == 24
    assert tiles == [{"row": 1, "column": 1, "height": 6, "width": 6}]


def test_l_shaped_dp_decomposition():
    l_grid = [
        "11110000",
        "11110000",
        "11111111",
        "11111111",
        "00000000",
        "00000000",
        "00000000",
        "00000000",
    ]
    count, perimeter, tiles = mod.optimize_rectilinear_layout(l_grid)
    assert count == 2
    assert len(tiles) == 2
    assert sum(t["width"] * t["height"] for t in tiles) == 24


def test_contract_register_and_query():
    fixture_path = Path(__file__).resolve().parent.parent / "fixtures" / "sample_footprint.json"
    raw_bytes = fixture_path.read_bytes()
    gl.nondet.web.get = lambda _url: types.SimpleNamespace(status=200, body=raw_bytes)

    contract = _new_contract()
    assert contract.get_survey_stats() == {"plans": 0}
    assert contract.get_building_canopy(1001005) == {}

    contract.register_building_canopy(1001005)
    assert contract.get_survey_stats() == {"plans": 1}

    stored = contract.get_building_canopy(1001005)
    assert stored["bin"] == 1001005
    assert stored["tile_count"] == 1
    assert stored["cell_count"] == 36
    assert len(stored["geometry_sha256"]) == 64
