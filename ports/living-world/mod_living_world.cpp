#include "ScriptMgr.h"
#include "Config.h"
#include "LivingWorldLifecycle.h"
#include <chrono>
namespace {
class LivingWorldScript final : public WorldScript {
public:
    LivingWorldScript() : WorldScript("demoncore_living_world") {}
    void OnStartup() override {
        lifecycle_.start(sConfigMgr->GetBoolDefault("LivingWorld.Enabled", false));
    }
    void OnUpdate(uint32 diff) override {
        const auto seconds=std::chrono::duration_cast<std::chrono::seconds>(
            std::chrono::system_clock::now().time_since_epoch()).count();
        if (seconds>=0) lifecycle_.update(diff, static_cast<std::uint64_t>(seconds));
        // No schedule definitions loaded or gameplay actions admitted yet.
    }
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
