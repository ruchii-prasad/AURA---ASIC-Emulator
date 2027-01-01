"""Protocol programs, fourth set. Firmware only: they run on the frozen chip and on V2. Checked by tb/test_protocols4.py."""
from protocols2 import *
# ================ 1, 2. infrared with any unit and carrier: RC5 (889 us, 36 kHz) and RC6 (444 us, 36 kHz). Pin 0 LED, pin 1 the unit's value, read back by JPIN
def ir_units(b, clk, unit_us, carrier=36000):
    """One byte per unit: 0xFF = carrier for the whole unit, 0 = dark."""
    U = 4 * round(clk * unit_us * 1e-6 / 4); H = round(clk / carrier / 2); w = 16; n = (U - w - 8) // (2 * H); assert n < 256
    return prog(b, [setp(3, 0), 's', pull(), out(1), wdl(w), jpin(1, 1, 'm')] + wait(U - w - 8) + [jmp('s'),
                'm', ldx(n), 'c', setp(1, 1), wdl(H), setp(1, 0), wdl(H), djnz('c')] + wait(U - w - 2 * H * n - 8) + [jmp('s')])
def rc5(addr, cmd, toggle=0):
    b = [1, 1, toggle] + [addr >> i & 1 for i in range(4, -1, -1)] + [cmd >> i & 1 for i in range(5, -1, -1)]; return [255 * u for x in b for u in (1 - x, x)] + [0] * 3
def rc6(addr, data, toggle=0):
    o = [1] * 6 + [0] * 2
    for x in [1, 0, 0, 0]: o += [x, 1 - x]
    o += [toggle] * 2 + [1 - toggle] * 2
    for v in (addr, data):
        for i in range(7, -1, -1): x = v >> i & 1; o += [x, 1 - x]
    return [255 * u for u in o + [0] * 8]
# ================ 3. Microwire: 93C46 EEPROM, 16-bit words. Output and input on separate wires, one direction at a time. Pins 0 SK, 1 DI, 2 DO, 3 CS
def microwire_read(b, H):
    """Send mw_address(a): start bit, read command, 6 address bits. Reply: 2 bytes, high byte first."""
    ck = [wdl(H), setp(1, 1, tag=CLOCK), wdl(H), setp(1, 0)]; rd = lambda l: [ldx(8), l, wdl(H), setp(1, 1, tag=CLOCK), wdl(H), inp(2, 1), setp(1, 0), djnz(l), push()]
    return prog(b, [setp(11, 0), 's', pull(), setp(8, 8), ldx(8), 'a', out(1, 1, tag=DATA)] + ck + [djnz('a'), pull(), out(1, 1, tag=DATA)] + ck + [setp(2, 0)] + rd('h') + rd('l') + [wdl(H), setp(8, 0), wdl(4 * H), jmp('s')])
def mw_address(a): return pack([1, 1, 0] + [a >> i & 1 for i in range(5, -1, -1)], 0)
# ================ 4. Modbus RTU on RS-485: one pair of wires for both directions, so the program switches the driver. Pins 0 DI, 1 DE
def rs485_send(b, B, n=8):
    """Driver on, n bytes (8N1), driver off half a bit after the last stop bit. Every Modbus request 1 to 6 has 8 bytes. Use uart_rx_checked in another thread for the answer."""
    p = [setp(3, 1), 's', pull(), setp(2, 2)] + wait(B)
    for i in range(n): p += ([pull()] if i else []) + [setp(1, 0), ldx(8), f'l{i}'] + wait(B) + [out(0, tag=DATA), djnz(f'l{i}')] + wait(B) + [setp(1, 1)] + wait(B)
    return prog(b, p + wait(B // 2) + [setp(2, 0), jmp('s')])
def modbus(d):
    c = 0xFFFF
    for v in d:
        c ^= v
        for _ in range(8): c = c >> 1 ^ (0xA001 if c & 1 else 0)
    return list(d) + [c & 255, c >> 8]
# ================ 5. Maple Bus (Sega Dreamcast): the two wires take turns as clock and data. Pins 0 SDCKA, 1 SDCKB
def maple_send(b, Q, n):
    """Start pattern, n bytes, end pattern. Q = clocks per quarter of two bits, at least 16."""
    assert Q >= 16; a, c = lambda v: [setp(1, v), wdl(Q)], lambda v: [setp(2, 2 * v), wdl(Q)]; p = [setp(3, 3), 's', pull(), wdl(Q)] + a(0) + [ldx(4), 'p'] + c(0) + [setp(2, 2), wdl(Q), djnz('p')] + [setp(1, 1)]
    for i in range(n):
        p += ([pull()] if i else []) + [ldx(4), f'l{i}', out(1, 1), wdl(Q), setp(1, 0), wdl(Q), setp(2, 2), out(0, 1), wdl(Q), setp(2, 0), wdl(Q), setp(1, 1), djnz(f'l{i}')]
    return prog(b, p + [wdl(Q)] + c(1) + c(0) + a(0) + a(1) + a(0) + a(1) + c(1) + [jmp('s')])
def maple_frame(cmd, dst, src=0, data=()):
    f = [len(data) // 4, src, dst, cmd] + list(data); x = 0
    for v in f: x ^= v
    return f + [x]
# ================ 6. PT2262 remote controls: three-valued bits. Runs on the line program `line`, one byte per code bit
def pt2262(code):
    """12 characters out of 0, 1 and f (pin left open)"""
    return [{'0': 0x88, '1': 0xEE, 'f': 0x8E}[c] for c in code] + [0x80, 0, 0, 0]
# ================ 7. DShot: motor controllers of drones. The pulse width carries the bit, 16 bits without a step between the two bytes. Pin 0
def dshot(b, clk, kbit=600):
    B = 4 * round(clk / kbit / 4e3); h = round(B * .375)
    bit = [setp(1, 1), wdl(h + 4), out(0, 1, tag=DATA), wdl(h), setp(1, 0)]; rest = B - 2 * h - 4                # between T and the rising edge lies one more slot than between T and the other edges, hence + 4
    return prog(b, [setp(1, 0), 's', pull(), ldx(7), 'a'] + bit + [wdl(rest), djnz('a')] + bit + [wdl(rest - 4), pull(), ldx(7), 'b'] + bit + [wdl(rest), djnz('b')] + bit + wait(4 * B) + [jmp('s')])
def dshot_frame(throttle, telemetry=0): v = throttle << 1 | telemetry; v = v << 4 | (v ^ v >> 4 ^ v >> 8) & 15; return [v >> 8, v & 255]
