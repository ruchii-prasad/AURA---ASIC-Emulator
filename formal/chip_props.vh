// inside tt_um_aura, program memory output free: holds for EVERY program, every host bit pattern and every pin pattern
reg ok=0; reg [1:0] c4=0; always @(posedge clk) ok<=1; always @* if (!ok) assume(!rst_n && !rs[0] && !rs[1] && cr);
integer j; always @* if (ok && !cr) begin
  for (j=0;j<4;j=j+1) begin
    assert(!(txp[j] && tx_empty[j]));                       // no thread ever takes a byte from an empty queue
    assert(!(rxp[j] && rx_full[j]));                        // no thread ever hands a byte to a full queue
    assert(!(txp[j] && now[1:0]!=j[1:0]+2'd1)); assert(!(rxp[j] && now[1:0]!=j[1:0]+2'd1));   // each queue is used only in its thread's turn
  end
  assert((txp&(txp-1))==0 && (rxp&(rxp-1))==0);
  assert(!(iwe && run));                                    // program memory is never written while running
end
