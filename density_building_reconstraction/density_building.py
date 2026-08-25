import sys, os
workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

import math
from collections import defaultdict

from shapely.geometry import Point, LineString, Polygon

from strait_building_reconstraction.strait_building import StraitBuilding
from tools.segment_presentation import present_segments


class DensityBuilding(StraitBuilding):
    """A strait building whose walls are given physical thickness (density).

    Centerline generation is reused as-is from StraitBuilding (with an extra
    check to disallow crossing segments). Once the centerline segments
    exist, each one is thickened into a rectangular wall of width
    `wall_width`. At each joint (corner / T / X junction) one wall is
    extended to pass straight through it while the others are trimmed back
    to butt flush against it, so walls never overlap.
    """

    def __init__(self, width, height, min_wall_length=1, wall_width=0.1, segments: list = None):
        super().__init__(width, height, min_wall_length, segments, axis_gap_tol=min_wall_length)
        self.wall_width = wall_width
        self.wall_rectangles = []

    def seg_legal_check(self, new_segment):
        # StraitBuilding allows two segments to cross in their interiors (it
        # only checks endpoint proximity), which real walls can't do. A
        # crossing would force a thickened wall to be cut into pieces to
        # stay overlap-free, so it's rejected here at generation time.
        if not super().seg_legal_check(new_segment):
            return False
        new_line = LineString(new_segment)
        return not any(LineString(seg).crosses(new_line) for seg in self.segments)

    def create_random_building(self, num_of_segments):
        super().create_random_building(num_of_segments)
        self.build_walls()

    def build_walls(self, joint_tol=9):
        half_width = self.wall_width / 2

        def key(p):
            return (round(p[0], joint_tol), round(p[1], joint_tol))

        # adjust[i][end] : +half_width extends past the joint, -half_width
        # trims back before it, 0 leaves that end untouched
        adjust = [[0.0, 0.0] for _ in self.segments]
        resolved = [[False, False] for _ in self.segments]

        # Pass 1: T-junctions where an endpoint lands on another segment's
        # *interior* (e.g. a corner segment clipped to the building
        # boundary, landing mid-edge rather than on a frame corner).
        # seg_legal_check allows this (distance 0 to the other segment's
        # body), so the wall builder has to handle it too: the touched
        # segment is a straight through-wall that already covers the joint
        # on its own, so only the touching segment's end is trimmed back.
        for i, seg in enumerate(self.segments):
            for end_idx, point in enumerate(seg):
                for j, other in enumerate(self.segments):
                    if i == j:
                        continue
                    if point == other[0] or point == other[1]:
                        continue
                    if LineString(other).distance(Point(point)) < 1e-9:
                        adjust[i][end_idx] = -half_width
                        resolved[i][end_idx] = True
                        break

        # Pass 2: joints formed by segment ends sharing the exact same
        # point. Every wall is axis-aligned, so such a joint is a corner / T
        # / X junction between segments of both orientations. One
        # orientation is picked as "primary" and passes straight through,
        # fully covering the corner square (extended past the joint by
        # half_width only if it isn't already a through-pair that tiles the
        # square on its own); every other segment meeting there is
        # "secondary" and is trimmed back by half_width so it butts flush
        # against the primary wall's outer face instead of overlapping it.
        joints = defaultdict(list)
        for i, ((x1, y1), (x2, y2)) in enumerate(self.segments):
            direction = 'H' if y1 == y2 else 'V'
            if not resolved[i][0]:
                joints[key((x1, y1))].append((i, 0, direction))
            if not resolved[i][1]:
                joints[key((x2, y2))].append((i, 1, direction))

        for ends in joints.values():
            if len(ends) < 2:
                continue
            h_ends = [e for e in ends if e[2] == 'H']
            v_ends = [e for e in ends if e[2] == 'V']
            if not h_ends or not v_ends:
                continue  # collinear meeting only: segments already tile with no gap or overlap

            if len(h_ends) >= 2:
                primary, secondary = h_ends, v_ends
            elif len(v_ends) >= 2:
                primary, secondary = v_ends, h_ends
            else:
                primary, secondary = h_ends, v_ends  # tie-break: horizontal is primary

            if len(primary) == 1:
                i, end_idx, _ = primary[0]
                adjust[i][end_idx] = half_width

            for i, end_idx, _ in secondary:
                adjust[i][end_idx] = -half_width

        rectangles = []
        for i, ((x1, y1), (x2, y2)) in enumerate(self.segments):
            dx, dy = x2 - x1, y2 - y1
            length = math.hypot(dx, dy)
            if length == 0:
                continue
            ux, uy = dx / length, dy / length
            nx, ny = -uy * half_width, ux * half_width

            adjust_start, adjust_end = adjust[i]
            sx, sy = x1 - ux * adjust_start, y1 - uy * adjust_start
            ex, ey = x2 + ux * adjust_end, y2 + uy * adjust_end

            rectangles.append(Polygon([
                (sx + nx, sy + ny),
                (sx - nx, sy - ny),
                (ex - nx, ey - ny),
                (ex + nx, ey + ny),
            ]))

        self.wall_rectangles = rectangles

    def wall_rectangle_rings(self):
        """Wall rectangles as coordinate lists, for filled display.

        Each wall is its own simple 4-point quad, trimmed/extended at
        joints so they meet flush with zero overlap (see build_walls).
        """
        return [list(rect.exterior.coords) for rect in self.wall_rectangles]


if __name__ == '__main__':
    building = DensityBuilding(5, 5)
    building.create_random_building(10)
    present_segments(
        [],
        polygon_lists=[building.wall_rectangle_rings()],
        polygon_colors=['red'],
        title="Density Building",
    )
    pass

# [(1.4908410693471956, 1.555691053726262), (2.6030543813043896, 1.555691053726262)]

# [(2.6098742332799674, 2.605314701856346), (3.8829214344662066, 2.605314701856346)]