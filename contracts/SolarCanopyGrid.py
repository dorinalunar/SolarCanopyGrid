# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
from hashlib import sha256
import json
import re


NYC_FOOTPRINT_ENDPOINT = "https://data.cityofnewyork.us/resource/5zhs-2jue.json?bin={}&$limit=2"
SUBDIVISION_RESOLUTION = 8
FIXED_POINT_UNIT = 10**12


def abort_with_error(reason: str) -> None:
    raise gl.vm.UserError(reason)


def serialize_canonical(payload) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def reject_duplicate_object_keys(entries):
    mapping = {}
    for k, v in entries:
        if k in mapping:
            raise ValueError("Duplicate JSON key")
        mapping[k] = v
    return mapping


def parse_scaled_degree(raw_coord, max_abs_deg: int) -> int:
    if type(raw_coord) is not int and not isinstance(raw_coord, str):
        abort_with_error("Unsupported coordinate")
    parsed = re.fullmatch(r"(-?)([0-9]{1,3})(?:\.([0-9]{1,12}))?", str(raw_coord))
    if parsed is None:
        abort_with_error("Unsupported coordinate precision")
    neg_sign, integer_part, decimal_part = parsed.groups()
    scaled_val = int(integer_part) * FIXED_POINT_UNIT + int((decimal_part or "").ljust(12, "0"))
    if scaled_val > max_abs_deg * FIXED_POINT_UNIT:
        abort_with_error("Coordinate outside geographic bounds")
    return -scaled_val if neg_sign else scaled_val


def signed_cross_2d(origin, pt_a, pt_b) -> int:
    return (pt_a[0] - origin[0]) * (pt_b[1] - origin[1]) - (pt_a[1] - origin[1]) * (pt_b[0] - origin[0])


def point_lies_on_segment(seg_start, seg_end, target) -> bool:
    return (
        signed_cross_2d(seg_start, seg_end, target) == 0
        and min(seg_start[0], seg_end[0]) <= target[0] <= max(seg_start[0], seg_end[0])
        and min(seg_start[1], seg_end[1]) <= target[1] <= max(seg_start[1], seg_end[1])
    )


def segments_intersect(p1, p2, q1, q2) -> bool:
    orient_p1 = signed_cross_2d(p1, p2, q1)
    orient_p2 = signed_cross_2d(p1, p2, q2)
    orient_q1 = signed_cross_2d(q1, q2, p1)
    orient_q2 = signed_cross_2d(q1, q2, p2)
    if orient_p1 * orient_p2 < 0 and orient_q1 * orient_q2 < 0:
        return True
    return (
        point_lies_on_segment(p1, p2, q1)
        or point_lies_on_segment(p1, p2, q2)
        or point_lies_on_segment(q1, q2, p1)
        or point_lies_on_segment(q1, q2, p2)
    )


def build_polygon_segments(vertices):
    return list(zip(vertices, vertices[1:] + vertices[:1]))


def verify_simple_polygon(vertices) -> None:
    if len(set(vertices)) != len(vertices):
        abort_with_error("Footprint repeats a vertex")
    boundary = build_polygon_segments(vertices)
    if sum(v0[0] * v1[1] - v0[1] * v1[0] for v0, v1 in boundary) == 0:
        abort_with_error("Footprint has zero area")
    for idx, (v0, v1) in enumerate(boundary):
        v2 = vertices[(idx + 2) % len(vertices)]
        if (
            signed_cross_2d(v0, v1, v2) == 0
            and (v1[0] - v0[0]) * (v2[0] - v1[0]) + (v1[1] - v0[1]) * (v2[1] - v1[1]) <= 0
        ):
            abort_with_error("Footprint doubles back")
        for other_idx in range(idx + 2, len(boundary)):
            if idx == 0 and other_idx == len(boundary) - 1:
                continue
            if segments_intersect(v0, v1, *boundary[other_idx]):
                abort_with_error("Footprint self-intersects")


def is_strictly_inside_polygon(probe, boundary) -> bool:
    inside_flag = False
    for v0, v1 in boundary:
        if point_lies_on_segment(v0, v1, probe):
            return False
        if (v0[1] > probe[1]) != (v1[1] > probe[1]) and (signed_cross_2d(v0, v1, probe) > 0) == (
            v1[1] > v0[1]
        ):
            inside_flag = not inside_flag
    return inside_flag


