import time

import numpy as np

from .windows import primary


class Capture:
    def __init__(self, log):
        self.camera = None
        self.last = 0
        self.log = log
        import mss

        self.fallback = mss.mss()
        try:
            import dxcam

            self.camera = dxcam.create(output_color="BGR")
            log("DXGI ready · synchronous capture")
        except Exception as e:
            log(f"Using GDI capture · {e}")

    def grab(self, rect):
        x, y, r, b = rect
        mw, mh = primary()
        if self.camera and 0 <= x < r <= mw and 0 <= y < b <= mh:
            try:
                frame = self.camera.grab(region=rect, new_frame_only=True)
                now = time.monotonic()
                if frame is not None:
                    self.last = now
                    return frame
                if now - self.last < 0.095:
                    return None
            except Exception as e:
                self.log(f"DXGI switched to GDI · {e}")
                self.camera.release()
                self.camera = None
        # A fresh GDI read handles static menus and secondary monitors.
        self.last = time.monotonic()
        return np.ascontiguousarray(np.asarray(self.fallback.grab(rect))[:, :, :3])

    def close(self):
        try:
            if self.camera:
                self.camera.release()
        finally:
            self.fallback.close()
