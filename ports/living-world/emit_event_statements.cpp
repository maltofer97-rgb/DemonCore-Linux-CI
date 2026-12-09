#include "EventStatements.h"
#include <iostream>
#include <stdexcept>
#include <string>
using namespace demoncore::living;
int main(int argc,char** argv) {
    if (argc!=4 && argc!=6) return 2;
    const std::string action=argv[1];
    auto id=static_cast<std::uint32_t>(std::stoul(argv[2]));
    auto due=std::stoull(argv[3]);
    Statements s;
    if (argc==4 && action=="admit") s=admit(id,due);
    else if (argc==4 && action=="materialize") s=materialize(id,due);
    else if (argc==6) {
        Transition t;
        if(action=="start") t=Transition::Start;
        else if(action=="advance") t=Transition::Advance;
        else if(action=="fail") t=Transition::Fail;
        else return 2;
        s=transition(id,due,std::stoull(argv[4]),static_cast<std::uint32_t>(std::stoul(argv[5])),t);
    } else return 2;
    for(const auto& stmt:s) std::cout<<stmt<<";\n";
}
