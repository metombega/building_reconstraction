# AmmarK made this change: New ThickStraitBuilding class added here.
# It extends StraitBuilding so that each wall has a physical thickness (stored as a
# centerline + a global wall_thickness value). The key addition is a critical-pair
# check in seg_legal_check: two wall endpoints form a "critical pair" when BOTH their
# horizontal distance AND vertical distance are less than wall_thickness. Critical pairs
# make the k-visibility reconstruction ambiguous so they must be forbidden.
# Reference: see paper condition 5 (critical pairs of walls).

import sys, os
workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

from strait_building_reconstraction.strait_building import StraitBuilding


class ThickStraitBuilding(StraitBuilding):
    """
    Straight-wall building where every wall has a physical thickness.

    Walls are stored as zero-width centerline segments (same format as StraitBuilding)
    plus a single global wall_thickness value.  Call get_face_segments() or
    get_all_face_segments_flat() to obtain the actual physical wall faces needed for
    ray-shooting.

    Per-wall thickness is not supported yet but the design is ready for it:
    replace self.wall_thickness with a per-segment dict when needed.
    """

    def __init__(self, width, height, wall_thickness=0.3, min_wall_length=1, segments=None):
        super().__init__(width, height, min_wall_length, segments)
        # AmmarK: wall_thickness is the global physical thickness of every wall.
        # Unit should match the coordinate system (e.g. metres or cm consistently).
        self.wall_thickness = wall_thickness

    # ------------------------------------------------------------------
    # Legal check (overrides StraitBuilding.seg_legal_check)
    # ------------------------------------------------------------------

    def seg_legal_check(self, new_segment, critical_pair_threshold=None):
        # AmmarK: first run all original StraitBuilding checks (overlap, min-distance, etc.)
        if not super().seg_legal_check(new_segment):
            return False

        # AmmarK: then add the new critical-pair check.
        # critical_pair_threshold defaults to wall_thickness, but callers can override it
        # to test stricter or looser conditions without changing the building's thickness.
        if critical_pair_threshold is None:
            critical_pair_threshold = self.wall_thickness

        return not self._has_critical_pair(new_segment, critical_pair_threshold)

    def _has_critical_pair(self, new_segment, threshold):
        """
        Returns True if adding new_segment would create a critical pair.

        A critical pair exists between point P (endpoint of new_segment) and point Q
        (endpoint of any existing segment) when ALL of the following hold:
          - P and Q are NOT the same point (shared corners between connected walls are fine)
          - |P.x - Q.x| < threshold
          - |P.y - Q.y| < threshold

        Both distances must be smaller than threshold simultaneously; if even one
        dimension is >= threshold the pair is not critical.
        """
        t = threshold
        new_endpoints = [new_segment[0], new_segment[1]]

        for seg in self.segments:
            for ep in (seg[0], seg[1]):
                for np_ in new_endpoints:
                    # shared endpoint (connected walls) is not a critical pair
                    if np_ == ep:
                        continue
                    dx = abs(np_[0] - ep[0])
                    dy = abs(np_[1] - ep[1])
                    # critical pair: BOTH horizontal AND vertical distance are too small
                    if dx < t and dy < t:
                        return True
        return False

    # ------------------------------------------------------------------
    # Face-segment expansion (centerline -> physical wall faces)
    # ------------------------------------------------------------------

    def get_face_segments(self):
        """
        Expand every centerline wall into its two physical face segments.

        For a horizontal wall at y=Y spanning x1..x2:
            bottom face: y = Y - wall_thickness/2
            top    face: y = Y + wall_thickness/2

        For a vertical wall at x=X spanning y1..y2:
            left  face: x = X - wall_thickness/2
            right face: x = X + wall_thickness/2

        Returns a list of (face1, face2) tuples — one tuple per wall in
        self.segments (same order).  Each face is a [(x1,y1),(x2,y2)] list.
        """
        # AmmarK: this is the key method for k-visibility with thick walls.
        # Rays should be shot against get_all_face_segments_flat(), not self.segments,
        # so that each thick wall contributes TWO crossing events instead of one.
        t = self.wall_thickness / 2
        faces = []
        for seg in self.segments:
            (x1, y1), (x2, y2) = seg
            if abs(y1 - y2) < 1e-9:
                # horizontal wall — offset in y
                face1 = [(x1, y1 - t), (x2, y2 - t)]
                face2 = [(x1, y1 + t), (x2, y2 + t)]
            elif abs(x1 - x2) < 1e-9:
                # vertical wall — offset in x
                face1 = [(x1 - t, y1), (x2 - t, y2)]
                face2 = [(x1 + t, y1), (x2 + t, y2)]
            else:
                # non-axis-aligned wall (shouldn't appear in StraitBuilding, kept for safety)
                face1 = [(x1, y1), (x2, y2)]
                face2 = [(x1, y1), (x2, y2)]
            faces.append((face1, face2))
        return faces

    def get_all_face_segments_flat(self):
        """
        Flat list of all face segments (2 per wall).
        Pass this to k_visibility.count_crossings() instead of self.segments when
        you want ray measurements that account for wall thickness.
        """
        flat = []
        for face1, face2 in self.get_face_segments():
            flat.append(face1)
            flat.append(face2)
        return flat


if __name__ == '__main__':
    from tools.segment_presentation import present_segments

    building = ThickStraitBuilding(width=8, height=10, wall_thickness=0.3)
    building.create_random_building(num_of_segments=14)

    centerlines = building.segments
    faces = building.get_all_face_segments_flat()

    print(f"Walls (centerlines): {len(centerlines)}")
    print(f"Face segments: {len(faces)}")
    present_segments([centerlines, faces], colors=['blue', 'red'])
