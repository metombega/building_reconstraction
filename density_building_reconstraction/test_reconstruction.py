"""End-to-end reconstruction statistics for density_building_reconstraction.

Runs the whole pipeline (axis rays -> grid -> possible segments -> diagonal
rays -> find_segments) on many random buildings and reports how often the
reconstruction matches the real building.

A trial counts as a *perfect* reconstruction when every point of the true
wall centrelines lies within ``0.5 * wall_width`` of the reconstructed
segments and vice versa, measured per axis (x and y independently) - i.e.
no wall is off by more than half a wall width in any direction.

Usage::

    python density_building_reconstraction/test_reconstruction.py [trials]
        run the report; if anything fails, the failing cases are written to
        failed_cases.json (a clean run leaves the file untouched)

    python density_building_reconstraction/test_reconstruction.py --failed [path] [--stages] [--case N]
        run ONLY the cases stored in failed_cases.json (a regression check
        after touching the algorithm): rebuild each, re-run, print PASS/FAIL
        against the saved deviation. --stages pops a window for every
        pipeline step; --case N (or --case seed=7) isolates one case for
        debugging.  ("replay" is accepted as an alias.)

To run/debug from VS Code without a launch config, just hit F5 on this file
and it obeys the MODE / REPLAY_STAGES / ONLY_CASE constants below. Set
breakpoints in reconstraction_algorithm.py; the .vscode/launch.json in the
repo also has ready-made configurations.
"""

import sys, os, io, json, time, random, contextlib, textwrap

workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

from density_building_reconstraction.density_building import DensityBuilding
from density_building_reconstraction.reconstraction_algorithm import (
    create_axis_align_rays,
    find_grid,
    find_possible_segments,
    create_diagonal_rays,
    find_segments,
)
from tools.segment_presentation import present_segments

WIDTH = 8
HEIGHT = 8
WALL_WIDTH = 0.1
DIST_BETWEEN_RAYS = WALL_WIDTH / 4      # axis-ray sweep step (must stay < WALL_WIDTH)
MIN_WALL_LENGTH = 1
NUM_SEGMENTS = 10
ERROR_RATES = (0, 1, 2, 5, 7)          # percent noise added to every density
DEFAULT_TRIALS = 30
SHOW_FAILURES = False                    # on a miss, pop a true-vs-reconstructed window
MAX_FAILURE_WINDOWS = 5                 # ... but stop after this many (they block on close)
FAILED_CASES_PATH = os.path.join(os.path.dirname(__file__), "failed_cases.json")

# --- what a no-argument launch does (VS Code "Run / Debug File", or plain F5) ---
MODE = "report"          # "report": full stats run;  "failed": re-run failed_cases.json
REPLAY_STAGES = False     # "failed" mode: pop a window at each pipeline step
ONLY_CASE = None          # "failed" mode: isolate one case - an int index, or "seed=<n>"


# --------------------------------------------------------------------------- #
# pipeline
# --------------------------------------------------------------------------- #
def reconstruct(building, error_rate, present=False):
    """Full pipeline. Returns the list of reconstructed wall segments."""
    horizontal_rays, vertical_rays = create_axis_align_rays(
        building.width, building.height, building.wall_width,
        DIST_BETWEEN_RAYS, present=present)
    horizontal_grid, vertical_grid = find_grid(
        building, horizontal_rays, vertical_rays, building.wall_width, error_rate,
        present=present)
    ver_possible_seg, hor_possible_seg = find_possible_segments(
        building, horizontal_grid, vertical_grid, present=present)
    diagonal_rays = create_diagonal_rays(
        building, horizontal_grid, vertical_grid, present=present)
    return find_segments(
        building, diagonal_rays, ver_possible_seg, hor_possible_seg, error_rate,
        present=present)


# --------------------------------------------------------------------------- #
# accuracy metric: symmetric per-axis (Chebyshev) Hausdorff distance
# --------------------------------------------------------------------------- #
def _linf_point_to_segment(px, py, seg):
    """Chebyshev (max of |dx|, |dy|) distance from a point to an axis-aligned segment."""
    (x1, y1), (x2, y2) = seg
    dx = 0.0 if x1 - 1e-12 <= px <= x2 + 1e-12 or x2 - 1e-12 <= px <= x1 + 1e-12 \
        else min(abs(px - x1), abs(px - x2))
    dy = 0.0 if y1 - 1e-12 <= py <= y2 + 1e-12 or y2 - 1e-12 <= py <= y1 + 1e-12 \
        else min(abs(py - y1), abs(py - y2))
    return max(dx, dy)


