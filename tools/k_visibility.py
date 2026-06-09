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

# AmmarK made this change: added two functions below for thick-wall k-visibility support.
# expand_to_face_segments converts zero-width centerline walls into their two physical
# face segments (one on each side of the centerline).  count_crossings_thick then
# uses these face segments so that a ray crossing a thick wall registers TWO crossings
# (one per face) instead of one — matching what a real WiFi/radar signal would measure.
#
# Ray-spacing recommendation: set dist_between_rays = wall_thickness in the
# reconstruction algorithm.  This guarantees that at least one ray falls between
# every pair of parallel faces, so no face is skipped.  Using a smaller spacing
# (e.g. wall_thickness / 2) gives more precision at the cost of more rays.

def expand_to_face_segments(centerline_segments, wall_thickness):
    """
    Expand a list of zero-width centerline segments into their physical face segments.

    Each horizontal wall (same y) produces:
        bottom face: y - wall_thickness/2
        top    face: y + wall_thickness/2

    Each vertical wall (same x) produces:
        left  face: x - wall_thickness/2
        right face: x + wall_thickness/2

    Non-axis-aligned segments are passed through unchanged (not used in StraitBuilding).

    centerline_segments: iterable of ((x1,y1),(x2,y2))
    wall_thickness:      physical thickness of every wall (same unit as coordinates)
    returns:             flat list of face segments — always 2× len(centerline_segments)
                         for axis-aligned walls
    """
    t = wall_thickness / 2
    face_segments = []
    for seg in centerline_segments:
        (x1, y1), (x2, y2) = seg
        if abs(y1 - y2) < 1e-9:
            # horizontal wall
            face_segments.append([(x1, y1 - t), (x2, y2 - t)])
            face_segments.append([(x1, y1 + t), (x2, y2 + t)])
        elif abs(x1 - x2) < 1e-9:
            # vertical wall
            face_segments.append([(x1 - t, y1), (x2 - t, y2)])
            face_segments.append([(x1 + t, y1), (x2 + t, y2)])
        else:
            # non-axis-aligned: no expansion (kept as-is)
            face_segments.append([(x1, y1), (x2, y2)])
    return face_segments


def count_crossings_thick(
    seg, centerline_segments, wall_thickness,
    include_endpoints=True,
    include_colinear=True
):
    """
    Count ray crossings for thick walls.

    Expands centerline walls to their face segments first, then delegates to
    count_crossings.  A ray crossing a thick wall will register a count of 2
    (one per face) rather than 1.

    seg:                  the ray: ((x1,y1),(x2,y2))
    centerline_segments:  zero-width centerline walls
    wall_thickness:       physical thickness of every wall
    returns:              int (same semantics as count_crossings; -1 means colinear overlap)
    """
    face_segs = expand_to_face_segments(centerline_segments, wall_thickness)
    return count_crossings(seg, face_segs, include_endpoints, include_colinear)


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