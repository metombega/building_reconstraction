import sys, os
workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

from density_building_reconstraction.density_building import DensityBuilding
from tools.segment_presentation import present_segments


def create_axis_align_rays(width, height, wall_width):
    """Horizontal and vertical rays spaced 0.9*wall_width apart.

    Horizontal rays run along x from -1 to width+1, stacked in y from 0 to
    height. Vertical rays run along y from -1 to height+1, stacked in x from
    0 to width. The spacing is tight enough (< wall_width) that no wall can
    slip between two consecutive rays undetected.
    """
    dist_between_rays = 0.9 * wall_width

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
