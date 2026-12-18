//! The network as a fixed list of kernel launches. [`Net::read`] takes in a picture of the screen once and keeps on the GPU what every layer made of it.
//! [`Net::ask`] starts from there, for any number of questions side by side. Weights stay packed on the GPU; activations are int8 inside every large product.
use crate::cuda::{Arg, Arg::*, Cu, Func, Graph, Host, Launch, Ptr, Res};
use crate::file::{bf, inflate, unbf, File, Quant, Words};
use crate::tok::Tok;
use std::collections::HashMap;
use std::sync::{Arc, Condvar, Mutex};

pub const D: usize = 1024;
/// width of a pointer key
pub const KD: usize = 256;
const ATTN: [usize; 6] = [3, 7, 11, 15, 19, 23];
/// most rows of questions at a time
pub const MAXR: usize = 1024;
/// most tokens of one question
pub const MAXT: usize = 64;
const REGS: usize = 160;
const STAGE: usize = 16 << 20;
/// one block of 64 rows: room for the block that `layers` lets one kernel run too far
const SPARE: usize = 64 * 4096;

fn al(a: usize, b: usize) -> usize { a.div_ceil(b) * b }
fn cd(a: usize, b: usize) -> u32 { a.div_ceil(b) as u32 }
fn i(x: usize) -> Arg { I(x as i32) }
fn raw<T>(v: &[T]) -> &[u8] { unsafe { std::slice::from_raw_parts(v.as_ptr() as *const u8, size_of_val(v)) } }

/// a picture: 3 bytes per pixel are RGB, 4 are BGRA
pub struct Pic<'a> { pub w: usize, pub h: usize, pub ch: usize, pub data: &'a [u8] }

/// packed matrix on the GPU
#[derive(Clone, Copy)]
struct Mat { nib: Ptr, ext: Ptr, sc: Ptr, gs: f32, bits: usize, n: usize, k: usize }

struct Buf {
    x: Ptr, n: Ptr, m: Ptr, qb: Ptr, kb: Ptr, vb: Ptr, xi: Ptr, xs: Ptr, ab: Ptr, beta: Ptr, g: Ptr, a: Ptr, h: Ptr, rot: Ptr, ms: Ptr, // layers
    vx: Ptr, vi: Ptr, vq: Ptr, vqs: Ptr, vk: Ptr, vv: Ptr, vks: Ptr, ps: Ptr, // picture tower
    q: Ptr, heat: Ptr, // pointer
    o: Ptr, // pieces of the questions' attention
    dims: Ptr, // rows and cells of every screen
    hx: Ptr, hh: Ptr, hk: Ptr, hnh: Ptr, hnul: Ptr, hbq: Ptr, hout: Ptr, hsel: Ptr, hz: Ptr, hz2: Ptr, hbox: Ptr, hrows: Ptr, // pointer head
}
/// what the layers keep of the screen
/// in one piece: states, last rows for the convolutions, keys and values of the attention layers, keys of the pointer
struct Saved { state: Ptr, conv: Ptr, k: Ptr, v: Ptr, keys: Ptr }
/// bytes of the states with the rows for the convolutions
const STATE: usize = (18 << 19) + 18 * 3 * 12288;
/// a screen or a part of it that was read and put away, no larger than it needs to be
struct Kept { p: Ptr, seen: Seen }
/// those lie in pieces of this many bytes: two full enlarged parts, or the largest screen
const POOL: usize = 52 << 20;

/// tables that depend on the picture size only
struct View { pos: Ptr, rot: Ptr, t: [Table; 2], rows: Ptr, /// everything to give back when many sizes have been seen
    own: Vec<(Ptr, usize)> }
#[derive(Clone, Copy)]
struct Table { lo: Ptr, w: Ptr, k: i32 }

enum Op { Run(Launch), Copy(Ptr, Ptr, usize), Zero(Ptr, usize), /// for tests: keep a copy of some bf16 numbers
    Mark(Ptr, usize) }

/// a screen that was read, in the size the network sees
#[derive(Clone, Debug)]
pub struct Seen { pub w: usize, pub h: usize, pub gw: usize, pub gh: usize, n: usize, at: usize, /// the 32 px tiles that were looked at, row by row
    pub tiles: Arc<[u32]> }

/// Which 32 px tiles show anything: the others have one colour, give or take `t`. The corners always count, they say how big the screen is
fn full(p: &Pic, nw: usize, nh: usize, t: u8) -> Arc<[u32]> {
    let (gw, gh) = (nw / 32, nh / 32);
    let side = |k: usize, n: usize, m: usize| { let e = if n == m { 0 } else { 1 + m / n }; ((k * 32 * m / n).saturating_sub(e), (((k + 1) * 32 * m).div_ceil(n) + e).min(m)) };
    let any = |x: usize, y: usize| {
        let ((x0, x1), (y0, y1)) = (side(x, nw, p.w), side(y, nh, p.h));
        let first = &p.data[(y0 * p.w + x0) * p.ch..][..p.ch];
        let (mut lo, mut hi) = ([255u8; 32], [0u8; 32]);
        for r in y0..y1 {
            let row = &p.data[(r * p.w + x0) * p.ch..][..(x1 - x0) * p.ch];
            if p.ch == 4 { for c in row.chunks_exact(32) { for i in 0..32 { lo[i] = lo[i].min(c[i]); hi[i] = hi[i].max(c[i]); } } }
            let rest = if p.ch == 4 { row.len() / 32 * 32 } else { 0 };
            for c in row[rest..].chunks_exact(p.ch) { for i in 0..3 { lo[i] = lo[i].min(c[i]); hi[i] = hi[i].max(c[i]); } }
            if r % 4 == 3 || r + 1 == y1 { for i in 0..3 { let (mut a, mut b) = (first[i], first[i]); for j in (i..32).step_by(p.ch) { if hi[j] >= lo[j] { a = a.min(lo[j]); b = b.max(hi[j]); } } if b - a > t { return true; } } }
        }
        false
    };
    (0..gw * gh).filter(|&i| { let (x, y) = (i % gw, i / gw); (x == 0 || x == gw - 1) && (y == 0 || y == gh - 1) || any(x, y) }).map(|i| i as u32).collect()
}

pub struct Net {
    cu: Cu,
    pub tok: Tok,
    words: Words,
    /// tensors the CPU uses: the small layers at the end
    pub cpu: HashMap<String, Vec<f32>>,
    f: HashMap<String, Func>,
    mats: HashMap<String, Mat>,
    small: HashMap<String, Ptr>,
    table: Vec<f32>,
    tiles: (usize, usize),
    /// most tokens of a screen (with the words before it), most patches
    maxl: usize,
    maxv: usize,
    b: Buf,
    /// where screens are read and asked about: 0 the screen, 1 an enlarged part or the whole screen with its empty parts
    saved: Vec<Saved>,
    /// which of the two is meant
    pub at: usize,
    kept: Vec<Kept>,
    /// where they lie, with the bytes in use
    pool: Vec<(Ptr, usize)>,
    /// the one that is in place 1 at the moment
    held: Option<usize>,
    img: (Ptr, usize),
    tmp: (Ptr, usize),
    views: HashMap<(usize, usize, usize, usize), View>,
    puts: Vec<(Ptr, usize)>,
    reads: HashMap<[usize; 7], Vec<Op>>,
    asks: HashMap<[usize; 4], Vec<Op>>,
    /// the same, recorded: one call starts all of them
    graphs: HashMap<[usize; 4], Graph>,
    /// questions together with the pointer head
    pgraphs: HashMap<[usize; 4], Graph>,
    rgraphs: HashMap<[usize; 7], Graph>,
    /// token ids in front of every screen
    pre: Vec<u32>,
    pub seen: Vec<Option<Seen>>,
    /// enlarge pictures by this much, as far as there is room
    pub zoom: f64,
    /// leave out tiles whose colours differ by no more than this. None: look at all
    pub skip: Option<u8>,
    stage: Host,
    pic: Host,
    /// rows and cells of every screen, on their way to the GPU
    dimh: Host,
    /// for tests: the old attention kernel for questions
    pub slow: bool,
    /// for tests: the numbers at every mark, when switched on before the first read
    pub trace: Option<std::cell::RefCell<Vec<Vec<u16>>>>,
    /// tile numbers on the GPU: rows of the places table, then tiles; and the turns of the tiles for the tower
    pick: [Ptr; 3],
}

