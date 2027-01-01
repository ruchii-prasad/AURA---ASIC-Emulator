"""One entry per protocol. v_pipeline.py runs every entry through the same steps.
  prog, tx      what AURA runs and what the host sends            rec        pins to record, one channel each
  dec, ann      sigrok decoders and annotations                   want       text written by hand from the intended message
  wave          recorded pin against a waveform from reference.py  limits     pulse widths, set-up and hold, in ns, from the specification
  second        second decoder from reference.py                  bad        a broken variant that every judge able to see it must reject
  known         reason why an entry fails today. It is reported, not hidden, and an unexpected pass is an error"""
import reference as ref
from programs import *
P = {}
def add(name, **k): assert name not in P; P[name] = k
po = lambda i: lambda b: b.po >> i & 1
pin = lambda i: lambda b: b.pin >> i & 1
bus = lambda i: lambda b: b.bus >> i & 1
def serial(baud, data, tol=.02): return lambda d, clk: ref.compare_chars(d, 0, data, clk, tol * clk / baud, baud=baud)      # tolerance: 2% of a bit per character
def line_(segs, tol=1): return lambda d, clk: ref.compare(d, 0, segs, clk, tol)
# ================ required protocols
T = [0x41, 0x55, 0x00, 0xFF]
add('UART 8N1 at 115200', clk=60e6, prog=lambda: uart_tx(0, 521), tx=T, rec=[po(0)], run=521 * 48, dec='uart:rx=0:baudrate=115200', ann='uart=rx-data', want=['41', '55', '00', 'FF'],
    wave=serial(115200, T), second=lambda d, clk: ref.read_uart(d, 0, clk, 115200) == T, bad=dict(prog=lambda: uart_tx(0, 560)))
for m in range(4):                                                                                    # SPI has no common limits. 100 ns high, low, set-up and hold suit parts rated 5 MHz
    X = [0xA5, 0x3C, 0x01]
    add(f'SPI mode {m}', clk=60e6, prog=lambda m=m: spi_mode(0, 14, m, 3), tx=X, dev='spi_not', rec=[po(0), po(1), pin(2), po(3)], run=3000, dec=f'spi:clk=0:mosi=1:miso=2:cs=3:cpol={m >> 1}:cpha={m & 1}', ann='spi=mosi-data:miso-data', want=['5A', 'A5', 'C3', '3C', 'FE', '01'], sort=1, reply=[0x5A, 0xC3, 0xFE],
        limits=dict(clock=lambda d, clk: ref.widths(d, 0, clk, dict(high=(100, None), low=(100, None))), data=lambda d, clk, m=m: ref.setup_hold(d, 0, 1, clk, 100, 100, rising=m in (0, 3), when=lambda x: not x >> 3 & 1)),
        second=lambda d, clk, m=m: ref.read_spi(d, 0, 1, 3, m) == X, bad=dict(tx=[0xA5, 0x3D, 0x01]))
add('I2C controller, 100 kHz', clk=60e6, prog=lambda: i2c_write(0, 146), tx=[0xA0, 0x12, 0x34], dev='i2c_ack', rec=[bus(0), bus(1)], run=24000, dec='i2c:scl=0:sda=1', ann='i2c=addr-data', want=['Start', 'Write', 'Address write: 50', 'ACK', 'Data write: 12', 'ACK', 'Data write: 34', 'ACK', 'Stop'],
    limits=dict(scl=lambda d, clk: ref.widths(d, 0, clk, dict(high=(4000, None), low=(4700, None)))), bad=dict(dev='i2c_deaf'))                                        # UM10204, standard mode
# ================ others in the repository that had only own models
add('1-Wire', clk=4e6, prog=lambda: onewire(0, 4), tx=[0, 0xCC, 0x44], dev='ow_present', rec=[bus(0)], run=4 * 2600, dec='onewire_link:owr=0,onewire_network', ann='onewire_link=reset:presence,onewire_network', want=['Reset', 'Presence: true', "ROM command: 0xcc 'Skip ROM'", 'Data: 0x44'], loose=1, bad=dict(dev='ow_absent'))
LED = [0x12, 0x34, 0x56, 0xFF, 0x00, 0x80]
add('WS2812', clk=60e6, prog=lambda: ws2812(0, 60e6), tx=LED, rec=[po(0)], run=10000, dec='rgb_led_ws281x:din=0', ann='rgb_led_ws281x=rgb', want=['#341256', '#00ff80'], second=lambda d, clk: ref.read_ws2812(d, 0, clk) == LED,
    limits=dict(pulses=lambda d, clk: ref.widths(d, 0, clk, dict(high=(250, 950), low=(300, 1000)), ignore_low_over=40000)), known='low time at byte ends is over 1000 ns and sigrok misreads a bit; fix proposed, not applied', bad=dict(tx=[0x12, 0x35] + LED[2:]))
# ================ new on the frozen hardware
S = [(0x123456 + i, 0x0ABCDE - i) for i in range(6)]
add('S/PDIF 48 kHz', clk=49.152e6, prog=lambda: txk(0, 8, 0), tx=lambda: pack(spdif(S), 0), rec=[po(0)], run=8 * 8 * 100, dec='spdif:data=0', ann=None, want=['Audio 0xabcde', 'Audio 0x123457', 'Audio 0xabcdd', 'Audio 0x123458', 'Audio 0xabcdc'], trim=8, loose=1,
    wave=lambda d, clk: ref.compare(d, 0, ref.spdif_line(S, 48000), clk, 0), bad=dict(tx=lambda: [x ^ (16 if i == 21 else 0) for i, x in enumerate(pack(spdif(S), 0))]))
