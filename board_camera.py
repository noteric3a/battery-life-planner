"""Map the visible breadboard region between hole space and screen pixels."""


class Camera:
    def __init__(self, frame):
        self.frame = frame
        self.zoom = 1
        self.crop = frame.copy()
        self.pan_start = None

    def world(self, point):
        return (
            self.crop.x + round((point[0] - self.frame.x) * self.crop.w / self.frame.w),
            self.crop.y + round((point[1] - self.frame.y) * self.crop.h / self.frame.h),
        )

    def local(self, world):
        return world[0] - self.crop.x, world[1] - self.crop.y

    def magnify(self, scale, anchor, area):
        before = self.world(anchor)
        self.zoom = max(0.65, min(3.5, self.zoom * scale))
        self.crop.size = tuple(round(n / self.zoom) for n in self.frame.size)
        after = self.world(anchor)
        self.move(before[0] - after[0], before[1] - after[1], area)

    def move(self, dx, dy, area):
        self.crop.move_ip(round(dx), round(dy))
        self.crop.clamp_ip(area)