/// cubic filter with antialiasing, same definition as Pillow: first source pixel and weights for every target pixel
fn filter(n: usize, m: usize) -> (Vec<i32>, Vec<f32>, usize) {
    let sc = n as f64 / m as f64;
    let fs = sc.max(1.);
    let f = |x: f64| { let x = x.abs(); if x < 1. { (1.5 * x - 2.5) * x * x + 1. } else if x < 2. { ((-0.5 * x + 2.5) * x - 4.) * x + 2. } else { 0. } };
    let c = |i: usize| (i as f64 + 0.5) * sc;
    let lo: Vec<usize> = (0..m).map(|i| ((c(i) - 2. * fs + 0.5) as i64).max(0) as usize).collect();
    let hi: Vec<usize> = (0..m).map(|i| ((c(i) + 2. * fs + 0.5) as usize).min(n)).collect();
    let k = (0..m).map(|i| hi[i] - lo[i]).max().unwrap();
    let mut w = vec![0f32; m * k];
    for i in 0..m {
        let v: Vec<f64> = (lo[i]..hi[i]).map(|x| f((x as f64 + 0.5 - c(i)) / fs)).collect();
        let s: f64 = v.iter().sum();
        for (j, x) in v.iter().enumerate() { w[i * k + j] = (x / s) as f32; }
    }
    // rows near the far edge have fewer pixels than k: start earlier so that no read runs over the edge
    let mut lo: Vec<i32> = lo.into_iter().map(|x| x as i32).collect();
    for i in 0..m {
        let over = (lo[i] as usize + k).saturating_sub(n);
        if over > 0 && over <= lo[i] as usize { w[i * k..(i + 1) * k].rotate_right(over); lo[i] -= over as i32; }
    }
    (lo, w, k)
}

/// decompress in parallel, hand the pieces to `each` in order
fn unpack_all(file: &File, jobs: &[(usize, usize)], mut each: impl FnMut(usize, Vec<u8>) -> Res<()>) -> Res<()> {
    let workers = std::thread::available_parallelism().map_or(4, |n| n.get()).clamp(2, 16);
    let st = Mutex::new((0usize, 0usize, HashMap::<usize, Res<Vec<u8>>>::new())); // next job, jobs consumed, finished pieces
    let cv = Condvar::new();
    std::thread::scope(|s| {
        for _ in 0..workers {
            s.spawn(|| loop {
                let j = {
                    let mut g = st.lock().unwrap();
                    while g.0 < jobs.len() && g.0 > g.1 + 4 * workers { g = cv.wait(g).unwrap(); }
                    g.0 += 1;
                    g.0 - 1
                };
                if j >= jobs.len() { return; }
                let r = file.b(jobs[j]).and_then(inflate);
                st.lock().unwrap().2.insert(j, r);
                cv.notify_all();
            });
        }
        let mut go = || {
            for j in 0..jobs.len() {
                let r = {
                    let mut g = st.lock().unwrap();
                    loop {
                        if let Some(r) = g.2.remove(&j) { g.1 = j + 1; break r; }
                        g = cv.wait(g).unwrap();
                    }
                };
                cv.notify_all();
                each(j, r?)?;
            }
            Ok(())
        };
        let r = go();
        st.lock().unwrap().0 = jobs.len();
        cv.notify_all();
        r
    })
}

/// turning angles for rows at places (t, y, x)
fn turn(places: impl Iterator<Item = [usize; 3]>) -> Vec<f32> {
    let inv: [f32; 32] = std::array::from_fn(|i| 1. / 1e7f32.powf((2 * i) as f32 / 64.));
    let mut o = vec![];
    for p in places {
        let a: [f32; 32] = std::array::from_fn(|i| p[if i % 3 == 1 { 1 } else if i % 3 == 2 && i < 30 { 2 } else { 0 }] as f32 * inv[i]);
        o.extend(a.iter().map(|x| x.cos()));
        o.extend(a.iter().map(|x| x.sin()));
    }
    o
}

