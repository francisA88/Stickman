import math
from copy import deepcopy as dc
from pathlib import Path

from kivy.animation import Animation

from kivy.clock import Clock
from kivy.core.window import Window as win
from kivy.graphics import *
from kivy.properties import ObjectProperty, ListProperty
from kivy.uix.widget import Widget
from kivy.vector import Vector


from .algos import dist, linePointCollided

cos = lambda x: math.cos(math.radians(x))
sin = lambda x: math.sin(math.radians(x))


def group(iterable, l=2):
    k = 0
    new = []
    temp = []
    for i in range(len(iterable)):
        temp.append(iterable[i])
        k += 1
        if k == l:
            new.append(dc(temp))
            temp.clear()
            k = 0
    return new


class Circle(Ellipse):
    @property
    def center(self):
        x, y = self.pos
        w, h = self.size
        return x + w / 2, y + h / 2

    @center.setter
    def center(self, val):
        x, y = val
        w, h = self.size
        self.pos = x - w / 2, y - h / 2

    @property
    def bottom(self):
        return self.center[0], self.center[1] - self.size[1] / 2


class Vector(Vector):
    @property
    def xy(self):
        return Vector(self.x, self.y)


def rotate_about(point, ang, about=[0, 0]):
    ''' Rotates a point about another point through an angle '''
    t = Vector(point) - Vector(about)
    x, y = t
    res = [x * cos(ang) - y * sin(ang), x * sin(ang) + y * cos(ang)]
    return Vector(*res) + Vector(*about)


# Note: To set the bottom of the stickman, that is, where it’s feet touches, set stickmaninstance.hcenter = x, (max(headsize)/10)*52 + y
"""
Example:::
	sm = StickMan((0,0), headsize=[30,30])
	bottom_x, bottom_y = 30,  30
	sm.hcenter = bottom_x, 52*3 + bottom_y
"""


class NiceDict(dict):
    def __getattr__(self, attr):
        try:
            return super().__getattr__(attr)
        except AttributeError:
            return self[attr]

    def __setattr__(self, attr, val):
        self[attr] = val


