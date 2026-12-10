"""Fixed tests on actual applied native source, no model-generated tests."""
import pathlib
import sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"native"))
from test_native import compile_run,extract
from native_agent_lane import catalog,ROOT,marker_path

def test(core,t):
    path=(core if t["repo"]=="core" else core/"modules/mod-playerbots")/t["path"]
    source=path.read_text()
    edit=t["edits"][0]["new"]
    assert source.count(edit)==1
    tid=t["id"]
    if tid=="N101":
        code="void World::ShutdownCancel()"+extract(source,"void World::ShutdownCancel()","\n\nvoid World::SendServerMessage")
        pre=r'''
#include <cassert>
#include <string>
using uint32=unsigned;
enum ServerMessageType {SERVER_MSG_RESTART_CANCELLED,SERVER_MSG_SHUTDOWN_CANCELLED};
constexpr uint32 SHUTDOWN_MASK_RESTART=1,SHUTDOWN_EXIT_CODE=0;
std::string logged;
#define TC_LOG_DEBUG(cat,fmt,arg) logged=(arg)
struct Script {void OnShutdownCancel(){}} script;
Script* sScriptMgr=&script;
struct World {
 uint32 m_ShutdownMask=0,m_ShutdownTimer=1,m_ExitCode=1;bool m_stopEvent=false;
 ServerMessageType sent=SERVER_MSG_SHUTDOWN_CANCELLED;
 void SendServerMessage(ServerMessageType t){sent=t;}
 void ShutdownCancel();
};
'''
        post=r'''
int main(){World a;a.m_ShutdownMask=1;a.ShutdownCancel();assert(logged=="restart");assert(a.sent==SERVER_MSG_RESTART_CANCELLED);assert(a.m_ShutdownMask==0&&a.m_ShutdownTimer==0);
World b;b.ShutdownCancel();assert(logged=="shuttingdown");assert(b.sent==SERVER_MSG_SHUTDOWN_CANCELLED);}
'''
    elif tid=="N102":
        code=edit
        pre=r'''
#include <algorithm>
#include <cassert>
using int32=int;using uint32=unsigned;
enum SummonRevive {A,B,C};
struct Config {int value; int GetIntDefault(char const*,int){return value;}} config;
Config* sConfigMgr=&config;
void test(int v,int expect){config.value=v;SummonRevive _summonRevive=A;uint32 _combatLog=0;
'''
        post=r'''
assert(int(_summonRevive)==expect&&_combatLog==uint32(expect));}
int main(){test(-1,0);test(0,0);test(1,1);test(2,2);test(100,2);}
'''
    elif tid=="N103":
        code=edit+" return true;\nreturn false;}"
        pre=r'''
#include <cassert>
#include <cstdint>
#include <limits>
using uint64=std::uint64_t;
struct Auction {uint64 bid,buyout,step;uint64 GetAuctionOutBid() const{return step;}};
struct Packet {uint64 BidAmount;};
bool reject(Packet packet,Auction* auction){
if(packet.BidAmount<=auction->bid)return true;
'''
        post=r'''
int main(){Auction a{100,0,5};assert(reject({104},&a));assert(!reject({105},&a));a.buyout=104;assert(!reject({104},&a));uint64 m=std::numeric_limits<uint64>::max();Auction b{m-2,0,10};assert(reject({m},&b));}
'''
    elif tid=="N104":
        code=edit
        pre=r'''
#include <cassert>
#include <cstdint>
using uint8=std::uint8_t;
constexpr unsigned MAX_SPELL_EFFECTS=32;
struct Effect {bool present,area;bool IsEffect()const{return present;}bool IsTargetingArea()const{return area;}};
struct SpellInfo {Effect* Effects[32]={};bool IsTargetingAreaCast(uint8 effect) const;};
'''
        post=r'''
int main(){SpellInfo s;Effect e{true,true},n{false,true},b{true,false};s.Effects[31]=&e;s.Effects[1]=&n;s.Effects[2]=&b;assert(s.IsTargetingAreaCast(31));assert(!s.IsTargetingAreaCast(32));assert(!s.IsTargetingAreaCast(255));assert(!s.IsTargetingAreaCast(0));assert(!s.IsTargetingAreaCast(1));assert(!s.IsTargetingAreaCast(2));}
'''
    else:raise ValueError("Missing fixed test")
    compile_run(pre+code+post,core)
    print("Fixed native test passed:",tid)

if __name__=="__main__":
    core=pathlib.Path(sys.argv[1])
    for t in catalog().values():
        if (ROOT/marker_path(t)).is_file():test(core,t)