impl Net {
    /// pre: the words in front of every screen. max: most tokens of 32 x 32 pixels a screen may have, 2040 fit 1920 x 1088
    pub fn load(file: &File, device: i32, pre: &str, max: usize) -> Res<Net> {
        let mut cu = Cu::new(device)?;
        let mut f = HashMap::new();
        let ptx = String::from_utf8(inflate(include_bytes!("../kernels/finder.ptx.z"))?).map_err(|e| e.to_string())?;
        let m = cu.module(&ptx, REGS)?;
        for l in ptx.lines().filter_map(|l| l.split_once(".entry ")) {
            let n = l.1.split('(').next().unwrap().trim();
            let p: Vec<u32> = n.strip_prefix("ig_").map_or(vec![], |s| s.split('_').map(|x| x.parse().unwrap()).collect());
            let sh = if p.len() == 4 && p[1] > 1 { p[2] * p[3] * 2048 } else if n == "askrec" { (MAXT * 512 + MAXT * MAXT * 8 + MAXT * 20) as u32 } else if n == "askrec2" { (MAXT * 920 + MAXT * MAXT * 8 + 8192) as u32 } else if n == "askp" { (64 * 129 * 4 + MAXT * 768) as u32 } else { 0 };
            f.insert(n.to_string(), cu.func(m, n, sh, 0)?);
        }
        // six kernels come with the model file
        let (src, kern) = file.kernels()?;
        let mut mods = HashMap::new();
        for n in ["t_kkt", "t_wu", "t_h", "t_o", "t_lattn", "t_gemm_32_1024_0_0_0"] {
            let k = kern.get(n).ok_or_else(|| format!("the model file has no kernel {n}"))?;
            if let std::collections::hash_map::Entry::Vacant(e) = mods.entry(k.ptx) { e.insert(cu.module(&src[k.ptx], 0)?); }
            f.insert(n.into(), cu.func(mods[&k.ptx], &k.func, k.shared, k.warps)?);
        }
        let (words, (t, sp)) = (file.words()?, file.tokens()?);
        let mut tok = Tok::new(t, sp);
        let pre = tok.encode(pre);
        let (maxl, maxv) = (al((max + pre.len()).max(MAXR), 64) + 64, al(max * 4, 128));

        // Buffers. The picture tower and the layers never run at the same time, so they share one block
        let x = cu.alloc(maxl * D * 2)?;
        let ml = al((maxl * 16384 + SPARE).max(maxv * 4608), 256);
        let xsn = al((maxv * 48).max(maxl * 128), 256);
        let one = [maxl * 2048, maxl * 4096, maxl * 4096, maxl * 4096, maxl * 2048, maxl * 64, maxl * 32, maxl * 64, (maxl / 64 + 1) << 19];
        let two = [maxv * 1536, maxv * 1536, maxv * 768, maxv * 48, maxv * 768, maxv * 768, maxv * 48];
        let sum = |v: &[usize]| v.iter().map(|n| al(*n, 256)).sum::<usize>();
        let arena = cu.alloc(ml + xsn + sum(&one).max(sum(&two)))?;
        let place = |v: &[usize]| { let mut at = arena + (ml + xsn) as u64; v.iter().map(|n| { let p = at; at += al(*n, 256) as u64; p }).collect::<Vec<_>>() };
        let (p, q) = (place(&one), place(&two));
        let a = cu.alloc(maxl * 2048)?; // its upper triangles must stay zero
        cu.zero(a, maxl * 2048)?;
        let b = Buf {
            x, m: arena, xs: arena + ml as u64, a, n: p[0], qb: p[1], kb: p[2], vb: p[3], xi: p[4], ab: p[5], beta: p[6], g: p[7], h: p[8],
            vx: q[0], vi: q[1], vq: q[2], vqs: q[3], vk: q[4], vv: q[5], vks: q[6],
            ms: cu.alloc((maxv * 192).max(maxl * 256))?, ps: cu.alloc(maxv * 96)?, rot: cu.alloc(maxl * 256)?,
            q: cu.alloc(64 * KD * 4)?, heat: cu.alloc(maxv * 4 * 64)?, o: cu.alloc(2 * MAXR * 8 * 257 * 4)?,
            dims: cu.alloc(64 * 8)?, hx: cu.alloc(64 * 1024 * 4)?, hh: cu.alloc(64 * 1024 * 4)?, hk: cu.alloc(64 * 256 * 4)?, hnh: cu.alloc(64 * 256 * 4)?, hnul: cu.alloc(64 * 4)?, hbq: cu.alloc(64 * 256 * 4)?,
            hout: cu.alloc(64 * 49 * 4)?, hsel: cu.alloc(64 * 24 * 4)?, hz: cu.alloc(64 * 24 * 256 * 4)?, hz2: cu.alloc(64 * 24 * 256 * 4)?, hbox: cu.alloc(64 * 24 * 4 * 4)?, hrows: cu.alloc(64 * 4)?,
        };
        let saved = vec![];
        let (stage, pic) = (cu.host(STAGE)?, cu.host(1920 * 1080 * 4)?);
        let (dense, table, quant) = (file.dense()?, file.pos()?, file.quant());
        let tiles = (file.tile("lattn"), file.tile("32_1024"));
        let pick = [cu.alloc(maxl * 4)?, cu.alloc(maxl * 4)?, cu.alloc(maxv * 256)?];
        let mut s = Net { cu, tok, words, cpu: HashMap::new(), f, mats: HashMap::new(), small: HashMap::new(), table, tiles, maxl, maxv, b, saved, at: 0, kept: vec![], pool: vec![], held: None, img: (0, 0), tmp: (0, 0), views: HashMap::new(), puts: vec![], reads: HashMap::new(), asks: HashMap::new(), graphs: HashMap::new(), pgraphs: HashMap::new(), rgraphs: HashMap::new(), pre, seen: vec![], zoom: 1., skip: None, pick, stage, pic, dimh: Host { p: std::ptr::null_mut(), n: 0 }, trace: None, slow: false };
        s.dimh = s.cu.host(64 * 8)?;
        for k in 0..2 { s.at = k; s.slot()?; }
        s.at = 0;
        let shift = s.load_weights(&file, &quant)?;
        for (k, v) in dense {
            if k == "digits" || k.starts_with("heads.") && k != "heads.key.bias" { if k.starts_with("heads.") { let p = s.put(&v)?; s.small.insert(k.clone(), p); } s.cpu.insert(k, v); continue; }
            let p = if k.ends_with(".ab") {
                s.put(&v.iter().map(|&x| bf(x)).collect::<Vec<u16>>())?
            } else if k == "vision.patch.bias" {
                s.put(&v.iter().zip(&shift).map(|(a, b)| a + b * 0.5 / 127.5).collect::<Vec<f32>>())?
            } else {
                s.put(&v)?
            };
            s.small.insert(k, p);
        }
        s.cu.launch(&s.k("fillf", [cd(maxv * 24, 256), 1, 1], 256, &[P(s.b.ps), F(1. / 127.5), i(maxv * 24)])?)?;
        s.cu.sync()?;
        Ok(s)
    }
    /// room for the screen `at`
    fn slot(&mut self) -> Res<()> {
        while self.saved.len() <= self.at {
            let (l, v) = (self.maxl, self.maxv);
            let p = self.cu.alloc(STATE + 12 * l * 1024 + v * KD * 2)?;
            let k = p + STATE as u64;
            let s = Saved { state: p, conv: p + (18 << 19), k, v: k + (6 * l * 1024) as u64, keys: k + (12 * l * 1024) as u64 };
            self.saved.push(s);
            self.seen.push(None);
        }
        Ok(())
    }
    /// Puts away what was read at the current place. Gives its number for `fetch`
    pub fn keep(&mut self) -> Res<usize> {
        let s = self.seen[self.at].clone().ok_or("read a screen first")?;
        let (row, keys) = (al(s.n, 64) * 1024, s.tiles.len() * 4 * KD * 2);
        let need = al(STATE + 12 * row + keys, 256);
        let j = match self.pool.iter().position(|c| c.1 + need <= POOL) { Some(j) => j, None => { let p = self.cu.alloc(POOL)?; self.pool.push((p, 0)); self.pool.len() - 1 } };
        let p = self.pool[j].0 + self.pool[j].1 as u64;
        self.pool[j].1 += need;
        let (v, kv) = (&self.saved[self.at], p + STATE as u64);
        self.cu.copy(p, v.state, STATE)?;
        self.cu.copy_rows((kv, row), (v.k, self.maxl * 1024), row, 12)?;
        self.cu.copy(kv + (12 * row) as u64, v.keys, keys)?;
        self.kept.push(Kept { p, seen: s });
        if self.at == 1 { self.held = Some(self.kept.len() - 1); }
        Ok(self.kept.len() - 1)
    }
    /// Puts number j back at place 1 and goes there. Takes about 0.1 ms, so that one set of recorded launches serves everything that was put away
    pub fn fetch(&mut self, j: usize) -> Res<()> {
        self.at = 1;
        if self.held == Some(j) { return Ok(()); }
        let (k, v) = (&self.kept[j], &self.saved[1]);
        let (row, keys, kv) = (al(k.seen.n, 64) * 1024, k.seen.tiles.len() * 4 * KD * 2, k.p + STATE as u64);
        self.cu.sync()?; // the numbers of the one before have left the page-locked memory
        self.cu.copy(v.state, k.p, STATE)?;
        self.cu.copy_rows((v.k, self.maxl * 1024), (kv, row), row, 12)?;
        self.cu.copy(v.keys, kv + (12 * row) as u64, keys)?;
        self.seen[1] = Some(k.seen.clone());
        self.held = Some(j);
        self.size()
    }
    /// forget what was put away; pieces of memory that the last screen did not need go back
    pub fn clear(&mut self) -> Res<()> {
        self.kept.clear();
        self.held = None;
        if self.pool.iter().any(|c| c.1 == 0) { self.cu.sync()?; }
        for c in std::mem::take(&mut self.pool) { if c.1 == 0 { self.cu.free(c.0, POOL)?; } else { self.pool.push((c.0, 0)); } }
        Ok(())
    }
    /// rows and cells at the current place, for the launches
    fn size(&mut self) -> Res<()> {
        let s = self.seen[self.at].as_ref().ok_or("read a screen first")?;
        let d = self.dimh.slice::<i32>(self.at * 8, 2);
        d.copy_from_slice(&[s.n as i32, (s.tiles.len() * 4) as i32]);
        self.cu.up(self.b.dims + self.at as u64 * 8, d)
    }
    /// the launches for screens refer to buffers that are about to change
    fn drop_reads(&mut self) { let _ = self.cu.sync(); self.reads.clear(); for (_, g) in self.rgraphs.drain() { self.cu.drop_graph(g); } }
    pub fn info(&self) -> String { format!("{}, {} MB of GPU memory", self.cu.name, self.cu.total / 1_000_000) }
    /// call once on every thread that uses the network
    pub fn bind(&self) -> Res<()> { self.cu.bind() }

