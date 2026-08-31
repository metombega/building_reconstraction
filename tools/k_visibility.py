from shapely.geometry import LineString, Polygon
from shapely.strtree import STRtree

def ray_material_density(ray, wall_polygons):
    """
    Total length of `ray` that passes through wall material (e.g. a
    DensityBuilding's wall_rectangles). A ray crossing a wall of thickness w
    at an angle theta to the wall's face travels w / sin(theta) through it,
    so a 45 degree crossing of a 0.1-wide wall adds sqrt(0.02).

    ray: ((x1,y1),(x2,y2))
    wall_polygons: iterable of shapely Polygon, or of point-list rings
    returns: float
    """
    target = LineString(ray)
    polys = [p if isinstance(p, Polygon) else Polygon(p) for p in wall_polygons]
    if not polys:
        return 0.0

    tree = STRtree(polys)
    candidate_indices = tree.query(target)

    total = 0.0
    for idx in candidate_indices:
        inter = target.intersection(polys[idx])
        if not inter.is_empty:
            total += inter.length
    return total

def ray_cross_seg(ray, seg, tol=1e-9):
    """Where `ray` crosses `seg`, as a fraction along `seg`.

    Both `ray` and `seg` are treated as finite segments ((x1,y1),(x2,y2)).
    Returns a value in [0, 1] giving the crossing point's position along
    `seg` (0 at seg[0], 1 at seg[1]) when the two segments intersect, and
    0.0 when they don't intersect (or are parallel / degenerate).

    Example: ray ((0,0),(4,4)) and seg ((1,0),(1,2)) meet at (1,1), the
    midpoint of seg, so the result is 0.5.
    """
    (rx1, ry1), (rx2, ry2) = ray
    (sx1, sy1), (sx2, sy2) = seg
    rdx, rdy = rx2 - rx1, ry2 - ry1
    sdx, sdy = sx2 - sx1, sy2 - sy1

    denom = rdx * sdy - rdy * sdx
    if abs(denom) < tol:
        return 0.0  # parallel or zero-length

    diffx, diffy = sx1 - rx1, sy1 - ry1
    u = (diffx * sdy - diffy * sdx) / denom   # position along ray
    t = (diffx * rdy - diffy * rdx) / denom   # position along seg

    if -tol <= u <= 1 + tol and -tol <= t <= 1 + tol:
        return min(1.0, max(0.0, t))
    return 0.0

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