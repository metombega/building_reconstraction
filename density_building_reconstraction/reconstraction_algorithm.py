import sys, os
workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

from density_building_reconstraction.density_building import DensityBuilding
from tools.k_visibility import ray_material_density, ray_cross_seg, find_k_visibility
from tools.segment_presentation import present_segments


def create_axis_align_rays(width, height, wall_width, dist_between_rays=None, present=False):
    """Horizontal and vertical rays a fraction of a wall width apart.

    Horizontal rays run along x from -1 to width+1, stacked in y from 0 to
    height. Vertical rays run along y from -1 to height+1, stacked in x from
    0 to width. `dist_between_rays` is the sweep step (default
    ``wall_width / 4``); it must stay below `wall_width` so every wall is
    straddled by at least one - and usually two or more - consecutive rays,
    which `find_grid_lines` then collapses back to a single centreline.

    The sweep starts a full wall_width outside the building on each side so
    the outer frame walls get a clear empty ray beyond them and read as a
    raised run rather than a lone edge.
    """
    if dist_between_rays is None:
        dist_between_rays = wall_width / 4
    margin = wall_width

    horizontal_rays = []
    y = -margin
    while y <= height + margin:
        horizontal_rays.append([(-1, y), (width + 1, y)])
        y += dist_between_rays

    vertical_rays = []
    x = -margin
    while x <= width + margin:
        vertical_rays.append([(x, -1), (x, height + 1)])
        x += dist_between_rays

    if present:
        present_segments(
            [horizontal_rays, vertical_rays],
            colors=['blue', 'green'],
            polygon_lists=[building.wall_rectangle_rings()],
            polygon_colors=['red'],
            title="Density Building - Axis Aligned Rays",
        )
    return horizontal_rays, vertical_rays


def find_grid_lines(coords, measurements, tol=1e-6, min_line_gap=0.0):
    """Collapse a sweep of ray measurements into grid-line positions.

    `coords` is the fixed coordinate of each ray (y for a horizontal ray, x
    for a vertical one), `measurements` its material density, both in sweep
    order. A density change between two consecutive rays means a wall
    boundary lies between them; the boundary is placed at their midpoint.

    With the rays spaced ``wall_width / 2`` apart a single wall is crossed by
    one or two rays, so it shows up as a *pair* of nearby transitions (a
    rising then a falling edge, e.g. densities ``0, 5, 5, 0``) - and any
    perpendicular wall ending at that same coordinate adds a small extra
    step right next to them. All transitions lying within `min_line_gap` of
    each other therefore belong to one wall and collapse to a single line at
    the midpoint of the cluster; genuine grid lines sit at least
    ``min_wall_length`` apart, so nothing real is merged. ``0, 5, 0``
    (a lone straddling ray) collapses to that ray; a plain step between two
    density levels is a cluster of one and stays put.
    """
    mids = [(coords[i] + coords[i + 1]) / 2
            for i in range(len(measurements) - 1)
            if abs(measurements[i] - measurements[i + 1]) > tol]

    grid_lines = []
    start = 0
    for k in range(1, len(mids) + 1):
        if k == len(mids) or mids[k] - mids[k - 1] > min_line_gap:
            grid_lines.append((mids[start] + mids[k - 1]) / 2)
            start = k

    return grid_lines


