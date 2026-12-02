"""Day / Week / Month opening price line and label manager."""

from math import nan, floor
from datetime import datetime
from indie import MainContext, color, line_style
from indie.drawings import LineSegment, LabelAbs, AbsolutePosition, callout_position

from .drawings import Palette, new_line, new_label, fmt_price


class OpenPriceManager:
    """Draws the dotted horizontal opening-price line for the Day, Week, or Month."""

    def __init__(self, palette: Palette) -> None:
        self.palette = palette
        self.dwm_prev = -1
        self.dwm_started = False
        self.dwm_px = nan
        self.dwm_ln = new_line()
        self.dwm_lb = new_label()

    def _period_id(self, t: float, mode: str) -> int:
        s = t
        if t > 100000000000.0:
            s = t / 1000.0  # timestamp in ms -> s
        days = floor(s / 86400.0)
        if mode == 'the Day':
            return days
        if mode == 'the Week':
            return floor((days + 3) / 7.0)  # Monday-based weeks, UTC
        d = datetime.utcfromtimestamp(s)
        return d.year * 12 + d.month

    def step(self, ctx: MainContext, mode: str, label_on: bool) -> None:
        t = ctx.time[0]
        o = ctx.open[0]
        cur = self._period_id(t, mode)

        tag = 'MO'
        if mode == 'the Day':
            tag = 'DO'
        if mode == 'the Week':
            tag = 'WO'

        if cur != self.dwm_prev:
            ctx.chart.erase(self.dwm_lb)
            self.dwm_px = o
            self.dwm_ln = LineSegment(
                AbsolutePosition(t, o),
                AbsolutePosition(t, o),
                color=self.palette.gray,
                line_style=line_style.DOTTED,
            )
            ctx.chart.draw(self.dwm_ln)
            self.dwm_started = True
            if label_on:
                self.dwm_lb = LabelAbs(
                    tag + '(' + fmt_price(ctx, o) + ')',
                    AbsolutePosition(t, o),
                    font_size=9,
                    text_color=self.palette.gray,
                    bg_color=color.TRANSPARENT,
                    callout_position=callout_position.TOP_LEFT,
                )
                ctx.chart.draw(self.dwm_lb)
        elif self.dwm_started:
            self.dwm_ln.point_b = AbsolutePosition(t, self.dwm_px)
            ctx.chart.draw(self.dwm_ln)
            if label_on:
                self.dwm_lb.position = AbsolutePosition(t, self.dwm_px)
                ctx.chart.draw(self.dwm_lb)

        self.dwm_prev = cur
