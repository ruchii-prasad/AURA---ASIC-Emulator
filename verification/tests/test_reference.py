"""Checks the reference side by itself, without AURA. Plain Python: python3 verification/tests/test_reference.py
Numbers are published check values or frames written out by hand."""
from reference import *
def rec(segs, clk, idle=1, lead=20):
    d = bytearray([idle] * lead); t = 0
    for v, ns in segs: n = round((t + ns) * clk / 1e9) - round(t * clk / 1e9); d += bytes([v]) * n; t += ns
    return d + bytes([segs[-1][0]]) * 4
c = uart_char(0x41, 1e6); assert c == [(0, 1000), (1, 1000), (0, 5000), (1, 1000), (0, 1000), (1, 1000)]                    # 'A': 0 10000010 1
assert uart_char(0x41, 1e6, parity='even')[-1][1] == 1000 and uart_char(0x41, 1e6, parity='odd')[-1][1] == 2000
d = rec(c * 1, 60e6); assert read_uart(d + bytes([1]) * 99, 0, 60e6, 1e6) == [0x41]; assert compare(d, 0, c, 60e6, 0)['ok']
assert not compare(rec(uart_char(0x43, 1e6), 60e6), 0, c, 60e6, 1)['ok'] and not compare(rec(uart_char(0x41, 1.05e6), 60e6), 0, c, 60e6, 6)['ok']
assert compare_chars(d + bytes([1]) * 300 + d, 0, [0x41, 0x41], 60e6, 1, baud=1e6)['ok'] and not compare_chars(d + d, 0, [0x41, 0x42], 60e6, 1, baud=1e6)['ok'] and not compare_chars(d, 0, [0x41, 0x41], 60e6, 1, baud=1e6)['ok']
import reference as r
assert r._remainder(int.from_bytes(b"123456789", "big"), 72, 0x5D6DCB, 24, 0xFEDCBA) == 0x7979BD                          # CRC-24/FLEXRAY-A, catalogue check value
assert r._remainder(int.from_bytes(b"123456789", "big"), 72, 0x385, 11, 0x1A) == 0x5A3                                    # CRC-11/FLEXRAY, catalogue check value
s = spdif_line([(0, 0)], 48000); assert abs(sum(x for _, x in s) - 1e9 / 48000) < 1 and [round(x / 162.76) for _, x in s[:4]] == [3, 1, 1, 3]  # one frame lasts one sample period; preamble B = 11101000
assert sum(x for _, x in rc5_detector(0, 0, 0)) == 14 * 1778000; assert round(sum(x for _, x in rc6_detector(0, 0)) / 444444) == 8 + 2 * 20 + 4
w = [(1, 350), (0, 900), (1, 750), (0, 500)] * 4 + [(1, 10)]; assert read_ws2812(rec(w, 60e6, 0), 0, 60e6) == [0x55]
assert widths(rec(w, 60e6, 0), 0, 60e6, {'high': (250, 850), 'low': (450, 950)})['ok'] and not widths(rec(w, 60e6, 0), 0, 60e6, {'high': (250, 700)})['ok']
q = bytearray()
for bit in (1, 0, 1, 0, 0, 1, 0, 1): q += bytes([bit << 1] * 10 + [bit << 1 | 1] * 10)
q = bytes([0] * 5) + q + bytes([4] * 5); assert read_spi(q, 0, 1, 2, 0) == [0xA5]; assert setup_hold(q, 0, 1, 1e9, 10, 10)['ok'] and not setup_hold(q, 0, 1, 1e9, 11, 10)['ok']
print("reference side: all checks pass")