def is_grid_cell_enclosed(x_min: int, y_min: int, x_max: int, y_max: int, boundary) -> bool:
    cell_vertices = [(x_min, y_min), (x_max, y_min), (x_max, y_max), (x_min, y_max)]
    if not all(is_strictly_inside_polygon(corner, boundary) for corner in cell_vertices):
        return False
    cell_edges = build_polygon_segments(cell_vertices)
    for v0, v1 in boundary:
        if x_min <= v0[0] <= x_max and y_min <= v0[1] <= y_max:
            return False
        if any(segments_intersect(v0, v1, e0, e1) for e0, e1 in cell_edges):
            return False
    return True


def discretize_footprint_grid(vertices):
    min_lon = min(x for x, _ in vertices)
    max_lon = max(x for x, _ in vertices)
    min_lat = min(y for _, y in vertices)
    max_lat = max(y for _, y in vertices)
    span_x, span_y = max_lon - min_lon, max_lat - min_lat
    if not 0 < span_x <= FIXED_POINT_UNIT // 50 or not 0 < span_y <= FIXED_POINT_UNIT // 50:
        abort_with_error("Footprint extent outside planner bounds")
    scaled_boundary = build_polygon_segments(
        [((x - min_lon) * SUBDIVISION_RESOLUTION, (y - min_lat) * SUBDIVISION_RESOLUTION) for x, y in vertices]
    )
    bitmap_rows = [
        "".join(
            "1"
            if is_grid_cell_enclosed(
                col * span_x,
                row * span_y,
                (col + 1) * span_x,
                (row + 1) * span_y,
                scaled_boundary,
            )
            else "0"
            for col in range(SUBDIVISION_RESOLUTION)
        )
        for row in range(SUBDIVISION_RESOLUTION)
    ]
    return [min_lon, min_lat, max_lon, max_lat], bitmap_rows


def optimize_rectilinear_layout(bitmap_rows):
    cols, rows = len(bitmap_rows[0]), len(bitmap_rows)
    prefix_sums = [[0] * (cols + 1) for _ in range(rows + 1)]
    for r_idx, line in enumerate(bitmap_rows, 1):
        for c_idx, cell in enumerate(line, 1):
            prefix_sums[r_idx][c_idx] = (
                prefix_sums[r_idx - 1][c_idx]
                + prefix_sums[r_idx][c_idx - 1]
                - prefix_sums[r_idx - 1][c_idx - 1]
                + (cell == "1")
            )
    memo = {}

    def decompose(c0: int, r0: int, c1: int, r1: int):
        state_key = (c0, r0, c1, r1)
        if state_key in memo:
            return memo[state_key]
        active_cells = (
            prefix_sums[r1][c1] - prefix_sums[r0][c1] - prefix_sums[r1][c0] + prefix_sums[r0][c0]
        )
        if active_cells == 0:
            optimal = (0, 0, ())
        elif active_cells == (c1 - c0) * (r1 - r0):
            optimal = (1, 2 * ((c1 - c0) + (r1 - r0)), ((r0, c0, r1, c1),))
        else:
            candidates = [
                (decompose(c0, r0, split_c, r1), decompose(split_c, r0, c1, r1))
                for split_c in range(c0 + 1, c1)
            ]
            candidates.extend(
                (decompose(c0, r0, c1, split_r), decompose(c0, split_r, c1, r1))
                for split_r in range(r0 + 1, r1)
            )
            optimal = min(
                (left[0] + right[0], left[1] + right[1], tuple(sorted(left[2] + right[2])))
                for left, right in candidates
            )
        memo[state_key] = optimal
        return optimal

    panel_count, total_perimeter, rect_regions = decompose(0, 0, cols, rows)
    panels = [
        {"row": r0, "column": c0, "height": r1 - r0, "width": c1 - c0}
        for r0, c0, r1, c1 in rect_regions
    ]
    return panel_count, total_perimeter, panels


