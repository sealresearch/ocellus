//! Minimal CUDA driver binding. Loads nvcuda.dll / libcuda.so.1 at run time, so nothing has to be installed besides the driver.
use std::ffi::{c_char, c_int, c_uint, c_void, CString};
use std::ptr::{null, null_mut};

pub type Res<T> = Result<T, String>;
pub type Ptr = u64;

#[cfg(windows)]
mod dl {
    use std::ffi::{c_char, c_void};
    #[link(name = "kernel32")]
    extern "system" {
        fn LoadLibraryExA(n: *const c_char, f: *mut c_void, flags: u32) -> *mut c_void;
        fn GetProcAddress(m: *mut c_void, n: *const c_char) -> *mut c_void;
    }
    pub unsafe fn open() -> *mut c_void {
        LoadLibraryExA(c"nvcuda.dll".as_ptr(), std::ptr::null_mut(), 0x800) // system32 only
    }
    pub unsafe fn sym(m: *mut c_void, n: *const c_char) -> *mut c_void {
        GetProcAddress(m, n)
    }
}
#[cfg(not(windows))]
mod dl {
    use std::ffi::{c_char, c_int, c_void};
    extern "C" {
        fn dlopen(n: *const c_char, f: c_int) -> *mut c_void;
        fn dlsym(m: *mut c_void, n: *const c_char) -> *mut c_void;
    }
    pub unsafe fn open() -> *mut c_void {
        dlopen(c"libcuda.so.1".as_ptr(), 2)
    }
    pub unsafe fn sym(m: *mut c_void, n: *const c_char) -> *mut c_void {
        dlsym(m, n)
    }
}

macro_rules! api { ($($f:ident = $n:literal ($($t:ty),*);)*) => {
    struct Api { $($f: unsafe extern "system" fn($($t),*) -> c_int,)* }
    impl Api { unsafe fn load() -> Res<Api> {
        let m = dl::open(); if m.is_null() { return Err("no NVIDIA driver found (nvcuda.dll / libcuda.so.1)".into()); }
        Ok(Api { $($f: { let p = dl::sym(m, concat!($n, "\0").as_ptr() as *const c_char); if p.is_null() { return Err(concat!("the NVIDIA driver is too old: no ", $n).into()); } std::mem::transmute::<*mut c_void, unsafe extern "system" fn($($t),*) -> c_int>(p) },)* })
    } }
}; }
api! {
    init = "cuInit"(c_uint);
    dev_get = "cuDeviceGet"(*mut c_int, c_int);
    dev_attr = "cuDeviceGetAttribute"(*mut c_int, c_int, c_int);
    dev_name = "cuDeviceGetName"(*mut c_char, c_int, c_int);
    ctx_retain = "cuDevicePrimaryCtxRetain"(*mut *mut c_void, c_int);
    ctx_set = "cuCtxSetCurrent"(*mut c_void);
    stream_create = "cuStreamCreate"(*mut *mut c_void, c_uint);
    stream_sync = "cuStreamSynchronize"(*mut c_void);
    alloc = "cuMemAlloc_v2"(*mut Ptr, usize);
    copy2 = "cuMemcpy2DAsync_v2"(*const [usize; 16], *mut c_void);
    free = "cuMemFree_v2"(Ptr);
    alloc_host = "cuMemAllocHost_v2"(*mut *mut c_void, usize);
    up = "cuMemcpyHtoDAsync_v2"(Ptr, *const c_void, usize, *mut c_void);
    down = "cuMemcpyDtoHAsync_v2"(*mut c_void, Ptr, usize, *mut c_void);
    copy = "cuMemcpyDtoDAsync_v2"(Ptr, Ptr, usize, *mut c_void);
    set8 = "cuMemsetD8Async"(Ptr, u8, usize, *mut c_void);
    module = "cuModuleLoadDataEx"(*mut *mut c_void, *const c_void, c_uint, *const c_int, *const *mut c_void);
    func = "cuModuleGetFunction"(*mut *mut c_void, *mut c_void, *const c_char);
    func_attr = "cuFuncSetAttribute"(*mut c_void, c_int, c_int);
    ev_new = "cuEventCreate"(*mut *mut c_void, c_uint);
    ev_rec = "cuEventRecord"(*mut c_void, *mut c_void);
    ev_ms = "cuEventElapsedTime"(*mut f32, *mut c_void, *mut c_void);
    cap_begin = "cuStreamBeginCapture_v2"(*mut c_void, c_int);
    cap_end = "cuStreamEndCapture"(*mut c_void, *mut *mut c_void);
    graph_make = "cuGraphInstantiateWithFlags"(*mut *mut c_void, *mut c_void, u64);
    graph_run = "cuGraphLaunch"(*mut c_void, *mut c_void);
    graph_free = "cuGraphDestroy"(*mut c_void);
    graph_exec_free = "cuGraphExecDestroy"(*mut c_void);
    launch = "cuLaunchKernel"(*mut c_void, c_uint, c_uint, c_uint, c_uint, c_uint, c_uint, c_uint, *mut c_void, *const *mut c_void, *const *mut c_void);
}