    fn load_weights(&mut self, file: &File, q: &HashMap<String, Quant>) -> Res<Vec<f32>> {
        let mut groups: Vec<(Vec<String>, bool)> = ["vision.patch", "vision.m1", "vision.m2", "heads.key", "heads.fine"].iter().map(|n| (vec![n.to_string()], false)).collect();
        for l in 0..12 { for n in ["qkv", "proj", "fc1", "fc2"] { groups.push((vec![format!("vision.blocks.{l}.{n}")], false)); } }
        for l in 0..24 {
            let nm = |n: &[&str]| n.iter().map(|n| format!("layers.{l}.{n}")).collect::<Vec<_>>();
            if ATTN.contains(&l) {
                groups.push((nm(&["mix.q_proj", "mix.k_proj", "mix.v_proj"]), false));
                groups.push((nm(&["mix.o_proj"]), false));
            } else {
                groups.push((nm(&["mix.in_proj_qkv", "mix.in_proj_z"]), false));
                groups.push((nm(&["mix.out_proj"]), false));
            }
            groups.push((nm(&["mlp.gate_proj", "mlp.up_proj"]), true));
            groups.push((nm(&["mlp.down_proj"]), false));
        }
        // place every part, then stream the compressed pieces through the packing kernel
        struct Part { name: String, dst: Mat, ds: f32, mul: usize, off: usize }
        let (mut parts, mut jobs, mut last) = (vec![], vec![], vec![]);
        for (names, weave) in &groups {
            let qs = names.iter().map(|n| q.get(n).ok_or_else(|| format!("the model file has no {n}"))).collect::<Res<Vec<_>>>()?;
            let (bits, k, n) = (qs[0].bits, qs[0].inp, qs.iter().map(|q| q.out).sum::<usize>());
            if qs.iter().any(|q| q.bits != bits || q.inp != k) { return Err(format!("{} mixes bit widths, the engine does not know that", names[0])); }
            let g = n * k / 64;
            let dst = Mat { nib: self.cu.alloc(g * 32)?, ext: if bits > 4 { self.cu.alloc(g * (bits - 4) * 8)? } else { 0 }, sc: self.cu.alloc(g * 2)?, gs: (qs[0].smax / 8. - 8.).exp2() / (1 << (8 - bits)) as f32, bits, n, k };
            self.mats.insert(names[0].clone(), dst);
            let mut off = 0;
            for (j, (name, p)) in names.iter().zip(&qs).enumerate() {
                for c in &p.chunks { jobs.push(*c); last.push(None); }
                *last.last_mut().unwrap() = Some(parts.len());
                parts.push(Part { name: name.clone(), dst, ds: (p.smax - qs[0].smax) / 8., mul: if *weave { 2 } else { 1 }, off: if *weave { j } else { off / 64 } });
                off += p.out;
            }
        }
        let biggest = q.values().map(|q| if q.bits > 4 { q.out * q.inp } else { q.out * q.inp / 2 }).max().unwrap();
        let (scr, scc) = (self.cu.alloc(biggest)?, self.cu.alloc(1 << 20)?);
        let (mut fill, mut shift, mut patch) = (0usize, vec![], vec![]);
        {
            let s = &*self;
            unpack_all(file, &jobs, |j, v| {
                s.cu.up(scr + fill as u64, &v)?;
                fill += v.len();
                if j < q["vision.patch"].chunks.len() { patch.extend_from_slice(&v); }
                let Some(p) = last[j].map(|j: usize| &parts[j]) else { return Ok(()) };
                let w = &q[&p.name];
                let c = inflate(file.b(w.scales)?)?;
                s.cu.up(scc, &c)?;
                fill = 0;
                if p.name == "vision.patch" {
                    // pixels enter the integer product shifted by half a step, which adds a constant to every output
                    let g = w.inp / 64;
                    let val = |a: usize| if w.bits > 4 { patch[a] } else { (patch[a / 2] >> ((a & 1) * 4)) & 15 };
                    shift = (0..w.out).map(|o| (0..g).map(|k| {
                        let z = c[o * g + k];
                        let t: i32 = (0..64).map(|x| val(o * w.inp + k * 64 + x) as i32 - (1 << (w.bits - 1))).sum();
                        t as f32 * ((w.smax - (z & 127) as f32) / 8.).exp2() * if z & 128 != 0 { -1. } else { 1. }
                    }).sum()).collect();
                }
                s.cu.launch(&s.k("pack", [cd(w.out * w.inp / 64 * 4, 256), 1, 1], 256, &[P(scr), P(scc), P(p.dst.nib), P(p.dst.ext), P(p.dst.sc), F(p.ds), i(w.out), i(w.inp), i(p.mul), i(p.off), i(w.bits)])?)?;
                s.cu.sync()
            })?;
        }
        self.cu.free(scr, biggest)?;
        self.cu.free(scc, 1 << 20)?;
        Ok(shift)
    }

    // ---- launch builders ----
    fn k(&self, n: &str, grid: [u32; 3], block: u32, a: &[Arg]) -> Res<Launch> {
        Ok(Launch::new(*self.f.get(n).ok_or_else(|| format!("no kernel {n}"))?, grid, block, a))
    }
    /// kernels from the model file take two unused pointers at the end
    fn t(&self, n: &str, grid: [u32; 3], a: &[Arg]) -> Res<Launch> {
        let mut a = a.to_vec();
        a.extend([P(0), P(0)]);
        self.k(n, grid, 32 * self.f[n].warps, &a)
    }
    /// one warp per row, eight rows per block
    fn rows(&self, n: &str, rows: usize, a: &[Arg]) -> Res<Launch> { self.k(n, [cd(rows, 8), 1, 1], 256, a) }
    fn s(&self, n: &str) -> Arg { P(self.small[n]) }
    /// out = x * matrix. mode 0 plain, 1 add to out, 2 swiglu, 3 gelu tanh, 4 gelu erf (2 to 4 give int8 and scales)
    #[allow(clippy::too_many_arguments)]
    fn mul(&self, name: &str, mode: usize, x: Ptr, xs: Ptr, rows: usize, out: Ptr, outs: Ptr, bias: Arg, split: usize) -> Res<Launch> {
        let w = self.mats[name];
        if rows <= 64 && w.bits == 4 && mode <= 2 && !self.slow { // few rows: the kernel that splits the inputs between warps
            let (wn, ks) = if mode == 2 { (4, 2) } else { (1, 8) };
            let mut f = self.f[&format!("igk_4_{mode}")];
            f.shared = (32 * 32 * wn * 4 + if mode == 2 { 32 * 32 * wn * 2 } else { 0 }) as u32;
            let a = [P(x), P(xs), P(w.nib), P(w.ext), P(w.sc), P(out), P(outs), bias, F(w.gs), i(rows), i(w.n), i(w.k), i(if split > 0 { split } else { w.n })];
            return Ok(Launch::new(f, [(w.n / (32 * wn)) as u32, cd(rows, 32), 1], (32 * wn * ks) as u32, &a));
        }
        let (wm, wn) = if mode == 2 { (1, 4) } else { (2, 2) };
        let sms = self.cu.sms as u32;
        let tiles = cd(rows, 32 * wm) * (w.n / (32 * wn)) as u32;
        let a = [P(x), P(xs), P(w.nib), P(w.ext), P(w.sc), P(out), P(outs), bias, F(w.gs), i(rows), i(w.n), i(w.k), i(sms as usize), I(2), i(if split > 0 { split } else { w.n })];
        self.k(&format!("ig_{}_{mode}_{wm}_{wn}", w.bits), [tiles.div_ceil(sms) * sms, 1, 1], (32 * wm * wn) as u32, &a)
    }
    fn put<T: Copy>(&mut self, v: &[T]) -> Res<Ptr> { let p = self.cu.alloc(size_of_val(v))?; self.cu.up(p, v)?; self.puts.push((p, size_of_val(v))); Ok(p) }
    fn resampler(&mut self, n: usize, m: usize) -> Res<Table> { let (lo, w, k) = filter(n, m); Ok(Table { lo: self.put(&lo)?, w: self.put(&w)?, k: k as i32 }) }

    /// position tables for a picture of gh x gw patches
    fn grid(&self, gh: usize, gw: usize) -> (Vec<f32>, Vec<f32>) {
        let (mut pos, mut rot) = (vec![0f32; gh * gw * 768], vec![0f32; gh * gw * 64]);
        let inv: [f32; 16] = std::array::from_fn(|k| 1. / 10000f32.powf((2 * k) as f32 / 32.));
        // the 48 x 48 position table, stretched to the grid
        let line = |n: usize| -> Vec<(usize, usize, f64)> { (0..n).map(|k| { let x = if k + 1 == n { 47. } else { (k as f64 * (47. / (n - 1) as f64)) as f32 }; let a = x as usize; (a, (a + 1).min(47), x as f64 - a as f64) }).collect() };
        let (ys, xs) = (line(gh), line(gw));
        for y in 0..gh {
            for x in 0..gw {
                let r = ((y / 2) * (gw / 2) + x / 2) * 4 + (y & 1) * 2 + (x & 1);
                let ((y0, y1, dy), (x0, x1, dx)) = (ys[y], xs[x]);
                let t = |a: usize, b: usize| &self.table[(a * 48 + b) * 768..][..768];
                let (a, b, c, d) = (t(y0, x0), t(y0, x1), t(y1, x0), t(y1, x1));
                for (k, o) in pos[r * 768..][..768].iter_mut().enumerate() { *o = (a[k] as f64 * ((1. - dy) * (1. - dx)) + b[k] as f64 * ((1. - dy) * dx) + c[k] as f64 * (dy * (1. - dx)) + d[k] as f64 * (dy * dx)) as f32; }
                for k in 0..16 { for (j, v) in [(0, y), (16, x)] { let e = (v as f64 * inv[k] as f64) as f32; rot[r * 64 + j + k] = e.cos(); rot[r * 64 + 32 + j + k] = e.sin(); } }
            }
        }
        (pos, rot)
    }
    /// size the network sees a picture in: the nearest multiples of 32, smaller when it would be too much
    pub fn fit(&self, w: usize, h: usize) -> (usize, usize) {
        let most = (self.maxl - 64 - self.pre.len()).min(self.maxv / 4);
        let mut z = self.zoom;
        loop {
            let r = |v: usize| ((v as f64 * z / 32.).round() as usize).max(2);
            if r(w) * r(h) <= most { return (r(w) * 32, r(h) * 32); }
            z *= 0.995;
        }
    }

    /// rows of a table, `bytes` each, picked by number
    fn take(&self, from: Ptr, to: Ptr, ix: Ptr, n: usize, bytes: usize) -> Res<Launch> { self.k("take", [cd(n * bytes / 16, 256), 1, 1], 256, &[P(from), P(to), P(ix), i(n), i(bytes / 16)]) }

