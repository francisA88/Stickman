# Stickman — Comprehensive Documentation & API Reference

> A Python/Kivy library for rendering, animating, and interacting with a 2D articulated stickman figure. Animations are authored in a declarative XML format and played back in real time via Kivy's animation engine.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Architecture](#2-architecture)
3. [Installation & Requirements](#3-installation--requirements)
4. [Quick Start](#4-quick-start)
5. [Core Concepts](#5-core-concepts)
   - 5.1 [Body Anatomy & Coordinate System](#51-body-anatomy--coordinate-system)
   - 5.2 [Rotation Hierarchy](#52-rotation-hierarchy)
   - 5.3 [Vector Tracking](#53-vector-tracking)
6. [API Reference — `stickman.stickman`](#6-api-reference--stickmanstickmany)
   - 6.1 [Module-level Utilities](#61-module-level-utilities)
   - 6.2 [`Circle`](#62-circle)
   - 6.3 [`NiceDict`](#63-nicedict)
   - 6.4 [`StickMan`](#64-stickman)
7. [API Reference — `stickman.algos`](#7-api-reference--stickmanalgos)
8. [API Reference — `stickman.helpers`](#8-api-reference--stickmanhelpers)
9. [API Reference — `stickman.parser`](#9-api-reference--stickmanparser)
   - 9.1 [`xmlanimparser2.Animloader`](#91-xmlanimparser2animloader) *(primary XML parser)*
   - 9.2 [`specialanimation`](#92-specialanimation)
   - 9.3 [`animationloader.Animloader`](#93-animationloaderanimloader) *(legacy text parser)*
   - 9.4 [`animToXML`](#94-animtoxml) *(migration utility)*
10. [XML Animation Format](#10-xml-animation-format)
    - 10.1 [Document Structure](#101-document-structure)
    - 10.2 [Control Tags](#102-control-tags)
    - 10.3 [Body-Part Tags](#103-body-part-tags)
    - 10.4 [Full Tag Reference](#104-full-tag-reference)
11. [Animation Examples](#11-animation-examples)
12. [Object Attachment System](#12-object-attachment-system)
13. [Collision Detection](#13-collision-detection)
14. [Extending the Library](#14-extending-the-library)
15. [Known Limitations & Notes](#15-known-limitations--notes)
16. [File & Directory Layout](#16-file--directory-layout)

---

## 1. Project Overview

**Stickman** is a Kivy-based 2D animation library that models a fully articulated stickman figure as a tree of connected line segments. Each joint is a `Rotate` instruction inside a Kivy canvas `PushMatrix`/`PopMatrix` block, which means every limb respects the full parent-joint hierarchy automatically via OpenGL matrix stacking.

Key features:

- **Procedural drawing** — the figure is drawn entirely with Kivy canvas primitives (no image sprites).
- **Declarative XML animations** — animations are text files; no Python code is needed to create new moves.
- **Real-time vector tracking** — actual world-space positions of every limb endpoint are recomputed at 30 Hz, enabling collision detection and object attachment.
- **Object attachment** — external Kivy/canvas objects can be "held" by either arm and will follow the arm's motion and rotation automatically.
- **Flip support** — the figure can face left or right; attached objects mirror correctly.

---

## 2. Architecture

```
Stickman/
├── stickman/                    # Core library package
│   ├── __init__.py
│   ├── stickman.py              # StickMan widget + drawing + vector tracking
│   ├── algos.py                 # Collision geometry utilities
│   ├── helpers.py               # Generic list helper
│   └── parser/                  # Animation parsing subsystem
│       ├── __init__.py
│       ├── xmlanimparser2.py    # PRIMARY XML animation parser (Animloader)
│       ├── animationloader.py   # Legacy plain-text animation parser
│       ├── specialanimation.py  # MyAnimation, SequentialAnim, ParallelAnim
│       └── animToXML.py         # Converts legacy .anim files → XML
├── animations/                  # Bundled XML animation files
│   ├── walk_by_claude.xml
│   ├── stance1.xml
│   ├── straight_punch.xml
│   ├── advance.xml
│   └── … (15 more)
└── test_holding_ability.py      # Integration demo / test script
```

**Dependency graph:**

```
test_holding_ability.py
    └── stickman.stickman.StickMan
    └── stickman.parser.xmlanimparser2.Animloader
            └── stickman.parser.specialanimation  (MyAnimation, SequentialAnim, ParallelAnim)
            └── kivy.animation.Animation
    └── stickman.algos  (dist, linePointCollided)
```

---

## 3. Installation & Requirements

| Requirement | Version |
|---|---|
| Python | 3.7+ (tested on 3.10 & 3.11) |
| Kivy | Any recent stable release (2.x recommended) |

Install Kivy:

```bash
pip install kivy
```

No additional packages are required. Clone or unzip the project, then import from within the `Stickman/` root directory.

---

## 4. Quick Start

```python
from kivy.base import runTouchApp
from kivy.clock import Clock
from kivy.core.window import Window

from stickman.stickman import StickMan
from stickman.parser.xmlanimparser2 import Animloader

# 1. Create a stickman centred at (200, 400) with a 40×40 head
sm = StickMan([200, 400], color=[0.2, 0.4, 0.9], headsize=[40, 40])

# 2. Create an animation loader bound to this stickman
loader = Animloader(sm)

# 3. Schedule an animation to start 4 seconds after launch
Clock.schedule_once(lambda dt: loader.run_file('animations/walk_by_claude.xml'), 4)

# 4. Run the Kivy app
runTouchApp(sm)
```

---

## 5. Core Concepts

### 5.1 Body Anatomy & Coordinate System

The stickman is drawn relative to `headcenter` — the pixel position of the centre of the head. All other body parts are placed proportionally using `headsize` (a `[w, h]` list; only the maximum dimension is used, so the head is always circular).

| Part | Description |
|---|---|
| `head` | Circle at `hcenter` |
| `axis` | Neck/upper-spine line segment (from head bottom downward ~1.05 head-heights) |
| `axis1` | Lower spine segment (continues ~2.1 head-heights below `axis`) |
| `arm11` / `arm12` | Left upper arm / lower arm |
| `arm21` / `arm22` | Right upper arm / lower arm |
| `leg11` / `leg12` | Left upper leg / lower leg |
| `leg21` / `leg22` | Right upper leg / lower leg |

**Setting the ground position:**

```python
# Place the stickman so its feet are at y=100
sm.bottom = 100
# Equivalent explicit form:
sm.hcenter = (x, 54 * max(sm.headsize) / 10 + 100)
```

### 5.2 Rotation Hierarchy

Canvas matrix operations are nested so that rotating a parent joint automatically carries all children. The hierarchy is:

```
orotation  (whole-body rotation, e.g. falling over)
  └── scale  (whole-body flip: scale.x = -1 when facing left)
        └── oposition  (whole-body translation: x, y)
              ├── ax_rot  (upper-body tilt — affects arms, head, upper spine)
              │     └── uax_rot  (upper-spine fine rotation)
              │           ├── arm1j1  (left shoulder)
              │           │     └── arm1j2  (left elbow)
              │           └── arm2j1  (right shoulder)
              │                 └── arm2j2  (right elbow)
              └── lrot  (lower-body tilt — affects both legs)
                    ├── leg1j1  (left hip)
                    │     └── leg1j2  (left knee)
                    │           └── leg1j2an  (left ankle)
                    └── leg2j1  (right hip)
                          └── leg2j2  (right knee)
```

Every `Rotate` object exposes an `angle` property (degrees) and an `origin` property (pivot point in canvas coordinates).

### 5.3 Vector Tracking

Because Kivy's OpenGL matrix stack does not expose transformed coordinates back to Python, `StickMan` manually recomputes the world-space endpoint of every limb segment at 30 Hz using `rotate_about()`. The results are stored as `n_*` attributes (prefixed `n_` for "new"):

| Attribute | World-space position of… |
|---|---|
| `n_arm11` | Left upper-arm tip (elbow) |
| `n_arm12` | Left lower-arm tip (wrist/hand) |
| `n_arm21` | Right upper-arm tip (elbow) |
| `n_arm22` | Right lower-arm tip (wrist/hand) |
| `n_leg11` | Left upper-leg tip (knee) |
| `n_leg12` | Left lower-leg tip (ankle/foot) |
| `n_leg21` | Right upper-leg tip (knee) |
| `n_leg22` | Right lower-leg tip (ankle/foot) |
| `n_axis`  | Upper-spine tip (shoulder girdle) |
| `n_axis1` | Lower-spine tip (pelvis) |
| `n_hcenter` | Head centre |

These are `Vector` instances updated by `_sync_vectors_with_body()` every frame.

---

## 6. API Reference — `stickman.stickman`

### 6.1 Module-level Utilities

#### `rotate_about(point, ang, about=[0, 0]) → Vector`

Rotates a 2-D point about another point by an angle in degrees.

| Parameter | Type | Description |
|---|---|---|
| `point` | array-like `[x, y]` | The point to rotate |
| `ang` | `float` | Rotation angle in degrees |
| `about` | array-like `[x, y]` | Pivot point (default origin) |

**Returns:** `Vector` — the rotated point.

```python
from stickman.stickman import rotate_about
new_pos = rotate_about([100, 0], 90, about=[0, 0])
# → Vector(0, 100)
```

---

#### `group(iterable, l=2) → list`

Splits a flat list into sub-lists of length `l`.

```python
group([1, 2, 3, 4], 2)  # → [[1, 2], [3, 4]]
```

Used internally to pair `(x, y)` coordinate values from Kivy `Line.points` lists.

---

### 6.2 `Circle`

A thin subclass of `kivy.graphics.Ellipse` that adds `center` and `bottom` convenience properties.

| Property | Type | Description |
|---|---|---|
| `center` | `(float, float)` | Get/set the centre of the ellipse (read: computed from `pos`+`size`; write: updates `pos`) |
| `bottom` | `(float, float)` | Read-only. Returns the point at the bottom-centre of the ellipse |

---

### 6.3 `NiceDict`

A `dict` subclass that exposes its keys as attributes via `__getattr__`/`__setattr__`, used for `StickMan.orig_vectors`.

```python
d = NiceDict({"arm11": Vector(10, 20)})
d.arm11   # same as d["arm11"]
d.arm11 = Vector(5, 5)  # same as d["arm11"] = Vector(5, 5)
```

---

### 6.4 `StickMan`

```python
class StickMan(kivy.uix.widget.Widget)
```

The main stickman widget. Inherits from Kivy `Widget`, so it can be added to any Kivy layout or used as a root widget.

#### Constructor

```python
StickMan(
    headcenter,               # [x, y] — pixel position of the head centre
    color=[0.9, 0.4, 0.4],   # RGB or RGBA list — body colour
    headsize=[50, 50],        # [w, h] — head diameter (only max is used; head is always circular)
    eyecolor=[255, 50, 50],   # Reserved; not yet rendered
    **kws                     # Passed through to kivy.uix.widget.Widget
)
```

**Example:**

```python
sm = StickMan([300, 500], color=[0.1, 0.6, 0.9], headsize=[60, 60])
```

---

#### Properties

| Property | Type | R/W | Description |
|---|---|---|---|
| `hcenter` | `(float, float)` | R/W | Head centre position. **Setting this redraws the whole figure.** |
| `bottom` | `float` | R/W | Y-coordinate of the stickman's feet. Setting this automatically repositions `hcenter`. |
| `hs` | `list` | R/W | Alias for `headsize`. |
| `flipped` | `bool` | R/W | `True` = facing left (scale.x = −1). `False` = facing right (default). |

---

#### Canvas / Joint Attributes

All of the following are `kivy.graphics.Rotate` instances (unless noted). Each exposes:
- `.angle` — rotation angle in degrees
- `.origin` — pivot point `[x, y]` in canvas coordinates

| Attribute | Description |
|---|---|
| `orotation` | Whole-body rotation (e.g., for knockdown/flip effects) |
| `oposition` | `Translate` — whole-body translation (`oposition.x`, `oposition.y`) |
| `scale` | `Scale` — used for horizontal flip (`scale.x = ±1`) |
| `ax_rot` | Upper-body tilt (shoulders, arms, head) |
| `uax_rot` | Fine upper-spine rotation |
| `lrot` | Lower-body tilt (both legs together) |
| `arm1j1` | Left shoulder joint |
| `arm1j2` | Left elbow joint |
| `arm2j1` | Right shoulder joint |
| `arm2j2` | Right elbow joint |
| `leg1j1` | Left hip joint |
| `leg1j2` | Left knee joint |
| `leg1j2an` | Left ankle joint |
| `leg2j1` | Right hip joint |
| `leg2j2` | Right knee joint |

**Canvas Line / Circle objects (geometry, read-only):**

| Attribute | Description |
|---|---|
| `head` | `Circle` — the head |
| `axis` | `Line` — upper spine |
| `axis1` | `Line` — lower spine / torso |
| `arm11` | `Line` — left upper arm |
| `arm12` | `Line` — left lower arm |
| `arm21` | `Line` — right upper arm |
| `arm22` | `Line` — right lower arm |
| `leg11` | `Line` — left upper leg |
| `leg12` | `Line` — left lower leg |
| `leg21` | `Line` — right upper leg |
| `leg22` | `Line` — right lower leg |

---

#### Methods

##### `draw() → None`

Redraws the entire stickman from scratch on the canvas, re-establishing the full `PushMatrix`/`PopMatrix` hierarchy and all joint objects. Also (re)schedules `_sync_vectors_with_body` at 30 Hz.

> **Note:** Called automatically when `hcenter` is set. You should not normally need to call this manually.

---

##### `reset_all() → None`

Animates all joints back to their zero-angle default pose over ~0.33 seconds. Also resets `flipped` to `False` and animates `oposition` back to `(0, 0)`.

Override `on_reset_done()` to react when the reset is complete:

```python
def on_reset_done(self, animation_instance):
    print("Reset finished!")

sm.on_reset_done = on_reset_done
```

---

##### `_sync_vectors_with_body(dt) → None`

**Called automatically at 30 Hz by Kivy's Clock.** Recomputes the world-space positions of all limb endpoints by cascading `rotate_about()` through the joint hierarchy. Updates all `n_*` vector attributes and calls `_sync_object_with_part()` for every attached object.

> You should not need to call this manually; it runs continuously while the widget is alive.

---

##### `collides_with_point(point) → callable`

Schedules a one-shot collision check for the next frame. Returns a scheduler function; does not return the collision result directly.

| Parameter | Type | Description |
|---|---|---|
| `point` | `[x, y]` | The point to test against the stickman's body |

Internally tests the point against all 10 limb line segments (using `linePointCollided` with `Line.width` as thickness) and against the head circle. If any test passes, `on_collide_point(point)` is called.

> **Status:** Partial implementation — works for point-in-body tests but is not yet integrated into a continuous per-frame collision loop.

---

##### `on_collide_point(point) → None`

Callback invoked when `collides_with_point` detects a hit. Override this method to react:

```python
def my_on_collide(point):
    print(f"Hit at {point}!")

sm.on_collide_point = my_on_collide
```

---

##### `attach_object_to(stickman_part, obj, anchor_property) → None`

Attaches an external canvas object so that it follows a stickman arm end, mimicking the stickman "holding" it.

| Parameter | Type | Description |
|---|---|---|
| `stickman_part` | `str` | Must be `'arm12'` (left wrist) or `'arm22'` (right wrist) |
| `obj` | object | The external object to attach. **Must have a `rotation` attribute that is a `kivy.graphics.Rotate` instance.** |
| `anchor_property` | `str` | The property name on `obj` that accepts a `(x, y)` tuple for positioning (e.g., `'center'`, `'midleft'`) |

**Requirements on `obj`:**
- Must have `obj.rotation` — a `kivy.graphics.Rotate` instance (used to set angle and origin).
- Must have `obj.flipped` — a property that accepts a `bool` (mirrors the stickman's flip state).
- Must have `obj.scale` — a `Scale` instance whose `origin` can be synchronised.
- Must have the property named by `anchor_property` with a tuple setter.

**Example — attaching a rectangle to the right wrist:**

```python
class RectObject:
    def __init__(self, bottomleft, size, widget):
        with widget.canvas:
            PushMatrix()
            self.scale = Scale(1, 1, 1)
            PushMatrix()
            self.rotation = Rotate(0, 0, 1)
            self.rect = Rectangle(pos=bottomleft, size=size)
            PopMatrix()
            PopMatrix()

    @property
    def midleft(self): return self._midleft

    @midleft.setter
    def midleft(self, value):
        x, y = value
        self.rect.pos = x, y - self.rect.size[1] / 2
        self._midleft = value

    @property
    def flipped(self): return self.scale.x == -1

    @flipped.setter
    def flipped(self, val): self.scale.x = (-1) ** int(val)

rect = RectObject((200, 100), (100, 50), Window)
sm.attach_object_to('arm22', rect, 'midleft')
```

---

##### `_sync_object_with_part(stickman_part, obj, anchor_property, initial_angle) → None`

Internal method called every frame for each attached object. Computes the current angle of the forearm vector and sets `obj.rotation.angle` and `obj.<anchor_property>` accordingly. Not intended for direct use.

---

## 7. API Reference — `stickman.algos`

```python
from stickman.algos import dist, lineCircleCollided, linePointCollided
```

#### `dist(a, b) → float`

Euclidean distance between two 2-D points.

```python
dist([0, 0], [3, 4])  # → 5.0
```

---

#### `lineCircleCollided(line, thickness, circle) → bool`

Tests whether a line segment (with thickness) overlaps a circle.

| Parameter | Type | Description |
|---|---|---|
| `line` | `[x1, y1, x2, y2]` | Line segment endpoints |
| `thickness` | `float` | Visual width of the line |
| `circle` | `[[cx, cy], radius]` | Circle centre and radius |

**Returns:** `True` if the circle overlaps the thick line.

**Algorithm:** Projects the circle centre onto the line, computes perpendicular distance, then checks `radius >= distance - thickness/2`.

---

#### `linePointCollided(line, thickness, point) → bool`

Tests whether a point lies within the bounds of a thick line segment.

| Parameter | Type | Description |
|---|---|---|
| `line` | `[x1, y1, x2, y2]` | Line segment endpoints |
| `thickness` | `float` | Visual width of the line |
| `point` | `[x, y]` | Point to test |

**Returns:** `True` if the point is within the line's bounding "capsule".

Implementation: delegates to `lineCircleCollided` with radius 0.5 (a near-zero circle).

---

## 8. API Reference — `stickman.helpers`

```python
from stickman.helpers import List
```

#### `class List(list)`

A `list` subclass with a convenience functional iteration method.

##### `forEach(function) → None`

Calls `function(item)` for every item in the list, passing the item directly (not an index).

```python
from stickman.helpers import List
li = List([4, 5, 6])
li.forEach(lambda x: print(x * 2))
# 8  10  12
```

---

## 9. API Reference — `stickman.parser`

### 9.1 `xmlanimparser2.Animloader`

**This is the primary, recommended animation loader.** It parses the XML animation format described in [Section 10](#10-xml-animation-format) and drives a `StickMan` instance using Kivy animations.

```python
from stickman.parser.xmlanimparser2 import Animloader
```

#### Constructor

```python
Animloader(sm)
```

| Parameter | Type | Description |
|---|---|---|
| `sm` | `StickMan` | The stickman instance to animate |

---

#### Instance Attributes

| Attribute | Type | Default | Description |
|---|---|---|---|
| `sm` | `StickMan` | — | Bound stickman |
| `speed` | `float` | `1` | Current animation speed multiplier. Duration = `1 / speed` seconds per step. |
| `speeds` | `list[float]` | `[1]` | History of speed values (used to restore previous speed with `speed="prev"`) |
| `is_sync` | `bool` | `False` | Whether currently inside a `<Sync>` block |
| `attr_setter_type` | `str` | `"as-is"` | `"as-is"` — set joint to exact value; `"increment"` — add value to current joint angle |

---

#### Methods

##### `run(string) → None`

Parses and immediately begins playing an XML animation from a string.

```python
xml_string = """
<Stickman>
    <speed speed="4"/>
    <arm1j1 angle="45"/>
</Stickman>
"""
loader.run(xml_string)
```

---

##### `run_file(filename) → None`

Reads an XML file from disk and runs it.

```python
loader.run_file('animations/walk_by_claude.xml')
```

---

##### `oncomplete(*args) → None`

Called automatically when the entire animation sequence finishes. Override to chain animations:

```python
def after_walk(*args):
    loader.run_file('animations/stance1.xml')

loader.oncomplete = after_walk
loader.run_file('animations/walk_by_claude.xml')
```

---

##### `walk_children(elem, n) → None`

Internal recursive method that processes each XML child element in sequence, dispatching to the appropriate handler. Do not call this directly.

---

##### `_handle_speed(elem, n) → None`

Internal. Handles `<speed>` tags.

---

##### `_handle_sync(elem, n) → None`

Internal. Handles `<Sync>` tags at the root level (runs all child animations in parallel).

---

##### `_handle_loop(elem, n) → None`

Internal. Handles `<Loop>` tags by duplicating child instructions `n` times and queueing them as a `SequentialAnim`.

---

### 9.2 `specialanimation`

Low-level animation primitives used internally by `xmlanimparser2.Animloader`. Importable for advanced use.

```python
from stickman.parser.specialanimation import MyAnimation, SequentialAnim, ParallelAnim
```

---

#### `class MyAnimation(kivy.animation.Animation)`

An `Animation` subclass that bundles the **target object** (`prop`) with the animation itself, so it can be started, paused, and resumed without needing to re-specify the target.

| Method | Description |
|---|---|
| `start()` | Starts the animation on `self.prop` |
| `pause()` | Stops the animation and marks `is_paused = True` |
| `resume()` | Restarts the animation with the same parameters if paused |
| `__gt__(other)` | Operator `>` — chains: `anim1 > anim2` makes `anim2` start when `anim1` completes |

```python
a1 = MyAnimation(joint, angle=45, duration=0.5)
a2 = MyAnimation(joint, angle=0,  duration=0.5)
a1 > a2   # a2 starts automatically when a1 finishes
a1.start()
```

---

#### `class SequentialAnim`

Runs a list of animations one after another. Supports both `MyAnimation` and nested `ParallelAnim` objects.

| Method | Signature | Description |
|---|---|---|
| `queue` | `queue(anim)` | Appends an animation to the sequence |
| `start` | `start()` | Starts the first animation; chains complete callbacks through the sequence |
| `oncomplete` | `oncomplete(*args)` | Called when the final animation finishes. Override to react. |

```python
seq = SequentialAnim()
seq.queue(MyAnimation(joint1, angle=30, duration=0.3))
seq.queue(MyAnimation(joint2, angle=-30, duration=0.3))
seq.oncomplete = lambda *a: print("Done!")
seq.start()
```

---

#### `class ParallelAnim`

Runs a list of animations simultaneously. Calls `oncomplete` when the **longest** animation finishes.

| Method | Signature | Description |
|---|---|---|
| `queue` | `queue(anim)` | Appends an animation |
| `start` | `start()` | Starts all queued animations at once |
| `oncomplete` | `oncomplete(*args)` | Called when the longest animation finishes |

```python
par = ParallelAnim()
par.queue(MyAnimation(arm_joint, angle=45, duration=0.4))
par.queue(MyAnimation(leg_joint, angle=-20, duration=0.3))
par.oncomplete = lambda *a: print("Parallel done!")
par.start()
```

---

### 9.3 `animationloader.Animloader`

A **legacy plain-text** animation parser. The format predates the XML format. Included for historical compatibility but **not recommended for new work**.

```python
from stickman.parser.animationloader import Animloader
```

#### Text Format Overview

Each non-blank, non-comment line is either a **keyword line** (contains `:`) or a **movement line**.

Movement line syntax:
```
part.attribute  value
```

Example:
```
arm1j1.angle  45
leg2j2.angle  -30

sync:
arm1j1.angle  20
arm2j1.angle  -20
endsync:

speed: 3
loop: 4
arm1j1.angle  10
endloop:
```

#### Key differences from XML parser

| Feature | XML Parser | Legacy Text Parser |
|---|---|---|
| Format | XML `.xml` | Plain text `.anim` |
| Default setter type | `"as-is"` | `"increment"` |
| Supported | Yes (active) | Legacy only |

---

### 9.4 `animToXML`

A one-shot migration utility to convert old `.anim` text files to XML.

```python
from stickman.parser.animToXML import convert, convertFile
```

#### `convert(string, out=None) → str`

Converts an `.anim` format string to an XML string.

| Parameter | Type | Description |
|---|---|---|
| `string` | `str` | The `.anim` file contents |
| `out` | `str \| None` | If provided, writes the XML to this file path. Prompts before overwriting. |

**Returns:** The XML string.

---

#### `convertFile(source, out=None) → str`

Reads a `.anim` file from `source` and converts it.

```python
convertFile('animations/mymove.anim', 'animations/mymove.xml')
```

---

## 10. XML Animation Format

### 10.1 Document Structure

Every animation file must begin with a `<Stickman>` (or `<StickMan>`) root element. The tag name is case-insensitive.

```xml
<Stickman>
    <!-- Animation instructions go here -->
</Stickman>
```

Instructions are executed **sequentially** top-to-bottom, one at a time, unless grouped in a `<Sync>` block.

---

### 10.2 Control Tags

#### `<speed speed="N"/>`

Sets the animation speed for all subsequent instructions. The duration of each step is `1 / N` seconds. Higher N = faster animation.

| Attribute | Type | Description |
|---|---|---|
| `speed` | `float` or `"prev"` | New speed. `"prev"` restores the previous speed. |

```xml
<speed speed="4"/>          <!-- Fast -->
<speed speed="0.5"/>        <!-- Slow (2 seconds per step) -->
<speed speed="prev"/>       <!-- Restore previous speed -->
```

**Default speed:** `1` (one step per second).

---

#### `<Sync>…</Sync>`

Runs all immediate child instructions **in parallel** (simultaneously). The next instruction after `</Sync>` does not start until the longest child animation finishes.

```xml
<Sync>
    <arm1j1 angle="45"/>
    <leg2j1 angle="-20"/>
    <oposition y="5"/>
</Sync>
```

---

#### `<Loop n="N">…</Loop>`

Repeats the contained instructions `N` times sequentially. Supports nested `<Sync>` and `<speed>` tags.

| Attribute | Type | Description |
|---|---|---|
| `n` | `int` | Number of repetitions |

```xml
<Loop n="4">
    <arm1j1 angle="30"/>
    <arm1j1 angle="-30"/>
</Loop>
```

---

#### `<flip/>`

Horizontally flips the stickman (toggles `sm.flipped`). Each `<flip/>` toggles the current state.

```xml
<flip/>
```

---

### 10.3 Body-Part Tags

A movement instruction targets a specific joint. The tag name is the **joint attribute name** on `StickMan` (case-insensitive), and the single XML attribute specifies **what to set and to what value**.

```xml
<joint_name attribute_name="value"/>
```

**Example:**

```xml
<arm1j1 angle="45"/>
```

This sets `sm.arm1j1.angle = 45` (the left shoulder rotates 45°).

For `oposition` (translation), only one attribute per tag is read:

```xml
<oposition y="10"/>   <!-- Move body up by 10 px -->
<oposition x="5"/>    <!-- Move body right by 5 px -->
```

---

### 10.4 Full Tag Reference

| Tag Name | Target Attribute | Typical Attribute | Description |
|---|---|---|---|
| `arm1j1` | `sm.arm1j1` | `angle` | Left shoulder rotation (degrees) |
| `arm1j2` | `sm.arm1j2` | `angle` | Left elbow rotation (degrees) |
| `arm2j1` | `sm.arm2j1` | `angle` | Right shoulder rotation (degrees) |
| `arm2j2` | `sm.arm2j2` | `angle` | Right elbow rotation (degrees) |
| `leg1j1` | `sm.leg1j1` | `angle` | Left hip rotation (degrees) |
| `leg1j2` | `sm.leg1j2` | `angle` | Left knee rotation (degrees) |
| `leg1j2an` | `sm.leg1j2an` | `angle` | Left ankle rotation (degrees) |
| `leg2j1` | `sm.leg2j1` | `angle` | Right hip rotation (degrees) |
| `leg2j2` | `sm.leg2j2` | `angle` | Right knee rotation (degrees) |
| `ax_rot` | `sm.ax_rot` | `angle` | Upper-body tilt (degrees) |
| `uax_rot` | `sm.uax_rot` | `angle` | Fine upper-spine rotation (degrees) |
| `lrot` | `sm.lrot` | `angle` | Lower-body tilt — both legs together (degrees) |
| `orotation` | `sm.orotation` | `angle` | Whole-body rotation (degrees) |
| `oposition` | `sm.oposition` | `x` or `y` | Whole-body translation (pixels) |
| `speed` | *(control)* | `speed` | Set animation speed |
| `flip` | *(control)* | *(none)* | Flip stickman horizontally |
| `Sync` | *(control)* | *(none)* | Run children in parallel |
| `Loop` | *(control)* | `n` | Repeat children N times |

> **Angle convention:** Positive angles rotate counter-clockwise (standard Kivy/OpenGL convention). The effect on the body depends on the joint's orientation and position in the hierarchy.

---

## 11. Animation Examples

### Simple Single Punch

```xml
<Stickman>
    <speed speed="5"/>
    <!-- Wind up -->
    <Sync>
        <ax_rot angle="7"/>
        <arm1j1 angle="20"/>
        <arm1j2 angle="-140"/>
        <arm2j1 angle="-20"/>
        <arm2j2 angle="-30"/>
    </Sync>
    <!-- Follow through -->
    <Sync>
        <arm1j2 angle="-20"/>
        <arm1j1 angle="-38"/>
    </Sync>
</Stickman>
```

### Walking Loop (excerpt)

```xml
<Stickman>
    <speed speed="4"/>
    <!-- Set initial stance -->
    <Sync>
        <leg1j1 angle="35"/>
        <leg2j1 angle="-25"/>
        <arm1j1 angle="-20"/>
        <arm2j1 angle="25"/>
    </Sync>
    <!-- Repeat walking cycle 10 times -->
    <Loop n="10">
        <speed speed="3.5"/>
        <Sync>
            <oposition y="3"/>
            <leg1j1 angle="40"/>
            <leg2j1 angle="-35"/>
            <arm1j1 angle="-30"/>
            <arm2j1 angle="35"/>
        </Sync>
        <!-- … more steps … -->
    </Loop>
</Stickman>
```

### Triggering an Animation from Python

```python
loader = Animloader(sm)

# Chain two animations
def play_stance(*args):
    loader.run_file('animations/stance1.xml')

loader.oncomplete = play_stance
loader.run_file('animations/walk_by_claude.xml')
```

---

## 12. Object Attachment System

The attachment system lets you make the stickman "hold" an object. Every frame, the object's position and rotation are updated to match the forearm it is attached to.

### Requirements on the Attached Object

```python
class HoldableObject:
    rotation: kivy.graphics.Rotate    # Must exist; will have .angle and .origin set
    scale:    kivy.graphics.Scale     # Must exist; scale.x will be set to ±1
    flipped:  bool (property)         # Will be set to match sm.flipped
    <anchor>: tuple (property)        # The property named by anchor_property;
                                      # will receive (x, y) world coordinates each frame
```

### Attaching and Detaching

```python
# Attach
sm.attach_object_to('arm22', my_object, 'midleft')

# Detach — remove from the list manually
sm.attached_objects.clear()          # remove all
sm.attached_objects.remove(entry)    # remove specific (entry is the 4-element list)
```

### Current Limitations

- Only `'arm12'` (left wrist) and `'arm22'` (right wrist) are supported as attachment points.
- The object's rotation angle tracks the forearm's angle relative to a fixed reference vector `Vector(15, 0)`. Objects with complex geometry may need their own pivot offset.
- Flipping behaviour on attached objects requires the object to implement `flipped` and `scale` correctly (see `RectObject` in `test_holding_ability.py` for a reference implementation).

---

## 13. Collision Detection

### Point Collision

```python
sm.collides_with_point([mouse_x, mouse_y])
```

This schedules a one-frame deferred check. If the point falls within any limb segment (using each segment's `Line.width` as capsule radius) or inside the head circle, `sm.on_collide_point([mouse_x, mouse_y])` is called.

Override the callback:

```python
sm.on_collide_point = lambda point: print(f"Stickman was hit at {point}!")
```

### Using `algos` Directly

```python
from stickman.algos import linePointCollided, lineCircleCollided, dist

# Check if a point hits a body segment
hit = linePointCollided(
    [sm.n_arm11.x, sm.n_arm11.y, sm.arm1joint.x, sm.arm1joint.y],
    sm.arm11.width,
    [touch.x, touch.y]
)

# Check if a circle (e.g. projectile) hits a segment
hit = lineCircleCollided(
    [x1, y1, x2, y2],
    line_thickness,
    [[cx, cy], radius]
)
```

---

## 14. Extending the Library

### Creating a Custom Animation Callback

```python
from stickman.parser.xmlanimparser2 import Animloader

class MyAnimloader(Animloader):
    def oncomplete(self, *args):
        print("Animation finished!")
        # Automatically play the next move
        self.run_file('animations/stance1.xml')

loader = MyAnimloader(sm)
loader.run_file('animations/walk_by_claude.xml')
```

### Building Sequential/Parallel Animations Programmatically

```python
from stickman.parser.specialanimation import MyAnimation, SequentialAnim, ParallelAnim

seq = SequentialAnim()

# Step 1: kick forward
par1 = ParallelAnim()
par1.queue(MyAnimation(sm.leg1j1, angle=45, duration=0.2))
par1.queue(MyAnimation(sm.ax_rot, angle=-10, duration=0.2))
seq.queue(par1)

# Step 2: return to stance
par2 = ParallelAnim()
par2.queue(MyAnimation(sm.leg1j1, angle=0, duration=0.3))
par2.queue(MyAnimation(sm.ax_rot, angle=0, duration=0.3))
seq.queue(par2)

seq.oncomplete = lambda *a: print("Kick sequence done")
seq.start()
```

### Subclassing StickMan

```python
from stickman.stickman import StickMan

class FighterStickMan(StickMan):
    def on_collide_point(self, point):
        self.health -= 10
        print(f"Ouch! Health: {self.health}")
    
    def on_reset_done(self, anim):
        print("Fighter reset to neutral stance")
```

---

## 15. Known Limitations & Notes

| Area | Issue |
|---|---|
| **Collision** | `collides_with_point` is not integrated into a continuous loop — it runs once per call. Line-endpoint segments (head-joint, axis-to-axis) are not included in the collision lines. |
| **Ankle joint** | `leg1j2an` (left ankle) exists in the matrix stack but has no corresponding XML tag documentation and is not yet used in bundled animations. |
| **Attach points** | Only `arm12` and `arm22` (wrist endpoints) can be used as attachment anchors. Hip/knee/foot attachment is not yet implemented. |
| **Eye rendering** | `eyecolor` is accepted in the constructor but eyes are not yet drawn on the canvas. |
| **`leg1j2an` rotation origin** | The ankle rotation is set up in the matrix stack (`leg1j2an`) but does not propagate its world position via a `n_leg1j2an` attribute. |
| **`stickman (copy).py`** | An older/experimental copy of `stickman.py` is present in the package. It should not be imported and may be removed in a future cleanup. |
| **Kivy dependency** | This library cannot be used without a running Kivy application context. All canvas operations require `Window` to be initialised. |

---

## 16. File & Directory Layout

```
Stickman/
├── stickman/
│   ├── __init__.py                  # Empty package marker
│   ├── stickman.py                  # ← Main module: StickMan, Circle, NiceDict, rotate_about
│   ├── stickman (copy).py           # Older experimental copy — do not import
│   ├── algos.py                     # ← Geometry: dist, lineCircleCollided, linePointCollided
│   ├── helpers.py                   # ← List.forEach helper
│   ├── test.pyx                     # Cython stub (unused; 1 line)
│   └── parser/
│       ├── __init__.py              # Exports nothing
│       ├── xmlanimparser2.py        # ← PRIMARY parser: Animloader (XML)
│       ├── animationloader.py       # Legacy plain-text Animloader + Parser
│       ├── specialanimation.py      # ← MyAnimation, SequentialAnim, ParallelAnim
│       └── animToXML.py             # Migration: .anim → .xml converter
├── animations/                      # Bundled XML animation files
│   ├── walk_by_claude.xml           # Full walking cycle (authored by Claude)
│   ├── walk_by_gemini.xml           # Simpler walk (authored by Gemini)
│   ├── walk_step1.xml               # Single walk step
│   ├── advance.xml                  # Advancing movement
│   ├── stance1.xml                  # Combat stance
│   ├── straight_punch.xml           # Straight punch
│   ├── straight_double_punch.xml    # Double punch
│   ├── uppercut.xml                 # Uppercut
│   ├── rib_punch.xml                # Rib punch
│   ├── punch_from_above.xml         # Overhead punch
│   ├── reverse_high_kick.xml        # High kick (reverse)
│   ├── straight_knee_kick.xml       # Knee kick
│   ├── slash.xml                    # Slash attack
│   ├── backflip_1.xml               # Backflip
│   ├── run_full.xml                 # Full running cycle
│   ├── run_onestep.xml              # Single run step
│   ├── part_wall_crawl.xml          # Partial wall crawl move
│   └── doube_arm_block_or_ready_stance.xml  # Defensive stance
└── test_holding_ability.py          # Integration demo (object attachment + walk animation)
```

---

*Documentation generated from source code analysis of the Stickman project (as of 2025-12-10).*
