"""Segment person from video frames -> grayscale mask PNGs (temporal smoothing)."""
import sys, os, glob
import numpy as np, cv2
import mediapipe as mp
from mediapipe.tasks import python as mpt
from mediapipe.tasks.python import vision

model, src_dir, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out_dir, exist_ok=True)
opts = vision.ImageSegmenterOptions(
    base_options=mpt.BaseOptions(model_asset_path=model),
    running_mode=vision.RunningMode.IMAGE,
    output_confidence_masks=True)
seg = vision.ImageSegmenter.create_from_options(opts)
prev = None
files = sorted(glob.glob(os.path.join(src_dir, '*.png')))
for f in files:
    bgr = cv2.imread(f)
    h, w = bgr.shape[:2]
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    res = seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    # class 0 = background; person = 1 - background
    bg = res.confidence_masks[0].numpy_view()
    m = 1.0 - bg
    m = cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)
    # edge-aware refine with guided-ish bilateral on image
    m = np.clip((m - 0.35) / 0.3, 0, 1).astype(np.float32)
    m = cv2.GaussianBlur(m, (0, 0), 2.0)
    if prev is not None:
        m = 0.6 * m + 0.4 * prev
    prev = m
    cv2.imwrite(os.path.join(out_dir, os.path.basename(f)), (m * 255).astype(np.uint8))
print(len(files), 'frames')
