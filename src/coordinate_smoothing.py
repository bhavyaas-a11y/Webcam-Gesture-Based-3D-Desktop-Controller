
class CoordinateSmoother:
    def __init__(self, alpha=0.25):
        self.alpha = alpha
        self.x = None
        self.y = None

    def update(self, x, y):
        if self.x is None:
            self.x = x
            self.y = y
        else:
            self.x = self.alpha * x + (1 - self.alpha) * self.x
            self.y = self.alpha * y + (1 - self.alpha) * self.y

        return self.x, self.y

    def reset(self):
        self.x = None
        self.y = None