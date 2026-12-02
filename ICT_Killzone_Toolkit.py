# indie:lang_version = 5
# ICT Killzones Toolkit - Indie port of the LuxAlgo Pine v5 indicator.
# Original work (c) LuxAlgo, licensed CC BY-NC-SA 4.0
# https://creativecommons.org/licenses/by-nc-sa/4.0/
# This derivative keeps the same licence: attribution, non-commercial, share-alike.

from math import nan, isnan, floor
from datetime import time, datetime
from dataclasses import dataclass
from indie import indicator, param, color, line_style, MainContext, Color
from indie.algorithms import Atr, Highest, Lowest, PivotHighLow
from indie.drawings import Rectangle, LineSegment, LabelAbs, AbsolutePosition, callout_position
from indie.schedule import ScheduleRule, Schedule


# ----------------------------------------------------------------------------
# Small state holders (Pine's user-defined types)
# ----------------------------------------------------------------------------

@dataclass
class Kz:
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


@dataclass
class Ob:
    top: float
    btm: float
    t0: float
    box: Rectangle
    txt: LabelAbs
    positioned: bool
    ob_live: bool
    broken: bool
    t_bb: float
    bb_box: Rectangle
    bb_txt: LabelAbs
    bb_outline: Rectangle
    bb_shown: bool
    bb_live: bool


@dataclass
class Fvg:
    top: float
    btm: float
    t0: float
    box: Rectangle
    txt: LabelAbs
    live: bool


@dataclass
class Mss:
    ln: LineSegment
    txt: LabelAbs


# ----------------------------------------------------------------------------
# Placeholder drawings (created once, only drawn when needed)
# ----------------------------------------------------------------------------

def new_rect() -> Rectangle:
    return Rectangle(AbsolutePosition(0.0, nan), AbsolutePosition(0.0, nan), line_color=color.TRANSPARENT)


def new_line() -> LineSegment:
    return LineSegment(AbsolutePosition(0.0, nan), AbsolutePosition(0.0, nan))


def new_label() -> LabelAbs:
    return LabelAbs('', AbsolutePosition(0.0, nan), font_size=10, bg_color=color.TRANSPARENT)


def make_kz(name: str, col: Color) -> Kz:
    return Kz(name, col, False, nan, nan, nan, nan, False, False,
              new_rect(), new_line(), new_line(), new_line(), new_line(), new_label(), new_label())


def new_ob(top: float, btm: float, t0: float) -> Ob:
    return Ob(top, btm, t0, new_rect(), new_label(), False, True, False, nan,
              new_rect(), new_label(), new_rect(), False, True)


# ----------------------------------------------------------------------------
# Indicator
# ----------------------------------------------------------------------------