add('RC-5 infrared, envelope', clk=1e6, prog=lambda: line(0, 888, 1), tx=lambda: pack([1] * 4 + rc5(5, 35) + [1] * 4), rec=[po(0)], run=888 * 44, dec='ir_rc5:ir=0', ann='ir_rc5=address:command', want=['Address: 5 (Video cassette recorder 1)', 'Command: 35'], loose=1,
    wave=line_(ref.rc5_detector(5, 35, 0), 30), bad=dict(tx=lambda: pack([1] * 4 + rc5(5, 34) + [1] * 4)))                                                            # 888 for 889 us, adds up over 14 bits
add('RC-6 infrared, envelope', clk=1e6, prog=lambda: line(0, 444, 1), tx=lambda: pack([1] * 4 + [1 - x for x in rc6(4, 12)] + [1] * 16), rec=[po(0)], run=444 * 90, dec='ir_rc6:ir=0', ann='ir_rc6=address:command', want=['Address: 04', 'Data: 0C'], loose=1,
    wave=line_(ref.rc6_detector(4, 12), 30), bad=dict(tx=lambda: pack([1] * 4 + [1 - x for x in rc6(4, 13)] + [1] * 16)))
M = [0x90, 60, 100, 0x80, 60, 0]
add('MIDI', clk=60e6, prog=lambda: uart_tx(0, 1920), tx=M, rec=[po(0)], run=1920 * 75, dec='uart:rx=0:baudrate=31250,midi', ann='midi=text-verbose', want=["note on (note = 60 'C4', velocity = 100)", "note off (note = 60 'C4', velocity = 0)"], loose=1,
    wave=serial(31250, M), second=lambda d, clk: ref.read_uart(d, 0, clk, 31250) == M, bad=dict(tx=[0x90, 61, 100, 0x80, 60, 0]))
MB = [1, 3, 0, 0x10, 0, 2, 0xC5, 0xCE]                                                                # CRC checked by sigrok
add('Modbus RTU request', clk=10e6, prog=lambda: uart_tx(0, 1042), tx=lambda: MB[:6] + crc_modbus(MB[:6]), rec=[po(0)], run=1042 * 130, dec='uart:tx=0:baudrate=9600,modbus:cschannel=TX', ann='modbus=cs', want=['Slave ID: 1', 'Function 3', 'CRC correct'], loose=1,
    wave=serial(9600, MB), second=lambda d, clk: ref.read_uart(d, 0, clk, 9600) == MB, bad=dict(tx=MB[:7] + [0xCF]))
add('Microwire EEPROM read', clk=10e6, prog=lambda: microwire(0, 20, 1, 2), tx=[0x80 | 0x15], dev='mw_rom', rec=[po(3), po(0), po(1), pin(2)], run=3000, dec='microwire:cs=0:sk=1:si=2:so=3,eeprom93xx:addresssize=6:wordsize=16', ann='eeprom93xx', want=['Read word', 'Address: 0x0015', 'Data: 0xbeef'], loose=1, reply=[0xBE, 0xEF],
    limits=dict(clock=lambda d, clk: ref.widths(d, 1, clk, dict(high=(250, None), low=(250, None)))), bad=dict(tx=[0x80 | 0x14]))
D8 = [0x12, 0x34, 0x56, 0x78, 0x9A, 0xBC, 0xDE, 0xF0]
add('TDM audio, 4 x 16 bit', clk=60e6, prog=lambda: tdm(0, 16, 8), tx=D8 * 2, rec=[po(0), po(1), po(2)], run=8000, dec='tdm_audio:clock=0:frame=1:data=2:bps=16:channels=4', ann='tdm_audio', want=['Channel 1: 1234', 'Channel 2: 5678', 'Channel 3: 9abc', 'Channel 4: def0'], loose=1,
    limits=dict(data=lambda d, clk: ref.setup_hold(d, 0, 2, clk, 100, 100), frame=lambda d, clk: ref.setup_hold(d, 0, 1, clk, 100, 100)), bad=dict(tx=(D8[:3] + [0x79] + D8[4:]) * 2))
add('Servo PWM', clk=1e6, prog=lambda: servo_n(0, 1e6, 125), tx=[1, 1, 1, 1], rec=[po(0)], run=82000, dec='pwm:data=0', ann='pwm=duty-cycle', want=['7.500000%', '7.500000%'], loose=1, wave=line_(ref.servo_line(1500, 4), 0), bad=dict(prog=lambda: servo_n(0, 1e6, 135)))
add('FlexRay 5 Mbit/s', clk=60e6, prog=lambda: txk(0, 12, 1), tx=lambda: pack(flexray(5, 9, [0xDE, 0xAD])), rec=[po(0)], run=12 * 8 * 40, dec='flexray:channel=0:bitrate=5000000', ann=None, want=['Frame ID: 5', 'Header CRC', 'Cycle: 9', 'Data byte 0: 0xde', 'Data byte 1: 0xad', '(OK)'], loose=1,
    wave=line_(ref.flexray_line(5, 9, [0xDE, 0xAD], 5), 0), bad=dict(tx=lambda: [x ^ (8 if i == 9 else 0) for i, x in enumerate(pack(flexray(5, 9, [0xDE, 0xAD])))]))
add('DSI lighting', clk=1e6, prog=lambda: line(0, 832, 0), tx=lambda: pack([0] * 4 + dsi(0xC4) + [0] * 10, 0), rec=[po(0)], run=832 * 44, dec='dsi:dsi=0', ann='dsi=raw', want=['Data: C4'], loose=1, known='sigrok reads the bits inverted; the line polarity is not settled from a specification', bad=dict(tx=lambda: pack([0] * 4 + dsi(0xC5) + [0] * 10, 0)))