def find_grid(building, horizontal_rays, vertical_rays, wall_width, error_rate, present=False):
    """Reconstruct the building's critical horizontal/vertical grid lines.

    Measures every ray's material density, then sweeps each direction
    looking for density changes between consecutive rays (see
    `find_grid_lines`) to locate the walls' centerlines.
    """
    horizontal_measurements = [ray_material_density(ray, building.wall_rectangles, error_percentage=error_rate) for ray in horizontal_rays]
    vertical_measurements = [ray_material_density(ray, building.wall_rectangles, error_percentage=error_rate) for ray in vertical_rays]

    horizontal_coords = [ray[0][1] for ray in horizontal_rays]
    vertical_coords = [ray[0][0] for ray in vertical_rays]

    min_line_gap = 0.5 * building.min_wall_length
    horizontal_grid = find_grid_lines(horizontal_coords, horizontal_measurements,
                                      tol=0.5*wall_width, min_line_gap=min_line_gap)
    vertical_grid = find_grid_lines(vertical_coords, vertical_measurements,
                                    tol=0.5*wall_width, min_line_gap=min_line_gap)

    if present:
        horizontal_segments = [[(0, y), (building.width, y)] for y in horizontal_grid]
        vertical_segments = [[(x, 0), (x, building.height)] for x in vertical_grid]
        present_segments(
            [horizontal_segments, vertical_segments],
            colors=['blue', 'green'],
            polygon_lists=[building.wall_rectangle_rings()],
            polygon_colors=['red'],
            title="Density Building - Reconstructed Grid",
        )

    return horizontal_grid, vertical_grid

def grid_lines(building, horizontal_grid, vertical_grid, tol=None):
    """Reconstructed grid lines merged with the outer frame, sorted.

    Returns ``(xs, ys)`` - the x of every vertical line and the y of every
    horizontal line, each list starting at 0 and ending at the building
    width / height. A reconstructed frame line lands a ray-spacing or so off
    the exact 0 / width, so the merge tolerance is half a wall width (still
    far below the ``min_wall_length`` gap between genuine lines).
    """
    if tol is None:
        tol = 0.5 * building.wall_width

    def merged(values, hi):
        out = []
        for v in sorted([0.0, hi] + list(values)):
            if not out or abs(v - out[-1]) > tol:
                out.append(v)
        return out

    return merged(vertical_grid, building.width), merged(horizontal_grid, building.height)


def create_diagonal_rays(building, horizontal_grid, vertical_grid, present=False):
    """One steep, left-leaning ray between every pair of consecutive grid crossroads.

    All rays share the angle ``tan(alpha) = building.height + 0.5`` (steep,
    and deliberately not an integer so the k-visibility split stays
    unambiguous). Each ray is a line ``x = c - m*y`` with ``m = 1/tan(alpha)``;
    ``c`` is its x-intercept at ``y = 0``. Every crossroads ``(x_a, y_b)``
    sits on the line ``c = x_a + m*y_b``, so sorting those intercepts and
    dropping one ray in each gap guarantees consecutive rays are separated
    by exactly one crossroads - which is what ``find_segments`` relies on.
    """
    xs, ys = grid_lines(building, horizontal_grid, vertical_grid)

    tan_alpha = building.height + 0.5
    m = 1.0 / tan_alpha
    y_lo, y_hi = ys[0] - 1.0, ys[-1] + 1.0

    intercepts = sorted(x + m * y for x in xs for y in ys)
    uniq = []
    for c in intercepts:
        if not uniq or c - uniq[-1] > 1e-9:
            uniq.append(c)

    ray_cs = ([uniq[0] - 0.5]
              + [(a + b) / 2 for a, b in zip(uniq, uniq[1:])]
              + [uniq[-1] + 0.5])
    left_angle_rays = [((c - m * y_lo, y_lo), (c - m * y_hi, y_hi)) for c in ray_cs]

    if present:
        present_segments(
            [left_angle_rays],
            colors=['black'],
            polygon_lists=[building.wall_rectangle_rings()],
            polygon_colors=['red'],
            title="Density Building - Diagonal Rays",
        )
    return left_angle_rays

