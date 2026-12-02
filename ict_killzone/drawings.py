"""Shared colour palette, placeholder drawing factories, and zone drawing helper."""

from math import nan
from dataclasses import dataclass
from indie import MainContext, Color, color
from indie.drawings import Rectangle, LineSegment, LabelAbs, AbsolutePosition


@dataclass
class Palette:
    """All editable indicator colours in one place."""
    asia: Color
    ldn: Color
    nyam: Color
    nypm: Color
    gray: Color
    bull_ob: Color
    bear_ob: Color
    bull_bb: Color
    bear_bb: Color
    fvg_bull: Color
    fvg_bear: Color
    mss_bull: Color
    mss_bear: Color


def default_palette() -> Palette:
    return Palette(
        asia=color.hex('#e91e63'),
        ldn=color.hex('#00bcd4'),
        nyam=color.hex('#ff5d00'),
        nypm=color.hex('#2157f3'),
        gray=color.GRAY,
        bull_ob=color.hex('#2157f3'),
        bear_ob=color.hex('#ff5d00'),
        bull_bb=color.hex('#ff1100'),
        bear_bb=color.hex('#0cb51a'),
        fvg_bull=color.hex('#4caf50'),
        fvg_bear=color.RED,
        mss_bull=color.TEAL,
        mss_bear=color.RED,
    )


# ----------------------------------------------------------------------------
# Placeholder drawings (created once so dataclass fields are never None)
# ----------------------------------------------------------------------------

def new_rect() -> Rectangle:
    return Rectangle(
        AbsolutePosition(0.0, nan),
        AbsolutePosition(0.0, nan),
        line_color=color.TRANSPARENT,
    )


def new_line() -> LineSegment:
    return LineSegment(AbsolutePosition(0.0, nan), AbsolutePosition(0.0, nan))


def new_label() -> LabelAbs:
    return LabelAbs('', AbsolutePosition(0.0, nan), font_size=10, bg_color=color.TRANSPARENT)


# ----------------------------------------------------------------------------
# Shared rendering helpers
# ----------------------------------------------------------------------------

def fmt_price(ctx: MainContext, price: float) -> str:
    return str(round(price, ctx.info.price_precision))


def draw_zone(
    ctx: MainContext,
    box: Rectangle,
    lb: LabelAbs,
    t0: float,
    top: float,
    t1: float,
    btm: float,
    col: Color,
    txt_on: bool,
    txt: str,
) -> None:
    """Position and draw a borderless 20%-alpha zone box with optional centred label."""
    box.point_a = AbsolutePosition(t0, top)
    box.point_b = AbsolutePosition(t1, btm)
    box.bg_color = col(0.2)
    box.line_color = color.TRANSPARENT
    ctx.chart.draw(box)

    if txt_on:
        lb.text = txt
        lb.text_color = col
        lb.position = AbsolutePosition((t0 + t1) / 2.0, (top + btm) / 2.0)
        ctx.chart.draw(lb)
