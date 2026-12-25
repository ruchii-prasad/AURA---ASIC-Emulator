reg okh=0; always @(posedge clk) okh<=1; always @* if (okh) begin
  assert(!(iwe && run)); assert((tx_push&(tx_push-1))==0 && (rx_pop&(rx_pop-1))==0); end
