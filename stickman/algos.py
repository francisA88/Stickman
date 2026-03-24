from math import radians, sin

from kivy.vector import Vector

dist = lambda a,b: ((a[0]-b[0])**2 + (a[1]-b[1])**2)**.5

def lineCircleCollided(line,thickness, circle):
	#:line - [x1,y1, x2,y2]
	#:circle - [center(list, two items), radius]
	p1,p2 = line[:2], line[2:]
	c, r = circle
	dist_c_a = dist(p1, c)
	ang = (Vector(p2)-Vector(p1)).angle((Vector(c)-Vector(p1)))
	dist_c_line = abs(dist_c_a * sin(radians(ang)))

	return r >= dist_c_line-thickness/2

def linePointCollided(line, thickness, point):
	return lineCircleCollided(line, thickness, [point, .5])
	
if __name__ == '__main__':
	from kivy.base import runTouchApp
	from kivy.core.window import Window
	from kivy.graphics import *
	
	l = [50,50, 150,150]
	th = 4
	cp = [75,85]
	ep = [130,140]
	with Window.canvas:
		Line(points=l, width=th)
		Point(pointsize=1, points=cp)
		ell = Ellipse(pos=[ep[0]-10, ep[1]-10], size=[20,20])
	print(linePointCollided(l, th, cp))
	print(lineCircleCollided(l, th, [ell.pos,10]))
	runTouchApp()