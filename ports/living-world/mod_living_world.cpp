#include "ScriptMgr.h"
#include "Config.h"
#include "LivingWorldLifecycle.h"
namespace {
class LivingWorldScript final : public WorldScript {
public:
    LivingWorldScript() : WorldScript("demoncore_living_world") {}
    void OnStartup() override {
        lifecycle_.start(sConfigMgr->GetBoolDefault("LivingWorld.Enabled", false));
    }
    void OnUpdate(uint32 diff) override { lifecycle_.update(diff); }
    void OnShutdown() override { lifecycle_.stop(); }
private:
    demoncore::living::Lifecycle lifecycle_;
};
}
void Addmod_living_worldScripts() {
    std::string error;
    sConfigMgr->LoadModuleConfig("living_world.conf",error);
    new LivingWorldScript();
}