pub struct Cu {
    a: Api,
    ctx: *mut c_void,
    stream: *mut c_void,
    pub sms: i32,
    pub name: String,
    pub total: usize,
}
unsafe impl Send for Cu {}

#[derive(Clone, Copy)]
pub struct Module(*mut c_void);
#[derive(Clone, Copy)]
pub struct Func {
    pub f: *mut c_void,
    pub shared: u32,
    pub warps: u32,
}
unsafe impl Send for Func {}

/// One kernel argument. Everything is stored in eight bytes; the driver reads as many as the kernel declares.
#[derive(Clone, Copy)]
pub enum Arg {
    P(Ptr),
    I(i32),
    F(f32),
    L(i64),
}
impl Arg {
    fn bits(self) -> u64 {
        match self {
            Arg::P(p) => p,
            Arg::I(i) => i as u32 as u64,
            Arg::F(f) => f.to_bits() as u64,
            Arg::L(l) => l as u64,
        }
    }
}

/// A frozen kernel launch.
pub struct Launch {
    f: Func,
    grid: [u32; 3],
    block: u32,
    vals: Box<[u64]>,
    ptrs: Box<[*mut c_void]>,
}
unsafe impl Send for Launch {}
impl Launch {
    pub fn new(f: Func, grid: [u32; 3], block: u32, args: &[Arg]) -> Launch {
        let mut vals: Box<[u64]> = args.iter().map(|a| a.bits()).collect();
        let b = vals.as_mut_ptr();
        let ptrs = (0..args.len()).map(|i| unsafe { b.add(i) as *mut c_void }).collect();
        Launch { f, grid, block, vals, ptrs }
    }
    pub fn id(&self) -> usize { self.f.f as usize }
    pub fn grid(&self) -> ([u32; 3], u32) { (self.grid, self.block) }
    pub fn set(&mut self, i: usize, a: Arg) {
        self.vals[i] = a.bits();
    }
}

/// A recorded list of launches
pub struct Graph(*mut c_void);
unsafe impl Send for Graph {}

/// Page-locked host memory.
pub struct Host {
    pub p: *mut u8,
    pub n: usize,
}
unsafe impl Send for Host {}
impl Host {
    #[allow(clippy::mut_from_ref)]
    pub fn slice<T: Copy>(&self, at: usize, n: usize) -> &mut [T] {
        assert!(at + n * size_of::<T>() <= self.n && at.is_multiple_of(align_of::<T>()));
        unsafe { std::slice::from_raw_parts_mut(self.p.add(at) as *mut T, n) }
    }
}

fn ck(r: c_int, what: &str) -> Res<()> {
    if r == 0 { Ok(()) } else { Err(format!("{what} failed with CUDA error {r}{}", match r { 2 => " (out of GPU memory)", 100 => " (no NVIDIA GPU)", 218 => " (the driver rejected the kernels)", _ => "" })) }
}

