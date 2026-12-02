"""Fair Value Gaps (FVG) detection, extension, and mitigation."""

from dataclasses import dataclass
from indie import MainContext
from indie.drawings import Rectangle, LabelAbs

from .drawings import Palette, new_rect, new_label, draw_zone


@dataclass
class Fvg:
    """State and drawings for one Fair Value Gap."""
    top: float
    btm: float
    t0: float
    box: Rectangle
    txt: LabelAbs
    live: bool


class FairValueGapManager:
    """Detects ATR-filtered Fair Value Gaps inside killzones and manages mitigation."""

    def __init__(self, palette: Palette) -> None:
        self.palette = palette
        self.fx_b = True
        self.fx_a = True
        self.b_fvg: list[Fvg] = []
        self.a_fvg: list[Fvg] = []

    def step(
        self,
        ctx: MainContext,
        in_kz: bool,
        kz_start: bool,
        atr_thresh: float,
        fvg_remove: bool,
        fvg_extend: bool,
        fvg_display: str,
        fvg_text: bool,
    ) -> None:
        if kz_start:
            self.fx_b = True
            self.fx_a = True
            if fvg_extend:
                self.b_fvg.clear()
                self.a_fvg.clear()

        h = ctx.high[0]
        l = ctx.low[0]
        c1 = ctx.close[1]
        h1 = ctx.high[1]
        l1 = ctx.low[1]
        h2 = ctx.high[2]
        l2 = ctx.low[2]
        t = ctx.time[0]

        if in_kz:
            # Bullish FVG
            bull_g0 = l > h1
            bull_g1 = l1 > h2
            if (l - h2) > atr_thresh and l > h2 and c1 > h2 and not (bull_g0 or bull_g1) and self.fx_b:
                f = Fvg(l, h2, ctx.time[1], new_rect(), new_label(), True)
                self.b_fvg.insert(0, f)
                draw_zone(ctx, f.box, f.txt, f.t0, f.top, t, f.btm, self.palette.fvg_bull, fvg_text, 'FVG')
                if fvg_display == 'First':
                    self.fx_b = False
                if len(self.b_fvg) > 1 and fvg_display == 'Last':
                    old = self.b_fvg.pop()
                    ctx.chart.erase(old.box)
                    ctx.chart.erase(old.txt)

            # Bearish FVG
            bear_g0 = h < l1
            bear_g1 = h1 < l2
            if (l2 - h) > atr_thresh and h < l2 and c1 < l2 and not (bear_g0 or bear_g1) and self.fx_a:
                g = Fvg(l2, h, ctx.time[1], new_rect(), new_label(), True)
                self.a_fvg.insert(0, g)
                draw_zone(ctx, g.box, g.txt, g.t0, g.top, t, g.btm, self.palette.fvg_bear, fvg_text, 'FVG')
                if fvg_display == 'First':
                    self.fx_a = False
                if len(self.a_fvg) > 1 and fvg_display == 'Last':
                    old2 = self.a_fvg.pop()
                    ctx.chart.erase(old2.box)
                    ctx.chart.erase(old2.txt)

        if fvg_extend or in_kz:
            for i in range(len(self.b_fvg) - 1, -1, -1):
                fb = self.b_fvg[i]
                if fb.live:
                    if l < fb.btm:
                        if fvg_remove:
                            ctx.chart.erase(fb.box)
                            ctx.chart.erase(fb.txt)
                        else:
                            draw_zone(ctx, fb.box, fb.txt, fb.t0, fb.top, t, fb.btm, self.palette.fvg_bull, fvg_text, 'FVG')
                        fb.live = False
                    else:
                        draw_zone(ctx, fb.box, fb.txt, fb.t0, fb.top, t, fb.btm, self.palette.fvg_bull, fvg_text, 'FVG')

            for j in range(len(self.a_fvg) - 1, -1, -1):
                fa = self.a_fvg[j]
                if fa.live:
                    if h > fa.top:
                        if fvg_remove:
                            ctx.chart.erase(fa.box)
                            ctx.chart.erase(fa.txt)
                        else:
                            draw_zone(ctx, fa.box, fa.txt, fa.t0, fa.top, t, fa.btm, self.palette.fvg_bear, fvg_text, 'FVG')
                        fa.live = False
                    else:
                        draw_zone(ctx, fa.box, fa.txt, fa.t0, fa.top, t, fa.btm, self.palette.fvg_bear, fvg_text, 'FVG')
        else:
            self.b_fvg.clear()
            self.a_fvg.clear()
