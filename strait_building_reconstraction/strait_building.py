import sys, os
workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

import random
from tools.geometric import point_to_line_dist, lines_are_overlap
from tools.segment_presentation import present_segments

class StraitBuilding():
    def __init__(self, width, height, min_wall_length=1, segments: list = None, axis_gap_tol=0):
        self.width = width
        self.height = height
        self.min_wall_length = min_wall_length
        # Avoid using a mutable default argument. Create a fresh list per instance.
        self.segments = list(segments) if segments is not None else []
        self.horizontal_segments = []
        self.vertical_segments = []
        self.frame_segments = []
        # If > 0, seg_legal_check rejects a new segment whose endpoint lands
        # within this distance (on the x axis) of another segment's endpoint
        # without actually touching it. Subclasses that thicken segments into
        # walls (e.g. DensityBuilding) enable this with their wall width, since
        # such a near-miss would otherwise leave a sliver gap/overlap once
        # thickened instead of a clean joint.
        self.axis_gap_tol = axis_gap_tol

    def create_random_building(self, num_of_segments):
            
        self.add_frame()

        while(len(self.segments) < num_of_segments):
            if random.random() < 0.4:
                self.add_rand_seg()
            else:
                self.add_rand_corner_seg()
    
    def add_rand_corner_seg(self):
        seg_to_connect = random.choice(self.segments)
        point_to_connect = random.choice(seg_to_connect)
        reverse = False
        if seg_to_connect in self.horizontal_segments:
            h = random.uniform(self.min_wall_length, self.height/2)
            x2 = point_to_connect[0]
            if random.random() < 0.5:
                y2 = min(point_to_connect[1] + h, self.height)
            else:
                y2 = max(point_to_connect[1] - h, 0)
                reverse = True 
        elif seg_to_connect in self.vertical_segments:
            w = random.uniform(self.min_wall_length, self.width/2)
            y2 = point_to_connect[1]
            if random.random() < 0.5:
                x2 = min(point_to_connect[0] + w, self.width)
            else:
                x2 = max(point_to_connect[0] - w, 0)
                reverse = True
        else: 
            return
        if reverse:
            new_segment = [(x2,y2), point_to_connect]    
        else:
            new_segment = [point_to_connect, (x2,y2)]
        if (self.seg_legal_check(new_segment)):
            self.segments.append(new_segment)
            if seg_to_connect in self.horizontal_segments:
                self.vertical_segments.append(new_segment)
            else:
                self.horizontal_segments.append(new_segment)
         
    def add_rand_seg(self):
        is_horizontal = random.random() < 0.5
        if is_horizontal:
            w = random.uniform(self.min_wall_length, self.width/2)
            x1 = random.uniform(self.min_wall_length, self.width - w - self.min_wall_length)
            y1 = random.uniform(self.min_wall_length, self.height - self.min_wall_length)
            x2 = x1 + w
            y2 = y1
        else:
            h = random.uniform(self.min_wall_length, self.height/2)
            x1 = random.uniform(self.min_wall_length, self.width - self.min_wall_length)
            y1 = random.uniform(self.min_wall_length, self.height - h - self.min_wall_length)
            x2 = x1
            y2 = y1 + h
        new_segment = [(x1, y1), (x2, y2)]
        
        if (self.seg_legal_check(new_segment)):
            self.segments.append(new_segment)
            if is_horizontal:
                self.horizontal_segments.append(new_segment)
            else:
                self.vertical_segments.append(new_segment)
    
    def add_frame(self):
        self.segments.append([(0,0), (self.width, 0)])
        self.frame_segments.append([(0,0), (self.width, 0)])
        self.segments.append([(self.width, 0), (self.width, self.height)])
        self.frame_segments.append([(self.width, 0), (self.width, self.height)])
        self.segments.append([(self.width, self.height), (0,self.height)])
        self.frame_segments.append([(self.width, self.height), (0,self.height)])
        self.segments.append([(0,self.height), (0,0)])
        self.frame_segments.append([(0,self.height), (0,0)])

    def seg_legal_check(self, new_segment):
        # check if segment is not too close to another segment, or overlaps
        for seg in self.segments:
            if ((point_to_line_dist(seg[0], new_segment) < self.min_wall_length
                and point_to_line_dist(seg[0], new_segment) != 0)
                or (point_to_line_dist(seg[1], new_segment) < self.min_wall_length
                and point_to_line_dist(seg[1], new_segment) != 0)
                or (point_to_line_dist(new_segment[0], seg) < self.min_wall_length
                and point_to_line_dist(new_segment[0], seg) != 0)
                or (point_to_line_dist(new_segment[1], seg) < self.min_wall_length
                and point_to_line_dist(new_segment[1], seg) != 0)
                or lines_are_overlap(seg, new_segment)):
                    return False
        if self.axis_gap_tol and self.has_axis_gap_violation(new_segment):
            return False
        return True

    def has_axis_gap_violation(self, new_segment):
        # Reject a new segment that lands within axis_gap_tol of another
        # segment on the x axis or the y axis without actually connecting to
        # it. Two segments that are unconnected but nearly aligned would
        # otherwise thicken into walls with a sliver gap or a near-overlap
        # instead of a clean joint or a clean separation.
        #
        # Segments that DO connect (share a point, or one's endpoint lies on
        # the other's body, e.g. a T-junction) are skipped entirely: once two
        # collinear segments join, their far endpoints naturally share the
        # same x (or y) too, and that's just the resulting straight wall, not
        # a near-miss.
        for seg in self.segments:
            if self._segments_touch(new_segment, seg):
                continue
            for new_point in new_segment:
                for other_point in seg:
                    if (abs(new_point[0] - other_point[0]) < self.axis_gap_tol
                        or abs(new_point[1] - other_point[1]) < self.axis_gap_tol):
                        return True
        return False

    @staticmethod
    def _segments_touch(seg_a, seg_b):
        for point in seg_a:
            if point in seg_b or point_to_line_dist(point, seg_b) < 1e-9:
                return True
        for point in seg_b:
            if point_to_line_dist(point, seg_a) < 1e-9:
                return True
        return False


if __name__ == '__main__':
    building = StraitBuilding(8,10)
    building.create_random_building(14)
    print(building.segments)
    present_segments([building.segments])