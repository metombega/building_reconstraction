import sys, os
workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

from shapely.geometry import LineString, MultiLineString, Polygon
from tools.segment_presentation import present_segments
from tools.k_visibility import count_crossings
from strait_building import StraitBuilding
from tqdm import tqdm
import random
import math
import time


def make_floor_map(height: int, width: int) -> dict:
    random.seed(None)
    building = StraitBuilding(width, height)
    building.add_frame()

    
    while len(building.segments) < 9:
        x1 = random.uniform(0, width)
        y1 = random.uniform(0, height)
        x2 = width 
        y2 = y1
        new_seg = [(x1, y1), (x2, y2)]
        # if building.seg_legal_check(new_seg)
        building.segments.append(new_seg)
        building.horizontal_segments.append(new_seg)

    boundary = Polygon([(0, 0), (width, 0), (width, height), (0, height)])
    inner_segments = [s for s in building.segments if s not in building.frame_segments]
    walls = MultiLineString([LineString([p0, p1]) for p0, p1 in inner_segments])

    return {
        "boundary": boundary,
        "walls":    walls,
        "segments": building.segments,
        "building": building,
    }


def create_rays(width, height, dist_between_rays, angle):
    angle_dist = height / math.tan(angle)
    rays = []
    if angle < math.pi / 2:
        for i in range(int((width + angle_dist) // dist_between_rays) + 3):
            x1 = i * dist_between_rays - angle_dist - dist_between_rays / 2
            x2 = x1 + angle_dist
            rays.append([(x1, 0), (x2, height)])
    else:
        for i in range(int((width - angle_dist) // dist_between_rays) + 3):
            x1 = i * dist_between_rays - dist_between_rays / 2
            x2 = x1 + angle_dist
            rays.append([(x1, 0), (x2, height)])
    return rays


def get_angle_measurements(rays, building: StraitBuilding, show_bar=False):
    inner_segments = [s for s in building.segments if s not in building.frame_segments]
    measurements = []
    ray_iter = tqdm(rays) if show_bar else rays
    for ray in ray_iter:
        measurements.append(count_crossings(ray, inner_segments))
    return measurements



def all_single_point(floor_map: dict, width, height, dist_between_rays, ray_angle) -> bool:
    #Return true if every slice has 0 or 1 end-points of inner wall
    building     = floor_map['building']
    rays         = create_rays(width, height, dist_between_rays, ray_angle)
    measurements = get_angle_measurements(rays, building)

    print(f"Total rays: {len(rays)}")
    print(f"Measurements: {measurements}")
    for i in range(len(measurements) - 1):
        diff = measurements[i + 1] - measurements[i]
        if diff >= 2:
            return False

    return True


def show_floor_map(floor_map: dict, width, height, dist_between_rays, ray_angle):
    rays = create_rays(width, height, dist_between_rays, ray_angle)
    present_segments([floor_map['segments'], rays])

def repetitions(n_trials):
    h,w = 9,9
    dist_between_rays  = 2
    ray_angle  = math.pi / 4 #45 
    trues = 0
    falses = 0
    for i in range(n_trials):
        floor_map = make_floor_map(h, w)
        result = all_single_point(floor_map, w, h, dist_between_rays, ray_angle)
        #show_floor_map(floor_map, w, h, dist_between_rays, ray_angle)
        #print(f"has_single_point = {result}")
        if result:
            trues += 1
        else:
            falses += 1
    p_hat = trues/n_trials
    return trues, falses, p_hat


if __name__ == "__main__":
    # h, w       = 9, 9
    # dist_between_rays  = 2
    # ray_angle  = math.pi / 4
    # floor_map = make_floor_map(h, w)

    # show_floor_map(floor_map, w, h, dist_between_rays, ray_angle)

    # result = all_single_point(floor_map, w, h, dist_between_rays, ray_angle)
    # print(f"has_single_point = {result}")


    start_time = time.perf_counter()
    print(start_time)
    result = repetitions(25000)
    end_time = time.perf_counter()
    print(f"Result of repetitions: {result}")
    elapsed_time = end_time - start_time
    print(f"Function took {elapsed_time:.6f} seconds to complete.") 