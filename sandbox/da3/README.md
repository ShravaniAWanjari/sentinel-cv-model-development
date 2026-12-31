# Depth Anything 3 for ground setup (trial, 30 Dec 2026)

Fits the ground camera (lens, tilt, roll, height: the four numbers in `usecases/ground.py`) from one frame.

- `src/`: clone of github.com/ByteDance-Seed/Depth-Anything-3 (Apache 2.0).
- `hf/`: weights. DA3-BASE (542 MB) and DA3METRIC-LARGE (1.34 GB), both Apache 2.0. The DA3 Large and Giant models are
  CC BY-NC (non-commercial) and are not used.
- `.venv/`: separate environment, torch 2.14.1 (the same as Sentinel's; torch 2.16 breaks DA3's `torch.jit.script`).
  xformers, gsplat, open3d and pycolmap are not installed. `stubs/pycolmap` stands in for pycolmap, which DA3 imports
  only for COLMAP export; the real wheel clashes with torch over OpenMP on macOS.
- `ground_from_depth.py`: DA3-BASE gives the focal length and depth up to scale. RANSAC finds the ground plane and gives
  tilt and roll. DA3METRIC-LARGE (metres = focal_px x output / 300) gives the camera height.
- `frames/`: test frames, results (`da3_ground.json`, `da3_people_scaled.json`), and per-frame depth (`*_da3.npz`).

Run:

    PYTHONPATH=stubs HF_HOME=hf .venv/bin/python ground_from_depth.py frames/*.jpg --out frames/da3_ground.json

Takes about 0.35 s a frame on the Mac (MPS) for both models together.
