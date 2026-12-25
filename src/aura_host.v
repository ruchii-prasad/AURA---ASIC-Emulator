// Host port: SPI target, mode 0, MSB first, sampled by clk (SCK at most clk/8).
// One frame = CSn low, command byte, data bytes. Commands (high nibble; low nibble is an argument):
//   0x0-  control: data [0] run, [1] core reset           0x1-  program: address high, address low, then words (high byte first)
//   0x2k  overlay table address k: base, mask              0x3-  GPIO map: first pad, then one entry per byte
//   0x4t  send bytes to thread t                           0x5t  read: number waiting, then bytes from thread t
//   0x6t  status: {rx waiting[3:0], tx full[3:0]}, {0,tx level t,0,rx level t}, {0,tx dropped,clash,run}, 0xA1
// Program words are accepted only while run=0. Overlay delays and the GPIO map may change while running.
`default_nettype none
module aura_host (
  input wire clk, rst, sck, mosi, csn, output wire miso,
  input wire [1:0] slot, output reg run, core_rst,
  output reg iwe, output reg [8:0] iwa, output reg [15:0] iwd,
  output reg ov_we, output wire [2:0] ov_addr, output reg [5:0] ov_base, ov_mask, input wire clash,
  output reg map_we, output reg [4:0] map_a, output wire [5:0] map_d,
  output reg [3:0] tx_push, input wire [3:0] tx_full, input wire [11:0] tx_level,
  output reg [3:0] rx_pop, input wire [31:0] rx_q, input wire [11:0] rx_level, output reg [7:0] rxb);
  reg [2:0] sk; reg [1:0] sd, cs;
  always @(posedge clk) begin sk <= {sk[1:0],sck}; sd <= {sd[0],mosi}; cs <= rst ? 2'b11 : {cs[0],csn}; end
  wire up = sk[2:1]==2'b01, dn = sk[2:1]==2'b10;
  reg [2:0] bc; reg [7:0] sh, cmd; reg [6:0] in; reg got; reg [2:0] n; reg run_q, drop, ld, shown; reg [7:0] hold;
  wire bv = up && bc==7 && !cs[1]; wire [7:0] b = {in,sd[1]};   // one whole byte has arrived
  wire [1:0] th = cmd[1:0]; wire [3:0] op = cmd[7:4];
  wire [2:0] txl = tx_level[3*th +: 3], rxl = rx_level[3*th +: 3];
  assign miso = sh[7]; assign ov_addr = cmd[2:0]; assign map_d = rxb[5:0];
  integer i; reg [3:0] rx_any;
  always @* for (i=0;i<4;i=i+1) rx_any[i] = rx_level[3*i +: 3]!=0;
  // reply byte number n of the current command
  reg [7:0] rep;
  always @* begin
    rep = 8'd0;
    if (op==5) rep = n==0 ? {5'd0,rxl} : rxl!=0 ? rx_q[8*th +: 8] : 8'd0;
    if (op==6) case (n) 0: rep={rx_any,tx_full}; 1: rep={1'b0,txl,1'b0,rxl}; 2: rep={5'd0,drop,clash,run}; default: rep=8'hA1; endcase
  end
  always @(posedge clk) begin
    iwe<=0; ov_we<=0; map_we<=0; tx_push<=0; rx_pop<=0; ld<=0;
    if (up) in <= b[6:0];
    if (cs[1]) begin bc<=0; got<=0; n<=0; sh<=0; shown<=0; end
    else begin
      if (up) bc <= bc+1'b1;
      if (bv) begin
        rxb<=b; ld<=1;
        if (!got) begin got<=1; cmd<=b; end
        else begin
          if (n!=7) n<=n+1'b1;
          case (op)
            4'd0: {core_rst,run_q}<=b[1:0];
            4'd1: case (n) 0: iwa[8]<=b[0]; 1: iwa[7:0]<=b;
                    default: if (n[0]) begin iwe<=!run && !run_q; iwd<={hold,b}; n<=2; end
                             else hold<=b;
                  endcase
            4'd2: if (n==0) ov_base<=b[5:0]; else if (n==1) begin ov_mask<=b[5:0]; ov_we<=1; end
            4'd3: if (n==0) map_a<=b[4:0]; else map_we<=1;
            4'd4: begin tx_push[th]<=1; if (tx_full[th]) drop<=1; end
            4'd5: if (shown) rx_pop[th]<=1;               // the host has now received the whole byte
            default: ;
          endcase
        end
      end
      if (iwe) iwa <= iwa+1'b1;
      if (map_we) map_a <= map_a+1'b1;
      if (ld2) begin sh <= rep; shown <= op==5 && n!=0 && rxl!=0; end else if (dn && bc!=0) sh <= {sh[6:0],1'b0};
    end
    // run changes only in one phase of the thread rotation, so a run always starts the same way
    if (slot==2'd0 || core_rst) run <= run_q && !core_rst;
    if (rst) begin run_q<=0; run<=0; core_rst<=1; end
    if (rst || core_rst) drop<=0;
  end
  reg ld1, ld2; always @(posedge clk) begin ld1<=ld; ld2<=ld1; end   // wait for a popped queue to settle
endmodule
`default_nettype wire