@indicator('ICT Killzones Toolkit', overlay_main_pane=True)
@param.bool('show_asia', default=True, title='Show Asian killzone')
@param.str('asia_session', default='2000-0000', title='Asian session (HHMM-HHMM)')
@param.bool('show_london', default=True, title='Show London killzone')
@param.str('london_session', default='0200-0500', title='London session (HHMM-HHMM)')
@param.bool('show_nyam', default=True, title='Show New York AM killzone')
@param.str('nyam_session', default='0830-1100', title='New York AM session (HHMM-HHMM)')
@param.bool('show_nypm', default=True, title='Show New York PM killzone')
@param.str('nypm_session', default='1330-1600', title='New York PM session (HHMM-HHMM)')
@param.str('tz', default='America/New_York', title='Killzone timezone (IANA name)')
@param.bool('kz_lines', default=True, title='Killzone lines: top/bottom')
@param.bool('kz_mean', default=False, title='Killzone mean line')
@param.bool('kz_extend', default=True, title='Extend top/bottom lines')
@param.bool('kz_labels', default=True, title='Killzone labels')
@param.int('max_tf', default=15, min=1, max=60, title='Show killzones up to timeframe (minutes)')
@param.str('open_of', default='None', options=['Killzones', 'the Day', 'the Week', 'the Month', 'None'], title='Open price of')
@param.bool('open_label', default=True, title='Open price label')
@param.bool('show_ob', default=True, title='Order Blocks')
@param.bool('show_bb', default=False, title='Breaker Blocks')
@param.int('swing_len', default=5, min=3, title='Swing detection length')
@param.str('mit_price', default='Closing Price', options=['Closing Price', 'Wick'], title='Mitigation price')
@param.bool('use_body', default=False, title='Use candle body in detection')
@param.bool('remove_mit', default=True, title='Remove mitigated OB/BB')
@param.bool('extend_obb', default=True, title='Extend OB/BB beyond killzones')
@param.str('obb_display', default='First', options=['All', 'First', 'Last'], title='Display OB/BB')
@param.bool('obb_text', default=True, title='Show OB/BB text')
@param.bool('show_mss', default=False, title='Market Structure Shifts')
@param.int('mss_len', default=7, min=1, title='MSS detection length')
@param.str('mss_display', default='First', options=['All', 'First', 'Last'], title='Display MSS')
@param.bool('mss_text', default=True, title='Show MSS text')
@param.bool('show_fvg', default=True, title='Fair Value Gaps')
@param.float('fvg_width', default=1.2, min=0.0, step=0.1, title='FVG width filter (x ATR144)')
@param.bool('fvg_remove', default=True, title='Remove mitigated FVG')
@param.bool('fvg_extend', default=True, title='Extend FVG beyond killzones')
@param.str('fvg_display', default='First', options=['All', 'First', 'Last'], title='Display FVG')
@param.bool('fvg_text', default=True, title='Show FVG text')
class Main(MainContext):

    def __init__(self):
        # colours (edit here)
        self.c_asia = color.hex('#e91e63')
        self.c_ldn = color.hex('#00bcd4')
        self.c_nyam = color.hex('#ff5d00')
        self.c_nypm = color.hex('#2157f3')
        self.c_gray = color.GRAY
        self.c_bull_ob = color.hex('#2157f3')
        self.c_bear_ob = color.hex('#ff5d00')
        self.c_bull_bb = color.hex('#ff1100')
        self.c_bear_bb = color.hex('#0cb51a')
        self.c_fvg_bull = color.hex('#4caf50')
        self.c_fvg_bear = color.RED
        self.c_mss_bull = color.TEAL
        self.c_mss_bear = color.RED

        # killzones
        placeholder = ScheduleRule(start=time(hour=0), end=time(hour=0))
        self.ready = False
        self.s_asia = Schedule(rules=[placeholder])
        self.s_ldn = Schedule(rules=[placeholder])
        self.s_nyam = Schedule(rules=[placeholder])
        self.s_nypm = Schedule(rules=[placeholder])
        self.kz_asia = make_kz('Asian', self.c_asia)
        self.kz_ldn = make_kz('London', self.c_ldn)
        self.kz_nyam = make_kz('New York AM', self.c_nyam)
        self.kz_nypm = make_kz('New York PM', self.c_nypm)
        self.prev_in_kz = False

        # day/week/month open
        self.dwm_prev = -1
        self.dwm_started = False
        self.dwm_px = nan
        self.dwm_ln = new_line()
        self.dwm_lb = new_label()

        # parameter mirrors used by helper methods
        self.show_ob = True
        self.show_bb = False
        self.extend_obb = True
        self.remove_mit = True
        self.mit_close = True
        self.use_body = False
        self.obb_display = 'First'
        self.obb_text = True
        self.show_mss = False
        self.mss_len = 7
        self.mss_display = 'First'
        self.mss_text = True
        self.fvg_extend = True
        self.fvg_remove = True
        self.fvg_display = 'First'
        self.fvg_text = True

        # swings / order blocks
        self.os = 0
        self.prev_os = 0
        self.top_y = nan
        self.top_i = -1
        self.top_x = False
        self.btm_y = nan
        self.btm_i = -1
        self.btm_x = False
        self.sb_i = 0
        self.xb_bull = True
        self.xb_bear = True
        self.lbb_bull = -1.0
        self.lbb_bear = -1.0
        self.b_ob: list[Ob] = []
        self.a_ob: list[Ob] = []

        # fair value gaps
        self.fx_b = True
        self.fx_a = True
        self.b_fvg: list[Fvg] = []
        self.a_fvg: list[Fvg] = []

        # market structure shifts
        self.pp_h = nan
        self.pp_hx = False
        self.pp_ht = nan
        self.pp_l = nan
        self.pp_lx = False
        self.pp_lt = nan
        self.shift = 0
        self.b_mss: list[Mss] = []
        self.a_mss: list[Mss] = []

    def pre_calc(self):
        # history depth needed by the OB / FVG look-backs (Pine: max_bars_back = 500)
        self.open.request_size(600)
        self.high.request_size(600)
        self.low.request_size(600)
        self.close.request_size(600)
        self.time.request_size(600)

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    def mk_sched(self, s: str, tz: str) -> Schedule:
        h1 = int(s[0:2])
        m1 = int(s[2:4])
        h2 = int(s[5:7])
        m2 = int(s[7:9])
        rule = ScheduleRule(start=time(hour=h1, minute=m1), end=time(hour=h2, minute=m2))
        return Schedule(rules=[rule], timezone=tz)

    def fmt(self, p: float) -> str:
        return str(round(p, self.info.price_precision))

    def omax(self, k: int) -> float:
        if self.use_body:
            return max(self.close[k], self.open[k])
        return self.high[k]

    def omin(self, k: int) -> float:
        if self.use_body:
            return min(self.close[k], self.open[k])
        return self.low[k]

    def period_id(self, t: float, mode: str) -> int:
        s = t
        if t > 100000000000.0:
            s = t / 1000.0          # timestamp in ms -> s
        days = floor(s / 86400.0)
        if mode == 'the Day':
            return days
        if mode == 'the Week':
            return floor((days + 3) / 7.0)   # Monday-based weeks, UTC
        d = datetime.utcfromtimestamp(s)
        return d.year * 12 + d.month

    def draw_zone(self, box: Rectangle, lb: LabelAbs, t0: float, top: float, t1: float, btm: float,
                  col: Color, txt_on: bool, txt: str) -> None:
        box.point_a = AbsolutePosition(t0, top)
        box.point_b = AbsolutePosition(t1, btm)
        box.bg_color = col(0.2)
        box.line_color = color.TRANSPARENT
        self.chart.draw(box)
        if txt_on:
            lb.text = txt
            lb.text_color = col
            lb.position = AbsolutePosition((t0 + t1) / 2.0, (top + btm) / 2.0)
            self.chart.draw(lb)

    # ------------------------------------------------------------------
    # killzones
    # ------------------------------------------------------------------

    def kz_step(self, kz: Kz, active: bool, any_kz: bool, show_lines: bool, show_mean: bool,
                extend_lines: bool, show_labels: bool, open_kz: bool, open_label: bool) -> None:
        t = self.time[0]
        o = self.open[0]
        h = self.high[0]
        l = self.low[0]

        if active and not kz.was_in:
            kz.t0 = t
            kz.top = h
            kz.btm = l
            kz.o_px = o
            kz.area = Rectangle(AbsolutePosition(t, h), AbsolutePosition(t, l),
                                line_color=color.TRANSPARENT, bg_color=kz.col(0.1))
            if show_lines:
                kz.ln_t = LineSegment(AbsolutePosition(t, h), AbsolutePosition(t, h), color=kz.col)
                kz.ln_b = LineSegment(AbsolutePosition(t, l), AbsolutePosition(t, l), color=kz.col)
            if show_mean:
                m0 = (h + l) / 2.0
                kz.ln_m = LineSegment(AbsolutePosition(t, m0), AbsolutePosition(t, m0),
                                      color=kz.col, line_style=line_style.DOTTED)
            if open_kz:
                kz.ln_o = LineSegment(AbsolutePosition(t, o), AbsolutePosition(t, o),
                                      color=self.c_gray, line_style=line_style.DOTTED)
                if open_label:
                    kz.lb_o = LabelAbs('KZO(' + self.fmt(o) + ')', AbsolutePosition(t, o), font_size=9,
                                       text_color=self.c_gray, bg_color=color.TRANSPARENT,
                                       callout_position=callout_position.TOP_LEFT)
            if show_labels:
                kz.lb = LabelAbs(kz.name, AbsolutePosition(t, h), font_size=11,
                                 text_color=kz.col, bg_color=color.TRANSPARENT)

        if active:
            kz.top = max(h, kz.top)
            kz.btm = min(l, kz.btm)
            kz.xt = True
            kz.xb = True
            kz.area.point_a = AbsolutePosition(kz.t0, kz.top)
            kz.area.point_b = AbsolutePosition(t, kz.btm)
            self.chart.draw(kz.area)
            if show_labels:
                kz.lb.position = AbsolutePosition((kz.t0 + t) / 2.0, kz.top)
                self.chart.draw(kz.lb)
            if show_lines:
                kz.ln_t.point_a = AbsolutePosition(kz.t0, kz.top)
                kz.ln_t.point_b = AbsolutePosition(t, kz.top)
                self.chart.draw(kz.ln_t)
                kz.ln_b.point_a = AbsolutePosition(kz.t0, kz.btm)
                kz.ln_b.point_b = AbsolutePosition(t, kz.btm)
                self.chart.draw(kz.ln_b)
            if show_mean:
                mid = (kz.top + kz.btm) / 2.0
                kz.ln_m.point_a = AbsolutePosition(kz.t0, mid)
                kz.ln_m.point_b = AbsolutePosition(t, mid)
                self.chart.draw(kz.ln_m)
            if open_kz:
                kz.ln_o.point_b = AbsolutePosition(t, kz.o_px)
                self.chart.draw(kz.ln_o)
                if open_label:
                    kz.lb_o.position = AbsolutePosition(t, kz.o_px)
                    self.chart.draw(kz.lb_o)

        # after the session: keep extending top/bottom until price sweeps them
        if (not active) and extend_lines and (not any_kz) and (not isnan(kz.t0)):
            if show_lines:
                if kz.xt:
                    kz.ln_t.point_b = AbsolutePosition(t, kz.top)
                    self.chart.draw(kz.ln_t)
                    if h >= kz.top:
                        kz.xt = False
                if kz.xb:
                    kz.ln_b.point_b = AbsolutePosition(t, kz.btm)
                    self.chart.draw(kz.ln_b)
                    if l <= kz.btm:
                        kz.xb = False
            if show_mean:
                mid2 = (kz.top + kz.btm) / 2.0
                kz.ln_m.point_b = AbsolutePosition(t, mid2)
                self.chart.draw(kz.ln_m)

        kz.was_in = active

    def dwm_step(self, mode: str, label_on: bool) -> None:
        t = self.time[0]
        o = self.open[0]
        cur = self.period_id(t, mode)
        tag = 'MO'
        if mode == 'the Day':
            tag = 'DO'
        if mode == 'the Week':
            tag = 'WO'
        if cur != self.dwm_prev:
            self.chart.erase(self.dwm_lb)
            self.dwm_px = o
            self.dwm_ln = LineSegment(AbsolutePosition(t, o), AbsolutePosition(t, o),
                                      color=self.c_gray, line_style=line_style.DOTTED)
            self.chart.draw(self.dwm_ln)
            self.dwm_started = True
            if label_on:
                self.dwm_lb = LabelAbs(tag + '(' + self.fmt(o) + ')', AbsolutePosition(t, o), font_size=9,
                                       text_color=self.c_gray, bg_color=color.TRANSPARENT,
                                       callout_position=callout_position.TOP_LEFT)
                self.chart.draw(self.dwm_lb)
        elif self.dwm_started:
            self.dwm_ln.point_b = AbsolutePosition(t, self.dwm_px)
            self.chart.draw(self.dwm_ln)
            if label_on:
                self.dwm_lb.position = AbsolutePosition(t, self.dwm_px)
                self.chart.draw(self.dwm_lb)
        self.dwm_prev = cur

    # ------------------------------------------------------------------
    # order blocks / breaker blocks
    # ------------------------------------------------------------------

    def obb_step(self, in_kz: bool, kz_start: bool) -> None:
        if kz_start:
            self.sb_i = self.bar_index
            self.xb_bull = True
            self.xb_bear = True
            if self.extend_obb:
                self.b_ob.clear()
                self.a_ob.clear()

        if in_kz:
            # bullish: previous close broke the last swing high
            if self.close[1] > self.top_y and not self.top_x and self.top_i >= self.sb_i:
                self.top_x = True
                minima = self.omax(1)
                maxima = self.omin(1)
                sbt = self.time[1]
                n = self.bar_index - self.top_i
                for k in range(1, n):
                    mk = self.omin(k)
                    if mk <= minima:
                        minima = mk
                        maxima = self.omax(k)
                        sbt = self.time[k]
                self.b_ob.insert(0, new_ob(maxima, minima, sbt))

            # bearish: previous close broke the last swing low
            # (sic) the original script compares the swing-HIGH index here; kept for identical output
            if self.close[1] < self.btm_y and not self.btm_x and self.top_i >= self.sb_i:
                self.btm_x = True
                minima2 = self.omin(1)
                maxima2 = self.omax(1)
                sbt2 = self.time[1]
                n2 = self.bar_index - self.btm_i
                for k in range(1, n2):
                    xk = self.omax(k)
                    if xk >= maxima2:
                        maxima2 = xk
                        minima2 = self.omin(k)
                        sbt2 = self.time[k]
                self.a_ob.insert(0, new_ob(maxima2, minima2, sbt2))

        if self.extend_obb or in_kz:
            self.obb_side(self.b_ob, True)
            self.obb_side(self.a_ob, False)
        else:
            self.b_ob.clear()
            self.a_ob.clear()

    def obb_side(self, lst: list[Ob], bull: bool) -> None:
        n = len(lst)
        t = self.time[0]
        t1 = self.time[1]
        c1 = self.close[1]
        o1 = self.open[1]
        h1 = self.high[1]
        l1 = self.low[1]
        c_ob = self.c_bear_ob
        c_bb = self.c_bear_bb
        if bull:
            c_ob = self.c_bull_ob
            c_bb = self.c_bull_bb

        for i in range(n - 1, -1, -1):
            ob = lst[i]
            pos_ok = self.show_ob and (self.obb_display != 'First' or i == n - 1)
            vis_ok = self.obb_display != 'Last' or i == 0

            if self.remove_mit:
                if not ob.ob_live:
                    self.chart.erase(ob.box)
                    self.chart.erase(ob.txt)
                if not ob.bb_live:
                    self.chart.erase(ob.bb_outline)
                    self.chart.erase(ob.bb_box)
                    self.chart.erase(ob.bb_txt)

            if not ob.broken:
                if pos_ok:
                    ob.positioned = True
                    if vis_ok:
                        self.draw_zone(ob.box, ob.txt, ob.t0, ob.top, t, ob.btm, c_ob, self.obb_text, 'OB')
                    else:
                        self.chart.erase(ob.box)
                        self.chart.erase(ob.txt)

                hit = False
                if bull:
                    px = l1
                    if self.mit_close:
                        px = c1
                    hit = min(px, o1) < ob.btm
                else:
                    px = h1
                    if self.mit_close:
                        px = c1
                    hit = max(px, o1) > ob.top

                if hit:
                    ob.broken = True
                    if self.show_ob:
                        ob.ob_live = False
                        if ob.positioned and vis_ok:
                            self.draw_zone(ob.box, ob.txt, ob.t0, ob.top, t1, ob.btm, c_ob, self.obb_text, 'OB')
                    first_ok = self.xb_bear
                    if bull:
                        first_ok = self.xb_bull
                    if self.show_bb and first_ok:
                        ob.t_bb = t1
                        ob.bb_shown = True
                        self.draw_zone(ob.bb_box, ob.bb_txt, t1, ob.top, t, ob.btm, c_bb, self.obb_text, 'BB')
                        hidden_first = self.obb_display == 'First' and i != n - 1
                        if (not self.show_ob) or self.remove_mit or hidden_first:
                            ob.bb_outline.point_a = AbsolutePosition(ob.t0, ob.top)
                            ob.bb_outline.point_b = AbsolutePosition(t1, ob.btm)
                            ob.bb_outline.bg_color = color.TRANSPARENT
                            ob.bb_outline.line_color = c_bb
                            self.chart.draw(ob.bb_outline)
                        if self.obb_display == 'First':
                            if bull:
                                self.xb_bull = False
                            else:
                                self.xb_bear = False
                        if self.obb_display == 'Last':
                            if bull:
                                self.lbb_bull = t1
                            else:
                                self.lbb_bear = t1
            else:
                # breaker phase
                if bull:
                    px2 = h1
                    if self.mit_close:
                        px2 = c1
                    if px2 > ob.top:
                        ob.bb_live = False
                else:
                    px2 = l1
                    if self.mit_close:
                        px2 = c1
                    if px2 < ob.btm:
                        ob.bb_live = False

                # only the 'Last' mode can change which OB is visible after mitigation
                if self.show_ob and ob.positioned and (not self.remove_mit) and self.obb_display == 'Last':
                    if vis_ok:
                        self.chart.draw(ob.box)
                        if self.obb_text:
                            self.chart.draw(ob.txt)
                    else:
                        self.chart.erase(ob.box)
                        self.chart.erase(ob.txt)

                if self.show_bb and ob.bb_shown:
                    last_t = self.lbb_bear
                    if bull:
                        last_t = self.lbb_bull
                    bb_vis = self.obb_display != 'Last' or ob.t_bb == last_t
                    if bb_vis:
                        if ob.bb_live:
                            self.draw_zone(ob.bb_box, ob.bb_txt, ob.t_bb, ob.top, t, ob.btm, c_bb, self.obb_text, 'BB')
                    else:
                        self.chart.erase(ob.bb_box)
                        self.chart.erase(ob.bb_txt)
                        self.chart.erase(ob.bb_outline)

    # ------------------------------------------------------------------
    # market structure shifts
    # ------------------------------------------------------------------

    def mss_step(self, in_kz: bool, pv_h: float, pv_l: float) -> None:
        if not isnan(pv_h):
            self.pp_h = pv_h
            self.pp_hx = False
            self.pp_ht = self.time[self.mss_len]
        if not isnan(pv_l):
            self.pp_l = pv_l
            self.pp_lx = False
            self.pp_lt = self.time[self.mss_len]

        if not in_kz:
            self.pp_l = 0.0
            self.pp_h = 1000000000.0
            self.shift = 0
            self.b_mss.clear()
            self.a_mss.clear()

        if self.show_mss and in_kz:
            c1 = self.close[1]
            t1 = self.time[1]

            if c1 > self.pp_h and not self.pp_hx:
                self.pp_hx = True
                if self.shift == -1 or self.shift == 0:
                    if self.mss_display != 'First' or len(self.b_mss) < 1:
                        ln = LineSegment(AbsolutePosition(self.pp_ht, self.pp_h),
                                         AbsolutePosition(t1, self.pp_h), color=self.c_mss_bull)
                        lb = LabelAbs('CHoCH', AbsolutePosition(self.pp_ht, self.pp_h), font_size=9,
                                      text_color=self.c_mss_bull, bg_color=color.TRANSPARENT)
                        self.chart.draw(ln)
                        if self.mss_text:
                            self.chart.draw(lb)
                        self.b_mss.insert(0, Mss(ln, lb))
                    if len(self.b_mss) > 1 and self.mss_display == 'Last':
                        old = self.b_mss.pop()
                        self.chart.erase(old.ln)
                        self.chart.erase(old.txt)
                self.shift = 1

            if c1 < self.pp_l and not self.pp_lx:
                self.pp_lx = True
                if self.shift == 1 or self.shift == 0:
                    if self.mss_display != 'First' or len(self.a_mss) < 1:
                        ln2 = LineSegment(AbsolutePosition(self.pp_lt, self.pp_l),
                                          AbsolutePosition(t1, self.pp_l), color=self.c_mss_bear)
                        lb2 = LabelAbs('CHoCH', AbsolutePosition(self.pp_lt, self.pp_l), font_size=9,
                                       text_color=self.c_mss_bear, bg_color=color.TRANSPARENT,
                                       callout_position=callout_position.BOTTOM_RIGHT)
                        self.chart.draw(ln2)
                        if self.mss_text:
                            self.chart.draw(lb2)
                        self.a_mss.insert(0, Mss(ln2, lb2))
                    if len(self.a_mss) > 1 and self.mss_display == 'Last':
                        old2 = self.a_mss.pop()
                        self.chart.erase(old2.ln)
                        self.chart.erase(old2.txt)
                self.shift = -1

    # ------------------------------------------------------------------
    # fair value gaps
    # ------------------------------------------------------------------

    def fvg_step(self, in_kz: bool, kz_start: bool, atr: float) -> None:
        if kz_start:
            self.fx_b = True
            self.fx_a = True
            if self.fvg_extend:
                self.b_fvg.clear()
                self.a_fvg.clear()

        h = self.high[0]
        l = self.low[0]
        c1 = self.close[1]
        h1 = self.high[1]
        l1 = self.low[1]
        h2 = self.high[2]
        l2 = self.low[2]
        t = self.time[0]

        if in_kz:
            bull_g0 = l > h1
            bull_g1 = l1 > h2
            if (l - h2) > atr and l > h2 and c1 > h2 and not (bull_g0 or bull_g1) and self.fx_b:
                f = Fvg(l, h2, self.time[1], new_rect(), new_label(), True)
                self.b_fvg.insert(0, f)
                self.draw_zone(f.box, f.txt, f.t0, f.top, t, f.btm, self.c_fvg_bull, self.fvg_text, 'FVG')
                if self.fvg_display == 'First':
                    self.fx_b = False
                if len(self.b_fvg) > 1 and self.fvg_display == 'Last':
                    old = self.b_fvg.pop()
                    self.chart.erase(old.box)
                    self.chart.erase(old.txt)

            bear_g0 = h < l1
            bear_g1 = h1 < l2
            if (l2 - h) > atr and h < l2 and c1 < l2 and not (bear_g0 or bear_g1) and self.fx_a:
                g = Fvg(l2, h, self.time[1], new_rect(), new_label(), True)
                self.a_fvg.insert(0, g)
                self.draw_zone(g.box, g.txt, g.t0, g.top, t, g.btm, self.c_fvg_bear, self.fvg_text, 'FVG')
                if self.fvg_display == 'First':
                    self.fx_a = False
                if len(self.a_fvg) > 1 and self.fvg_display == 'Last':
                    old2 = self.a_fvg.pop()
                    self.chart.erase(old2.box)
                    self.chart.erase(old2.txt)

        if self.fvg_extend or in_kz:
            for i in range(len(self.b_fvg) - 1, -1, -1):
                fb = self.b_fvg[i]
                if fb.live:
                    if l < fb.btm:
                        if self.fvg_remove:
                            self.chart.erase(fb.box)
                            self.chart.erase(fb.txt)
                        else:
                            self.draw_zone(fb.box, fb.txt, fb.t0, fb.top, t, fb.btm, self.c_fvg_bull, self.fvg_text, 'FVG')
                        fb.live = False
                    else:
                        self.draw_zone(fb.box, fb.txt, fb.t0, fb.top, t, fb.btm, self.c_fvg_bull, self.fvg_text, 'FVG')
            for j in range(len(self.a_fvg) - 1, -1, -1):
                fa = self.a_fvg[j]
                if fa.live:
                    if h > fa.top:
                        if self.fvg_remove:
                            self.chart.erase(fa.box)
                            self.chart.erase(fa.txt)
                        else:
                            self.draw_zone(fa.box, fa.txt, fa.t0, fa.top, t, fa.btm, self.c_fvg_bear, self.fvg_text, 'FVG')
                        fa.live = False
                    else:
                        self.draw_zone(fa.box, fa.txt, fa.t0, fa.top, t, fa.btm, self.c_fvg_bear, self.fvg_text, 'FVG')
        else:
            self.b_fvg.clear()
            self.a_fvg.clear()

    # ------------------------------------------------------------------
    # main per-bar calculation
    # ------------------------------------------------------------------

    def calc(self, show_asia, asia_session, show_london, london_session, show_nyam, nyam_session,
             show_nypm, nypm_session, tz, kz_lines, kz_mean, kz_extend, kz_labels, max_tf, open_of,
             open_label, show_ob, show_bb, swing_len, mit_price, use_body, remove_mit, extend_obb,
             obb_display, obb_text, show_mss, mss_len, mss_display, mss_text, show_fvg, fvg_width,
             fvg_remove, fvg_extend, fvg_display, fvg_text):

        # indicators/algorithms must run on every update
        atr_s = Atr.new(144)
        hi_n = Highest.new(self.high, swing_len)
        lo_n = Lowest.new(self.low, swing_len)
        ph_s, ph_unused = PivotHighLow.new(self.high, mss_len, mss_len)
        pl_unused, pl_s = PivotHighLow.new(self.low, mss_len, mss_len)

        # drawings/state are only advanced on closed bars (keeps realtime deterministic)
        if not self.is_closed_bar:
            return

        if not self.ready:
            self.s_asia = self.mk_sched(asia_session, tz)
            self.s_ldn = self.mk_sched(london_session, tz)
            self.s_nyam = self.mk_sched(nyam_session, tz)
            self.s_nypm = self.mk_sched(nypm_session, tz)
            self.ready = True

        # mirror parameters for the helper methods
        self.show_ob = show_ob
        self.show_bb = show_bb
        self.extend_obb = extend_obb
        self.remove_mit = remove_mit
        self.mit_close = mit_price == 'Closing Price'
        self.use_body = use_body
        self.obb_display = obb_display
        self.obb_text = obb_text
        self.show_mss = show_mss
        self.mss_len = mss_len
        self.mss_display = mss_display
        self.mss_text = mss_text
        self.fvg_extend = fvg_extend
        self.fvg_remove = fvg_remove
        self.fvg_display = fvg_display
        self.fvg_text = fvg_text

        t = self.time[0]
        tfs = self.time_frame.to_seconds()
        tf_ok = tfs < 86400 and tfs <= max_tf * 60

        a_in = show_asia and tf_ok and (t in self.s_asia)
        l_in = show_london and tf_ok and (t in self.s_ldn)
        n_in = show_nyam and tf_ok and (t in self.s_nyam)
        p_in = show_nypm and tf_ok and (t in self.s_nypm)
        in_kz = a_in or l_in or n_in or p_in
        kz_start = in_kz and not self.prev_in_kz

        # --- killzones ---
        open_kz = open_of == 'Killzones'
        self.kz_step(self.kz_nyam, n_in, in_kz, kz_lines, kz_mean, kz_extend, kz_labels, open_kz, open_label)
        self.kz_step(self.kz_ldn, l_in, in_kz, kz_lines, kz_mean, kz_extend, kz_labels, open_kz, open_label)
        self.kz_step(self.kz_nypm, p_in, in_kz, kz_lines, kz_mean, kz_extend, kz_labels, open_kz, open_label)
        self.kz_step(self.kz_asia, a_in, in_kz, kz_lines, kz_mean, kz_extend, kz_labels, open_kz, open_label)

        if tf_ok and (open_of == 'the Day' or open_of == 'the Week' or open_of == 'the Month'):
            self.dwm_step(open_of, open_label)

        # --- swing detection (feeds order blocks) ---
        if self.high[swing_len] > hi_n[0]:
            self.os = 0
        elif self.low[swing_len] < lo_n[0]:
            self.os = 1
        if self.os == 0 and self.prev_os != 0:
            self.top_y = self.high[swing_len]
            self.top_i = self.bar_index - swing_len
            self.top_x = False
        if self.os == 1 and self.prev_os != 1:
            self.btm_y = self.low[swing_len]
            self.btm_i = self.bar_index - swing_len
            self.btm_x = False
        self.prev_os = self.os

        if show_ob or show_bb:
            self.obb_step(in_kz, kz_start)

        self.mss_step(in_kz, ph_s[0], pl_s[0])

        if show_fvg:
            atr_v = atr_s[0]
            if isnan(atr_v):
                atr_v = 0.0
            self.fvg_step(in_kz, kz_start, atr_v * fvg_width)

        self.prev_in_kz = in_kz
        return
