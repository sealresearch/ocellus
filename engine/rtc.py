"""kernels/finder.cu -> kernels/finder.ptx.z: compile with NVIDIA's NVRTC library (no host compiler), mark as PTX 7.4 so that older drivers take it, deflate.
python rtc.py <folder with the unpacked cuda_nvrtc archive>"""
import ctypes as C,glob,os,re,sys,zlib
def ptx(src,lib,arch="compute_80"):
    d=glob.glob(lib+"/*/bin")[0]; os.add_dll_directory(d); os.environ["PATH"]=d+";"+os.environ["PATH"]; C.WinDLL(glob.glob(d+"/nvrtc-builtins*.dll")[0]); R=C.WinDLL(glob.glob(d+"/nvrtc64_*0.dll")[0])
    p=C.c_void_p(); assert not R.nvrtcCreateProgram(C.byref(p),src.encode(),b"k.cu",0,None,None); o=[f"--gpu-architecture={arch}","-std=c++17","--use_fast_math"]; a=(C.c_char_p*len(o))(*[x.encode() for x in o]); r=R.nvrtcCompileProgram(p,len(o),a)
    n=C.c_size_t(); R.nvrtcGetProgramLogSize(p,C.byref(n)); b=C.create_string_buffer(n.value); R.nvrtcGetProgramLog(p,b)
    if r or len(b.value)>1: print(b.value.decode()[:6000])
    if r: raise SystemExit(1)
    R.nvrtcGetPTXSize(p,C.byref(n)); b=C.create_string_buffer(n.value); R.nvrtcGetPTX(p,b); return b.value.decode()
if __name__=="__main__":
    K=os.path.dirname(os.path.abspath(__file__))+"/kernels/finder"; p=ptx(open(K+".cu",encoding="utf8").read(),sys.argv[1]); p=re.sub(r"\.version \S+",".version 7.4",p,count=1); p="\n".join(l for l in p.split("\n") if l.strip() and not l.lstrip().startswith("//"))
    c=zlib.compressobj(9,8,-15); z=c.compress(p.encode())+c.flush(); open(K+".ptx.z","wb").write(z); print(len(p),"->",len(z),re.findall(r"\.entry (\w+)",p))
