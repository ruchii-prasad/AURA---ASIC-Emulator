"""AURA Margin Map, targets. A target is everything the engine must know about one protocol and one kind of device.

To add one: subclass Target, fill in the class attributes, write setup(), judge() and edges(), and list it in TARGETS. Nothing else changes.
  thread, stimulus, n_reply   which AURA thread runs the transaction, the bytes it gets, the number of reply bytes
  draws                       tagged pin writes per transaction. Edge numbers and random delays count these
  max_delay                   largest delay that cannot run into the next write of the same pin
  judge(reply)                None if right, else a short reason
  learnable(reply)            the option value that makes this reply the right one, or None if the device did not answer
  edges()                     one dictionary per tagged write: index, label, direction (rising, falling), moves (False: the line already has this level),
                              nominal_clocks (from this edge to its reference at AURA's pads, without delay), reference (what it must precede)
  wrong_bit(index)            the stimulus with this one bit inverted, if that is harmless to send, else None. Used to find edges that cannot be judged
  setups(trace)               edge number -> setup times found in a logic analyser recording, see mm_physical.py
  clear_bus()                 frames that free the device after a hang"""
import hashlib
import aura_frames as F
from aura_asm import *
from bench import load

class Target:
    name = protocol = ""; thread = 0; parameter = None; tagged = DATA; max_delay = 63; learned = None
    def __init__(s, clk_hz, **options): s.clk = clk_hz; s.options = options
    def table(s): return F.choose({s.tagged: 1})
    def setup(s): yield from load(s.program, s.pads, drive=s.drive, table=s.table())
    def clear_bus(s): return; yield
    def config(s):
        """All that is needed to build the same target again."""
        return dict(target=s.name, protocol=s.protocol, options=s.options, clk_hz=s.clk, pads={f"{t}.{p}": v for (t, p), v in s.pads.items()},
                    stimulus=s.stimulus, program_sha256=hashlib.sha256(repr(sorted(s.program.items())).encode()).hexdigest(), **s.derived())
    def derived(s): return {}
    def wrong_bit(s, index): return None

def levels(data, before):
    """(index, bit, previous level) of every data bit, first bit highest. before(byte number) = level of the line just before that byte."""
    for n, v in enumerate(data):
        last = before(n)
        for i in range(8): b = v >> (7 - i) & 1; yield 8 * n + i, b, last; last = b

class I2cEeprom(Target):
    """Random read of one byte: device address, memory address, repeated start, device address + 1, one data byte. Nothing is written."""
    name = "i2c-eeprom"; protocol = "I2C controller"; parameter = "tSU.DAT"; n_reply = 2; drive = ()
    pads = {(0, 0): "uio0", (0, 1): "uio1"}
    def __init__(s, clk_hz, dev=0xA0, mem=0x1234, value=0x5A, address_bytes=2, khz=400):
        super().__init__(clk_hz, dev=dev, mem=mem, value=value, address_bytes=address_bytes, khz=khz)
        s.q = max(8, round(clk_hz / (khz * 1e3) / 4)); s.ab = address_bytes; s.value = value
        s.stimulus = [dev] + ([mem >> 8 & 255] if address_bytes == 2 else []) + [mem & 255, dev | 1]; s.draws = 8 * len(s.stimulus)
        s.program = i2c_read(0, s.q, address_bytes)
        s.max_delay = min(63, 4 * s.q - 8)
    learned = "value"
    def derived(s): return dict(quarter_bit_clocks=s.q)
    def wrong_bit(s, index):
        """Device address and memory address of the writing part: no data byte follows, so nothing is stored. Device address bits are included because some parts also answer at 1011xxx."""
        n = index // 8
        if n >= len(s.stimulus) - 1 or index == 7: return None
        x = list(s.stimulus); x[n] ^= 1 << 7 - index % 8; return x
    def learnable(s, r): return None if r[0] & (1 << len(s.stimulus)) - 1 else r[1]
    def setups(s, trace): return trace.i2c([9] * (len(s.stimulus) - 1), 8)
    channels = ("SCL", "SDA")
    def judge(s, r):
        if r[0] & (1 << len(s.stimulus)) - 1: return "no acknowledge"
        return None if r[1] == s.value else "wrong data"
    def edges(s):
        names = ["device address"] + (["memory address, high"] if s.ab == 2 else []) + ["memory address, low", "device address, read"]
        # After a (repeated) start the line is low. After an acknowledge the device lets go and the pull-up has brought it up
        before = lambda n: 0 if n in (0, len(s.stimulus) - 1) else 1
        return [dict(index=i, label=f"{names[i // 8]}, bit {7 - i % 8}", bit=b, direction="rising" if b else "falling", moves=b != last, nominal_clocks=s.q - 4,
                     reference="SCL released by AURA") for i, b, last in levels(s.stimulus, before)]
    def clear_bus(s):
        """Nine clocks with SDA released, then a stop: a device that is in the middle of a byte lets go of the bus. Fixed waits, so a stuck SCL cannot block it."""
        q = max(16, s.q); p = [setp(3, 0), pull(), setp(2, 0, 1), ldx(9), "l", setp(1, 1, 1), wdl(2 * q), setp(1, 0, 1), wdl(2 * q), djnz("l"),
                               setp(1, 1, 1), wdl(q), setp(2, 2, 1), wdl(q), setp(1, 0, 1), wdl(q), setp(2, 0, 1), wdl(2 * q), push(), "e", jmp("e")]
        yield from load(prog(0, p), s.pads); yield F.send(0, [0])
        for _ in range(40):
            if F.parse_status((yield F.status(0)))["rx_level"]: return

class SpiFlash(Target):
    """Identity read (0x9F) of a serial flash, mode 0. The eight command bits are tested."""
    name = "spi-flash"; protocol = "SPI controller, mode 0"; parameter = "tDVCH"; thread = 2; n_reply = 4; draws = 32; stimulus = [0x9F, 0, 0, 0]; drive = ()
    pads = {(2, 0): "uo1", (2, 1): "uo2", (2, 2): "ui1", (2, 3): "uo3"}
    def __init__(s, clk_hz, identity="000000", half=12):
        super().__init__(clk_hz, identity=identity, half=half); s.h = half; s.good = list(bytes.fromhex(identity)); s.program = spi_frame(256, half, 4)
        if len(s.good) != 3: raise ValueError("identity: give the three bytes from the part's datasheet, for example ef4016")
        s.max_delay = min(63, 2 * half)
    learned = "identity"
    def derived(s): return dict(half_bit_clocks=s.h)
    def learnable(s, r): return None if set(r[1:]) in ({0}, {255}) else bytes(r[1:]).hex()
    def setups(s, trace): return trace.spi(8)
    channels = ("SCK", "MOSI", "CS")
    def judge(s, r): return None if r[1:] == s.good else "wrong identity"
    def edges(s):
        return [dict(index=i, label=f"command, bit {7 - i}", bit=b, direction="rising" if b else "falling", moves=b != last, nominal_clocks=s.h - 4, reference="SCK rising")
                for i, b, last in levels(s.stimulus[:1], lambda n: 0)]

TARGETS = {t.name: t for t in (I2cEeprom, SpiFlash)}
def build(config):
    """A target from a saved configuration."""
    return TARGETS[config["target"]](config["clk_hz"], **config["options"])
