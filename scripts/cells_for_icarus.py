"""Icarus 12 ignores the timing checks that drive IHP's delayed_* nets, so flops never see a clock.
This writes a zero-delay copy: each delayed_X is tied straight to X and specify blocks are removed.
Function is unchanged; timing is NOT simulated."""
import re
s=open('ihp/sg13cmos5l_stdcell.v').read()
s=re.sub(r'\bspecify\b.*?\bendspecify\b','',s,flags=re.S)
s=re.sub(r'wire\s+(delayed_\w+(?:\s*,\s*delayed_\w+)*)\s*;',lambda m:'wire '+', '.join(f'{x.strip()} = {x.strip()[8:]}' for x in m[1].split(','))+';',s)
open('build/cells_zero_delay.v','w').write(s)
