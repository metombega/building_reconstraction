import sys, os
workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

from density_building_reconstraction.density_building import DensityBuilding
from tools.k_visibility import ray_material_density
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


if __name__ == '__main__':
    width, height = 9, 9
    wall_width = 0.1

    building = DensityBuilding(width, height, wall_width=wall_width)
    building.create_random_building(12)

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
