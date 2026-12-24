// NOT part of AURA. Size probes for the features that were considered and left to the host.
// sweep: runs `tries` trials at each delay, counts failures, stores nothing but the current point; host reads each point.
module probe_sweep(input wire clk, rst, go, done, fail, ack, input wire [5:0] first, last, step, input wire [7:0] tries,
  output reg [5:0] delay, output reg [7:0] bad, output reg start, ready);
  reg [7:0] n; reg [5:0] l, s; reg [7:0] t; reg busy;
  always @(posedge clk) begin start<=0;
    if (rst) begin busy<=0; ready<=0; end
    else if (go) begin delay<=first; l<=last; s<=step; t<=tries; n<=tries; bad<=0; busy<=1; ready<=0; start<=1; end
    else if (busy && !ready && done) begin bad<=bad+fail; if (n==1) ready<=1; else begin n<=n-1; start<=1; end end
    else if (ready && ack) begin ready<=0; bad<=0; n<=t; if (delay>=l) busy<=0; else begin delay<=delay+s; start<=1; end end
  end
endmodule
// search: binary search for the largest passing delay, `tries` clean trials needed to call a point good.
module probe_search(input wire clk, rst, go, done, fail, input wire [5:0] low, high, input wire [7:0] tries,
  output wire [5:0] delay, output reg [5:0] lo, output reg start, ready);
  reg [5:0] hi; reg [7:0] n, t; wire [6:0] sum = lo+hi; assign delay = sum[6:1]; reg busy, chk;
  always @(posedge clk) begin start<=0; chk<=0;
    if (rst) begin busy<=0; ready<=0; end
    else if (go) begin lo<=low; hi<=high; t<=tries; n<=tries; busy<=1; ready<=0; chk<=1; end
    else if (chk) begin n<=t; if (hi-lo<=1) begin ready<=1; busy<=0; end else start<=1; end
    else if (busy && done) begin if (fail) begin hi<=delay; chk<=1; end else if (n==1) begin lo<=delay; chk<=1; end else begin n<=n-1; start<=1; end end
  end
endmodule
// first-fail capture: which tagged write was the last one before a program reported a failure.
module probe_capture(input wire clk, rst, arm, tagged, fail, output reg [7:0] idx, first, output reg hit);
  always @(posedge clk) if (rst||arm) begin idx<=0; hit<=0; end else begin if (tagged) idx<=idx+1; if (fail && !hit) begin hit<=1; first<=idx; end end
endmodule
