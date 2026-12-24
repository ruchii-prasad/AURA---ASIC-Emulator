# Rollback

Version 7 is the baseline. There are four ways back, from fastest to most complete.

| Way | How | Evidence |
|---|---|---|
| At run time | Never write table address 7. Reset clears both modes | `scripts/equiv.sh idle` proves the circuit then equals Version 7 |
| At build time | `EXT=0` on the top module. The extra flip-flops are not built | `scripts/equiv.sh off` proves equality |
| In git, before the extension | `git checkout v7-integrated` | All tests passed at that tag |
| In git, before integration | `git checkout baseline-v7` | Exact copy of the optimization study |

Drop the extension (`EXT=0`) if any of these happens:

1. The FPGA shows any untagged edge that moves, or a chosen edge that is not the only one to move.
2. Layout with the extension misses 60 MHz at the slow corner and `EXT=0` meets it.
3. Bench work on two real parts gives no result that Version 7 with host sweeps could not give.

Drop the whole overlay only under the stop rules in the novelty report. The core without it is `OVERLAY=0` in `baseline/`.
