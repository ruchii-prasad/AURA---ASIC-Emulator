reg okc=0, up1=0; always @(posedge clk) begin okc<=1; up1<=!rst; end always @* if (okc && !rst) begin
  assert(tid==now[1:0]);                                    // thread turn and clock count can never drift apart (assumption of the overlay proof)
  assert(live==0 || live==4'hF);                            // threads start and stop together
  if (up1) begin if (txvq) assert(txv[tid]); if (rxrq) assert(rxr[tid]); end   // what the thread sees is still true when it acts on it
  else assert(live==0 && txp==0 && rxp==0);                 // nothing runs in the first clock after a reset (txvq is not reset, so this matters)
end
