#include "ScriptMgr.h"
#include "QuestData.h"
#include "GameEventMgr.h"
#include "Config.h"
#include "LivingWorldLifecycle.h"
#include "AsyncEventStore.h"
#include "AsyncNativeAssaultObserver.h"
// Native NPC world effects are separately opt-in and disabled by default.
#include "LegionNpcAdapter.h"
#include "AsyncNpcOwnerPump.h"
#include <chrono>
namespace {
class LivingWorldScript final : public WorldScript {
public:
    LivingWorldScript() : WorldScript("demoncore_living_world") {}
    void OnStartup() override {
        const bool enabled=sConfigMgr->GetBoolDefault("LivingWorld.Enabled", false);
        lifecycle_.start(enabled);
        const bool db=enabled&&sConfigMgr->GetBoolDefault("LivingWorld.DatabaseEnabled",false);
        const bool recovery=sConfigMgr->GetBoolDefault("LivingWorld.RecoveryEnabled",false);
        store_.start(db,recovery);
        nativeAssault_.start(enabled&&sConfigMgr->GetBoolDefault("LivingWorld.NativeAssaultObservationEnabled",false));
        ownerRequested_=demoncore::living::fixtureEnabled()&&db&&recovery&&sConfigMgr->GetBoolDefault("LivingWorld.NpcWorldEnabled",false);
    }
    void OnUpdate(uint32 diff) override {
        const auto seconds=std::chrono::duration_cast<std::chrono::seconds>(
            std::chrono::system_clock::now().time_since_epoch()).count();
        if (seconds>=0) {
            lifecycle_.update(diff, static_cast<std::uint64_t>(seconds));
            store_.update(diff, static_cast<std::uint64_t>(seconds));
            nativeAssault_.hint(sQuestDataStore->ConsumeLivingWorldQuestSignals(),sGameEventMgr->ConsumeLivingWorldEventSignals());
            nativeAssault_.update(static_cast<std::uint64_t>(seconds));
        }
        if(ownerRequested_&&store_.healthy()&&store_.recovery().ready()) { owner_.start(true);ownerRequested_=false; }
        owner_.update();
    }
    void OnLivingWorldMapUpdate(Map* map) override {
        auto c=owner_.coordinator();
        if(c&&map)c->onMapTick(*map);
    }
    void OnLivingWorldNpcDeath(uint32 map,uint32 instance,uint64 id,uint64 attempt,uint64 epoch,uint64 high,uint64 low) override {
        auto c=owner_.coordinator();
        if(c)c->onDeath({map,instance,id,attempt,epoch,{high,low}});
    }
    void OnLivingWorldNpcRemoved(uint32 map,uint32 instance,uint64 id,uint64 attempt,uint64 epoch,uint64 high,uint64 low,bool wasAlive) override {
        auto c=owner_.coordinator();
        if(c)c->onRemoved(map,instance,id,attempt,epoch,{high,low},wasAlive);
    }
    void OnLivingWorldMapDestroyed(Map* map) override {
        auto c=owner_.coordinator();
        if(c&&map)c->onMapDestroyed(*map);
    }
    void OnShutdownInitiate(ShutdownExitCode,ShutdownMask) override { owner_.requestDrain(); }
    // Cancellation never rearms a drained or draining owner in this process.
    void OnShutdown() override {
        owner_.stop();
        nativeAssault_.stop(); store_.stop(); lifecycle_.stop();
    }
private:
    bool ownerRequested_=false;
    demoncore::living::AsyncNpcOwnerPump owner_;
    demoncore::living::Lifecycle lifecycle_;
    demoncore::living::AsyncEventStore store_;
    demoncore::living::AsyncNativeAssaultObserver nativeAssault_;
};
}
void Addmod_living_worldScripts() {
    std::string error;
    sConfigMgr->LoadModuleConfig("living_world.conf",error);
    new LivingWorldScript();
}