def find_possible_segments(building, horizontal_grid, vertical_grid, tol=None, present=False):
    """Enumerate every unit grid segment implied by the reconstructed lines.

    The vertical grid lines (x values in `vertical_grid`) and horizontal
    grid lines (y values in `horizontal_grid`), together with the
    building's outer frame, partition the plane into a grid of cells. Each
    edge of that grid - a piece of one grid line running between two
    consecutive perpendicular grid lines - is a "possible segment": a
    place a wall might sit.

    Returns `(vertical_segments, horizontal_segments)`. A vertical segment
    has a fixed x and spans two consecutive horizontal lines; a horizontal
    segment has a fixed y and spans two consecutive vertical lines. For a
    unit 2x2 grid the vertical segments are
    [((0, 0), (0, 1)), ((0, 1), (0, 2)),
     ((1, 0), (1, 1)), ((1, 1), (1, 2)),
     ((2, 0), (2, 1)), ((2, 1), (2, 2))].
    """
    if tol is None:
        tol = 0.5 * building.wall_width

    def merged(values, lo, hi):
        deduped = []
        for v in sorted([lo, hi] + list(values)):
            if not deduped or abs(v - deduped[-1]) > tol:
                deduped.append(v)
        return deduped

    xs = merged(vertical_grid, 0, building.width)
    ys = merged(horizontal_grid, 0, building.height)

    vertical_segments = [((x, y0), (x, y1))
                         for x in xs
                         for y0, y1 in zip(ys, ys[1:])]
    horizontal_segments = [((x0, y), (x1, y))
                           for y in ys
                           for x0, x1 in zip(xs, xs[1:])]

    if present:
        present_segments(
            [[list(seg) for seg in vertical_segments],
             [list(seg) for seg in horizontal_segments]],
            colors=['green', 'blue'],
            polygon_lists=[building.wall_rectangle_rings()],
            polygon_colors=['red'],
            title="Density Building - Possible Segments",
        )

    return vertical_segments, horizontal_segments

def filter_rays(building, left_angle_rays, ver_possible_seg, present=False):
    """For each possible vertical segment, pick the diagonal ray that
    crosses it closest to its midpoint (t = 0.5 along the segment).

    Segments whose interior no ray crosses are skipped. Returns the list of
    selected rays, one per matched segment.
    """

    left_angle_rays_filtered = []
    for seg in ver_possible_seg:
        best_ray = None
        best_err = None
        for ray in left_angle_rays:
            cross_location = ray_cross_seg(ray, seg)
            if cross_location <= 0.0:
                continue  # 0.0 means no interior crossing
            err = abs(cross_location - 0.5)
            if best_err is None or err < best_err:
                best_err, best_ray = err, ray
        if best_ray is not None:
            left_angle_rays_filtered.append(best_ray)

    if present:
        present_segments(
            [left_angle_rays_filtered, [list(seg) for seg in ver_possible_seg]],
            colors=['black', 'green'],
            polygon_lists=[building.wall_rectangle_rings()],
            polygon_colors=['red'],
            title="Density Building - Filtered Rays",
        )
    return left_angle_rays_filtered

def _ray_x_at(ray, y):
    """x coordinate where `ray` is at height `y` (rays are never horizontal)."""
    (x1, y1), (x2, y2) = ray
    return x1 + (y - y1) * (x2 - x1) / (y2 - y1)


def ray_k_visibilities(building, diagonal_rays, xs, ys, error_rate):
    """k-visibility ``(h, v)`` of every diagonal ray, in sweep order.

    ``h``/``v`` are how many horizontal / vertical grid lines the ray's
    accumulated wall material implies it crossed (see ``find_k_visibility``);
    ``xs``/``ys`` are the reconstructed grid lines and only bound the search.
    """
    max_horizontal_lines, max_vertical_lines = len(ys), len(xs)
    k_visibilities = []
    for ray in diagonal_rays:
        (x1, y1), (x2, y2) = ray
        tan_alpha = abs((y2 - y1) / (x2 - x1))
        density = ray_material_density(ray, building.wall_rectangles, error_percentage=error_rate)
        k_visibilities.append(find_k_visibility(
            density, max_horizontal_lines, max_vertical_lines,
            tan_alpha, building.wall_width,
        ))
    return k_visibilities


