"""Apply verified six-edit candidate to exact disposable native checkout."""
import pathlib
import subprocess
import sys
import verify

def main(core,logs):
    core=core.resolve(strict=True)
    m=verify.M
    verify.require(subprocess.check_output(["git","-C",str(core),"rev-parse","HEAD"],text=True).strip()==m["core"],"Wrong native revision")
    source=core/m["path"]
    verify.require(source.resolve()==source and source.is_file(),"Unexpected source path")
    original=source.read_bytes()
    verify.require(original==subprocess.check_output(["git","-C",str(core),"show","HEAD:"+m["path"]]),"Dirty native source")
    combined=verify.main(source,logs)
    verify.require(source.read_bytes()==original,"Original changed during verification")
    verify.require(verify.identity(combined,m["result_blob"],m["result_sha256"]),"Combined identity")
    source.write_bytes(combined)
    verify.require(source.read_bytes()==combined,"Write mismatch")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
