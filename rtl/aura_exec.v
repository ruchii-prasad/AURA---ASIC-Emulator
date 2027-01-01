// aura_exec: combinational execute stage shared by every engine style.
// Takes one thread's state plus one instruction, returns the next state.
// V2: XFER, XRD (opcode 13) and LDO (opcode 14) exist only with XE=1. Otherwise both opcodes do nothing, as before.
`default_nettype none
module aura_exec #(parameter PW = 9, parameter PHASE = 0, parameter GAP = 0, parameter XE = 0) (
  input  wire [15:0]   ir,      // instruction
  input  wire [PW-1:0] pc,
  input  wire [15:0]   t,       // deadline register
  input  wire [15:0]   tgt,     // t + ir[11:0], summed one stage earlier
  input  wire [1:0]    left,    // clocks still to go to tgt, valid when due and not late
  input  wire          late, due, // deadline passed; deadline passed or inside this slot
  input  wire [7:0]    x, osr, isr,
  input  wire [1:0]    ph,      // sub-slot phase (PHASE=1 only)
  input  wire [15:0]   now,     // free-running clock count
  input  wire [3:0]    pin,     // synchronised pins of this thread
  input  wire [11:0]   evp,     // pending events
  input  wire [1:0]    age,     // clocks since the selected edge (PHASE=1)
  input  wire [7:0]    txd,
  input  wire          txv, rxr,
  input  wire          xfree, xrv, // shift engine: can take a byte; has a received byte
  input  wire [7:0]    xq,         // received byte, first bit highest
  output reg  [PW-1:0] n_pc,
  output reg  [15:0]   n_t,
  output reg  [7:0]    n_x, n_osr, n_isr,
  output reg  [1:0]    n_ph,
  output reg  [3:0]    po_m, oe_m, po_v, oe_v, // masked pin writes
  output reg           pop, push,
  output reg           xgo, xtk,   // start a byte; collect a byte
  output reg  [11:0]   evclr,
  output reg  [3:0]    raise
);
  localparam SETP=0, OUT=1, IN=2, WDL=3, WEV=4, LDX=5, DJNZ=6, JMP=7,
             JPIN=8, PULL=9, PUSH=10, RAISE=11, CLR=12, XFER=13, LDO=14;
  wire [3:0]  op     = ir[15:12];
  wire        obit   = ir[2] ? osr[7] : osr[0]; // MSB or LSB first
  wire [15:0] edge_t = PHASE ? now - {14'b0, age} : now;
  wire [15:0] gap    = edge_t - t;               // edge time minus last deadline
  wire [PW-1:0] pc1  = pc + 1'b1;
  always @* begin
    n_pc = pc1; n_t = t; n_x = x; n_osr = osr; n_isr = isr; n_ph = ph;
    po_m = 0; oe_m = 0; po_v = ir[3:0]; oe_v = ir[3:0];
    pop = 0; push = 0; xgo = 0; xtk = 0; evclr = 0; raise = 0;
    case (op)
      SETP: if (ir[8]) oe_m = ir[7:4]; else po_m = ir[7:4];
      OUT: begin
        po_v = {4{obit}}; oe_v = {4{~obit}};    // open-drain: drive only 0
        if (ir[3]) oe_m = 4'b1 << ir[1:0]; else po_m = 4'b1 << ir[1:0];
        n_osr = ir[2] ? {osr[6:0],1'b0} : {1'b0,osr[7:1]};
      end
      IN:   n_isr = ir[2] ? {isr[6:0],pin[ir[1:0]]} : {pin[ir[1:0]],isr[7:1]};
      WDL:  if (due) begin
              n_t = tgt;
              n_ph = (PHASE && !late) ? left : 2'd0;
            end else n_pc = pc;
      WEV:  if (evp[ir[3:0]]) begin
              evclr = 12'b1 << ir[3:0];
              n_t  = edge_t;                         // anchor to the edge itself
              if (GAP && ir[4]) n_isr = |gap[15:8] ? 8'hFF : gap[7:0];
              n_ph = PHASE ? 2'd3 - age : 2'd0;        // constant reaction time
            end else n_pc = pc;
      LDX:  n_x = ir[7:0];
      DJNZ: begin n_x = x - 1'b1; if (x != 8'd1) n_pc = ir[PW-1:0]; end
      JMP:  n_pc = ir[PW-1:0];
      JPIN: if (pin[ir[10:9]] == ir[11]) n_pc = ir[PW-1:0]; // pol[11] pin[10:9] addr[8:0]
      PULL: if (txv) begin n_osr = txd; pop = 1; n_t = now; n_ph = 0; end
            else n_pc = pc;
      PUSH: if (rxr) push = 1; else n_pc = pc;
      RAISE: raise = 4'b1 << ir[1:0];
      CLR:  evclr = 12'b1 << ir[3:0];
      XFER: if (XE) begin
              if (ir[11]) begin                        // XRD: wait for the received byte, same bit order rule as IN
                if (xrv) begin xtk = 1; n_isr = ir[8] ? xq : {xq[0],xq[1],xq[2],xq[3],xq[4],xq[5],xq[6],xq[7]}; end
                else n_pc = pc;
              end else if (xfree) xgo = 1; else n_pc = pc;
            end
      LDO:  if (XE) n_osr = ir[7:0];
      default: ;
    endcase
  end
endmodule
`default_nettype wire
