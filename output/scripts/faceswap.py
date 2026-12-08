"""Face swap helpers: insightface inswapper + GFPGAN restore."""
import numpy as np, cv2, onnxruntime as ort
import insightface
from insightface.app import FaceAnalysis
from insightface.utils import face_align

MD = '/tmp/claude-0/s/288369063229/scratchpad/models/'
_app = FaceAnalysis(name='buffalo_l', providers=['CPUExecutionProvider'])
_app.prepare(ctx_id=-1, det_size=(640, 640))
_swapper = insightface.model_zoo.get_model(MD + 'inswapper_128.onnx', providers=['CPUExecutionProvider'])
_gfp = ort.InferenceSession(MD + 'gfpgan_1.4.onnx', providers=['CPUExecutionProvider'])
_gfp_in = _gfp.get_inputs()[0].name

# FFHQ 512 template (5 points) used by GFPGAN
FFHQ = np.array([[192.98138, 239.94708], [318.90277, 240.1936], [256.63416, 314.01935],
                 [201.26117, 371.41043], [313.08905, 371.15118]], np.float32)

def detect(img_bgr):
    return _app.get(img_bgr)

def source_face(paths):
    """average normed embedding over several frames of the source person"""
    faces = []
    for p in paths:
        fs = detect(cv2.imread(p))
        if fs: faces.append(max(fs, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1])))
    base = faces[0]
    emb = np.mean([f.normed_embedding for f in faces], axis=0)
    emb /= np.linalg.norm(emb)
    base.embedding = emb * np.linalg.norm(base.embedding)
    return base, len(faces)

def restore(img, face, blend=0.75):
    M = cv2.estimateAffinePartial2D(face.kps.astype(np.float32), FFHQ, method=cv2.LMEDS)[0]
    crop = cv2.warpAffine(img, M, (512, 512), borderMode=cv2.BORDER_REPLICATE)
    x = crop[:, :, ::-1].astype(np.float32) / 255.0
    x = (x - 0.5) / 0.5
    x = x.transpose(2, 0, 1)[None]
    y = _gfp.run(None, {_gfp_in: x})[0][0]
    y = (np.clip(y.transpose(1, 2, 0), -1, 1) + 1) / 2
    y = (y[:, :, ::-1] * 255).astype(np.float32)
    y = cv2.addWeighted(y, blend, crop.astype(np.float32), 1 - blend, 0)
    # soft elliptical mask in crop space
    m = np.zeros((512, 512), np.float32)
    cv2.ellipse(m, (256, 290), (180, 230), 0, 0, 360, 1, -1)
    m = cv2.GaussianBlur(m, (0, 0), 25)
    IM = cv2.invertAffineTransform(M)
    h, w = img.shape[:2]
    yb = cv2.warpAffine(y, IM, (w, h), flags=cv2.INTER_LINEAR)
    mb = cv2.warpAffine(m, IM, (w, h))[:, :, None]
    return (img.astype(np.float32) * (1 - mb) + yb * mb).clip(0, 255).astype(np.uint8)

def swap(img_bgr, src, min_size=28, enhance=True):
    faces = detect(img_bgr)
    out = img_bgr
    used = []
    for f in faces:
        if f.det_score < 0.5 or (f.bbox[2] - f.bbox[0]) < min_size: continue
        out = _swapper.get(out, f, src, paste_back=True)
        used.append(f)
    if enhance:
        for f in used:
            out = restore(out, f)
    return out, len(used)
