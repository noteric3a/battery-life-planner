"""Map the visible breadboard region between hole space and screen pixels."""


class Camera:
    """Convert board coordinates to and from the current pan and zoom."""

    def __init__(self, frame):
        """Set the viewport and initial pan and zoom state."""
        self.frame = frame
        # Docking the tools changes the projection, never the underlying zoom.
        self.native_size = frame.size
        self.zoom = 1
        self.crop = frame.copy()
        self.pan_start = None
        self.pan_button = None

    def world(self, point):
        """Map a screen point into the visible board region."""
        return (
            self.crop.x + round((point[0] - self.frame.x) * self.crop.w / self.frame.w),
            self.crop.y + round((point[1] - self.frame.y) * self.crop.h / self.frame.h),
        )

    def screen(self, world):
        """Project a board position onto the scaled viewport."""
        x, y = self.local(world)
        return (
            self.frame.x + round(x * self.frame.w / self.crop.w),
            self.frame.y + round(y * self.frame.h / self.crop.h),
        )

    def fit(self, area, focus):
        """Frame the work area around the requested focus at up to native size."""
        width, height = self.native_size
        self.zoom = min(1, width / area.w, height / area.h)
        self.crop.size = tuple(round(n / self.zoom) for n in self.native_size)
        self.crop.center = focus
        self.crop.clamp_ip(area)

    def local(self, world):
        """Express a world position relative to the crop's top left corner."""
        return world[0] - self.crop.x, world[1] - self.crop.y

    def magnify(self, scale, anchor, area):
        """Adjust the zoom while keeping the anchor over the same board point."""
        before = self.world(anchor)
        width, height = self.native_size
        minimum = min(0.34, width / area.w, height / area.h)
        self.zoom = max(minimum, min(3.5, self.zoom * scale))
        self.crop.size = tuple(round(n / self.zoom) for n in self.native_size)
        after = self.world(anchor)
        self.move(before[0] - after[0], before[1] - after[1], area)

    def move(self, dx, dy, area):
        """Pan the crop within the allowed bounds of the board area."""
        self.crop.move_ip(round(dx), round(dy))
        # Pan freely at overview scale while keeping some of the workspace in reach.
        bounds = area.inflate(self.crop.w, self.crop.h)
        self.crop.clamp_ip(bounds)