    /// picture -> int8 patches -> tower -> rows of the first layer at `out`, and the tower's part of the pointer keys
    fn tower(&self, l: &mut Vec<Op>, v: &View, (w, h, ch): (usize, usize, usize), (nw, nh): (usize, usize), k: usize, out: Ptr) -> Res<()> {
        let (b, xi) = (&self.b, self.b.vi);
        let m = nh / 16 * (nw / 16);
        l.push(Op::Run(self.k("rsh", [cd(h * nw, 256), 1, 1], 256, &[P(self.img.0), P(v.t[0].lo), P(v.t[0].w), I(v.t[0].k), i(w), i(h), i(nw), P(self.tmp.0), i(ch)])?));
        l.push(Op::Run(self.k("rsvq", [cd(nh * nw, 256), 1, 1], 256, &[P(self.tmp.0), P(v.t[1].lo), P(v.t[1].w), I(v.t[1].k), i(h), i(nh), i(nw), I(0), I(2), P(xi)])?));
        l.push(Op::Run(self.mul("vision.patch", 0, xi, b.ps, m, b.vx, 0, self.s("vision.patch.bias"), 0)?));
        l.push(Op::Run(self.k("addf", [cd(m * 768, 256), 1, 1], 256, &[P(b.vx), P(v.pos), L((m * 768) as i64)])?));
        let (m, turns) = if k * 4 < m { // go on with the tiles that show something
            l.push(Op::Run(self.take(b.vx, b.m, self.pick[1], k, 6144)?));
            l.push(Op::Copy(b.vx, b.m, k * 6144));
            l.push(Op::Run(self.take(v.rot, self.pick[2], self.pick[1], k, 1024)?));
            (k * 4, self.pick[2])
        } else { (m, v.rot) };
        let norm = |n: &str, mg: usize| self.rows("lnq", m, &[P(b.vx), self.s(&format!("{n}.weight")), self.s(&format!("{n}.bias")), P(xi), P(b.xs), i(m), i(mg)]);
        for k in 0..12 {
            let nm = |x: &str| format!("vision.blocks.{k}.{x}");
            let bias = |x: &str| self.s(&format!("vision.blocks.{k}.{x}.bias"));
            l.push(Op::Run(norm(&nm("norm1"), 1)?));
            l.push(Op::Run(self.mul(&nm("qkv"), 0, xi, b.xs, m, b.m, 0, bias("qkv"), 0)?));
            l.push(Op::Run(self.rows("vispre3", al(m, 64), &[P(b.m), P(turns), P(b.vq), P(b.vqs), P(b.vk), P(b.vv), P(b.vks), i(m), i(al(m, 64)), I(0)])?));
            l.push(Op::Run(self.k("vat8", [cd(m.div_ceil(16) * 12, 4), 1, 1], 128, &[P(b.vq), P(b.vqs), P(b.vk), P(b.vv), P(b.vks), P(xi), P(b.xs), i(m), i(al(m, 64)), I(0)])?));
            l.push(Op::Run(self.mul(&nm("proj"), 1, xi, b.xs, m, b.vx, 0, bias("proj"), 0)?));
            l.push(Op::Run(norm(&nm("norm2"), 1)?));
            l.push(Op::Run(self.mul(&nm("fc1"), 3, xi, b.xs, m, b.m, b.ms, bias("fc1"), 0)?));
            l.push(Op::Run(self.mul(&nm("fc2"), 1, b.m, b.ms, m, b.vx, 0, bias("fc2"), 0)?));
            if self.trace.is_some() { l.push(Op::Mark(b.vx, m * 768)); }
        }
        l.push(Op::Run(self.rows("lnq2", m, &[P(b.vx), self.s("vision.norm.weight"), self.s("vision.norm.bias"), P(xi), P(b.xs), i(m)])?));
        l.push(Op::Run(self.mul("heads.fine", 0, xi, b.xs, m, self.saved[self.at].keys, 0, P(0), 0)?));
        l.push(Op::Run(norm("vision.norm", 4)?));
        l.push(Op::Run(self.mul("vision.m1", 4, xi, b.xs, m / 4, b.m, b.ms, self.s("vision.m1.bias"), 0)?));
        l.push(Op::Run(self.mul("vision.m2", 0, b.m, b.ms, m / 4, out, 0, self.s("vision.m2.bias"), 0)?));
        Ok(())
    }

