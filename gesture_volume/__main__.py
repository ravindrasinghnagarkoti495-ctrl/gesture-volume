import os

# MediaPipe / TensorFlow Lite are chatty on startup; keep the terminal readable.
os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

from .app import main  # noqa: E402

main()
