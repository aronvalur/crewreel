# Vendored models

`nanodet_plus_m_416.onnx` — NanoDet-Plus m 1.5x 416 (COCO, 80 classes), as published in OpenCV Zoo
(`models/object_detection_nanodet/object_detection_nanodet_2022nov.onnx`), Apache License 2.0
(NanoDet: RangiLyu, https://github.com/RangiLyu/nanodet; conversion: OpenCV Zoo). Fetched 2026-12-19 by run 47.
sha256 4b82da9944b88577175ee23a459dce2e26e6e4be573def65b1055dc2d9720186.

Used by `render/people.py` (person class only) to keep the method plate off the crew. Run through cv2.dnn; the
pre / post processing is our own code. If the file is missing, people() finds nobody and the reel falls back to colour cues.
