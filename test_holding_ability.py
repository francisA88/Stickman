# Small script to test the stickman's object holding capability

from time import sleep
import os

from kivy.base import runTouchApp
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Ellipse, Color, Rotate, PushMatrix, PopMatrix, Rectangle, Scale
from kivy.vector import Vector

from stickman.parser.xmlanimparser2 import Animloader
from stickman.stickman import StickMan

sm = StickMan([200, 400], color=[.2, .4, .9,], headsize=[40,40])
print(dir(sm))
loader = Animloader(sm)

# Clock.schedule_once(lambda dt: loader.run_file('animations/stance1.xml'), 5)
print(sm.orig_vectors.arm12)
print(sm.leg12.group)
with Window.canvas.after:
    Color(.1, 1, .2)
    ell = Ellipse(size=[10,10], pos=sm.orig_vectors.arm12 - Vector(5,5))
# loader.
    
# files = os.listdir('stickman/animations')

class CircleObject:
    def __init__(self, x, y, radius, widget):
        self._center = x, y
        self.radius = radius
        with widget.canvas:
            PushMatrix()
            self.rotation = Rotate(0, 0, 1)
            self.circle = Ellipse(pos=[x-radius, y-radius], size=[radius*2, radius*2])
            PopMatrix()
    
    @property
    def center(self):
        return self._center
    
    @center.setter
    def center(self, value):
        x, y = value
        self.circle.pos = x - self.radius, y - self.radius
        self._center = value

class RectObject:
    def __init__(self, bottomleft, size, widget):
        self._pos = bottomleft
        with widget.canvas:
            PushMatrix()
            self.scale = Scale(1, 1, 1)
            PushMatrix()
            self.rotation = Rotate(0, 0, 1)
            self.rect = Rectangle(pos=bottomleft, size=size)
            PopMatrix()
            PopMatrix()
    
    @property
    def pos(self):
        return self._pos
    @pos.setter
    def pos(self, value):
        self.rect.pos = value

    @property
    def midleft(self):
        return self._midleft
    
    @midleft.setter
    def midleft(self, value):
        self._midleft = value
        x, y = value
        self.pos = x, y - self.rect.size[1]/2
    
    @property
    def flipped(self):
        return self.scale.x == -1
    
    @flipped.setter
    def flipped(self, val):
        self.scale.x = (-1) ** int(val)
    
circle = CircleObject(40, 40, 20, Window)
rect = RectObject((200, 100), (100, 50), Window)
# sm.attach_object_to('arm12', circle, 'center')
sm.attach_object_to('arm22', rect, 'midleft')

def move_forward(dt):
    sm.oposition.x += .5

#Clock.schedule_interval(move_forward, 1/60)
# loader.oncomplete = pos
# sm.flipped = True
Clock.schedule_once(lambda x: loader.run_file(f'animations/walk_by_claude.xml'), 4)
#Clock.schedule_once(lambda x: loader.run_file(f'animations/slash.xml'), 6)
runTouchApp(sm)
