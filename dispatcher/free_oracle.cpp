// Read only generated integer fixtures. No generated model output is compiled.
#include "../ports/classes/EffectIndexFence.h"
#include "../ports/living-world/LifecycleFence.h"
#include "../ports/living-world/SpawnBudget.h"
#include "../ports/playerbots/TargetFence.h"
#include <iostream>

int main() {
    unsigned op, a, b, c, d, e, f, g;
    while (std::cin >> op) {
        if (!(std::cin >> a >> b >> c >> d >> e >> f >> g)) return 2;
        switch (op) {
        case 0: std::cout << demoncore::bots::sameTarget(a,b,c,d,e,f,g); break;
        case 1: std::cout << demoncore::living::validLifecycle(a,b,c,d,e); break;
        case 2: std::cout << demoncore::living::spawnAllowance(a,b,c,d); break;
        case 3: std::cout << demoncore::generated::classes::indexAllowed(a,b,c); break;
        default: return 3;
        }
        std::cout << '\n';
    }
}
