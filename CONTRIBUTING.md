# Contributing

Bug reports, questions and measurements on real devices are welcome.

## The RTL is close to a freeze

Until the design is submitted, RTL changes are accepted only for a failed official check, a wrong result on the FPGA, or missed timing. No new instruction, mode, table field or pin function will be added. See [docs/FREEZE.md](docs/FREEZE.md). Programs, host software, tests and documents can still change.

## Before you open a pull request

1. Set up the tools as described in [docs/BUILD.md](docs/BUILD.md).
2. Run `make test`.
3. For a change in `rtl/`, also run `make prove equiv mutate synth gates`, and report the area before and after.
4. For a new feature, add a test, and a planted bug in `scripts/mutate.py` that the test catches.

## Reporting results

Always say which kind of evidence a number has: simulated, proved, synthesised, trial layout, measured on an FPGA, or signed off. Do not mix them. Include the command, the commit and the log. A measurement on a device also needs the part number, supply voltage, pull-ups and clock.

## Style

- Verilog-2005 with `` `default_nettype none ``, one clock and synchronous reset.
- One loop variable per `always` block.
- Comments explain why, not what.

Contributions are licensed under Apache-2.0, like the rest of the project.
