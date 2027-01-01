"""Tests that Tiny Tapeout's workflows run, on the RTL and on the final gate-level netlist, through the chip's pins only."""
import sys,pathlib; sys.path[:0]=[str(pathlib.Path(__file__).resolve().parent),str(pathlib.Path(__file__).resolve().parent.parent/"host")]
from test_chip import h1_identity_and_status,h4_live_delay_sweep,h6_queues,h9_queue_order_and_unconnected_pads,h10_pad_to_pad_reaction
from test_demo import m1_programs_talk_to_the_models
from test_xfer_chip import y1_four_spi_at_once      # V2 shift engines, on the netlist too
