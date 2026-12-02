"""
A tiny jumping-cube game built with PyPlayScii.

    pip install pyplayscii

Controls:  A / D or Left / Right = move,  SPACE = jump,  Q = quit
Note: PyPlayScii reads keys with the `keyboard` package, which needs
administrator rights on macOS and root (sudo) on Linux.
"""
from playscii import GameObject, GameManager
from playscii.input import Input

WIDTH, HEIGHT = 70, 16
GROUND = 1            # y-level of the ground surface (the '=' row is y=0)

SPEED = 22.0          # horizontal speed (cells / second)
JUMP_SPEED = 24.0     # initial upward speed
GRAVITY = 60.0        # downward acceleration

CUBE_SPRITE = "[##]\n[##]"
CUBE_W, CUBE_H = 4, 2

BOX_SPRITE = "+------+\n|      |\n+------+"
BOX_W, BOX_H = 8, 3
BOX_X = 30
BOX_TOP = GROUND + BOX_H   # y-level of the box's top surface


class Wall(GameObject):
    """Just a plain object that draws the ground."""


class Box(GameObject):
    def __init__(self):
        # (x, y) is the TOP-left of a sprite; y = 0 is the bottom of the screen
        super().__init__(pos=(BOX_X, BOX_TOP - 1), render=BOX_SPRITE,
                         size=(BOX_W, BOX_H))


class Cube(GameObject):
    def __init__(self):
        super().__init__(pos=(5, GROUND + CUBE_H - 1), render=CUBE_SPRITE,
                         size=(CUBE_W, CUBE_H))
        self.bottom = float(GROUND)   # y of the cube's feet
        self.vy = 0.0
        self.on_ground = True

    def _over_box(self, x):
        return x < BOX_X + BOX_W and x + CUBE_W > BOX_X

    def update(self):
        dt = min(self.delta_time, 0.05)   # avoid big jumps on slow frames

        # --- horizontal movement ---
        move = 0
        if Input.get_key('a') or Input.get_key('left'):
            move -= 1
        if Input.get_key('d') or Input.get_key('right'):
            move += 1

        new_x = self.x + move * SPEED * dt
        new_x = max(0, min(WIDTH - CUBE_W, new_x))

        # Run into the side of the box? Stop against it.
        if self._over_box(new_x) and self.bottom < BOX_TOP:
            new_x = BOX_X - CUBE_W if move > 0 else BOX_X + BOX_W
        self.x = new_x

        # --- jumping & gravity ---
        if Input.get_key_down('space') and self.on_ground:
            self.vy = JUMP_SPEED
            self.on_ground = False

        self.vy -= GRAVITY * dt
        new_bottom = self.bottom + self.vy * dt

        floor = GROUND
        if self._over_box(self.x) and self.bottom >= BOX_TOP:
            floor = BOX_TOP               # standing on / landing on the box

        if new_bottom <= floor:
            new_bottom = floor
            self.vy = 0.0
            self.on_ground = True
        else:
            self.on_ground = False
        self.bottom = new_bottom

        # Sprite position is its top row
        self.y = self.bottom + CUBE_H - 1


class JumpGame(GameManager):
    def __init__(self):
        super().__init__((WIDTH, HEIGHT))
        self.set_title("A/D or arrows: move | SPACE: jump | Q: quit")
        self.ground = Wall(pos=(0, 0), render="=" * WIDTH)
        self.box = Box()
        self.cube = Cube()

    def setup(self):
        self.add_object(self.ground)
        self.add_object(self.box)
        self.add_object(self.cube)

    def update(self):
        if Input.get_key_down('q'):
            self.quit()


if __name__ == "__main__":
    JumpGame().start()
