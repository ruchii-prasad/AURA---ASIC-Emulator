// reference queue: a plain shift register, compared entry by entry. Any push/pop/reset pattern.
reg [7:0] ref_ [0:3]; reg [2:0] n; reg ok=0; integer j;
wire rwr = push && n!=4, rrd = pop && n!=0;
always @(posedge clk) begin ok<=1;
  if (rst) n<=0; else begin n <= n + rwr - rrd;
    for (j=0;j<4;j=j+1) begin
      if (rrd) begin if (j<3) ref_[j]<=ref_[j+1]; if (rwr && j==n-1) ref_[j]<=d; end
      else if (rwr && j==n) ref_[j]<=d; end end end
always @* begin if (!ok) assume(rst); if (ok) begin
  assert(level==n && level<=4 && full==(n==4) && empty==(n==0)); assert(w-r==level[1:0]); if (n!=0) assert(q==ref_[0]);
  for (j=0;j<4;j=j+1) if (j<n) assert(m[r+j[1:0]]==ref_[j]); end end
