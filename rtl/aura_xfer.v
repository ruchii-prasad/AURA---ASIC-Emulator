// AURA shift engine (V2). Moves one byte between a thread and its pins with up to one bit per clock.
// The program still decides when a byte starts, what it contains and which line format it has; the engine only repeats the bit.
//   N=4: every thread has its own engine, so threads stay isolated.   N=1: one engine, claimed by the first thread that asks.
//
// Thread pins: 1 data out   0 clock or inverted data   2 data in. The GPIO map takes them to any pad.
// cfg, the low bits of XFER:  [10:9] format  [8] highest bit first  [7] variant  [6:4] bits-1  [3:0] clocks-1
//   format 0: plain, `clocks` per bit, pin 0 untouched             format 1: the same with inverted data on pin 0.
//                                                                Variant = the same data on pin 0 (both wires low: USB end of packet)
//   format 2: clocked, two halves per bit, pin 0 toggles from the level it had. Variant = clock phase (SPI CPHA)
//   format 3: Manchester, two halves per bit, inverted data on pin 0. A 1 is low-high (IEEE 802.3). Variant = the opposite
//
// Start: the first bit reaches the pin 3 clocks after the slot plus the phase, one clock later than a SETP in the same slot.
// One more XFER can wait behind the running one. It then follows without a gap, whatever the bit length.
// Input: data is taken at the end of each bit, as the pad was when this thread's own next edge left the chip.
`default_nettype none
module aura_xfer #(parameter N=4, LAG=4) (               // LAG: clocks from the end of a bit to its sample in `s`
  input wire clk, rst,
  input wire start, take, input wire [1:0] tid, ph, input wire [10:0] cfg, input wire [7:0] d,
  input wire [15:0] s, po,
  output wire [3:0] free,                                // free[t]: thread t may start a byte
  output wire [3:0] rv, output wire [31:0] rq,           // received byte waiting, highest bit = first bit
  output wire [15:0] em, ex);                            // pin writes: mask, value
  wire [7:0] first = cfg[8] ? d : {d[0],d[1],d[2],d[3],d[4],d[5],d[6],d[7]};
  genvar g; generate for (g=0; g<N; g=g+1) begin: e
    // ---- one waiting byte
    reg pv; reg [1:0] pw; reg [9:0] pc; reg [7:0] pd;
    // ---- the running byte
    reg bz, fr, half, idle, fin, vr; reg [1:0] fm; reg [2:0] nb; reg [3:0] h, hc; reg [7:0] sh;
    reg [LAG-1:0] st, sl; reg [6:0] rs; reg [7:0] rb; reg r;
    wire [1:0] th; wire mine;
    if (N==1) begin: one                                 // shared: remember who owns it until its byte is collected
      reg [1:0] o; assign th = o; assign mine = 1'b1;
      always @(posedge clk) if (start) o <= tid;
      wire quiet = !pv && !bz && st==0 && !r;
      assign free = pv ? 4'd0 : quiet ? 4'hF : 4'd1 << o;
      assign rv = {3'd0,r} << o; assign rq = {4{rb}};
    end else begin: own
      assign th = g[1:0]; assign mine = tid==g[1:0];
      assign free[g] = !pv; assign rv[g] = r; assign rq[8*g +: 8] = rb;
    end
    wire eh = hc==0, eb = eh && (half || !fm[1]), last = bz && eb && nb==0;
    wire ld = pv && pw==0 && (!bz || last);
    always @(posedge clk) begin
      if (start && mine) begin pv<=1; pw<=ph; pc<={cfg[10:9],cfg[7:0]}; pd<=first; end
      else begin if (pw!=0) pw<=pw-1'b1; if (ld) pv<=0; end
      fr <= 0; fin <= 0;
      if (ld) begin
        bz<=1; fr<=1; half<=0; {fm,vr,nb,h}<=pc; hc<=pc[3:0]; sh<=pd;
        if (!bz && !fin) idle<=po[{th,2'd0}];            // the clock line rests now; its level is the idle level
      end else if (bz) begin
        if (!eh) hc<=hc-1'b1;
        else begin
          hc<=h; fr<=!last; half<=fm[1] && !half;
          if (eb) begin sh<={sh[6:0],1'b0}; nb<=nb-1'b1; end
          if (last) bz<=0;
        end
      end
      if (last && fm==2'd2 && !vr) fin<=1;               // phase 0 ends on the active level: bring the clock back
      st <= {st[LAG-2:0], bz && eb}; sl <= {sl[LAG-2:0], last};
      if (st[LAG-1]) rs <= sl[LAG-1] ? 7'd0 : {rs[5:0],s[{th,2'd2}]};
      if (sl[LAG-1]) begin rb<={rs,s[{th,2'd2}]}; r<=1; end else if (take && mine) r<=0;
      if (rst) begin pv<=0; bz<=0; fr<=0; fin<=0; st<=0; sl<=0; r<=0; rs<=0; end
    end
    // ---- pins
    wire b  = sh[7] ^ (fm==2'd3 && (half==vr));
    wire c0 = fm==2'd2 ? idle ^ half ^ vr : b ^ !(fm==2'd1 && vr);
    wire [3:0] m = {2'b00, fr && (!half || fm==2'd3), (fr && fm!=0) || fin}, x = {2'b00, b, fr && fm!=0 ? c0 : idle};
    if (N==1) begin: drv1 assign em = {12'd0,m} << {th,2'd0}; assign ex = {12'd0,x} << {th,2'd0}; end
    else begin: drv4 assign em[4*g +: 4] = m; assign ex[4*g +: 4] = x; end
  end endgenerate
endmodule
`default_nettype wire