    /// The layers over the n rows of words and picture that end at row t, a multiple of 64. What lies in front is zero and stays zero, so it changes nothing in the recurrent layers; the attention layers skip it.
    fn layers(&self, l: &mut Vec<Op>, t: usize, n: usize) -> Res<()> {
        let (b, sv) = (&self.b, &self.saved[self.at]);
        let (nt, si, x) = ((t / 64) as u32, i(t), b.x + ((t - n) * D * 2) as u64);
        // w, u, vn reuse the space of q, k, v once those are convolved; z sits behind them and must survive, also the one block too many of vn
        let at = |p: Ptr, bytes: usize| p + bytes as u64;
        let (w, u, vn, m, z) = (b.m, at(b.m, t * 4096), at(b.m, t * 8192), at(b.m, SPARE), at(b.m, SPARE + t * 12288));
        let (mut rec, mut att) = (0, 0);
        for k in 0..24 {
            let nm = |x: &str| format!("layers.{k}.{x}");
            let w8 = |x: &str| self.s(&format!("layers.{k}.{x}"));
            if ATTN.contains(&k) {
                l.push(Op::Run(self.rows("rmsq", n, &[P(x), w8("n1.weight"), P(b.xi), P(b.xs), P(0), i(n)])?));
                l.push(Op::Run(self.mul(&nm("mix.q_proj"), 0, b.xi, b.xs, n, b.m, 0, P(0), 0)?));
                l.push(Op::Run(self.rows("attnpre2", n * 10, &[P(b.m), w8("mix.q_norm.weight"), w8("mix.k_norm.weight"), P(b.rot), P(b.qb), P(b.kb), i(n)])?));
                l.push(Op::Run(self.k("keep", [cd(al(n, 8) * 512, 256), 1, 1], 256, &[P(b.kb), P(b.m), P(at(sv.k, att * self.maxl * 1024)), P(at(sv.v, att * self.maxl * 1024)), i(n)])?));
                l.push(Op::Run(self.t("t_lattn", [cd(n, self.tiles.0), 8, 1], &[P(b.qb), P(b.kb), P(b.m + 2 * 4608), P(b.m + 2 * 256), P(b.vb), i(n)])?));
                l.push(Op::Run(self.k("q8", [cd(n * 128, 256), 1, 1], 256, &[P(b.vb), P(b.xi), P(b.xs), i(n), I(2048)])?));
                l.push(Op::Run(self.mul(&nm("mix.o_proj"), 1, b.xi, b.xs, n, x, 0, P(0), 0)?));
                att += 1;
            } else {
                l.push(Op::Run(self.rows("rmsq", t, &[P(b.x), w8("n1.weight"), P(b.xi), P(b.xs), P(b.n), si])?));
                l.push(Op::Run(self.mul(&nm("mix.in_proj_qkv"), 0, b.xi, b.xs, t, m, 0, P(0), 6144)?));
                l.push(Op::Copy(at(sv.conv, rec * 3 * 12288), at(m, (t - 3) * 12288), 3 * 12288));
                l.push(Op::Run(self.k("gdnpre2", [nt, 12, 1], 128, &[P(m), w8("mix.conv"), P(b.qb), P(b.kb), P(b.vb)])?));
                l.push(Op::Run(self.t("t_gemm_32_1024_0_0_0", [cd(t, self.tiles.1), 1, 1], &[P(b.n), w8("mix.ab"), P(b.ab), si])?));
                l.push(Op::Run(self.k("gate2", [nt * 2, 1, 1], 256, &[P(b.ab), w8("mix.A_log"), w8("mix.dt_bias"), P(b.beta), P(b.g), I(nt as i32)])?));
                l.push(Op::Run(self.t("t_kkt", [nt, 16, 1], &[P(b.kb), P(b.g), P(b.beta), P(b.a), si])?));
                l.push(Op::Run(self.t("t_wu", [nt, 16, 1], &[P(b.kb), P(b.vb), P(b.beta), P(w), P(u), P(b.a), P(b.g), si])?));
                // one block more than there is: the state in front of it is the state after the whole screen
                l.push(Op::Run(self.t("t_h", [4, 16, 1], &[P(b.kb), P(u), P(w), P(vn), P(b.g), P(b.h), i(t + 64)])?));
                l.push(Op::Copy(at(sv.state, rec << 19), at(b.h, (t / 64) << 19), 1 << 19));
                l.push(Op::Run(self.t("t_o", [1, nt, 16], &[P(b.qb), P(b.kb), P(vn), P(b.h), P(b.g), P(b.vb), F(128f32.powf(-0.5)), si])?));
                l.push(Op::Run(self.rows("gdnpost2", t * 16, &[P(b.vb), P(z), w8("mix.norm"), P(b.xi), P(b.xs), si])?));
                l.push(Op::Run(self.mul(&nm("mix.out_proj"), 1, b.xi, b.xs, t, b.x, 0, P(0), 0)?));
                rec += 1;
            }
            l.push(Op::Run(self.rows("rmsq", n, &[P(x), w8("n2.weight"), P(b.xi), P(b.xs), P(0), i(n)])?));
            l.push(Op::Run(self.mul(&nm("mlp.gate_proj"), 2, b.xi, b.xs, n, b.m, b.ms, P(0), 0)?));
            l.push(Op::Run(self.mul(&nm("mlp.down_proj"), 1, b.m, b.ms, n, x, 0, P(0), 0)?));
            if self.trace.is_some() { l.push(Op::Mark(x, n * D)); }
        }
        Ok(())
    }
    /// The layers over q questions of t rows each, from what is kept of a screen of n rows
    fn questions(&self, n: usize, q: usize, t: usize) -> Res<Vec<Op>> {
        let (b, sv, r) = (&self.b, &self.saved[self.at], q * t);
        let at = |p: Ptr, bytes: usize| p + bytes as u64;
        let (mut l, mut rec, mut att) = (vec![], 0, 0);
        let mut ask = self.f["askrec"];
        ask.shared = (t * 512 + t * t * 8 + t * 20) as u32;
        // the attention in pieces: enough blocks to fill the GPU, as long as the pieces fit their room
        let mut rec2 = self.f["askrec2"];
        rec2.shared = (t * 920 + t * t * 8 + 8192) as u32;
        let mut part = self.f["askp"];
        part.shared = (64 * 129 * 4 + t * 768) as u32;
        let c = (288 / (8 * q)).saturating_sub(1).clamp(1, al(self.maxl, 8).div_ceil(64)).min(2 * MAXR / r - 1).max(1);
        let dn = P(self.b.dims + self.at as u64 * 8);
        for k in 0..24 {
            let nm = |x: &str| format!("layers.{k}.{x}");
            let w8 = |x: &str| self.s(&format!("layers.{k}.{x}"));
            l.push(Op::Run(self.rows("rmsq", r, &[P(b.x), w8("n1.weight"), P(b.xi), P(b.xs), P(b.n), i(r)])?));
            if ATTN.contains(&k) {
                l.push(Op::Run(self.mul(&nm("mix.q_proj"), 0, b.xi, b.xs, r, b.m, 0, P(0), 0)?));
                l.push(Op::Run(self.rows("attnpre2", r * 10, &[P(b.m), w8("mix.q_norm.weight"), w8("mix.k_norm.weight"), P(b.rot), P(b.qb), P(b.kb), i(r)])?));
                if self.slow {
                    l.push(Op::Run(self.k("askat", [cd(t, 8) * (q * 8) as u32, 1, 1], 64, &[P(b.qb), P(b.kb), P(b.m), P(at(sv.k, att * self.maxl * 1024)), P(at(sv.v, att * self.maxl * 1024)), P(b.vb), i(n), i(q), i(t)])?));
                } else {
                    l.push(Op::Run(Launch::new(part, [((c + 1) * 8 * q) as u32, 1, 1], 256, &[P(b.qb), P(b.kb), P(b.m), P(at(sv.k, att * self.maxl * 1024)), P(at(sv.v, att * self.maxl * 1024)), P(b.o), dn, i(q), i(t), i(c)])));
                    l.push(Op::Run(self.rows("askf", r * 8, &[P(b.o), P(b.m), P(b.vb), i(r), i(c), dn])?));
                }
                l.push(Op::Run(self.k("q8", [cd(r * 128, 256), 1, 1], 256, &[P(b.vb), P(b.xi), P(b.xs), i(r), I(2048)])?));
                l.push(Op::Run(self.mul(&nm("mix.o_proj"), 1, b.xi, b.xs, r, b.x, 0, P(0), 0)?));
                att += 1;
            } else {
                l.push(Op::Run(self.mul(&nm("mix.in_proj_qkv"), 0, b.xi, b.xs, r, b.m, 0, P(0), 6144)?));
                l.push(Op::Run(self.t("t_gemm_32_1024_0_0_0", [cd(r, self.tiles.1), 1, 1], &[P(b.n), w8("mix.ab"), P(b.ab), i(r)])?));
                if self.slow {
                    l.push(Op::Run(Launch::new(ask, [(q * 16) as u32, 1, 1], 128, &[P(b.m), P(at(sv.conv, rec * 3 * 12288)), w8("mix.conv"), P(b.ab), w8("mix.A_log"), w8("mix.dt_bias"), P(at(sv.state, rec << 19)), P(b.h), P(b.vb), i(q), i(t)])));
                } else {
                    l.push(Op::Run(Launch::new(rec2, [(q * 64) as u32, 1, 1], 128, &[P(b.m), P(at(sv.conv, rec * 3 * 12288)), w8("mix.conv"), P(b.ab), w8("mix.A_log"), w8("mix.dt_bias"), P(at(sv.state, rec << 19)), P(b.vb), i(q), i(t)])));
                }
                l.push(Op::Run(self.rows("gdnpost2", r * 16, &[P(b.vb), P(at(b.m, r * 12288)), w8("mix.norm"), P(b.xi), P(b.xs), i(r)])?));
                l.push(Op::Run(self.mul(&nm("mix.out_proj"), 1, b.xi, b.xs, r, b.x, 0, P(0), 0)?));
                rec += 1;
            }
            l.push(Op::Run(self.rows("rmsq", r, &[P(b.x), w8("n2.weight"), P(b.xi), P(b.xs), P(0), i(r)])?));
            l.push(Op::Run(self.mul(&nm("mlp.gate_proj"), 2, b.xi, b.xs, r, b.m, b.ms, P(0), 0)?));
            l.push(Op::Run(self.mul(&nm("mlp.down_proj"), 1, b.m, b.ms, r, b.x, 0, P(0), 0)?));
            if self.trace.is_some() { l.push(Op::Mark(b.x, r * D)); }
        }
        l.push(Op::Run(self.rows("rmsq", r, &[P(b.x), self.s("norm.weight"), P(0), P(0), P(b.n), i(r)])?));
        Ok(l)
    }
    /// for measuring: GPU time of each kernel of the last list of launches for questions (0) or for a screen (1), added up by kernel
    pub fn profile(&self, which: usize) -> Res<Vec<(String, f64, usize)>> {
        let l = if which == 0 { self.asks.iter().min_by_key(|(k, _)| k[1]).map(|x| x.1) } else { self.reads.values().next() }.ok_or("nothing to measure")?;
        let names: HashMap<usize, &String> = self.f.iter().map(|(n, f)| (f.f as usize, n)).collect();
        let mut t: HashMap<String, (f64, usize)> = HashMap::new();
        for _ in 0..20 {
            self.cu.sync()?;
            let mut ev = vec![(self.cu.event()?, String::new())];
            for o in l {
                let n = match o { Op::Run(x) => { self.cu.launch(x)?; names.get(&x.id()).map_or("?".to_string(), |s| s.to_string()) } Op::Copy(to, from, n) => { self.cu.copy(*to, *from, *n)?; "copy".into() } Op::Zero(p, n) => { self.cu.zero(*p, *n)?; "zero".into() } Op::Mark(..) => continue };
                ev.push((self.cu.event()?, n));
            }
            self.cu.sync()?;
            for k in 1..ev.len() { let e = t.entry(ev[k].1.clone()).or_default(); e.0 += self.cu.since(ev[k - 1].0, ev[k].0)? as f64 / 20.; e.1 += 1; }
        }
        let mut v: Vec<_> = t.into_iter().map(|(k, (a, b))| (k, a, b / 20)).collect();
        v.sort_by(|a, b| b.1.total_cmp(&a.1));
        Ok(v)
    }
    /// the pointer head after the questions: q questions, m cells of the screen
    fn head(&self, q: usize, m: usize, scale: f32) -> Res<Vec<Op>> {
        let (b, n, keys, dn) = (&self.b, q * 24, self.saved[self.at].keys, P(self.b.dims + self.at as u64 * 8));
        #[allow(clippy::too_many_arguments)]
        let lin = |w: &str, x: Ptr, y: Ptr, o: usize, i_: usize, bb: usize, act: i32, mul: Ptr, per: usize| self.rows("hlin", o, &[self.s(&format!("heads.{w}.weight")), self.s(&format!("heads.{w}.bias")), P(x), P(y), i(o), i(i_), i(bb), I(act), P(mul), i(per)]);
        Ok(vec![
            Op::Run(self.rows("hrow", q, &[P(b.n), P(b.hrows), P(b.hx), i(q)])?),
            Op::Run(lin("query.0", b.hx, b.hh, 1024, 1024, q, 1, 0, 1)?),
            Op::Run(lin("query.2", b.hh, b.hk, KD, 1024, q, 0, 0, 1)?),
            Op::Run(self.rows("hq", q, &[P(b.hk), P(b.q), F(scale), i(q)])?),
            Op::Run(lin("null.0", b.hx, b.hnh, KD, 1024, q, 1, 0, 1)?),
            Op::Run(lin("null.2", b.hnh, b.hnul, 1, KD, q, 0, 0, 1)?),
            Op::Run(lin("bq", b.hx, b.hbq, KD, 1024, q, 2, 0, 1)?),
            Op::Run(self.rows("alike2", m, &[P(keys), P(b.q), P(b.heat), dn, i(q)])?),
            Op::Run(self.k("hpick", [q as u32, 1, 1], 256, &[P(b.heat), P(b.hnul), P(b.hout), P(b.hsel), dn])?),
            Op::Run(self.rows("hgather", n, &[P(keys), P(b.hsel), P(b.hz), i(n)])?),
            Op::Run(lin("bk", b.hz, b.hz2, KD, KD, n, 3, b.hbq, 24)?),
            Op::Run(lin("box.0", b.hz2, b.hz, KD, KD, n, 1, 0, 1)?),
            Op::Run(lin("box.2", b.hz, b.hbox, 4, KD, n, 0, 0, 1)?),
        ])
    }
    /// Where the pointer points for each question, in one go on the GPU. For every question: chance that the thing is not on the screen, the 24 best cells with their chances (best first), and a box for each of them (middle in cells from the cell's middle, log2 of width and height / 4 px)
    pub fn point(&mut self, q: &[Vec<u32>], scale: f32) -> Res<Vec<(f32, Vec<(usize, f32)>, Vec<[f32; 4]>)>> {
        let (n, m) = self.seen[self.at].as_ref().map(|s| (s.n, s.tiles.len() * 4)).ok_or("read a screen first")?;
        // rounded up to 8 tokens, so that a few recorded launches serve every question; the tokens after a question do not change its last row
        let t = q.iter().map(|q| q.len()).max().unwrap_or(0);
        let t = if self.slow { t } else { t.next_multiple_of(8).min(MAXT).max(t) };
        if q.len() > 64 { return Err("at most 64 questions at once".into()); }
        let key = Self::qkey(self.put_questions(q, t)?);
        if !self.pgraphs.contains_key(&key) {
            if self.pgraphs.len() > 512 { self.forget(); }
            let mut l = self.questions(n, q.len(), t)?;
            l.extend(self.head(q.len(), self.maxv, scale)?);
            let g = self.cu.record(|| self.ops(&l))?;
            self.pgraphs.insert(key, g);
        }
        let k = 24.min(m);
        let at = STAGE / 2 + (q.len() * t * (D * 2 + 256)).next_multiple_of(256);
        let rows = self.stage.slice::<i32>(at, q.len());
        for (j, x) in q.iter().enumerate() { rows[j] = (j * t + x.len() - 1) as i32; }
        self.cu.up(self.b.hrows, rows)?;
        self.cu.play(&self.pgraphs[&key])?;
        let (o, c, bx) = (self.stage.slice::<f32>(at + 256, q.len() * 49), self.stage.slice::<i32>(at + 256 + 64 * 49 * 4, q.len() * 24), self.stage.slice::<[f32; 4]>(at + 256 + 64 * 73 * 4, q.len() * 24));
        self.cu.down(o, self.b.hout)?;
        self.cu.down(c, self.b.hsel)?;
        self.cu.down(bx, self.b.hbox)?;
        self.cu.sync()?;
        Ok((0..q.len()).map(|j| (o[j * 49], (0..k).map(|i| (c[j * 24 + i] as usize, o[j * 49 + 1 + i])).collect(), bx[j * 24..][..k].to_vec())).collect())
    }
    /// Record the launches of one question of every length at the given places, so that no question has to wait for that later. Places that were not read are left out
    pub fn warm(&mut self, places: std::ops::Range<usize>, scale: f32) -> Res<()> {
        if self.slow { return Ok(()); }
        let keep = self.at;
        for at in places {
            let Some(n) = self.seen.get(at).and_then(|s| s.as_ref()).map(|s| s.n) else { continue };
            self.at = at;
            for t in (8..=MAXT).step_by(8) {
                let key = [0, 1, t, at];
                if self.pgraphs.contains_key(&key) { continue; }
                if self.pgraphs.len() > 512 { self.at = keep; return Ok(()); }
                let mut l = self.questions(n, 1, t)?;
                l.extend(self.head(1, self.maxv, scale)?);
                let g = self.cu.record(|| self.ops(&l))?;
                self.pgraphs.insert(key, g);
            }
        }
        self.at = keep;
        Ok(())
    }
    /// token rows and turning angles of the questions on their way to the GPU; the key of their launches
    fn put_questions(&mut self, q: &[Vec<u32>], t: usize) -> Res<[usize; 4]> {
        let (n, at) = self.seen[self.at].as_ref().map(|s| (s.n, s.at)).ok_or("read a screen first")?;
        let r = q.len() * t;
        if r == 0 || t > MAXT || r > MAXR { return Err(format!("{} questions of up to {t} tokens at once do not fit", q.len())); }
        let half = STAGE / 2; // the first half may still be on its way for `read`
        let x = self.stage.slice::<u16>(half, r * D);
        x.fill(0);
        for (k, q) in q.iter().enumerate() { for (j, &id) in q.iter().enumerate() { x[(k * t + j) * D..][..D].copy_from_slice(self.words.row(id)?); } }
        let rot = turn((0..r).map(|k| [at + k % t; 3]));
        let z = self.stage.slice::<f32>(half + r * D * 2, rot.len());
        z.copy_from_slice(&rot);
        self.cu.up(self.b.x, x)?;
        self.cu.up(self.b.rot, z)?;
        Ok([n, q.len(), t, self.at])
    }
    /// the launches for questions do not depend on the screen: only its rows and cells do, and those sit on the GPU
    fn qkey(k: [usize; 4]) -> [usize; 4] { [0, k[1], k[2], k[3]] }
    fn ops(&self, l: &[Op]) -> Res<()> {
        for o in l { match o { Op::Run(x) => self.cu.launch(x)?, Op::Copy(to, from, n) => self.cu.copy(*to, *from, *n)?, Op::Zero(p, n) => self.cu.zero(*p, *n)?, Op::Mark(p, n) => if let Some(t) = &self.trace { let mut v = vec![0u16; *n]; self.cu.down(&mut v, *p)?; self.cu.sync()?; t.borrow_mut().push(v); } } }
        Ok(())
    }

