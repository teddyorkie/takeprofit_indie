"""Killzone session schedules, boxes, high/low/mean lines, and killzone open prices."""

from math import nan, isnan
from datetime import time
from dataclasses import dataclass
from indie import MainContext, Color, color, line_style
from indie.drawings import Rectangle, LineSegment, LabelAbs, AbsolutePosition, callout_position
from indie.schedule import ScheduleRule, Schedule

from .drawings import Palette, new_rect, new_line, new_label, fmt_price


@dataclass
class Kz:
    """State and active drawings for one killzone session."""
    name: str
    col: Color
    was_in: bool
    t0: float
    top: float
    btm: float
    o_px: float
    xt: bool
    xb: bool
    area: Rectangle
    ln_t: LineSegment
    ln_b: LineSegment
    ln_m: LineSegment
    ln_o: LineSegment
    lb: LabelAbs
    lb_o: LabelAbs


def make_kz(name: str, col: Color) -> Kz:
    return Kz(
        name, col, False, nan, nan, nan, nan, False, False,
        new_rect(), new_line(), new_line(), new_line(), new_line(), new_label(), new_label(),
    )


class KillzoneManager:
    """Manages the 4 ICT Killzones (Asian, London, NY AM, NY PM)."""

    def __init__(self, palette: Palette) -> None:
        self.palette = palette
        placeholder = ScheduleRule(start=time(hour=0), end=time(hour=0))
        self.ready = False
        self.s_asia = Schedule(rules=[placeholder])
        self.s_ldn = Schedule(rules=[placeholder])
        self.s_nyam = Schedule(rules=[placeholder])
        self.s_nypm = Schedule(rules=[placeholder])

        self.kz_asia = make_kz('Asian', palette.asia)
        self.kz_ldn = make_kz('London', palette.ldn)
        self.kz_nyam = make_kz('New York AM', palette.nyam)
        self.kz_nypm = make_kz('New York PM', palette.nypm)
        self.prev_in_kz = False

    def _make_schedule(self, session_str: str, tz: str) -> Schedule:
        h1 = int(session_str[0:2])
        m1 = int(session_str[2:4])
        h2 = int(session_str[5:7])
        m2 = int(session_str[7:9])
        rule = ScheduleRule(start=time(hour=h1, minute=m1), end=time(hour=h2, minute=m2))
        return Schedule(rules=[rule], timezone=tz)

    def ensure_schedules(
        self,
        asia_session: str,
        london_session: str,
        nyam_session: str,
        nypm_session: str,
        tz: str,
    ) -> None:
        if not self.ready:
            self.s_asia = self._make_schedule(asia_session, tz)
            self.s_ldn = self._make_schedule(london_session, tz)
            self.s_nyam = self._make_schedule(nyam_session, tz)
            self.s_nypm = self._make_schedule(nypm_session, tz)
            self.ready = True

    def step(
        self,
        ctx: MainContext,
        tf_ok: bool,
        show_asia: bool,
        show_london: bool,
        show_nyam: bool,
        show_nypm: bool,
        kz_lines: bool,
        kz_mean: bool,
        kz_extend: bool,
        kz_labels: bool,
        open_kz: bool,
        open_label: bool,
    ) -> tuple[bool, bool]:
        """Advance all 4 killzones on the current closed bar. Returns (in_kz, kz_start)."""
        t = ctx.time[0]
        a_in = show_asia and tf_ok and (t in self.s_asia)
        l_in = show_london and tf_ok and (t in self.s_ldn)
        n_in = show_nyam and tf_ok and (t in self.s_nyam)
        p_in = show_nypm and tf_ok and (t in self.s_nypm)
        in_kz = a_in or l_in or n_in or p_in
        kz_start = in_kz and not self.prev_in_kz

        self._step_one(ctx, self.kz_nyam, n_in, in_kz, kz_lines, kz_mean, kz_extend, kz_labels, open_kz, open_label)
        self._step_one(ctx, self.kz_ldn, l_in, in_kz, kz_lines, kz_mean, kz_extend, kz_labels, open_kz, open_label)
        self._step_one(ctx, self.kz_nypm, p_in, in_kz, kz_lines, kz_mean, kz_extend, kz_labels, open_kz, open_label)
        self._step_one(ctx, self.kz_asia, a_in, in_kz, kz_lines, kz_mean, kz_extend, kz_labels, open_kz, open_label)

        self.prev_in_kz = in_kz
        return in_kz, kz_start

    def _step_one(
        self,
        ctx: MainContext,
        kz: Kz,
        active: bool,
        any_kz: bool,
        show_lines: bool,
        show_mean: bool,
        extend_lines: bool,
        show_labels: bool,
        open_kz: bool,
        open_label: bool,
    ) -> None:
        t = ctx.time[0]
        o = ctx.open[0]
        h = ctx.high[0]
        l = ctx.low[0]

        # 1. Start of a new killzone session
        if active and not kz.was_in:
            kz.t0 = t
            kz.top = h
            kz.btm = l
            kz.o_px = o
            kz.area = Rectangle(
                AbsolutePosition(t, h),
                AbsolutePosition(t, l),
                line_color=color.TRANSPARENT,
                bg_color=kz.col(0.1),
            )
            if show_lines:
                kz.ln_t = LineSegment(AbsolutePosition(t, h), AbsolutePosition(t, h), color=kz.col)
                kz.ln_b = LineSegment(AbsolutePosition(t, l), AbsolutePosition(t, l), color=kz.col)
            if show_mean:
                m0 = (h + l) / 2.0
                kz.ln_m = LineSegment(
                    AbsolutePosition(t, m0),
                    AbsolutePosition(t, m0),
                    color=kz.col,
                    line_style=line_style.DOTTED,
                )
            if open_kz:
                kz.ln_o = LineSegment(
                    AbsolutePosition(t, o),
                    AbsolutePosition(t, o),
                    color=self.palette.gray,
                    line_style=line_style.DOTTED,
                )
                if open_label:
                    kz.lb_o = LabelAbs(
                        'KZO(' + fmt_price(ctx, o) + ')',
                        AbsolutePosition(t, o),
                        font_size=9,
                        text_color=self.palette.gray,
                        bg_color=color.TRANSPARENT,
                        callout_position=callout_position.TOP_LEFT,
                    )
            if show_labels:
                kz.lb = LabelAbs(
                    kz.name,
                    AbsolutePosition(t, h),
                    font_size=11,
                    text_color=kz.col,
                    bg_color=color.TRANSPARENT,
                )

        # 2. Expand box, lines, and labels while inside the session
        if active:
            kz.top = max(h, kz.top)
            kz.btm = min(l, kz.btm)
            kz.xt = True
            kz.xb = True
            kz.area.point_a = AbsolutePosition(kz.t0, kz.top)
            kz.area.point_b = AbsolutePosition(t, kz.btm)
            ctx.chart.draw(kz.area)

            if show_labels:
                kz.lb.position = AbsolutePosition((kz.t0 + t) / 2.0, kz.top)
                ctx.chart.draw(kz.lb)
            if show_lines:
                kz.ln_t.point_a = AbsolutePosition(kz.t0, kz.top)
                kz.ln_t.point_b = AbsolutePosition(t, kz.top)
                ctx.chart.draw(kz.ln_t)
                kz.ln_b.point_a = AbsolutePosition(kz.t0, kz.btm)
                kz.ln_b.point_b = AbsolutePosition(t, kz.btm)
                ctx.chart.draw(kz.ln_b)
            if show_mean:
                mid = (kz.top + kz.btm) / 2.0
                kz.ln_m.point_a = AbsolutePosition(kz.t0, mid)
                kz.ln_m.point_b = AbsolutePosition(t, mid)
                ctx.chart.draw(kz.ln_m)
            if open_kz:
                kz.ln_o.point_b = AbsolutePosition(t, kz.o_px)
                ctx.chart.draw(kz.ln_o)
                if open_label:
                    kz.lb_o.position = AbsolutePosition(t, kz.o_px)
                    ctx.chart.draw(kz.lb_o)

        # 3. After the session: extend top/bottom lines until swept (outside other killzones)
        if (not active) and extend_lines and (not any_kz) and (not isnan(kz.t0)):
            if show_lines:
                if kz.xt:
                    kz.ln_t.point_b = AbsolutePosition(t, kz.top)
                    ctx.chart.draw(kz.ln_t)
                    if h >= kz.top:
                        kz.xt = False
                if kz.xb:
                    kz.ln_b.point_b = AbsolutePosition(t, kz.btm)
                    ctx.chart.draw(kz.ln_b)
                    if l <= kz.btm:
                        kz.xb = False
            if show_mean:
                mid2 = (kz.top + kz.btm) / 2.0
                kz.ln_m.point_b = AbsolutePosition(t, mid2)
                ctx.chart.draw(kz.ln_m)

        kz.was_in = active
