// Serial frames: one length byte N (1-255), then N bytes. They are sent as one SPI frame, and N reply bytes come back.
// SCK = clk/16. DIV = clk / baud rate.
`default_nettype none
module uart_spi_bridge #(parameter DIV=54) (input wire clk, rst, rx, output reg tx, output reg sck, mosi, csn, input wire miso);
  localparam W=$clog2(DIV);
  reg [2:0] r; reg [W:0] rc; reg [3:0] rb; reg [7:0] rs, rd; reg rv;
  always @(posedge clk) begin r<={r[1:0],rx}; rv<=0;
    if (rst) rb<=0;
    else if (rb==0) begin if (r[2]&&!r[1]) begin rb<=1; rc<=DIV/2; end end
    else if (rc!=0) rc<=rc-1'b1;
    else begin rc<=DIV-1; rb<=rb+1'b1;
      if (rb==1) begin if (r[1]) rb<=0; end
      else if (rb<=9) rs<={r[1],rs[7:1]};
      else begin rb<=0; if (r[1]) begin rd<=rs; rv<=1; end end end
  end
  // queues are 16 bytes of plain registers: SPI is faster than the serial line, so they stay almost empty. No block RAM
  (* ram_style="logic", mem2reg *) reg [7:0] im[0:15]; (* ram_style="logic", mem2reg *) reg [7:0] om[0:15]; reg [3:0] iw, ir, ow, orr; reg [7:0] left, iq, oq; reg [7:0] sh; reg [3:0] st; reg [2:0] bc; reg [3:0] pc;
  always @(posedge clk) begin if (rv) im[iw]<=rd; iq<=im[ir]; oq<=om[orr]; end
  reg wr; reg [7:0] wd; always @(posedge clk) if (wr) om[ow]<=wd;
  always @(posedge clk) begin wr<=0; if (wr) ow<=ow+1'b1; if (rv) iw<=iw+1'b1;
    if (rst) begin iw<=0; ir<=0; ow<=0; st<=0; sck<=0; csn<=1; mosi<=0; end
    else case (st)
      0: if (iw!=ir) st<=1;                               // length byte present
      1: st<=2;
      2: begin left<=iq; ir<=ir+1'b1; st<=(iq==0)?0:3; end
      3: begin csn<=0; pc<=0; st<=4; end
      4: if (iw!=ir) st<=5;                               // wait for the next byte of the frame
      5: st<=6;
      6: begin sh<=iq; mosi<=iq[7]; ir<=ir+1'b1; bc<=0; pc<=0; st<=7; end
      7: begin pc<=pc+1'b1; if (pc==7) begin sck<=1; sh<={sh[6:0],miso}; end  // sample as SCK rises (mode 0); AURA may change MISO 6 clocks later
           if (pc==15) begin sck<=0; mosi<=sh[7]; bc<=bc+1'b1; if (bc==7) begin wd<=sh; wr<=1; left<=left-1'b1; st<=(left==1)?8:4; end end end
      8: begin pc<=pc+1'b1; if (pc==15) begin csn<=1; st<=9; end end
      9: begin pc<=pc+1'b1; if (pc==15) st<=0; end
      default: st<=0;
    endcase
  end
  reg [W:0] tc; reg [3:0] tb; reg [8:0] ts; reg [1:0] tp;
  always @(posedge clk) if (rst) begin tx<=1; tb<=0; tp<=0; orr<=0; tc<=0; end
    else if (tb!=0) begin if (tc!=0) tc<=tc-1'b1; else begin tc<=DIV-1; tx<=ts[0]; ts<={1'b1,ts[8:1]}; tb<=tb-1'b1; end end
    else if (tc!=0) tc<=tc-1'b1;
    else case (tp) 0: if (ow!=orr) tp<=1; 1: tp<=2; default: begin ts<={oq,1'b0}; tb<=10; tc<=0; orr<=orr+1'b1; tp<=0; end endcase
endmodule
`default_nettype wire
