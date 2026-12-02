"""Swing detection, Order Blocks (OB), and Breaker Blocks (BB)."""

from math import nan
from dataclasses import dataclass
from indie import MainContext, color
from indie.drawings import Rectangle, LabelAbs, AbsolutePosition

from .drawings import Palette, new_rect, new_label, draw_zone


@dataclass
class Ob:
    """State and drawings for one Order Block and its optional Breaker Block conversion."""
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


def new_ob(top: float, btm: float, t0: float) -> Ob:
    return Ob(
        top, btm, t0, new_rect(), new_label(), False, True, False, nan,
        new_rect(), new_label(), new_rect(), False, True,
    )


class OrderBlockManager:
    """Tracks structural swings, Order Block detection, mitigation, and Breaker Block flips."""

    def __init__(self, palette: Palette) -> None:
        self.palette = palette

        # swing state
        self.os = 0
        self.prev_os = 0
        self.top_y = nan
        self.top_i = -1
        self.top_x = False
        self.btm_y = nan
        self.btm_i = -1
        self.btm_x = False

        # OB / BB state
        self.sb_i = 0
        self.xb_bull = True
        self.xb_bear = True
        self.lbb_bull = -1.0
        self.lbb_bear = -1.0
        self.b_ob: list[Ob] = []
        self.a_ob: list[Ob] = []

        # per-bar parameter mirrors
        self.show_ob = True
        self.show_bb = False
        self.extend_obb = True
        self.remove_mit = True
        self.mit_close = True
        self.use_body = False
        self.obb_display = 'First'
        self.obb_text = True

    def _omax(self, ctx: MainContext, k: int) -> float:
        if self.use_body:
            return max(ctx.close[k], ctx.open[k])
        return ctx.high[k]

    def _omin(self, ctx: MainContext, k: int) -> float:
        if self.use_body:
            return min(ctx.close[k], ctx.open[k])
        return ctx.low[k]

    def update_swings(self, ctx: MainContext, swing_len: int, hi_n: float, lo_n: float) -> None:
        """Update latest swing high / swing low used to trigger Order Blocks."""
        if ctx.high[swing_len] > hi_n:
            self.os = 0
        elif ctx.low[swing_len] < lo_n:
            self.os = 1

        if self.os == 0 and self.prev_os != 0:
            self.top_y = ctx.high[swing_len]
            self.top_i = ctx.bar_index - swing_len
            self.top_x = False
        if self.os == 1 and self.prev_os != 1:
            self.btm_y = ctx.low[swing_len]
            self.btm_i = ctx.bar_index - swing_len
            self.btm_x = False

        self.prev_os = self.os

    def step(
        self,
        ctx: MainContext,
        in_kz: bool,
        kz_start: bool,
        show_ob: bool,
        show_bb: bool,
        mit_price: str,
        use_body: bool,
        remove_mit: bool,
        extend_obb: bool,
        obb_display: str,
        obb_text: bool,
    ) -> None:
        """Detect new OBs inside killzones and update mitigation / Breaker Blocks."""
        self.show_ob = show_ob
        self.show_bb = show_bb
        self.mit_close = mit_price == 'Closing Price'
        self.use_body = use_body
        self.remove_mit = remove_mit
        self.extend_obb = extend_obb
        self.obb_display = obb_display
        self.obb_text = obb_text

        if kz_start:
            self.sb_i = ctx.bar_index
            self.xb_bull = True
            self.xb_bear = True
            if self.extend_obb:
                self.b_ob.clear()
                self.a_ob.clear()

        if in_kz:
            # bullish OB: previous close broke the last swing high
            if ctx.close[1] > self.top_y and not self.top_x and self.top_i >= self.sb_i:
                self.top_x = True
                minima = self._omax(ctx, 1)
                maxima = self._omin(ctx, 1)
                sbt = ctx.time[1]
                n = ctx.bar_index - self.top_i
                for k in range(1, n):
                    mk = self._omin(ctx, k)
                    if mk <= minima:
                        minima = mk
                        maxima = self._omax(ctx, k)
                        sbt = ctx.time[k]
                self.b_ob.insert(0, new_ob(maxima, minima, sbt))

            # bearish OB: previous close broke the last swing low
            # (sic) original LuxAlgo script checks top_i >= sb_i here; kept for identical output
            if ctx.close[1] < self.btm_y and not self.btm_x and self.top_i >= self.sb_i:
                self.btm_x = True
                minima2 = self._omin(ctx, 1)
                maxima2 = self._omax(ctx, 1)
                sbt2 = ctx.time[1]
                n2 = ctx.bar_index - self.btm_i
                for k in range(1, n2):
                    xk = self._omax(ctx, k)
                    if xk >= maxima2:
                        maxima2 = xk
                        minima2 = self._omin(ctx, k)
                        sbt2 = ctx.time[k]
                self.a_ob.insert(0, new_ob(maxima2, minima2, sbt2))

        if self.extend_obb or in_kz:
            self._update_side(ctx, self.b_ob, True)
            self._update_side(ctx, self.a_ob, False)
        else:
            self.b_ob.clear()
            self.a_ob.clear()

    def _update_side(self, ctx: MainContext, lst: list[Ob], bull: bool) -> None:
        n = len(lst)
        t = ctx.time[0]
        t1 = ctx.time[1]
        c1 = ctx.close[1]
        o1 = ctx.open[1]
        h1 = ctx.high[1]
        l1 = ctx.low[1]

        c_ob = self.palette.bear_ob
        c_bb = self.palette.bear_bb
        if bull:
            c_ob = self.palette.bull_ob
            c_bb = self.palette.bull_bb

        for i in range(n - 1, -1, -1):
            ob = lst[i]
            pos_ok = self.show_ob and (self.obb_display != 'First' or i == n - 1)
            vis_ok = self.obb_display != 'Last' or i == 0

            if self.remove_mit:
                if not ob.ob_live:
                    ctx.chart.erase(ob.box)
                    ctx.chart.erase(ob.txt)
                if not ob.bb_live:
                    ctx.chart.erase(ob.bb_outline)
                    ctx.chart.erase(ob.bb_box)
                    ctx.chart.erase(ob.bb_txt)

            if not ob.broken:
                if pos_ok:
                    ob.positioned = True
                    if vis_ok:
                        draw_zone(ctx, ob.box, ob.txt, ob.t0, ob.top, t, ob.btm, c_ob, self.obb_text, 'OB')
                    else:
                        ctx.chart.erase(ob.box)
                        ctx.chart.erase(ob.txt)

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
                            draw_zone(ctx, ob.box, ob.txt, ob.t0, ob.top, t1, ob.btm, c_ob, self.obb_text, 'OB')

                    first_ok = self.xb_bear
                    if bull:
                        first_ok = self.xb_bull
                    if self.show_bb and first_ok:
                        ob.t_bb = t1
                        ob.bb_shown = True
                        draw_zone(ctx, ob.bb_box, ob.bb_txt, t1, ob.top, t, ob.btm, c_bb, self.obb_text, 'BB')
                        hidden_first = self.obb_display == 'First' and i != n - 1
                        if (not self.show_ob) or self.remove_mit or hidden_first:
                            ob.bb_outline.point_a = AbsolutePosition(ob.t0, ob.top)
                            ob.bb_outline.point_b = AbsolutePosition(t1, ob.btm)
                            ob.bb_outline.bg_color = color.TRANSPARENT
                            ob.bb_outline.line_color = c_bb
                            ctx.chart.draw(ob.bb_outline)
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

                # only 'Last' mode can change which OB is visible after mitigation
                if self.show_ob and ob.positioned and (not self.remove_mit) and self.obb_display == 'Last':
                    if vis_ok:
                        ctx.chart.draw(ob.box)
                        if self.obb_text:
                            ctx.chart.draw(ob.txt)
                    else:
                        ctx.chart.erase(ob.box)
                        ctx.chart.erase(ob.txt)

                if self.show_bb and ob.bb_shown:
                    last_t = self.lbb_bear
                    if bull:
                        last_t = self.lbb_bull
                    bb_vis = self.obb_display != 'Last' or ob.t_bb == last_t
                    if bb_vis:
                        if ob.bb_live:
                            draw_zone(ctx, ob.bb_box, ob.bb_txt, ob.t_bb, ob.top, t, ob.btm, c_bb, self.obb_text, 'BB')
                    else:
                        ctx.chart.erase(ob.bb_box)
                        ctx.chart.erase(ob.bb_txt)
                        ctx.chart.erase(ob.bb_outline)
