import sys, os
workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

from density_building_reconstraction.density_building import DensityBuilding
from tools.k_visibility import ray_material_density, ray_cross_seg, find_k_visibility
from tools.segment_presentation import present_segments


def create_axis_align_rays(width, height, wall_width):
    """Horizontal and vertical rays spaced 0.9*wall_width apart.

    Horizontal rays run along x from -1 to width+1, stacked in y from 0 to
    height. Vertical rays run along y from -1 to height+1, stacked in x from
    0 to width. The spacing is tight enough (< wall_width) that no wall can
    slip between two consecutive rays undetected.
    """
    dist_between_rays = wall_width

    horizontal_rays = []
    y = -dist_between_rays
    while y <= height + dist_between_rays:
        horizontal_rays.append([(-1, y), (width + 1, y)])
        y += dist_between_rays

    vertical_rays = []
    x = -dist_between_rays
    while x <= width + dist_between_rays:
        vertical_rays.append([(x, -1), (x, height + 1)])
        x += dist_between_rays

    return horizontal_rays, vertical_rays


def find_grid_lines(coords, measurements, tol=1e-6):
    """Collapse a sweep of ray measurements into grid-line positions.

    `coords` is the fixed coordinate of each ray (y for a horizontal ray, x
    for a vertical one), `measurements` its material density, both in sweep
    order. A density change between two consecutive rays means a wall
    boundary lies between them, so a line is placed at their midpoint. When
    three consecutive rays are all pairwise different (a spike: a wall thin
    enough that a single ray lands inside it), the two boundaries either
    side of it collapse into one line at that middle ray instead.
    """
    transitions = [i for i in range(len(measurements) - 1)
                   if abs(measurements[i] - measurements[i + 1]) > tol]

    grid_lines = []
    i = 0
    while i < len(transitions):
        t = transitions[i]
        if i + 1 < len(transitions) and transitions[i + 1] == t + 1:
            grid_lines.append(coords[t + 1])
            i += 2
        else:
            grid_lines.append((coords[t] + coords[t + 1]) / 2)
            i += 1

    return grid_lines


def find_grid(building, horizontal_rays, vertical_rays, present=False):
    """Reconstruct the building's critical horizontal/vertical grid lines.

    Measures every ray's material density, then sweeps each direction
    looking for density changes between consecutive rays (see
    `find_grid_lines`) to locate the walls' centerlines.
    """
    horizontal_measurements = [ray_material_density(ray, building.wall_rectangles) for ray in horizontal_rays]
    vertical_measurements = [ray_material_density(ray, building.wall_rectangles) for ray in vertical_rays]

    horizontal_coords = [ray[0][1] for ray in horizontal_rays]
    vertical_coords = [ray[0][0] for ray in vertical_rays]

    horizontal_grid = find_grid_lines(horizontal_coords, horizontal_measurements)
    vertical_grid = find_grid_lines(vertical_coords, vertical_measurements)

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

def create_diagonal_rays(building, present=False):
    # TODO: make it a function of n,d,t. think more about this 0.5
    dist_between_rays = 0.5/(building.height+1)
    # extend each ray one unit past the building on both ends, keeping its angle:
    # it originally ran y=0..building.height, now y=-1..building.height+1
    left_angle_rays = []
    for i in range(2*((building.width + 1)*(building.height+1)) + 1):
        x_bottom = i*dist_between_rays - dist_between_rays
        x_top = i*dist_between_rays + dist_between_rays - 1
        dx_per_y = (x_top - x_bottom) / building.height
        left_angle_rays.append((
            (x_bottom - dx_per_y, -1),
            (x_top + dx_per_y, building.height + 1),
        ))
    if present:
        present_segments(
            [left_angle_rays],
            colors=['black'],
            polygon_lists=[building.wall_rectangle_rings()],
            polygon_colors=['red'],
            title="Density Building - Reconstructed Grid",
        )
    return left_angle_rays

def find_possible_segments(building, horizontal_grid, vertical_grid, tol=1e-6, present=False):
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

def find_segments(building, filtered_rays, ver_possible_seg, hor_possible_seg, present=False):
    """Decide which possible segments actually carry a wall.

    Step 1 - measure the wall material each filtered ray passes through.
    Each filtered ray was aimed at the midpoint of one possible vertical
    segment. If that segment carries a wall the ray tunnels through it and
    picks up roughly ``wall_width / sin(theta)`` of material; if the
    segment is empty the ray picks up (almost) nothing.

    Step 2 - turn each density into a k-visibility count: the number of
    horizontal and vertical grid lines the ray must have crossed to
    accumulate that much material (see ``find_k_visibility``).
    """
    ray_densities = [ray_material_density(ray, building.wall_rectangles)
                     for ray in filtered_rays]

    # grid line coordinates recovered from the possible-segment endpoints
    grid_xs = sorted({seg[0][0] for seg in ver_possible_seg})
    grid_ys = sorted({seg[0][1] for seg in hor_possible_seg})
    max_horizontal_lines = len(grid_ys)
    max_vertical_lines = len(grid_xs)

    k_visibilities = []
    for ray, density in zip(filtered_rays, ray_densities):
        (x1, y1), (x2, y2) = ray
        tan_alpha = abs((y2 - y1) / (x2 - x1))
        k_visibilities.append(find_k_visibility(
            density, max_horizontal_lines, max_vertical_lines,
            tan_alpha, building.wall_width,
        ))

    for ray, density, kv in zip(filtered_rays, ray_densities, k_visibilities):
        print(f"density {density:.4f} -> k-visibility (h={kv[0]}, v={kv[1]})")

    if present:
        present_segments(
            [filtered_rays],
            colors=['black'],
            polygon_lists=[building.wall_rectangle_rings()],
            polygon_colors=['red'],
            title="Density Building - Filtered Ray Densities",
        )

    return k_visibilities

if __name__ == '__main__':
    width, height = 5, 5
    wall_width = 0.1

    building = DensityBuilding(width, height, wall_width=wall_width)
    building.create_random_building(10)

    horizontal_rays, vertical_rays = create_axis_align_rays(width, height, wall_width)

    present_segments(
        [horizontal_rays, vertical_rays],
        colors=['blue', 'green'],
        polygon_lists=[building.wall_rectangle_rings()],
        polygon_colors=['red'],
        title="Density Building - Axis Aligned Rays",
    )

    horizontal_grid, vertical_grid = find_grid(building, horizontal_rays, vertical_rays, present=True)
    print(f"horizontal grid lines: {horizontal_grid}")
    print(f"vertical grid lines: {vertical_grid}")
    ver_possible_seg, hor_possible_seg = find_possible_segments(building, horizontal_grid, vertical_grid)

    left_angle_rays = create_diagonal_rays(building, present=True)
    filtered_rays = filter_rays(building, left_angle_rays, ver_possible_seg, present=True)
    find_segments(building, filtered_rays, ver_possible_seg, hor_possible_seg, present=True)
