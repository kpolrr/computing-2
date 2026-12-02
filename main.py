from playscii import GameObject, GameManager
from playscii.input import Input

CUBE = "###\n###\n###"

class Cube(GameObject):
    def __init__(self): # Constructor of your object
        super().__init__(pos=(40, 10), render=CUBE)

class Game(GameManager):
   def __init__(self):
       super().__init__((80, 20))
       self.cube = Cube()
       self.set_title("Press q to quit")

   def setup(self):
       self.add_object(self.cube)

   def update(self):
       if Input.get_key_down('q'):
           self.quit()

if __name__ == "__main__":
    manager = Game()
    manager.start()