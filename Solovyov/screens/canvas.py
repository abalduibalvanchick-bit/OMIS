from pathlib import Path
import tkinter as tk

from PIL import Image, ImageTk


ASSETS = Path(__file__).resolve().parents[1] / "assets"


BOUNDS = {
    "login": (147, 20, 698, 1217),
    "dashboard": (133, 13, 675, 1192),
    "stats": (141, 21, 691, 1216),
    "profile": (153, 23, 702, 1213),
}


BLUE = "#598bd7"


INK = "#303030"


BG = "#f5f5f5"


def _mockup(screen, page, paint):
    screen._canvas = tk.Canvas(screen, borderwidth=0, highlightthickness=0, bg=BG)
    screen._canvas.pack(fill="both", expand=True)
    screen._bounds = BOUNDS[page]
    screen._art = Image.open(ASSETS / f"{page}.png")
    screen._paint = paint
    screen._canvas.bind("<Configure>", lambda event: _render(screen, event.width, event.height))


def _render(screen, width=None, height=None):
    canvas = screen._canvas
    width = width or canvas.winfo_width()
    height = height or canvas.winfo_height()
    if width < 2 or height < 2:
        return
    if getattr(screen, "_dimensions", None) != (width, height):
        screen._dimensions = (width, height)
        image = screen._art.resize((width, height), Image.Resampling.LANCZOS)
        screen._photo = ImageTk.PhotoImage(image, master=canvas)
    canvas.delete("all")
    canvas.create_image(0, 0, image=screen._photo, anchor="nw")
    canvas.configure(cursor="")
    screen._paint(screen)


def _xy(screen, x, y):
    left, top, right, bottom = screen._bounds
    width, height = screen._dimensions
    return (x - left) * width / (right - left), (y - top) * height / (bottom - top)


def _font(screen, size, bold=False):
    scale = screen._dimensions[1] / screen._art.height
    return "Arial", -max(9, round(size * scale)), "bold" if bold else "normal"


def _text(screen, x, y, value, size=21, bold=False, color=INK, anchor="center"):
    screen._canvas.create_text(*_xy(screen, x, y), text=value,
                               font=_font(screen, size, bold), fill=color, anchor=anchor)


def _rectangle(screen, bounds, color, outline=""):
    left, top, right, bottom = bounds
    return screen._canvas.create_rectangle(*_xy(screen, left, top), *_xy(screen, right, bottom),
                                           fill=color, outline=outline)


def _button(screen, bounds, action):
    canvas = screen._canvas
    # A transparent canvas image makes the entire printed button clickable.
    left, top, right, bottom = bounds
    x1, y1 = _xy(screen, left, top)
    x2, y2 = _xy(screen, right, bottom)
    hit = tk.PhotoImage(width=max(1, round(x2 - x1)), height=max(1, round(y2 - y1)), master=canvas)
    item = canvas.create_image(x1, y1, image=hit, anchor="nw")
    screen._targets.append(hit)
    canvas.tag_bind(item, "<Enter>", lambda _event: canvas.configure(cursor="hand2"))
    canvas.tag_bind(item, "<Leave>", lambda _event: canvas.configure(cursor=""))
    canvas.tag_bind(item, "<ButtonRelease-1>", lambda _event: action())


def _tabs(screen, nav, bounds, *, stats_action=None):
    left, top, right, bottom = bounds
    size = (right - left) / 4
    for index, target in ((0, "dashboard"), (1, "stats"), (2, "training"), (3, "profile")):
        _button(screen, (left + index * size, top, left + (index + 1) * size, bottom),
                stats_action if target == "stats" and stats_action else lambda target=target: nav.navigateTo(target))


def _plot(screen, metrics, bounds, color, labels):
    x1, y1, x2, y2 = bounds
    if not metrics:
        _text(screen, (x1+x2)/2, (y1+y2)/2, "Нет измерений", 18, color="#516277")
        return
    stamp_min, stamp_max = metrics[0].timestamp, metrics[-1].timestamp
    span = max((stamp_max - stamp_min).total_seconds(), 1)
    bottom = min(m.value for m in metrics)
    top = max(m.value for m in metrics)
    if bottom == top:
        bottom, top = bottom - 1, top + 1
    for fraction in (0, .5, 1):
        y = y2 - fraction*(y2-y1)
        screen._canvas.create_line(*_xy(screen,x1,y), *_xy(screen,x2,y), fill="#d7dce5")
        if labels[0] is not None:
            _text(screen, x1+8, y, f"{bottom + fraction*(top-bottom):g}", 14, anchor="w")
    points = []
    left = x1 + 55 if labels[0] is not None else x1
    for metric in metrics:
        x = left + (x2-left) * (metric.timestamp-stamp_min).total_seconds()/span
        y = y2 - (y2-y1)*(metric.value-bottom)/(top-bottom)
        points.extend(_xy(screen,x,y))
    if len(points) > 2:
        screen._canvas.create_line(*points, fill=color, width=2)
    else:
        x,y=points
        screen._canvas.create_oval(x-3,y-3,x+3,y+3, fill=color, outline="")
    if labels[1]:
        _text(screen, left, y2+30, stamp_min.strftime(labels[1]), 14, anchor="w")
        _text(screen, x2, y2+30, stamp_max.strftime(labels[1]), 14, anchor="e")
