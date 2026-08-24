import sys, os
workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

import math
import random

from shapely.geometry import LineString

from density_building_reconstraction.density_building import DensityBuilding
from tools.k_visibility import ray_material_density
from tools.segment_presentation import present_segments


def random_perimeter_point(width, height):
    """Returns a random point on the building's boundary, tagged with which side it's on."""
    d = random.uniform(0, 2 * (width + height))
    if d < width:
        return (d, 0), 'bottom'
    d -= width
    if d < height:
        return (width, d), 'right'
    d -= height
    if d < width:
        return (width - d, height), 'top'
    d -= width
    return (0, height - d), 'left'


def random_ray(width, height, min_length=1):
    # both points must come from different sides, otherwise the "ray" would
    # run along the boundary/frame wall instead of crossing through the building
    while True:
        p1, side1 = random_perimeter_point(width, height)
        p2, side2 = random_perimeter_point(width, height)
        if side1 != side2 and LineString([p1, p2]).length >= min_length:
            return (p1, p2)


def extend_ray(ray, extend_by):
    """Stretch a ray past both of its endpoints by `extend_by`, keeping its direction."""
    (x1, y1), (x2, y2) = ray
    length = LineString(ray).length
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    return (
        (x1 - ux * extend_by, y1 - uy * extend_by),
        (x2 + ux * extend_by, y2 + uy * extend_by),
    )


def ray_angle_degrees(ray):
    (x1, y1), (x2, y2) = ray
    return math.degrees(math.atan2(y2 - y1, x2 - x1)) % 360


if __name__ == '__main__':
    width, height = 8, 10
    extend_by = 1.5

    building = DensityBuilding(width, height)
    building.create_random_building(14)

    ray_colors = ['blue', 'green', 'purple']
    rays = [extend_ray(random_ray(width, height), extend_by) for _ in range(3)]
    angles = [ray_angle_degrees(ray) for ray in rays]
    densities = [ray_material_density(ray, building.wall_rectangles) for ray in rays]

    for i, (color, angle, density) in enumerate(zip(ray_colors, angles, densities), start=1):
        print(f"Ray {i} ({color}): angle = {angle:.1f} deg, material density = {density:.4f}")

    present_segments(
        [[ray] for ray in rays],
        colors=ray_colors,
        polygon_lists=[building.wall_rectangle_rings()],
        polygon_colors=['red'],
        title="Density Building - Ray Material Density",
    )