def canonicalize_building_ring(api_records, building_bin: int):
    if not isinstance(api_records, list) or len(api_records) != 1 or not isinstance(api_records[0], dict):
        abort_with_error("No unique building footprint")
    record = api_records[0]
    if str(record.get("bin")) != str(building_bin):
        abort_with_error("Footprint identifier mismatch")
    geom = record.get("the_geom")
    if not isinstance(geom, dict) or geom.get("type") != "MultiPolygon":
        abort_with_error("Unsupported footprint geometry")
    polygons = geom.get("coordinates")
    if (
        not isinstance(polygons, list)
        or len(polygons) != 1
        or not isinstance(polygons[0], list)
        or len(polygons[0]) != 1
        or not isinstance(polygons[0][0], list)
    ):
        abort_with_error("A single footprint ring is required")
    raw_points = polygons[0][0]
    if not 4 <= len(raw_points) <= 65 or any(
        not isinstance(pt, list) or len(pt) != 2 for pt in raw_points
    ):
        abort_with_error("Invalid footprint ring size")
    vertices = [(parse_scaled_degree(pt[0], 180), parse_scaled_degree(pt[1], 90)) for pt in raw_points]
    if vertices[0] != vertices[-1]:
        abort_with_error("Footprint is not closed")
    vertices = vertices[:-1]
    verify_simple_polygon(vertices)
    anchor_idx = vertices.index(min(vertices))
    vertices = vertices[anchor_idx:] + vertices[:anchor_idx]
    vertices = min(vertices, vertices[:1] + vertices[:0:-1])
    return vertices


def fetch_and_compute_canopy(building_bin: int) -> dict:
    def fetch_and_solve():
        try:
            res = gl.nondet.web.get(NYC_FOOTPRINT_ENDPOINT.format(building_bin))
            if res.status != 200 or len(res.body) > 16384:
                abort_with_error("Footprint source unavailable")
            parsed_json = json.loads(
                res.body.decode("utf-8"),
                parse_float=str,
                object_pairs_hook=reject_duplicate_object_keys,
            )
        except (ValueError, UnicodeError):
            abort_with_error("Invalid footprint JSON")
        ring = canonicalize_building_ring(parsed_json, building_bin)
        bbox, grid_rows = discretize_footprint_grid(ring)
        panel_cnt, edge_sum, panel_specs = optimize_rectilinear_layout(grid_rows)
        ring_coords = [list(pt) for pt in ring]
        return {
            "bin": building_bin,
            "scale": FIXED_POINT_UNIT,
            "grid": SUBDIVISION_RESOLUTION,
            "bounds": bbox,
            "ring": ring_coords,
            "geometry_sha256": sha256(serialize_canonical(ring_coords).encode()).hexdigest(),
            "interior": grid_rows,
            "cell_count": sum(row.count("1") for row in grid_rows),
            "tile_count": panel_cnt,
            "tile_perimeter": edge_sum,
            "tiles": panel_specs,
        }

    def validate_leader(leader_outcome):
        try:
            local_result = fetch_and_solve()
        except gl.vm.UserError as err:
            return (
                not isinstance(leader_outcome, gl.vm.Return)
                and getattr(leader_outcome, "message", None) == err.message
            )
        except Exception:
            return False
        return isinstance(leader_outcome, gl.vm.Return) and local_result == leader_outcome.calldata

    return gl.vm.run_nondet_unsafe(fetch_and_solve, validate_leader)


def ensure_valid_nyc_bin(building_bin: int) -> None:
    if (
        type(building_bin) is not int
        or not 1_000_001 <= building_bin <= 5_999_999
        or building_bin % 1_000_000 == 0
    ):
        abort_with_error("Invalid building identifier")


class SolarCanopyGrid(gl.Contract):
    canopy_layouts: TreeMap[u256, str]
    total_surveyed: u256

    def __init__(self):
        self.total_surveyed = u256(0)

    @gl.public.write
    def register_building_canopy(self, building_bin: int) -> None:
        ensure_valid_nyc_bin(building_bin)
        bin_key = u256(building_bin)
        if bin_key in self.canopy_layouts:
            abort_with_error("Footprint already planned")
        self.canopy_layouts[bin_key] = serialize_canonical(fetch_and_compute_canopy(building_bin))
        self.total_surveyed = u256(int(self.total_surveyed) + 1)

    @gl.public.view
    def get_building_canopy(self, building_bin: int) -> dict:
        ensure_valid_nyc_bin(building_bin)
        bin_key = u256(building_bin)
        return json.loads(self.canopy_layouts[bin_key]) if bin_key in self.canopy_layouts else {}

    @gl.public.view
    def get_survey_stats(self) -> dict:
        return {"plans": int(self.total_surveyed)}