class StickMan(Widget):
    hsrc = ObjectProperty(None)
    legsrc = [[None, None], [None, None]]
    armsrc = ListProperty([[None, None], [None, None]])
    axsrc = ObjectProperty(None)
    # bottom = NumericProperty(0)
    orotation_origin = None
    orig_vectors = NiceDict({})

    def __init__(
        self,
        headcenter,
        color=[0.9, 0.4, 0.4],
        headsize=[50, 50],
        eyecolor=[255, 50, 50],
        **kws,
    ):
        self.hc = headcenter
        super().__init__(**kws)
        self.color = color
        headsize[1] = headsize[0]
        self.headsize = headsize
        self.eyecolor = eyecolor
        self._bottom = 0
        # with self.canvas:
        # 			Color(*self.color)
        # 		self.canvas.clear()
        self.attached_objects = []
        self.draw()

    @property
    def hs(self):
        return self.headsize

    @hs.setter
    def hs(self, v):
        self.headsize = v
        # self.draw()

    @property
    def hcenter(self):
        return self.hc

    @hcenter.setter
    def hcenter(self, value):
        self.hc = value
        self.draw()
        # self.canvas

    @property
    def flipped(self):
        return self.scale.x != 1

    @flipped.setter
    def flipped(self, value):
        self.scale.x = -1 if value else 1

    def draw(self):
        self.canvas.clear()
        self.headsize = [max(self.headsize)] * 2
        width = self.headsize[0] / 4
        with self.canvas:
            Color(*self.color)
            PushMatrix()  # For rotation whole body
            self.orotation = Rotate(1, 1, 0)
            PushMatrix()  # For whole body translation
            self.scale = Scale(1, 1, 1)
            self.oposition = Translate(0, 0, 0)  # Overall position
            # self.ocolor=Color(*self.color)
            PushMatrix()  # For rotation of upper half
            self.ax_rot = Rotate(
                1, 1, 0
            )  # Rotation for only the upper half. Used PushMatrix to ensure that.
            PushMatrix()  # For rotation of part of the upper half
            self.uax_rot = Rotate(1, 1, 0)
            PushMatrix()  # for translation of only upper half. Please do not use this part yet.
            self.uposition = Translate(0, 0, 0)  # upper half position
            # ax_rot.angle = 90
            self.head = Circle(size=self.headsize, source=self.hsrc)
            lw = (self.headsize[0] / 2) % 7
            h = self.head
            # Color(*self.eyecolor)
            # Put eye here
            # Circle(size=self.headsize).center = h.center[0]+100, h.center[1]
            # Color(*self.color)
            hc = self.hc
            self.head.center = self.hc
            self.scale.origin = (
                self.head.center[0] + self.oposition.x,
                self.head.center[1] + self.oposition.y,
            )
            # Center line
            self.axis = Line(
                width=width,
                points=[*h.bottom, hc[0], h.bottom[1] - 1.05 * h.size[1]],
                source=self.axsrc,
            )

            self.uax_rot.origin = self.axis.points[-2:]
            p = self.axis.points[1]
            q = self.axis.points[3]
            # m = max(p,q); n=min(p,q)
            # self.orotation.origin = self.axis.points[0],(m-n)/2
            self.headjoint = self.axis.points[0], self.axis.points[1]
            # Arms
            p = self.headjoint
            PushMatrix()  # For arm1, whole.
            self.arm1j1 = Rotate(1, 1, 0)
            self.arm11 = Line(
                points=[
                    (p[0], p[1] - h.size[1] * 0.2),
                    (p[0] - h.size[0] * 1.4, p[1] - h.size[1] * 1.34),
                ],
                width=width + 2,
                source=self.armsrc[0][0],
            )
            self.orig_vectors.arm11 = Vector(self.arm11.points[2:])
            self.arm1j1.origin = self.arm11.points[:2]

            PushMatrix()  # For arm1 lower part
            
            self.arm1j2 = Rotate(1, 1, 0)
            self.arm12 = Line(
                points=[
                    self.arm11.points[-2:],
                    (p[0] - h.size[0] * 2.48, p[1] - h.size[1] * 2.66),
                ],
                width=width,
                source=self.armsrc[0][1],
            )
            self.orig_vectors.arm12 = Vector(self.arm12.points[2:])
            self.arm1j2.origin = self.arm12.points[:2]
            PopMatrix()  # End for arm1, lower part
            PopMatrix()  # End for arm1, whole.
            PushMatrix()  # for arm2, whole.
            self.arm2j1 = Rotate(1, 1, 0)
            self.arm21 = Line(
                points=[
                    (p[0], p[1] - h.size[1] * 0.2),
                    (p[0] + h.size[0] * 1.4, p[1] - h.size[1] * 1.34),
                ],
                width=width + 2,
            )
            self.orig_vectors.arm21 = Vector(self.arm21.points[2:])
            self.arm2j1.origin = self.arm21.points[:2]
            PushMatrix()  # For arm2, lower.
            self.arm2j2 = Rotate(1, 1, 0)
            self.arm22 = Line(
                points=[
                    self.arm21.points[-2:],
                    (p[0] + h.size[0] * 2.48, p[1] - h.size[1] * 2.66),
                ],
                width=width,
                source=self.armsrc[1][1],
            )
            self.orig_vectors.arm22 = Vector(self.arm22.points[2:])
            self.arm2j2.origin = self.arm22.points[:2]
            PopMatrix()  # End for arm2, lower.
            PopMatrix()  # End for arm2, whole.
            PopMatrix()  # End upper half translation
            PopMatrix()  # End for rotation of part of upper half
            self.axis1 = Line(
                points=[
                    self.axis.points[2],
                    q,
                    self.axis.points[2],
                    h.bottom[1] - 2.1 * h.size[1],
                ],
                width=width,
            )
            self.orig_vectors.axis1 = Vector(self.axis1.points[:2])
            self.orig_vectors.axis = Vector(self.axis.points[:2])
            q = self.axis1.points[3]
            self.ax_rot.origin = self.axis1.points[2:]
            PopMatrix()  # End upper half rotation
            # Legs
            PushMatrix()  # For rotation of lower half alone (both legs at a time)
            self.lrot = Rotate(1, 1, 0)
            self.lrot.origin = self.ax_rot.origin
            PushMatrix()  # For whole of leg1
            self.leg1j1 = Rotate(1, 1, 0)
            self.leg11 = Line(
                points=[(p[0], q), (p[0] - h.size[0] * 0.69, p[1] - h.size[1] * 3.9)],
                width=width + 2,
                source=self.legsrc[0][0],
            )

            self.orig_vectors.leg11 = Vector(self.leg11.points[2:])
            self.leg1j1.origin = self.leg11.points[:2]
            PushMatrix()  # For leg1, lower part
            self.leg1j2 = Rotate(1, 1, 0)
            # Added this for rotation of leg1j2 about the ankle rather than about the knee
            PushMatrix()
            self.leg1j2an = Rotate(1, 1, 0)
            self.leg12 = Line(
                points=[
                    self.leg11.points[-2:],
                    (p[0] - h.size[0] * 1.08, p[1] - h.size[1] * 5.64),
                ],
                width=width,
                source=self.legsrc[0][1],
            )
            self.orig_vectors.leg12 = Vector(self.leg12.points[2:])
            self.leg1j2an.origin = self.leg12.points[2:]
            self.leg1j2.origin = self.leg12.points[:2]
            PopMatrix()  # End for leg1_an
            PopMatrix()  # end For leg1, lower
            PopMatrix()  # end For leg1 whole
            PushMatrix()  # For leg2 whole
            self.leg2j1 = Rotate(1, 1, 0)
            self.leg21 = Line(
                points=[(p[0], q), (p[0] + h.size[0] * 0.69, p[1] - h.size[1] * 3.9)],
                width=width + 2,
                source=self.legsrc[1][0],
            )
            self.orig_vectors.leg21 = Vector(self.leg21.points[2:])
            self.leg2j1.origin = self.leg21.points[:2]
            PushMatrix()  # For leg2 lower half
            self.leg2j2 = Rotate(1, 1, 0)
            self.leg22 = Line(
                points=(
                    self.leg21.points[-2:],
                    (p[0] + h.size[0] * 1.08, p[1] - h.size[1] * 5.64),
                ),
                width=width,
            )  # self.legs2 = Vector(self.leg22.points[2:])
            self.orig_vectors.leg22 = Vector(self.leg22.points[2:])
            self.leg2j2.origin = self.leg22.points[:2]
            self.orotation.origin = (
                self.leg11.points[:2]
                if not self.orotation_origin
                else self.orotation_origin
            )
            PopMatrix()  # end for leg2 lower
            PopMatrix()  # end for leg2 whole
            PopMatrix()  # end for lower rotation
            PopMatrix()  # end translate for whole body
            PopMatrix()  # End whole body rotation

        Clock.schedule_interval(self._sync_vectors_with_body, 1 / 30)

    def _sync_vectors_with_body(self, dt):
        og = self.orig_vectors
        orot_orig = (
            self.orotation_origin if self.orotation_origin else self.leg11.points[:2]
        )
        opos_xy = Vector(self.oposition.xy)
        # rotates the lower first arm by its joint first, then rotates it about the upper axis’s joint, then about the overall rotation’s origin and finally, about the lower axis’s joint. Then it translates each final position by the overall body translation.
        self.n_arm11 = (
            rotate_about(
                rotate_about(
                    rotate_about(
                        rotate_about(
                            og.arm11, self.arm1j1.angle, self.arm11.points[:2]
                        ),
                        self.uax_rot.angle,
                        self.axis.points[2:],
                    ),
                    self.ax_rot.angle,
                    self.axis1.points[2:],
                ),
                self.orotation.angle,
                orot_orig,
            )
            + opos_xy
        )
        self.n_arm11 *= (-1) ** int(self.flipped)

        self.n_arm12 = (
            rotate_about(
                rotate_about(
                    rotate_about(
                        rotate_about(
                            rotate_about(
                                og.arm12, self.arm1j2.angle, self.arm12.points[:2]
                            ),
                            self.arm1j1.angle,
                            self.arm11.points[:2],
                        ),
                        self.uax_rot.angle,
                        self.axis1.points[2:],
                    ),
                    self.ax_rot.angle,
                    self.axis.points[2:],
                ),
                self.orotation.angle,
                orot_orig,
            )
            + opos_xy
        )
        self.n_arm12.x *= (-1) ** int(self.flipped)

        self.n_arm21 = (
            rotate_about(
                rotate_about(
                    rotate_about(
                        rotate_about(
                            og.arm21, self.arm1j1.angle, self.arm11.points[:2]
                        ),
                        self.uax_rot.angle,
                        self.axis.points[2:],
                    ),
                    self.ax_rot.angle,
                    self.axis1.points[2:],
                ),
                self.orotation.angle,
                orot_orig,
            )
            + opos_xy
        )
        self.n_arm21.x *= (-1) ** int(self.flipped)

        self.n_arm22 = (
            rotate_about(
                rotate_about(
                    rotate_about(
                        rotate_about(
                            rotate_about(
                                og.arm22, self.arm2j2.angle, self.arm22.points[:2]
                            ),
                            self.arm2j1.angle,
                            self.arm11.points[:2],
                        ),
                        self.uax_rot.angle,
                        self.axis.points[2:],
                    ),
                    self.ax_rot.angle,
                    self.axis1.points[2:],
                ),
                self.orotation.angle,
                orot_orig,
            )
            + opos_xy
        )
        self.n_arm22.x *= (-1) ** int(self.flipped)

        self.n_leg11 = (
            rotate_about(
                rotate_about(
                    rotate_about(og.leg11, self.leg1j1.angle, self.leg11.points[:2]),
                    self.lrot.angle,
                    self.axis1.points[:2],
                ),
                self.orotation.angle,
                orot_orig,
            )
            + opos_xy
        )

        self.n_leg12 = (
            rotate_about(
                rotate_about(
                    rotate_about(
                        rotate_about(
                            og.leg12, self.leg1j2.angle, self.leg12.points[:2]
                        ),
                        self.leg1j1.angle,
                        self.leg11.points[:2],
                    ),
                    self.lrot.angle,
                    self.axis1.points[:2],
                ),
                self.orotation.angle,
                orot_orig,
            )
            + opos_xy
        )

        self.n_leg21 = (
            rotate_about(
                rotate_about(
                    rotate_about(og.leg21, self.leg2j1.angle, self.leg21.points[:2]),
                    self.lrot.angle,
                    self.axis1.points[:2],
                ),
                self.orotation.angle,
                orot_orig,
            )
            + opos_xy
        )

        self.n_leg22 = (
            rotate_about(
                rotate_about(
                    rotate_about(
                        rotate_about(
                            og.leg22, self.leg2j2.angle, self.leg22.points[:2]
                        ),
                        self.leg2j1.angle,
                        self.leg21.points[:2],
                    ),
                    self.lrot.angle,
                    self.axis1.points[:2],
                ),
                self.orotation.angle,
                orot_orig,
            )
            + opos_xy
        )

        self.n_axis = (
            rotate_about(
                rotate_about(
                    rotate_about(og.axis, self.uax_rot.angle, self.axis.points[2:]),
                    self.ax_rot.angle,
                    self.axis1.points[2:],
                ),
                self.orotation.angle,
                orot_orig,
            )
            + opos_xy
        )

        self.n_axis1 = (
            rotate_about(
                rotate_about(og.axis1, self.ax_rot.angle, self.axis1.points[2:]),
                self.orotation.angle,
                orot_orig,
            )
            + opos_xy
        )

        # For the new head center.
        theta = (self.n_axis - Vector(self.axis.points[2:])).angle((5, 0))
        r = self.headsize[0] / 2
        nx = r * cos(theta)
        ny = r * sin(theta)
        self.n_hcenter = self.n_axis + Vector(nx, ny)

        self.arm1joint = (
            rotate_about(
                rotate_about(
                    rotate_about(
                        self.arm11.points[:2], self.uax_rot.angle, self.axis.points[2:]
                    ),
                    self.ax_rot.angle,
                    self.axis1.points[2:],
                ),
                self.orotation.angle,
                orot_orig,
            )
            + opos_xy
        )
        self.arm2joint = self.arm1joint

        self.leg1joint = (
            rotate_about(self.leg11.points[:2], self.orotation.angle, orot_orig)
            + opos_xy
        )
        self.leg2joint = self.leg1joint

        for obj_info in self.attached_objects:
            self._sync_object_with_part(*obj_info)

    def reset_all(self):
        for part in dir(self):
            p = getattr(self, part)
            if hasattr(p, "angle"):
                Animation(angle=0, duration=1 / 3).start(p)
        self.flipped = False
        anm = Animation(xy=(0, 0), duration=1 / 3)
        # Do something when reset is done
        anm.on_complete = self.on_reset_done
        anm.start(self.oposition)
        # self.oposition.xy = 0,0

    def on_reset_done(self, e):
        pass

    @property
    def bottom(self):
        return self._bottom

    @bottom.setter
    def bottom(self, value):
        self.hcenter = self.hcenter[0], 54 * max(self.headsize) / 10 + value
        self._bottom = value

    def collides_with_point(self, point):
        """This is meant to check if the Stickman has collided with any point, or in other words, if a point resides within the stickman's body.
        This does not work yet though."""
        JUST_COLLIDED = False

        def _checker(dt):
            arm11_l = [*self.n_arm11, *self.arm1joint]
            arm12_l = [*self.n_arm12, *self.n_arm11]
            arm21_l = [*self.n_arm21, *self.arm2joint]
            arm22_l = [*self.n_arm22, *self.n_arm21]
            leg11_l = [*self.n_leg11, *self.leg1joint]
            leg12_l = [*self.n_leg12, *self.n_leg11]
            leg21_l = [*self.n_leg21, *self.leg2joint]
            leg22_l = [*self.n_leg22, *self.n_leg21]
            axis_l = [*self.n_axis, *self.n_axis1]
            axis1_l = [*self.n_axis1, *self.leg1joint]
            thickness = self.axis.width
            lines = [
                arm11_l,
                arm12_l,
                arm21_l,
                arm22_l,
                leg11_l,
                leg12_l,
                leg21_l,
                leg22_l,
                axis_l,
                axis1_l,
            ]
            for line in lines:
                if linePointCollided(line, thickness, point):
                    self.on_collide_point(point)
                    return True
            if dist(point, self.n_hcenter) <= self.head.size[0] / 2:
                self.on_collide_point(point)
                return True

    def on_collide_point(self, point):
        """Do something here when stickman collides with a point"""

    def attach_object_to(self, stickman_part: str, obj, anchor_property: str):
        """Attach an external object to a stickman part. This can be useful when a stickman needs to hold something, pick something up, etc.
        For now, only attaching objects to arm22 and arm12 endpoints are implemented.
        """
		
        # Call this method once here so Stickman has the n_* properties.
        self._sync_vectors_with_body(0)

        if not hasattr(obj, "rotation"):
            raise Exception(
				"Attached object must have `rotation` property which must be an instance of class `Rotate`."
			)
        
		# Assume for now that the only attachable body part are `arm_12` and `arm_22`
        if not stickman_part in ('arm12', 'arm22'):
            raise Exception(
                "Can only attach objects to the extreme ends of both arms which are `arm12` and `arm22` for now."
            )
        
		# The property `anchor_property` must be, or accept a tuple.
        # anchor_prop = getattr(obj, anchor_property)
        ext_point = Vector(15, 0)
        if stickman_part == 'arm12':
            vec_ab = self.n_arm12 - self.n_arm11
            vec_ca = ext_point - self.n_arm12
            # theta_cb = vec_ab.angle(vec_ca)
        
        elif stickman_part == 'arm22':
            # ext_point = Vector(15, 15)
            vec_ab = self.n_arm22 - self.n_arm21
            vec_ca = self.n_arm22 - ext_point
        
        initial_angle = vec_ab.angle(vec_ca)
        
        self.attached_objects.append([stickman_part, obj, anchor_property, initial_angle])
        
        #return self.attached_objects
        
    def _sync_object_with_part(self, stickman_part, obj, anchor_property, initial_angle):
        prop = getattr(self, 'n_' + stickman_part)

        ext_point = Vector(15, 0) # Some random point
        if stickman_part == 'arm12':
            vec_ab = self.n_arm12 - self.n_arm11
            vec_ca = ext_point - self.n_arm12
            # theta_cb = vec_ab.angle(vec_ca)
        
        elif stickman_part == 'arm22':
            # ext_point = Vector(15, 15)
            vec_ab = self.n_arm22 - self.n_arm21
            vec_ca = self.n_arm22 - ext_point
        
        obj.flipped = self.flipped
        obj.scale.origin = self.scale.origin
        # if self.flipped:
        #     vec_ab = - vec_ab
        #     vec_ca.x *= -1

        obj.rotation.origin = prop
        new_angle = vec_ab.angle(vec_ca)
        obj.rotation.angle = new_angle
        setattr(
            obj, 
            anchor_property,
            prop
        )

            