#include "ScriptMgr.h"
#include "Config.h"
#include "LivingWorldLifecycle.h"
#include "AsyncEventStore.h"
// Native adapter is compiled but not activated until a map-thread coordinator is proven.
#include "LegionNpcAdapter.h"
#include "NativeMapNpcCoordinator.h"
#include "NpcOwnerStatements.h"
#include <memory>
#include <chrono>
namespace {
class LivingWorldScript final : public WorldScript {
public:
    LivingWorldScript() : WorldScript("demoncore_living_world") {}
    void OnStartup() override {
        const bool enabled=sConfigMgr->GetBoolDefault("LivingWorld.Enabled", false);
        lifecycle_.start(enabled);
        store_.start(enabled && sConfigMgr->GetBoolDefault("LivingWorld.DatabaseEnabled", false),
            sConfigMgr->GetBoolDefault("LivingWorld.RecoveryEnabled", false));
    }
    void OnUpdate(uint32 diff) override {
        const auto seconds=std::chrono::duration_cast<std::chrono::seconds>(
            std::chrono::system_clock::now().time_since_epoch()).count();
        if (seconds>=0) {
            lifecycle_.update(diff, static_cast<std::uint64_t>(seconds));
            store_.update(diff, static_cast<std::uint64_t>(seconds));
        }
        // No schedule definitions loaded or gameplay actions admitted yet.
    }
    void OnLivingWorldMapUpdate(Map* map) override {
        auto c=std::atomic_load(&native_);
        if(c&&map)c->onMapTick(*map);
    }
    void OnLivingWorldNpcRemoved(uint32 map,uint32 instance,uint64 id,uint64 attempt,uint64 epoch,uint64 high,uint64 low,bool wasAlive) override {
        auto c=std::atomic_load(&native_);
        if(c)c->onRemoved(map,instance,id,attempt,epoch,{high,low},wasAlive);
    }
    void OnLivingWorldMapDestroyed(Map* map) override {
        auto c=std::atomic_load(&native_);
        if(c&&map)c->onMapDestroyed(*map);
    }
    void OnShutdown() override {
        auto c=std::atomic_exchange(&native_,std::shared_ptr<demoncore::living::NativeMapNpcCoordinator>{});
        if(c)c->mailbox().stop();
        store_.stop(); lifecycle_.stop();
    }
private:
    // Intentionally null: the durable async owner/readback pump must be wired before activation.
    std::shared_ptr<demoncore::living::NativeMapNpcCoordinator> native_;
    demoncore::living::Lifecycle lifecycle_;
    demoncore::living::AsyncEventStore store_;
};
}
void Addmod_living_worldScripts() {
    std::string error;
    sConfigMgr->LoadModuleConfig("living_world.conf",error);
    new LivingWorldScript();
}