def _sample_points(segments, step=0.1):
    pts = []
    for (x1, y1), (x2, y2) in segments:
        length = max(abs(x2 - x1), abs(y2 - y1))
        if length == 0:
            continue
        n = max(1, int(round(length / step)))
        for i in range(n + 1):
            t = i / n
            pts.append((x1 + t * (x2 - x1), y1 + t * (y2 - y1)))
    return pts


def _directed_linf_hausdorff(segs_from, segs_to):
    to_list = list(segs_to)
    worst = 0.0
    for px, py in _sample_points(segs_from):
        worst = max(worst, min(_linf_point_to_segment(px, py, s) for s in to_list))
    return worst


def max_deviation(building, reconstructed):
    """Worst per-axis gap between true walls and reconstruction, both directions."""
    truth = [s for s in building.segments if s[0] != s[1]]
    guess = [s for s in reconstructed if s[0] != s[1]]
    if not truth or not guess:
        return float("inf")
    return max(_directed_linf_hausdorff(guess, truth),
               _directed_linf_hausdorff(truth, guess))


# --------------------------------------------------------------------------- #
# saving / replaying failed cases
# --------------------------------------------------------------------------- #
def case_from_building(building, seed, noise_seed, error_rate, deviation):
    """A self-contained, replayable description of one trial."""
    return {
        "seed": seed,
        "noise_seed": noise_seed,
        "error_rate": error_rate,
        "width": building.width,
        "height": building.height,
        "wall_width": building.wall_width,
        "min_wall_length": building.min_wall_length,
        "num_segments": NUM_SEGMENTS,
        "max_deviation": deviation,
        # the actual geometry, so a case survives changes to the generator
        "segments": [[list(p) for p in seg] for seg in building.segments],
    }


def building_from_case(case):
    segments = [tuple(tuple(p) for p in seg) for seg in case["segments"]]
    building = DensityBuilding(
        case["width"], case["height"],
        min_wall_length=case["min_wall_length"],
        wall_width=case["wall_width"],
        segments=segments,
    )
    building.build_walls()
    return building


def save_cases(cases, path=FAILED_CASES_PATH):
    with open(path, "w") as fh:
        json.dump(cases, fh, indent=2)
    print(f"\nwrote {len(cases)} failing case(s) to {path}")


def load_cases(path=FAILED_CASES_PATH):
    with open(path) as fh:
        return json.load(fh)


# --------------------------------------------------------------------------- #
# presentation
# --------------------------------------------------------------------------- #
def show_failure(building, reconstructed, error_rate, seed, deviation):
    present_segments(
        [[list(s) for s in building.segments],
         [list(s) for s in reconstructed]],
        colors=['red', 'black'],
        side_by_side=True,
        same_scale=True,
        title=(f"MISS  seed={seed}  error={error_rate}%  "
               f"max off={deviation:.3f} (>{0.5 * WALL_WIDTH})   "
               f"left: true walls   right: reconstruction"),
    )


# --------------------------------------------------------------------------- #
# trial driver
# --------------------------------------------------------------------------- #
_failure_windows_shown = 0


def run_trials(error_rate, trials, base_seed=0, show_failures=SHOW_FAILURES):
    """Returns (perfect, warned, failed_cases)."""
    global _failure_windows_shown
    tol = 0.5 * WALL_WIDTH
    perfect = 0
    warned = 0
    failed_cases = []
    for t in range(trials):
        seed = base_seed + t
        random.seed(seed)
        building = DensityBuilding(WIDTH, HEIGHT,
                                   min_wall_length=MIN_WALL_LENGTH,
                                   wall_width=WALL_WIDTH)
        building.create_random_building(NUM_SEGMENTS)

        # dedicated noise seed so the run is reproducible from the saved case
        noise_seed = random.randrange(2 ** 31)
        random.seed(noise_seed)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            reconstructed = reconstruct(building, error_rate)
        if "warning" in buf.getvalue():
            warned += 1

        deviation = max_deviation(building, reconstructed)
        if deviation <= tol + 1e-9:
            perfect += 1
            continue

        failed_cases.append(
            case_from_building(building, seed, noise_seed, error_rate, deviation))
        if show_failures and _failure_windows_shown < MAX_FAILURE_WINDOWS:
            _failure_windows_shown += 1
            show_failure(building, reconstructed, error_rate, seed, deviation)
    return perfect, warned, failed_cases


