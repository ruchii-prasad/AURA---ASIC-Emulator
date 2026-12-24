# Sources of truth

First 12 digits of SHA-256. Run `sha256sum <file>` to check.

| File | SHA-256 | Role |
|---|---|---|
| `rtl/tt_um_aura.v` | `467cb9783a4e` | New top level |
| `rtl/aura_host.v` | `6dc8be406c12` | New host port |
| `rtl/aura_gpio.v` | `71adee92ee72` | New pin map |
| `rtl/aura_fifo.v` | `cb04981ea2e4` | New queue |
| `rtl/aura_core.v` | `5f206aa9659e` | Version 7 core, old delay logic removed |
| `rtl/aura_exec.v` | `032403d576e4` | Unchanged since the overlay prototype |
| `rtl/aura_overlay.v` | `60e398e3f0b4` | Version 7 plus the optional extension |
| `rtl/pinsync.v` | `927460b9dc4a` | Option added: first flop at the pads |
| `rtl/imem.v` | `ee8a18ed141e` | Unchanged since AURA mini |
| `baseline/aura_core.v` | `9c36161d42d6` | Core of the study, all overlay versions |
| `baseline/overlay_perpin.v` | `9ded7c07ed25` | Original overlay (STYLE 1) |
| `baseline/overlay_slot.v` | `f12bdd9329f7` | Version 7 as measured in the optimization report |
| `formal/props.vh` | `366187a10e8b` | Proof properties |
| `tb/model.py` | `17f653650b44` | Golden model |
| `ihp/sg13cmos5l_stdcell_typ_1p20V_25C.lib` | `34163f3e7de9` | IHP cells, commit e73adb4 |
| `ihp/sg13cmos5l_stdcell_slow_1p08V_125C.lib` | `3ee222c580ba` | IHP cells, slow |
| `ihp/RM_IHPSG13_1P_512x16_c2_bm_bist_slow_1p08V_125C.lib` | `cacb40bf9fd2` | IHP SRAM timing, slow |
