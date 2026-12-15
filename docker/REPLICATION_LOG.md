---
venue: RAL
year: 2021
repo: keenan-burnett__yeti_radar_odometry
url: https://github.com/keenan-burnett/yeti_radar_odometry
commit: 0e61ba6
paper: Do We Need to Compensate for Motion Distortion and Doppler Effects in Spinning Radar Navigation?
languages: C++, Python
ros: none
upstream_docker: Dockerfile broken (xenial + ROS kinetic + steam/libpointmatcher clones with an unset GIT_TOKEN placeholder and make -j32; not needed by the code, stopped after 300 s)
replication_files: docker/Dockerfile.demo, docker/run_demo.sh, docker/fetch_boreas_loc.py, docker/evaluate_localization.py
base_image: ubuntu:18.04
gpu_required: "no"
data: downloaded public Boreas boreas-2020-11-26-13-58 (authors' radar_loc_gt.csv + 833 radar scans, 306 MB, no account)
demo: paper Table II, radar metric localization forward vs. reverse traversal on Boreas with rigid, motion-compensated and motion+Doppler-compensated RANSAC; median errors vs. the paper
run_command: docker build -f docker/Dockerfile.demo -t osrr/keenan-burnett__yeti_radar_odometry:demo . && docker run --rm --cpus=3 osrr/keenan-burnett__yeti_radar_odometry:demo
result: partial
result_detail: "Table II reproduced on all 428 Boreas pairs: median trans/rot error rigid 2.296 m/0.713 deg (paper 2.298/0.711), MC 1.350/1.087 (paper 1.340/1.077), MC+Doppler 0.439/0.989 (paper 0.433/0.998), reduction 41.2%/80.9% (paper 41.7%/81.2%); Table I odometry not run (Oxford Radar RobotCar needs registration)"
fixes: OpenCV 3.4.16 built from source (needs OpenCV 3 >= 3.3); plain CMake instead of catkin; Python 3.6 paths for matplotlib-cpp; public Boreas scans renamed (mid-scan us vs. authors' end-of-scan ns gt times, 125 ms offset) mapped by symlinks; own evaluator instead of hard-coded get_localization_accuracy.py
image_size: 660 MB
build_minutes: 4
work_minutes: 50
date: "2026-12-15"
---

## Summary

yeti is the C++ code of Burnett et al. (RA-L 2021) for Navtech spinning-radar odometry and metric localization with
rigid RANSAC, motion-compensated RANSAC (MC-RANSAC) and a Doppler correction. The paper's localization experiment
(Table II) uses the authors' own Boreas sequence 2020-11-26, which is now public on S3 without an account, together
with the authors' ground-truth file `applanix/radar_loc_gt.csv`. The replication image builds all executables and
runs the full Table II experiment (428 radar pairs, about 3.5 min on 3 CPUs). It reproduces the paper's numbers to
within about 1 cm and 0.01 deg. The odometry experiment (Table I) needs the Oxford Radar RobotCar Dataset, which
requires registration, so it was not run. That is why the result is `partial`.

## Repository

- C++14 library (`association.cpp`: Ransac, MotionDistortedRansac; `features.cpp`: Cen 2018/2019; `radar_utils.cpp`)
  and executables `odometry`, `localization`, `showcase_distortion`, `test_motiondistortion`, `visualization`,
  `save_cartesians`. Python scripts for evaluation (`evaluate_odometry.py`, `get_localization_accuracy.py`,
  `get_radar_loc_gt.py`).
- Deps: Eigen 3.3, OpenCV 3 (>= 3.3 API), Boost, OpenMP, Python headers (matplotlib-cpp). No ROS is needed, even
  though the README describes a catkin workspace.
- Upstream `docker/Dockerfile`: Ubuntu 16.04, ROS kinetic, libnabo, libpointmatcher, steam and yaml-cpp. These are
  cloned with `https://$GIT_TOKEN@github.com/...`, where `GIT_TOKEN` is a placeholder. The build uses `make -j32` and
  clones the repo under its old name `keenan-burnett/yeti`.

## Steps

1. Read the README, CMakeLists and sources. `odometry` needs Oxford Radar RobotCar data, which requires
   registration (not done). `localization` needs Boreas 2020-11-26. The README's S3 access via a Google form is
   obsolete: the bucket `s3://boreas` is now public (`https://boreas.s3.amazonaws.com/boreas-2020-11-26-13-58/`),
   and it includes `applanix/radar_loc_gt.csv`, the authors' ground truth (428 pairs, ns timestamps).
2. Tried the upstream Dockerfile (`docker build` in `docker/`). Apt (xenial + ROS kinetic) still works. I stopped it
   at the 300 s timeout during `ros-kinetic-opencv*`. It would fail at the `git clone https://$GIT_TOKEN@...` steps
   (BuildKit warns: `SecretsUsedInArgOrEnv ... ENV "GIT_TOKEN"`). It also uses `make -j32`, which is more than the 3 parallel jobs we allow on our shared machine.
   None of those dependencies are used by this code.
3. Wrote `docker/Dockerfile.demo`: Ubuntu 18.04 with a minimal OpenCV 3.4.16 build from source. 18.04's OpenCV 3.2
   lacks `DescriptorMatcher::create(int)`, and OpenCV 4 fails `find_package(OpenCV 3)`. The first build failed with
   `CMake Error: The source directory "/tmp/opencv-build" does not exist`: cmake 3.10 has no `-S/-B`, so I switched
   to `mkdir && cd`. Python 3.6 include/lib are passed explicitly for matplotlib-cpp. All targets build with
   `make -j3` (the OpenCV step took about 3 min, yeti 25 s).
4. Data mapping. The public radar PNGs are named by the mid-scan time in µs (for example `1606417389532289.png`).
   The ground-truth file uses the pre-release names: end-of-scan time in ns, 125 ms later
   (`1606417389657578284`). I verified this from the per-azimuth timestamps inside the PNG: the last azimuth of
   the mapped scan is 290 µs from the gt time. Across all 856 references the offset is below 1.2 ms at the 99th
   percentile, and the maximum is 6.8 ms, so the tolerance is 20 ms (scans are 250 ms apart).
   `fetch_boreas_loc.py` downloads the gt file and the 833 referenced scans with 8 threads (about 4 min, 306 MB). It
   creates `radar/<ns>.png` symlinks so the unmodified `localization` binary finds them via `--root`.
   - Also checked: regenerating the gt from the public `radar_poses.csv` with the authors' `get_radar_loc_gt.py`
     gives 430 pairs. However, the public `angvel_z` has the opposite sign of the authors' file (correlation
     -0.985), and the public poses are at mid-scan time. I therefore used the authors' published gt file, which
     matches the `times[last]` reference used in `localization.cpp`.
5. `evaluate_localization.py` computes the median translation and rotation errors per estimator, as in
   `scripts/get_localization_accuracy.py`. That script reads a hard-coded `localization_accuracy_icra4.csv` and
   skips the first row. The output file has no header, so I keep every row.
6. Quick run (`MAX_PAIRS=10`, 15 s), then the full default run (6 min 43 s, including the download).

All containers ran with `--cpus=3 -e NVIDIA_VISIBLE_DEVICES=void --rm`, and builds used at most 3 jobs (`make -j3`).
Everything is CPU only, with no GPU and no training.

## Result

```
[fetch] 428 pairs, 833 unique radar scans
[fetch] check: gt time 1606417389657578 us, last azimuth of mapped scan 1606417389657288 us (diff 290 us)
[demo] localization finished in 212 s; last pair:
[demo] pairs processed: 428 / 428
[demo] method           med dt (m) med dr (deg)   paper (m, deg)
[demo] RIGID                2.2962       0.7132   2.2976, 0.7110
[demo] DOPP ONLY            2.6492       0.6397   -
[demo] MC+DOPP              0.4387       0.9889   0.4327, 0.9984
[demo] MC                   1.3499       1.0869   1.3403, 1.0766
[demo] MC then DOPP         0.4414       0.9732   -
[demo] translation error reduction vs rigid: MC 41.2 % (paper 41.7 %), MC+Doppler 80.9 % (paper 81.2 %)
[demo] RESULT: PASS
```

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/keenan-burnett__yeti_radar_odometry.git
cd keenan-burnett__yeti_radar_odometry
docker build -f docker/Dockerfile.demo -t osrr/keenan-burnett__yeti_radar_odometry:demo .
docker run --rm --cpus=3 osrr/keenan-burnett__yeti_radar_odometry:demo                      # all 428 pairs (~7 min)
docker run --rm -e MAX_PAIRS=10 osrr/keenan-burnett__yeti_radar_odometry:demo              # quick check
docker run --rm -v yeti_boreas:/data osrr/keenan-burnett__yeti_radar_odometry:demo          # keep the download
```

On a host whose default Docker runtime is nvidia, add `-e NVIDIA_VISIBLE_DEVICES=void`.

## Limitations / notes

- Table I (radar odometry on 32 Oxford Radar RobotCar sequences) was not reproduced: the dataset requires
  registration. `odometry` is built, but it hard-codes Oxford parameters (0.0432 m bins, 3768 bins, Oxford gt CSV),
  so it cannot run on Boreas scans (3360 bins) unchanged.
- The data mapping relies on the 125 ms naming offset between the public release and the authors' ground truth.
  The script checks this on the first scan.
- The default demo keeps downloads in `/data` inside the container (owned by the non-root user `yeti`, uid 1000).
  Use a named volume for persistence, because a host bind mount needs uid 1000 write access.
- `showcase_distortion` needs Boreas lidar data, and `test_motiondistortion` opens matplotlib windows. Neither was
  run.

## Reviewer note (main session, 2026-12-15)
Partial confirmed. Table II (localization: rigid, motion-compensated and Doppler-compensated) reproduces within about 1% on all 428 Boreas pairs, using the unmodified binary and the authors' own ground truth. Table I (odometry on Oxford Radar RobotCar) needs registration and was not run.
