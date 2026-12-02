"""Market Structure Shifts (CHoCH) inside active killzones."""

from math import nan, isnan
from dataclasses import dataclass
from indie import MainContext, color
from indie.drawings import LineSegment, LabelAbs, AbsolutePosition, callout_position

from .drawings import Palette


@dataclass
class Mss:
    """Line and CHoCH label for one Market Structure Shift."""
    ln: LineSegment
    txt: LabelAbs


class MarketStructureManager:
    """Detects and draws pivot-based Market Structure Shifts (CHoCH) during killzones."""

    def __init__(self, palette: Palette) -> None:
        self.palette = palette
        self.pp_h = nan
        self.pp_hx = False
        self.pp_ht = nan
        self.pp_l = nan
        self.pp_lx = False
        self.pp_lt = nan
        self.shift = 0
        self.b_mss: list[Mss] = []
        self.a_mss: list[Mss] = []

    def step(
        self,
        ctx: MainContext,
        in_kz: bool,
        pv_h: float,
        pv_l: float,
        show_mss: bool,
        mss_len: int,
        mss_display: str,
        mss_text: bool,
    ) -> None:
        if not isnan(pv_h):
            self.pp_h = pv_h
            self.pp_hx = False
            self.pp_ht = ctx.time[mss_len]
        if not isnan(pv_l):
            self.pp_l = pv_l
            self.pp_lx = False
            self.pp_lt = ctx.time[mss_len]

        if not in_kz:
            self.pp_l = 0.0
            self.pp_h = 1000000000.0
            self.shift = 0
            self.b_mss.clear()
            self.a_mss.clear()
            return

        if not show_mss:
            return

        c1 = ctx.close[1]
        t1 = ctx.time[1]

        # Bullish CHoCH
        if c1 > self.pp_h and not self.pp_hx:
            self.pp_hx = True
            if self.shift == -1 or self.shift == 0:
                if mss_display != 'First' or len(self.b_mss) < 1:
                    ln = LineSegment(
                        AbsolutePosition(self.pp_ht, self.pp_h),
                        AbsolutePosition(t1, self.pp_h),
                        color=self.palette.mss_bull,
                    )
                    lb = LabelAbs(
                        'CHoCH',
                        AbsolutePosition(self.pp_ht, self.pp_h),
                        font_size=9,
                        text_color=self.palette.mss_bull,
                        bg_color=color.TRANSPARENT,
                    )
                    ctx.chart.draw(ln)
                    if mss_text:
                        ctx.chart.draw(lb)
                    self.b_mss.insert(0, Mss(ln, lb))
                if len(self.b_mss) > 1 and mss_display == 'Last':
                    old = self.b_mss.pop()
                    ctx.chart.erase(old.ln)
                    ctx.chart.erase(old.txt)
            self.shift = 1

        # Bearish CHoCH
        if c1 < self.pp_l and not self.pp_lx:
            self.pp_lx = True
            if self.shift == 1 or self.shift == 0:
                if mss_display != 'First' or len(self.a_mss) < 1:
                    ln2 = LineSegment(
                        AbsolutePosition(self.pp_lt, self.pp_l),
                        AbsolutePosition(t1, self.pp_l),
                        color=self.palette.mss_bear,
                    )
                    lb2 = LabelAbs(
                        'CHoCH',
                        AbsolutePosition(self.pp_lt, self.pp_l),
                        font_size=9,
                        text_color=self.palette.mss_bear,
                        bg_color=color.TRANSPARENT,
                        callout_position=callout_position.BOTTOM_RIGHT,
                    )
                    ctx.chart.draw(ln2)
                    if mss_text:
                        ctx.chart.draw(lb2)
                    self.a_mss.insert(0, Mss(ln2, lb2))
                if len(self.a_mss) > 1 and mss_display == 'Last':
                    old2 = self.a_mss.pop()
                    ctx.chart.erase(old2.ln)
                    ctx.chart.erase(old2.txt)
            self.shift = -1