    /// Take in a picture. Returns at once, the GPU works on; questions wait for it
    pub fn read(&mut self, p: &Pic) -> Res<Seen> {
        let (w, h, ch) = (p.w, p.h, p.ch);
        if p.data.len() != w * h * ch || !(3..=4).contains(&ch) || w < 64 || h < 64 { return Err(format!("a {w}x{h} picture with {} bytes does not work", p.data.len())); }
        let (nw, nh) = self.fit(w, h);
        let (gw, gh, np) = (nw / 32, nh / 32, self.pre.len());
        let tiles = match self.skip { Some(t) => full(p, nw, nh, t), None => (0..(gw * gh) as u32).collect() };
        let k = tiles.len();
        let n = np + k;
        let t = al(n, 64);
        self.cu.sync()?; // the last picture has left the page-locked memory
        if self.at == 1 { self.held = None; }
        let (bytes, need) = (w * h * ch, h * nw * 12);
        self.slot()?;
        if self.img.1 < bytes { if self.img.1 > 0 { self.cu.free(self.img.0, self.img.1)?; } self.img = (self.cu.alloc(bytes)?, bytes); self.drop_reads(); }
        if self.tmp.1 < need { if self.tmp.1 > 0 { self.cu.free(self.tmp.0, self.tmp.1)?; } self.tmp = (self.cu.alloc(need)?, need); self.drop_reads(); }
        if self.pic.n < bytes { self.pic = self.cu.host(bytes)?; }
        let size = (w, h, nw, nh);
        if !self.views.contains_key(&size) {
            if self.views.len() >= 6 { self.drop_reads(); for (_, v) in std::mem::take(&mut self.views) { for (p, n) in v.own { self.cu.free(p, n)?; } } }
            self.puts.clear();
            let (pos, rot) = self.grid(nh / 16, nw / 16);
            let places = turn((0..np).map(|i| [i; 3]).chain((0..gw * gh).map(|i| [np, np + i / gw, np + i % gw])));
            let v = View { pos: self.put(&pos)?, rot: self.put(&rot)?, t: [self.resampler(w, nw)?, self.resampler(h, nh)?], rows: self.put(&places)?, own: vec![] };
            self.views.insert(size, View { own: std::mem::take(&mut self.puts), ..v });
        }
        let key = [w, h, nw, nh, ch, k, self.at];
        let bx = self.b.x;
        let row = |r: usize| bx + ((t - n + r) * D * 2) as u64;
        if !self.reads.contains_key(&key) {
            let mut l = vec![];
            self.tower(&mut l, &self.views[&size], (w, h, ch), (nw, nh), k, row(np))?;
            if t > n { l.push(Op::Zero(self.b.x, (t - n) * D * 2)); }
            if self.trace.is_some() { l.push(Op::Mark(row(0), n * D)); }
            self.layers(&mut l, t, n)?;
            // pointer keys: four 16 x 16 pixel cells per token
            l.push(Op::Run(self.rows("rmsq", k, &[P(row(np)), self.s("norm.weight"), P(0), P(0), P(self.b.n), i(k)])?));
            l.push(Op::Run(self.rows("lnk", k, &[P(self.b.n), P(self.b.xi), P(self.b.xs), i(k)])?));
            l.push(Op::Run(self.mul("heads.key", 1, self.b.xi, self.b.xs, k, self.saved[self.at].keys, 0, self.s("heads.key.bias"), 0)?));
            if self.reads.len() > 64 { self.drop_reads(); }
            self.reads.insert(key, l);
        } else if self.trace.is_none() && !self.rgraphs.contains_key(&key) { // the same launches again: worth recording
            let g = self.cu.record(|| self.ops(&self.reads[&key]))?; self.rgraphs.insert(key, g);
        }
        let s = self.pic.slice::<u8>(0, bytes);
        s.copy_from_slice(p.data);
        self.cu.up(self.img.0, s)?;
        let mut e = Vec::with_capacity(np * D);
        for &k in &self.pre { e.extend_from_slice(self.words.row(k)?); }
        let s = self.stage.slice::<u8>(0, e.len() * 2);
        s.copy_from_slice(raw(&e));
        self.cu.up(row(0), s)?;
        if k < gw * gh {
            let s = self.stage.slice::<i32>(e.len() * 2, n);
            for (i, s) in s.iter_mut().enumerate() { *s = if i < np { i } else { np + tiles[i - np] as usize } as i32; }
            self.cu.up(self.pick[0], s)?;
            let s = self.stage.slice::<u32>(e.len() * 2 + n * 4, k);
            s.copy_from_slice(&tiles);
            self.cu.up(self.pick[1], s)?;
            self.cu.launch(&self.take(self.views[&size].rows, self.b.rot, self.pick[0], n, 256)?)?;
        } else { self.cu.copy(self.b.rot, self.views[&size].rows, n * 256)?; }
        match self.rgraphs.get(&key) { Some(g) => self.cu.play(g)?, None => self.ops(&self.reads[&key])? }
        let seen = Seen { w: nw, h: nh, gw, gh, n, at: np + gw.max(gh), tiles };
        self.seen[self.at] = Some(seen.clone());
        self.size()?;
        Ok(seen)
    }

