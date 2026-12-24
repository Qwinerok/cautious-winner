from dataclasses import dataclass

@dataclass
class Camera:
    yaw: float = -0.61
    pitch: float = -0.96
    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0

    def rotate(self, dx, dy):
        self.yaw += dx * 0.011
        self.pitch = max(-1.553, min(1.553, self.pitch + dy * 0.011))

    def pan(self, dx, dy):
        self.pan_x += dx
        self.pan_y += dy

    def wheel_zoom(self, delta):
        self.zoom = max(0.05, min(20.0, self.zoom * (1.12 if delta > 0 else 1 / 1.12)))
