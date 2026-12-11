"""Compile only the exact regression-verified coordinate candidate."""
import pathlib
import subprocess
import sys
import test_coordinates as tests

def main(core,logs):
    core=core.resolve(strict=True)
    m=tests.M
    v=tests.verify
    v.require(subprocess.check_output(["git","-C",str(core),"rev-parse","HEAD"],text=True).strip()==m["core"],"Wrong native revision")
    source=core/m["path"]
    enums=core/"src/server/game/DataStores/DBCEnums.h"
    v.require(source.resolve()==source and source.is_file(),"Unexpected source path")
    original=source.read_bytes()
    v.require(original==subprocess.check_output(["git","-C",str(core),"show","HEAD:"+m["path"]]),"Dirty native source")
    result=tests.main(source,enums,logs)
    v.require(source.read_bytes()==original,"Original changed during verification")
    v.require(v.identity(result,"13dc00401c02239936d4fb17d5a845bb13d6371d","10e74b12e2de375979464d61ecb7aeaffbe9df9abd034b9e6f49e34548c49dd5"),"Coordinate candidate identity")
    source.write_bytes(result)
    v.require(source.read_bytes()==result,"Write mismatch")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