def find_segments(building, diagonal_rays, ver_possible_seg, hor_possible_seg, error_rate, present=False):
    """Reconstruct which possible segments carry a wall, from the ray sweep alone.

    Every diagonal ray has the same steep, left-leaning angle and
    ``create_diagonal_rays`` drops exactly one between each pair of
    crossroads (ordered by where the ray line meets ``y = 0``), so the two
    consecutive rays straddling a crossroads differ by exactly that one
    crossroads. Sweeping the ray rightwards past a crossroads ``p`` changes
    its k-visibility by a fixed amount::

        dv = [wall just above p] - [wall just below p]
        dh = [wall just right of p] - [wall just left of p]

    A running sum of ``dv`` up a column therefore turns into that column's
    vertical wall segments, and a running sum of ``dh`` along a row turns
    into that row's horizontal wall segments (same idea as
    ``grid_search_algorithm.find_segments``, but the split k-visibility
    removes the need for a second ray angle).
    """
    xs = sorted({seg[0][0] for seg in ver_possible_seg})
    ys = sorted({seg[0][1] for seg in hor_possible_seg})

    k_visibilities = ray_k_visibilities(building, diagonal_rays, xs, ys, error_rate)

    def crossroads_delta(gx, gy):
        """(dh, dv) read from the two consecutive rays straddling (gx, gy)."""
        hi = next((i for i, ray in enumerate(diagonal_rays)
                   if _ray_x_at(ray, gy) >= gx), None)
        if hi is None or hi == 0:
            return 0, 0  # crossroads outside the swept range
        lo = hi - 1
        return (k_visibilities[hi][0] - k_visibilities[lo][0],
                k_visibilities[hi][1] - k_visibilities[lo][1])

    # vertical walls: integrate dv up each column
    vertical_walls = []
    for x in xs:
        running = 0
        for k in range(len(ys) - 1):
            running += crossroads_delta(x, ys[k])[1]
            if running >= 1:
                vertical_walls.append(((x, ys[k]), (x, ys[k + 1])))
        running += crossroads_delta(x, ys[-1])[1]
        if running != 0:
            print(f"warning: vertical sweep for x={x:.2f} left a wall open (sum={running})")

    # horizontal walls: integrate dh along each row
    horizontal_walls = []
    for y in ys:
        running = 0
        for k in range(len(xs) - 1):
            running += crossroads_delta(xs[k], y)[0]
            if running >= 1:
                horizontal_walls.append(((xs[k], y), (xs[k + 1], y)))
        running += crossroads_delta(xs[-1], y)[0]
        if running != 0:
            print(f"warning: horizontal sweep for y={y:.2f} left a wall open (sum={running})")

    reconstructed = vertical_walls + horizontal_walls
    print(f"reconstructed {len(vertical_walls)} vertical + {len(horizontal_walls)} "
          f"horizontal wall segments")

    if present:
        present_segments(
            [[list(seg) for seg in reconstructed]],
            colors=['black'],
            polygon_lists=[building.wall_rectangle_rings()],
            polygon_colors=['red'],
            title="Density Building - Reconstructed Segments",
        )

    return reconstructed

if __name__ == '__main__':
    width, height = 8, 8
    wall_width = 0.1
    min_wall_length = 1
    error_rate = 2
    dist_between_rays = wall_width / 4

    building = DensityBuilding(width, height, min_wall_length=1, wall_width=wall_width)
    building.create_random_building(10)

    horizontal_rays, vertical_rays = create_axis_align_rays(width, height, wall_width, dist_between_rays, present=True)
    horizontal_grid, vertical_grid = find_grid(building, horizontal_rays, vertical_rays, wall_width, error_rate, present=True)

    ver_possible_seg, hor_possible_seg = find_possible_segments(building, horizontal_grid, vertical_grid)
    left_angle_rays = create_diagonal_rays(building, horizontal_grid, vertical_grid, present=True)
    reconstructed = find_segments(building, left_angle_rays, ver_possible_seg, hor_possible_seg, error_rate, present=True)
    print(f"reconstructed segments: {reconstructed}")