    /// Questions about the last picture, as token ids. Gives the state of every row, t rows per question (shorter ones are filled up behind)
    pub fn ask(&mut self, q: &[Vec<u32>]) -> Res<(Vec<f32>, usize)> {
        let t = q.iter().map(|q| q.len()).max().unwrap_or(0);
        let key = Self::qkey(self.put_questions(q, t)?);
        if !self.asks.contains_key(&key) {
            if self.asks.len() > 256 { self.cu.sync()?; self.forget(); }
            let n = self.seen[self.at].as_ref().map_or(0, |s| s.n);
            let l = self.questions(n, q.len(), t)?;
            if self.trace.is_none() && !self.slow { let g = self.cu.record(|| self.ops(&l))?; self.graphs.insert(key, g); }
            self.asks.insert(key, l);
        }
        match self.graphs.get(&key) { Some(g) => self.cu.play(g)?, None => self.ops(&self.asks[&key])? }
        let x = self.stage.slice::<u16>(STAGE / 2, q.len() * t * D);
        self.cu.down(x, self.b.n)?;
        self.cu.sync()?;
        Ok((x.iter().map(|&v| unbf(v)).collect(), t))
    }
    /// how alike the cells and some queries of 256 numbers are: for each query one number per 16 x 16 pixel cell, in the order of the tower (see `cell`)
    pub fn alike(&mut self, q: &[f32]) -> Res<Vec<f32>> {
        let (m, b) = (self.seen[self.at].as_ref().map_or(0, |s| s.tiles.len() * 4), q.len() / KD);
        if b > 64 { return Err("too many queries".into()); }
        self.cu.up(self.b.q, q)?;
        self.cu.launch(&self.rows("alike", m, &[P(self.saved[self.at].keys), P(self.b.q), P(self.b.heat), i(m), i(b)])?)?;
        let mut o = vec![0f32; m * b];
        self.cu.down(&mut o, self.b.heat)?;
        self.cu.sync()?;
        Ok(o)
    }
    /// keys of some cells
    pub fn keys(&self, cells: &[usize]) -> Res<Vec<Vec<f32>>> {
        let mut o = vec![vec![0u16; KD]; cells.len()];
        for (o, c) in o.iter_mut().zip(cells) { self.cu.down(o, self.saved[self.at].keys + (c * KD * 2) as u64)?; }
        self.cu.sync()?;
        Ok(o.into_iter().map(|v| v.into_iter().map(unbf).collect()).collect())
    }
    pub fn sync(&self) -> Res<()> { self.cu.sync() }
    /// for measuring: every kind of launch of the questions' list, 50 times in a row: µs each
    pub fn profile2(&self) -> Res<Vec<(String, f64)>> {
        let l = self.asks.iter().min_by_key(|(k, _)| k[1]).map(|x| x.1).ok_or("nothing to measure")?;
        let names: HashMap<usize, &String> = self.f.iter().map(|(n, f)| (f.f as usize, n)).collect();
        let mut o = vec![];
        let mut done = std::collections::HashSet::new();
        for op in l { if let Op::Run(x) = op {
            let n = names.get(&x.id()).map_or("?".to_string(), |s| s.to_string());
            let tag = format!("{n} {:?}", x.grid());
            if !done.insert(tag.clone()) { continue; }
            self.cu.sync()?;
            let a = self.cu.event()?;
            for _ in 0..50 { self.cu.launch(x)?; }
            let b = self.cu.event()?;
            self.cu.sync()?;
            o.push((tag, self.cu.since(a, b)? as f64 * 1e3 / 50.));
        } }
        Ok(o)
    }
    /// for measuring: how long the CPU takes to hand the launches for one question to the driver, and until the GPU is done
    pub fn issue(&self) -> Res<(f64, f64)> {
        let l = self.asks.iter().min_by_key(|(k, _)| k[1]).map(|x| x.1).ok_or("nothing to measure")?;
        let (mut a, mut b) = (vec![], vec![]);
        for _ in 0..30 { self.cu.sync()?; let t = std::time::Instant::now(); self.ops(l)?; a.push(t.elapsed().as_secs_f64() * 1e3); self.cu.sync()?; b.push(t.elapsed().as_secs_f64() * 1e3); }
        a.sort_by(f64::total_cmp); b.sort_by(f64::total_cmp);
        Ok((a[15], b[15]))
    }
    /// for tests: build the launches for questions anew
    pub fn forget(&mut self) { let _ = self.cu.sync(); self.asks.clear(); for (_, g) in self.graphs.drain().chain(self.pgraphs.drain()) { self.cu.drop_graph(g); } }
}
impl Seen {
    /// middle of a cell in pixels of the size the network sees
    pub fn cell(&self, c: usize) -> [f32; 2] {
        let (t, s) = (self.tiles[c / 4] as usize, c % 4);
        [((t % self.gw * 2 + (s & 1)) as f32 + 0.5) * 16., ((t / self.gw * 2 + (s >> 1)) as f32 + 0.5) * 16.]
    }
}
