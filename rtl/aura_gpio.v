// Programmable GPIO map: 20 pads, 16 thread pins (thread k owns 4k..4k+3).
// Each pad stores the number of the thread pin it is connected to.
//   pads 0-7 uio (both directions)   8-14 uo[0..6] (output)   15-18 ui[0..3]   19 ui[7] (input)
// Entry: [3:0] thread pin, [4] connected, [5] uio only: always drive (push-pull).
// Without [5] a uio pad drives only while the thread has set the pin's enable (open drain or turn-around).
// Several pads may show one thread pin. A thread pin with several input pads reads their AND.
// An unconnected thread pin reads 1. An unconnected output pad is 0 and not driven.
`default_nettype none
module aura_gpio (
  input wire clk, rst, we, input wire [4:0] wa, input wire [5:0] wd,
  input wire [15:0] po, oe, output reg [15:0] pin,          // core side; `pin` holds the first synchroniser flop
  input wire [7:0] uio_in, input wire [4:0] ui, output reg [7:0] uio_out, uio_oe, output reg [6:0] uo);
  reg [4:0] m [0:19]; reg [7:0] drv; integer i,v,r,w;     // one loop variable per block
  always @(posedge clk)
    if (rst) begin for (r=0;r<20;r=r+1) m[r]<=0; drv<=0; end
    else if (we && wa<20) begin m[wa]<=wd[4:0]; if (wa<8) drv[wa[2:0]]<=wd[5]; end
  // inputs: pads are captured before the map, so the map can never create a false edge
  reg [12:0] p; always @(posedge clk) p <= {ui,uio_in};
  always @* begin
    pin = 16'hFFFF;
    for (v=0;v<16;v=v+1) begin
      for (i=0;i<8;i=i+1) if (m[i][4] && m[i][3:0]==v[3:0] && !p[i]) pin[v]=0;
      for (i=0;i<5;i=i+1) if (m[15+i][4] && m[15+i][3:0]==v[3:0] && !p[8+i]) pin[v]=0;
    end
  end
  // outputs: registered after the map, so pads change once and on the clock edge
  always @(posedge clk) for (w=0;w<8;w=w+1) begin
    uio_out[w] <= !rst && m[w][4] && po[m[w][3:0]];
    uio_oe[w]  <= !rst && m[w][4] && (drv[w] || oe[m[w][3:0]]);
    if (w<7) uo[w] <= !rst && m[8+w][4] && po[m[8+w][3:0]];
  end
endmodule
`default_nettype wire
