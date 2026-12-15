# CLAUDE.md

## What this is

yeti (Burnett, Schoellig, Barfoot, "Do We Need to Compensate for Motion Distortion and Doppler Effects in Spinning
Radar Navigation?", RA-L 2021): classical Navtech spinning-radar odometry and metric localization. Keypoints are
extracted with Cen 2018 (or Cen 2019 / ORB), matched with ORB or Cen 2019 descriptors, and the relative pose is
estimated with rigid RANSAC or with **MC-RANSAC** (motion-compensated RANSAC: constant-velocity model solved with
Gauss-Newton using per-azimuth timestamps), optionally with a **Doppler correction** of the range measurements
(`delta_r = beta * v . u`, `beta = 0.049`). Pure C++ (Eigen, OpenCV 3, Boost, OpenMP), no ROS, no learning.

## Layout

- `src/association.cpp`, `include/association.hpp` - `Ransac` (rigid 2D/3D), `MotionDistortedRansac`
  (`correctForDoppler`, `setDopplerParameter`, `getMotion`, `getTransform`), `se3ToSE3`/`SE3tose3`.
- `src/features.cpp` - `cen2018features`, `cen2019features`, `cen2019descriptors`.
- `src/radar_utils.cpp` - `load_radar` (Oxford/Boreas polar PNG: per row int64 timestamp [us], uint16 encoder
  azimuth /5600, valid byte, then power bins; `CIR204` = Boreas, 3360 bins), polar->Cartesian, ground-truth readers,
  `validateArgs` (`--root`, `--sequence`, `--append`).
- Executables: `odometry` (Oxford Radar RobotCar; writes `accuracy<append>.csv` with rigid / MC / MC+Doppler per
  frame pair; Oxford parameters hard-coded), `localization` (Boreas 2020-11-26, forward vs. reverse traversal;
  reads `<root>/applanix/radar_loc_gt.csv` and `<root>/radar/<time1>.png`, writes `localization_accuracy.csv`
  with 5 estimators: rigid, Doppler only, Doppler+MD, MD only, MD+Doppler), `showcase_distortion`,
  `test_motiondistortion` (synthetic, matplotlib-cpp windows), `visualization`, `save_cartesians`.
- `scripts/` - `evaluate_odometry.py` (KITTI-style drift, Table I), `get_radar_loc_gt.py` (builds
  `radar_loc_gt.csv` from Applanix poses), `get_localization_accuracy.py` (median errors, Table II),
  `download_data.sh` (old private S3 access).
- `third_party/` - nanoflann, matplotlib-cpp (header only). `docker/Dockerfile` - upstream (xenial + ROS kinetic +
  steam/libpointmatcher clones with a `GIT_TOKEN` placeholder; not needed by this code).

## Build / run (upstream)

Plain CMake works (the `catkin_*` variables are simply empty):

```bash
mkdir build && cd build && cmake .. && make -j3
./localization --root /path/to/boreas-2020-11-26-13-58
./odometry --root /path/to/oxford/ --sequence 2019-01-10-11-46-21-radar-oxford-10k --append _seq
```

## Docker (replication)

- `docker/Dockerfile.demo` - Ubuntu 18.04, OpenCV 3.4.16 built from source (minimal module list; the code needs
  `find_package(OpenCV 3)` and the OpenCV >= 3.3 `DescriptorMatcher::create(int)` API, so 18.04's OpenCV 3.2 and
  20.04's OpenCV 4 do not fit), Eigen 3.3, Boost, Python 3.6 for matplotlib-cpp. Builds all targets with
  `make -j3`. Runs as non-root user `yeti`; CPU only.
- `docker/run_demo.sh` (default CMD) - paper Table II: downloads the public Boreas data, runs `localization`, then
  `evaluate_localization.py`; env `DATA_DIR` (default a temp dir; `/data` in the image), `MAX_PAIRS` (0 = all 428).
- `docker/fetch_boreas_loc.py` - stdlib-only downloader from the public bucket
  `https://boreas.s3.amazonaws.com/boreas-2020-11-26-13-58/`: the authors' `applanix/radar_loc_gt.csv` plus the
  referenced radar scans (~350 MB for all pairs). Public scans are named by mid-scan time in microseconds, the
  ground truth by the pre-release end-of-scan time in nanoseconds (125 ms later), so each gt time is mapped to the
  public scan 125 ms earlier (20 ms tolerance) and exposed as `radar/<ns>.png` symlinks; the convention is
  checked against the last azimuth timestamp inside the PNG.
- `docker/evaluate_localization.py` - median translation / rotation error per estimator (as in
  `scripts/get_localization_accuracy.py`) next to the paper's numbers; prints `[demo] RESULT: PASS` if all pairs
  were processed and MC+Doppler beats rigid RANSAC.

```bash
docker build -f docker/Dockerfile.demo -t osrr/keenan-burnett__yeti_radar_odometry:demo .
docker run --rm -v yeti_boreas:/data osrr/keenan-burnett__yeti_radar_odometry:demo           # all 428 pairs
docker run --rm -e MAX_PAIRS=50 osrr/keenan-burnett__yeti_radar_odometry:demo                 # quick
```

The odometry experiment (Table I) needs the Oxford Radar RobotCar Dataset, which requires registration; it is
built but not run by the demo.
