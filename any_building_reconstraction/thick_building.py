# ─────────────────────────────────────────────────────────────────────────────
# New file – created by Ammar K
#
# ThickBuilding extends AnyBuilding with the concept of wall thickness.
#
# Why this file exists:
#   AnyBuilding models walls as zero-width line segments.  Real walls have
#   physical thickness (e.g. 10 cm).  ThickBuilding adds a `thickness`
#   attribute and provides:
#
#     face_segments  – the actual wall faces a ray would cross (2 per wall)
#     ray_spacing    – the recommended ray spacing for reconstruction = thickness
#
#   It also overrides add_random_segments so that randomly generated walls
#   are at least `thickness` apart, satisfying condition 5 from the algorithm:
#
#     "There are no critical pairs of walls, meaning that for every pair of
#      wall endpoint and wall start point, both their horizontal and vertical
#      distances are at least t."
# ─────────────────────────────────────────────────────────────────────────────

import sys
import os

workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

import random
from any_building_reconstraction.any_building import AnyBuilding
from tools.k_visibility import _offset_segment


class ThickBuilding(AnyBuilding):
    """
    A building where every wall has a physical thickness (in meters).

    Inherits everything from AnyBuilding.  Walls are still stored as
    center-line segments in `self.segments` - the same format the rest of
    the code already uses.

    New things this class adds:
        thickness      - wall width (meters).  Default 0.1 m = 10 cm.
        face_segments  - property: returns a list of all wall face segments
                         (two per center-line segment, offset ±thickness/2).
        ray_spacing    - property: recommended ray spacing = thickness.

    Usage example:
        building = ThickBuilding(width=8, height=10, thickness=0.1)
        building.create_random_building(num_of_segments=12)

        # Use face_segments with count_crossings_thick for k-visibility:
        from tools.k_visibility import count_crossings_thick
        k = count_crossings_thick(my_ray, building.segments, building.thickness)
    """

    def __init__(self, width, height, thickness=0.1, segments=None):
        """
        Args:
            width, height : bounding box dimensions (same as AnyBuilding)
            thickness     : physical wall thickness in meters (default 0.1 = 10 cm)
            segments      : optional list of pre-existing center-line segments
        """
        super().__init__(width, height, segments)
        self.thickness = thickness

    @property
    def face_segments(self):
        """
        All wall face segments (2 per wall center-line).

        Each center-line segment is split into two parallel segments that
        represent the physical surfaces of the wall.  These are what a ray
        actually hits.

        Returns a flat list: [face1_of_wall0, face2_of_wall0,
                               face1_of_wall1, face2_of_wall1, ...]
        """
        faces = []
        for seg in self.segments:
            f1, f2 = _offset_segment(seg, self.thickness)
            faces.append(f1)
            faces.append(f2)
        return faces

    @property
    def ray_spacing(self):
        """
        Recommended spacing between parallel rays for this building.

        Shooting rays every `thickness` meters gives roughly one ray between
        the two faces of a single thick wall, which is the resolution needed
        to detect both wall position and wall thickness from k-visibility.
        """
        return self.thickness

    # ── Override ───────────────────────────────────────────────────────────────

    def add_random_segments(self, num_of_segments, points):
        """
        Same as AnyBuilding.add_random_segments but enforces that walls are
        at least `self.thickness` apart instead of the hardcoded 1-meter gap.

        This satisfies condition 5: no two wall features closer than t.
        """
        while len(self.segments) < num_of_segments:
            p1, p2 = random.sample(points, k=2)
            # Use thickness as the minimum allowed distance between walls
            if self.seg_legal_check([p1, p2], self.thickness):
                self.segments.append([p1, p2])

if __name__ == "__main__":
    from tools.k_visibility import count_crossings_thick
    from tools.segment_presentation import present_segments

    building = ThickBuilding(width=8, height=10, thickness=0.1)
    building.create_random_building(num_of_segments=8)

    print(f"Thickness : {building.thickness} m")
    print(f"Ray spacing: {building.ray_spacing} m")
    print(f"Center-line walls : {len(building.segments)}")
    print(f"Face segments      : {len(building.face_segments)}")

    # Show center lines (red) and face segments (blue) side by side
    present_segments(
        [building.segments, building.face_segments],
        colors=["red", "blue"],
        title="ThickBuilding: center lines (red) vs. wall faces (blue)",
        side_by_side=True,
        same_scale=True,
    )
