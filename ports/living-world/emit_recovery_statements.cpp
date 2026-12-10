#include "RecoveryStatements.h"
#include <iostream>
#include <string>
int main(int argc,char** argv) {
    using namespace demoncore::living;
    if(argc<2)return 1;
    const std::string op=argv[1];
    if(op=="snapshot"&&argc==2){std::cout<<RecoverySelect<<";\n";return 0;}
    Statements s;
    if(op=="reserve"&&argc==9)
        s=reserveNpc(std::stoul(argv[2]),std::stoull(argv[3]),std::stoul(argv[4]),std::stoull(argv[5]),std::stoul(argv[6]),std::stoul(argv[7]),std::stoul(argv[8]));
    else if(op=="claim"&&argc==8)
        s=claimSpawn(std::stoul(argv[2]),std::stoull(argv[3]),std::stoul(argv[4]),std::stoull(argv[5]),std::stoull(argv[6]),std::stoull(argv[7]));
    else if(op=="retire"&&argc==7)
        s=retireNpc(std::stoul(argv[2]),std::stoull(argv[3]),std::stoul(argv[4]),std::stoull(argv[5]),std::stoull(argv[6]));
    if(s.empty())return 1;
    for(const auto& line:s)std::cout<<line<<";\n";
}