def main(trials=DEFAULT_TRIALS):
    print(f"building {WIDTH}x{HEIGHT}, wall_width={WALL_WIDTH}, "
          f"{NUM_SEGMENTS} segments, {trials} trials per error rate")
    print(f"perfect := every wall within {0.5 * WALL_WIDTH} per axis of the "
          f"reconstruction, both ways\n")
    print(f"{'error %':>8} | {'perfect':>12} | {'rate':>7} | {'sweep warnings':>14}")
    print("-" * 50)
    all_failed = []
    for error_rate in ERROR_RATES:
        start = time.time()
        perfect, warned, failed = run_trials(error_rate, trials)
        all_failed.extend(failed)
        print(f"{error_rate:>8} | {perfect:>7}/{trials:<4} | "
              f"{perfect / trials:>6.0%} | {warned:>14}   ({time.time() - start:.1f}s)")
    if all_failed:
        save_cases(all_failed)
    else:
        print("\nno failures - failed_cases.json left untouched")


def _select_cases(cases, only):
    """`only` may be None, an int index, "3", or "seed=7"."""
    if only is None or only == "":
        return cases
    only = str(only)
    if only.startswith("seed="):
        wanted = int(only.split("=", 1)[1])
        return [c for c in cases if c["seed"] == wanted]
    return [cases[int(only)]]


def run_failed(path=None, stages=False, only=None):
    """Re-run only the cases saved in `path`; report PASS/FAIL for each.

    `only` isolates a single case for debugging - an int/str index into the
    file, or "seed=<n>".
    """
    global _failure_windows_shown
    path = path or FAILED_CASES_PATH
    if not os.path.exists(path):
        sys.exit(f"no saved cases at {path} - run the report first to create it")
    cases = _select_cases(load_cases(path), only)
    tol = 0.5 * WALL_WIDTH
    print(f"re-running {len(cases)} saved case(s) from {path}\n")
    print(f"{'#':>3} | {'seed':>5} | {'err%':>4} | {'saved dev':>9} | {'now dev':>9} | result")
    print("-" * 58)

    still_pass = 0
    for i, case in enumerate(cases):
        building = building_from_case(case)
        random.seed(case["noise_seed"])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            reconstructed = reconstruct(building, case["error_rate"], present=stages)
        deviation = max_deviation(building, reconstructed)
        ok = deviation <= tol + 1e-9
        warned = "warning" in buf.getvalue()
        still_pass += ok
        print(f"{i:>3} | {case['seed']:>5} | {case['error_rate']:>4} | "
              f"{case['max_deviation']:>9.3f} | {deviation:>9.3f} | "
              f"{'PASS' if ok else 'FAIL'}{'  (sweep warning)' if warned else ''}")
        if stages:
            print(textwrap.indent(buf.getvalue().strip(), "      "))
        if not ok and _failure_windows_shown < MAX_FAILURE_WINDOWS:
            _failure_windows_shown += 1
            show_failure(building, reconstructed, case["error_rate"], case["seed"], deviation)

    print(f"\n{still_pass}/{len(cases)} of the saved failures now reconstruct within "
          f"{tol} per axis")


# keep the old name working
replay = run_failed


if __name__ == "__main__":
    args = sys.argv[1:]

    if not args:
        # no-argument launch (VS Code Run/Debug File): obey the MODE constants
        if MODE == "failed":
            run_failed(stages=REPLAY_STAGES, only=ONLY_CASE)
        else:
            main()
    else:
        stages = "--stages" in args
        args = [a for a in args if a != "--stages"]
        only = None
        if "--case" in args:
            i = args.index("--case")
            only = args[i + 1]
            del args[i:i + 2]

        if args and args[0] in ("--failed", "replay", "--replay"):
            run_failed(args[1] if len(args) > 1 else None, stages=stages, only=only)
        elif args and args[0].lstrip("-").isdigit():
            main(int(args[0].lstrip("-")))
        else:
            main()
