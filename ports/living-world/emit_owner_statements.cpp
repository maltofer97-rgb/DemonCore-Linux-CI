#include "NpcPumpQueries.h"
#include "NpcDeathStatements.h"
#include <iostream>
#include <string>
int main(int argc,char** argv) {
    using namespace demoncore::living;
    if(argc<4)return 1;
    auto u=[&](int i){return std::stoull(argv[i]);};
    const std::string op=argv[1];
    auto epoch=u(2),token=u(3);
    Statements s;
    if(op=="read-owner"&&argc==4){std::cout<<ReadNpcOwner<<";\n";return 0;}
    if(op=="select-spawn"&&argc==4){std::cout<<selectSpawn(epoch,token)<<";\n";return 0;}
    if(op=="select-retire"&&argc==4){std::cout<<selectRemoval(epoch,token,false)<<";\n";return 0;}
    if(op=="select-drain"&&argc==4){std::cout<<selectRemoval(epoch,token,true)<<";\n";return 0;}
    if(op=="acquire"&&argc==4)s=acquireOwner(epoch,token);
    else if(op=="drain"&&argc==4)s=beginDrain(epoch,token);
    else if(op=="release"&&argc==4)s=releaseOwner(epoch,token);
    else if(argc==14||argc==15) {
        NpcIdentity n{u(4),u(5),epoch,{static_cast<std::uint32_t>(u(6)),u(7),static_cast<std::uint32_t>(u(8)),u(9)},static_cast<std::uint32_t>(u(10)),static_cast<std::uint32_t>(u(11)),argc==15?static_cast<std::uint32_t>(u(14)):0};
        RuntimeGuid g{u(12),u(13)};
        if(op=="read-attempt"){std::cout<<readAttempt(n,token)<<";\n";return 0;}
        NpcDeathNotice death{n.map,n.instance,n.id,n.attempt,n.epoch,g};
        if(op=="read-death"){std::cout<<readNpcDeath(death,token)<<";\n";return 0;}
        if(op=="death")s=recordNpcDeath(death,token);
        else if(op=="claim")s=claimOwnedNpc(n,token);
        else if(op=="bind")s=bindOwnedNpc(n,token,g);
        else if(op=="remove-drain")s=requestOwnedRemoval(n,token,g,true);
        else if(op=="remove-retire")s=requestOwnedRemoval(n,token,g,false);
        else if(op=="ack")s=acknowledgeOwnedRemoval(n,token,g);
    }
    if(s.empty())return 1;
    for(const auto& line:s)std::cout<<line<<";\n";
}
