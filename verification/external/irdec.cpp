// stdin: one line of alternating mark/space microseconds. stdout: protocol name, bits, value. Decoder: IRremoteESP8266, unchanged.
#include "IRsend_test.h"
#include "IRutils.h"
int main(){ IRsendTest s(0); IRrecv r(4); s.begin(); s.reset(); uint32_t v; int n=0; while(std::cin>>v){ if(n++&1) s.space(v); else s.mark(v);} s.space(100000); s.makeDecodeResult();
 if(!r.decode(&s.capture)){ std::cout<<"NONE\n"; return 1;} std::cout<<typeToString(s.capture.decode_type).c_str()<<" bits="<<s.capture.bits<<" value=0x"<<std::hex<<s.capture.value<<" address=0x"<<s.capture.address<<" command=0x"<<s.capture.command<<"\n"; }