impl Cu {
    pub fn new(dev: i32) -> Res<Cu> {
        unsafe {
            let a = Api::load()?;
            ck((a.init)(0), "cuInit")?;
            let mut d = 0;
            ck((a.dev_get)(&mut d, dev), "cuDeviceGet")?;
            let (mut ctx, mut stream, mut sms) = (null_mut(), null_mut(), 0);
            ck((a.ctx_retain)(&mut ctx, d), "cuDevicePrimaryCtxRetain")?;
            ck((a.ctx_set)(ctx), "cuCtxSetCurrent")?;
            ck((a.stream_create)(&mut stream, 0), "cuStreamCreate")?;
            ck((a.dev_attr)(&mut sms, 16, d), "cuDeviceGetAttribute")?;
            let (mut cc, mut nm) = (0, [0u8; 128]);
            ck((a.dev_attr)(&mut cc, 75, d), "cuDeviceGetAttribute")?;
            ck((a.dev_name)(nm.as_mut_ptr() as *mut c_char, 127, d), "cuDeviceGetName")?;
            let name = String::from_utf8_lossy(&nm).trim_end_matches('\0').to_string();
            if cc < 8 { return Err(format!("{name} is too old: an RTX 30 series card or newer is needed")); }
            Ok(Cu { a, ctx, stream, sms, name, total: 0 })
        }
    }
    /// make the context current on the calling thread
    pub fn bind(&self) -> Res<()> {
        unsafe { ck((self.a.ctx_set)(self.ctx), "cuCtxSetCurrent") }
    }
    pub fn alloc(&mut self, n: usize) -> Res<Ptr> {
        let mut p = 0;
        unsafe { ck((self.a.alloc)(&mut p, n.max(4)), "cuMemAlloc")? };
        self.total += n;
        Ok(p)
    }
    pub fn free(&mut self, p: Ptr, n: usize) -> Res<()> {
        self.total -= n;
        unsafe { ck((self.a.free)(p), "cuMemFree") }
    }
    pub fn host(&self, n: usize) -> Res<Host> {
        let mut p = null_mut();
        unsafe { ck((self.a.alloc_host)(&mut p, n), "cuMemAllocHost")?; std::ptr::write_bytes(p as *mut u8, 0, n) };
        Ok(Host { p: p as *mut u8, n })
    }
    pub fn zero(&self, p: Ptr, n: usize) -> Res<()> {
        unsafe { ck((self.a.set8)(p, 0, n, self.stream), "cuMemsetD8Async") }
    }
    /// the source must stay unchanged until the copy has run (page-locked memory) or until this returns (ordinary memory)
    pub fn up<T: Copy>(&self, p: Ptr, v: &[T]) -> Res<()> {
        if v.is_empty() { return Ok(()); }
        unsafe { ck((self.a.up)(p, v.as_ptr() as *const c_void, size_of_val(v), self.stream), "cuMemcpyHtoDAsync") }
    }
    pub fn down<T: Copy>(&self, v: &mut [T], p: Ptr) -> Res<()> {
        unsafe { ck((self.a.down)(v.as_mut_ptr() as *mut c_void, p, size_of_val(v), self.stream), "cuMemcpyDtoHAsync") }
    }
    /// GPU to GPU
    pub fn copy(&self, to: Ptr, from: Ptr, n: usize) -> Res<()> {
        unsafe { ck((self.a.copy)(to, from, n, self.stream), "cuMemcpyDtoDAsync") }
    }
    /// GPU to GPU: `rows` pieces of n bytes, the pieces `pitch` bytes apart
    pub fn copy_rows(&self, to: (Ptr, usize), from: (Ptr, usize), n: usize, rows: usize) -> Res<()> {
        // CUDA_MEMCPY2D: x, y, kind of memory (2: on the card), host, device, array, pitch; the same for the target; width, height
        let c = [0, 0, 2, 0, from.0 as usize, 0, from.1, 0, 0, 2, 0, to.0 as usize, 0, to.1, n, rows];
        unsafe { ck((self.a.copy2)(&c, self.stream), "cuMemcpy2DAsync") }
    }
    pub fn sync(&self) -> Res<()> {
        unsafe { ck((self.a.stream_sync)(self.stream), "cuStreamSynchronize") }
    }
    pub fn module(&self, ptx: &str, max_regs: usize) -> Res<Module> {
        let (mut m, s) = (null_mut(), CString::new(ptx).map_err(|e| e.to_string())?);
        let (o, v) = ([0 as c_int], [max_regs as *mut c_void]); // CU_JIT_MAX_REGISTERS
        unsafe { ck((self.a.module)(&mut m, s.as_ptr() as *const c_void, (max_regs > 0) as c_uint, o.as_ptr(), v.as_ptr()), "cuModuleLoadDataEx")? };
        Ok(Module(m))
    }
    pub fn func(&self, m: Module, name: &str, shared: u32, warps: u32) -> Res<Func> {
        let (mut f, s) = (null_mut(), CString::new(name).unwrap());
        unsafe {
            ck((self.a.func)(&mut f, m.0, s.as_ptr()), name)?;
            if shared > 49152 { ck((self.a.func_attr)(f, 8, shared as c_int), "cuFuncSetAttribute")?; }
        }
        Ok(Func { f, shared, warps })
    }
    /// Record what `f` puts into the stream, without running it, as one graph that can be started again with a single call
    pub fn record(&self, f: impl FnOnce() -> Res<()>) -> Res<Graph> {
        unsafe {
            ck((self.a.cap_begin)(self.stream, 2), "cuStreamBeginCapture")?; // relaxed
            let r = f();
            let mut g = null_mut();
            let e = (self.a.cap_end)(self.stream, &mut g);
            r?;
            ck(e, "cuStreamEndCapture")?;
            let mut x = null_mut();
            let e = (self.a.graph_make)(&mut x, g, 0);
            (self.a.graph_free)(g);
            ck(e, "cuGraphInstantiate")?;
            Ok(Graph(x))
        }
    }
    pub fn play(&self, g: &Graph) -> Res<()> { unsafe { ck((self.a.graph_run)(g.0, self.stream), "cuGraphLaunch") } }
    pub fn drop_graph(&self, g: Graph) { unsafe { (self.a.graph_exec_free)(g.0); } }
    /// for measuring: a mark in the stream, and the time between two marks once both have passed
    pub fn event(&self) -> Res<usize> { let mut e = null_mut(); unsafe { ck((self.a.ev_new)(&mut e, 0), "cuEventCreate")?; ck((self.a.ev_rec)(e, self.stream), "cuEventRecord")?; } Ok(e as usize) }
    pub fn since(&self, a: usize, b: usize) -> Res<f32> { let mut m = 0f32; unsafe { ck((self.a.ev_ms)(&mut m, a as *mut c_void, b as *mut c_void), "cuEventElapsedTime")?; } Ok(m) }
    pub fn launch(&self, l: &Launch) -> Res<()> {
        let g = l.grid;
        unsafe { ck((self.a.launch)(l.f.f, g[0], g[1], g[2], l.block, 1, 1, l.f.shared, self.stream, l.ptrs.as_ptr(), null()), "cuLaunchKernel") }
    }
    pub fn run(&self, l: &[Launch]) -> Res<()> {
        for x in l { self.launch(x)?; }
        Ok(())
    }
}
