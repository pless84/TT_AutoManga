"""Convert a YOLOv8 face detector (face_yolov8*.pt) to the ONNX file that lets
AutoManga keep balloons off faces (backend/faces.py).

Run it with a Python that has torch and ultralytics, e.g. SwarmUI's ComfyUI:

    ~/SwarmUI/dlbackend/ComfyUI/venv/bin/python scripts/export_face_detector.py \\
        ~/SwarmUI/Models/yolov8/face_yolov8m.pt data/models/face-detector/model.onnx

Loading a .pt file runs code from it: only convert files you trust.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("YOLO_AUTOINSTALL", "False")
os.environ.setdefault("YOLO_OFFLINE", "True")


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    import torch
    from ultralytics import YOLO
    out = Path(sys.argv[2])
    model = YOLO(sys.argv[1]).model.eval().float().fuse()
    model.model[-1].export, model.model[-1].format = True, "onnx"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".part")
    torch.onnx.export(model, torch.zeros(1, 3, 640, 640), str(tmp), opset_version=17,
                      input_names=["images"], output_names=["output0"], dynamo=False)
    tmp.replace(out)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
