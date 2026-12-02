# indie:lang_version = 5
# ICT Killzones Toolkit - Modular study version of the LuxAlgo Pine v5 Indie port.
# Original work (c) LuxAlgo, licensed CC BY-NC-SA 4.0
# https://creativecommons.org/licenses/by-nc-sa/4.0/
# This derivative keeps the same licence: attribution, non-commercial, share-alike.

from math import isnan
from indie import indicator, param, MainContext
from indie.algorithms import Atr, Highest, Lowest, PivotHighLow

from .drawings import default_palette
from .killzones import KillzoneManager
from .open_price import OpenPriceManager
from .order_blocks import OrderBlockManager
from .market_structure import MarketStructureManager
from .fair_value_gaps import FairValueGapManager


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
    """Thin per-bar orchestrator delegating each ICT feature to its own manager class."""

    def __init__(self):
        palette = default_palette()
        self.killzones = KillzoneManager(palette)
        self.open_price = OpenPriceManager(palette)
        self.order_blocks = OrderBlockManager(palette)
        self.market_structure = MarketStructureManager(palette)
        self.fvgs = FairValueGapManager(palette)

    def pre_calc(self):
        # history depth needed by OB / FVG look-backs (Pine: max_bars_back = 500)
        self.open.request_size(600)
        self.high.request_size(600)
        self.low.request_size(600)
        self.close.request_size(600)
        self.time.request_size(600)

    def calc(
        self, show_asia, asia_session, show_london, london_session, show_nyam, nyam_session,
        show_nypm, nypm_session, tz, kz_lines, kz_mean, kz_extend, kz_labels, max_tf, open_of,
        open_label, show_ob, show_bb, swing_len, mit_price, use_body, remove_mit, extend_obb,
        obb_display, obb_text, show_mss, mss_len, mss_display, mss_text, show_fvg, fvg_width,
        fvg_remove, fvg_extend, fvg_display, fvg_text,
    ):
        # 1. Built-in algorithms must run on every tick (even unclosed bars)
        atr_s = Atr.new(144)
        hi_n = Highest.new(self.high, swing_len)
        lo_n = Lowest.new(self.low, swing_len)
        ph_s, ph_unused = PivotHighLow.new(self.high, mss_len, mss_len)
        pl_unused, pl_s = PivotHighLow.new(self.low, mss_len, mss_len)

        # 2. Only advance drawings and state on closed bars
        if not self.is_closed_bar:
            return

        # 3. Initialize schedules once & evaluate timeframe filter
        self.killzones.ensure_schedules(asia_session, london_session, nyam_session, nypm_session, tz)
        tfs = self.time_frame.to_seconds()
        tf_ok = tfs < 86400 and tfs <= max_tf * 60

        # 4. Killzones
        in_kz, kz_start = self.killzones.step(
            self, tf_ok, show_asia, show_london, show_nyam, show_nypm,
            kz_lines, kz_mean, kz_extend, kz_labels, open_of == 'Killzones', open_label,
        )

        # 5. Day / Week / Month Open Price
        if tf_ok and (open_of == 'the Day' or open_of == 'the Week' or open_of == 'the Month'):
            self.open_price.step(self, open_of, open_label)

        # 6. Swings & Order / Breaker Blocks
        self.order_blocks.update_swings(self, swing_len, hi_n[0], lo_n[0])
        if show_ob or show_bb:
            self.order_blocks.step(
                self, in_kz, kz_start, show_ob, show_bb, mit_price,
                use_body, remove_mit, extend_obb, obb_display, obb_text,
            )

        # 7. Market Structure Shifts (CHoCH)
        self.market_structure.step(
            self, in_kz, ph_s[0], pl_s[0], show_mss, mss_len, mss_display, mss_text,
        )

        # 8. Fair Value Gaps (FVG)
        if show_fvg:
            atr_v = atr_s[0]
            if isnan(atr_v):
                atr_v = 0.0
            self.fvgs.step(
                self, in_kz, kz_start, atr_v * fvg_width,
                fvg_remove, fvg_extend, fvg_display, fvg_text,
            )
        return
