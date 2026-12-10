"""Copy reviewed portable module to an exact, clean upstream checkout; no builds or network."""
import pathlib, shutil, subprocess, sys
root=pathlib.Path(sys.argv[1]).resolve()
assert subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()=="4cf91b4806e285ab14d3053de13282783addf01f"
from install_native_identity import install
target=root/"modules/mod-living-world"
assert not target.exists(), "Refusing to overwrite existing module"
install(root)
src=pathlib.Path(__file__).resolve().parent
(target/"src").mkdir(parents=True)
(target/"conf").mkdir()
for name in ("RuntimeSignals.h","EventScheduler.h","EventStatements.h","AsyncEventStore.h","InvasionRecovery.h","RecoveryStatements.h","NpcWorldFence.h","NativeContentPolicy.h","NativeAssaultObservation.h","AsyncNativeAssaultObserver.h","LegionNpcAdapter.h","MapNpcCoordinator.h","NativeMapNpcCoordinator.h","NpcOwnerStatements.h","NpcPumpQueries.h","NpcDeathStatements.h","AsyncNpcOwnerPump.h","LivingWorldLifecycle.h","mod_living_world.cpp"):
    shutil.copyfile(src/name,target/"src"/name)
shutil.copyfile(src/"living_world.conf.dist",target/"conf/living_world.conf.dist")
shutil.copyfile(src/"LICENSE.LivingWorld",target/"LICENSE.LivingWorld")
