from shapely.geometry import LineString
from shapely.strtree import STRtree

def count_crossings(
    seg, segments,
    include_endpoints=True,   # count intersections that only touch at endpoints
    include_colinear=True     # count colinear overlaps as “crossings”
):
    """
    seg: ((x1,y1),(x2,y2))
    segments: iterable of ((x1,y1),(x2,y2))
    returns: int
    """
    target = LineString(seg)
    geoms  = [LineString(s) for s in segments]

    # Fast candidate filtering by bbox
    tree = STRtree(geoms)
    candidate_indices = tree.query(target)

    count = 0
    for idx in candidate_indices:
        g = geoms[idx]
        if target.equals(g):
            continue

        if target.crosses(g):
            count += 1
            continue

        if include_endpoints and target.touches(g):
            count += 1
            continue

        if include_colinear:
            inter = target.intersection(g)
            # Any 1D intersection (positive length) counts as colinear overlap,
            # including containment or partial overlap.
            if (inter.geom_type in ("LineString", "MultiLineString")) and inter.length > 0:
                return -1

    return count


# ─────────────────────────────────────────────────────────────────────────────
# Edited by Ammar K
# Added two new functions to support thick-wall k-visibility.
#
# Why:
#   Real walls have physical thickness (e.g. 10 cm). A ray crossing a thick
#   wall hits TWO faces (entry and exit), not just one line.
#
#   _offset_segment  – converts a zero-width center-line segment into the two
#                      real face segments, offset ±thickness/2 perpendicular
#                      to the wall direction.
#
#   count_crossings_thick – uses _offset_segment to expand every wall into two
#                           faces, then calls the existing count_crossings on
#                           those faces.  Keeps the original function untouched.
#
# Shoot rays at spacing = thickness so that between the two faces of one wall
# there is roughly one ray, making it possible to detect wall thickness from
# the k-visibility signal later.
# ─────────────────────────────────────────────────────────────────────────────
import math


def _offset_segment(seg, thickness):
    (x1, y1), (x2, y2) = seg
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 1e-12:
        raise ValueError("Degenerate segment (zero length).")
    # Unit normal perpendicular to the wall direction (rotate direction 90°)
    nx, ny = -dy / length, dx / length
    half_t = thickness / 2.0
    face1 = ((x1 + nx * half_t, y1 + ny * half_t), (x2 + nx * half_t, y2 + ny * half_t))
    face2 = ((x1 - nx * half_t, y1 - ny * half_t), (x2 - nx * half_t, y2 - ny * half_t))
    return face1, face2


def count_crossings_thick(ray, segments, thickness=0.1, **kwargs):
    face_segments = []
    for seg in segments:
        f1, f2 = _offset_segment(seg, thickness)
        face_segments.append(f1)
        face_segments.append(f2)
    return count_crossings(ray, face_segments, **kwargs)


# Finished edit – Ammar K
# ─────────────────────────────────────────────────────────────────────────────


if __name__ == "__main__":
    # myseg = ((0,0), (0,10))
    # segs = [((0,1), (6,6)),((0,2), (-6,-6)),((5,5), (6,6))]
    # a = count_crossings(seg=myseg,segments=segs,include_endpoints=True, include_colinear=True)
    # print(a)
    inray1 = ((10.342458976610367, 10), (-2.055540066829293, 0))
    inray2 = ((10.346921084092898, 10), (-2.063270788408099, 0))
    exray1 = ((3.1829193925205264, 0), (10.342458976610367, 10))
    exray2 = ((3.187381500003058, 0), (10.346921084092898, 10))

    segs = [
        ((0, 0), (8, 0)),
        ((8, 0), (8, 10)),
        ((8, 10), (0, 10)),
        ((0, 10), (0, 0)),
        ((5.778027418280737, 3.6221263865376265), (3.0294874811259414, 1.567961185216555)),
        ((0.34063599801817634, 8.512395982072805), (3.0294874811259414, 1.567961185216555)),
        ((6.945695347938577, 3.6434546120961544), (5.830982134140663, 3.696774243762092)),
        ((5.377475144342135, 3.462178330389297), (0.34063599801817634, 8.512395982072805)), # inray
    ]
    a = count_crossings(seg=inray1,segments=segs,include_endpoints=True, include_colinear=True)
    print(a)