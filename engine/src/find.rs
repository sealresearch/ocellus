//! From words to a place on the screen. The network answers in two ways at once: it points at a 16 x 16 pixel cell, and it can write the place in digits.
use crate::cuda::Res;
use crate::file::File;
use crate::net::{Net, Pic, Seen, D};
use std::collections::HashMap;

const PRE: &str = "<|im_start|>user\nLocalize an element on the GUI image according to the provided target and output a click position.\n * You must output a valid JSON following the format: {\"x\": int, \"y\": int}\n Your target is:\n<|vision_start|>";
const VE: u32 = 248054;
const END: u32 = 248046;
const TAIL: [u32; 4] = [198, 4754, 87, 763]; // \n{"x":
const THEN_Y: [u32; 3] = [1288, 88, 763]; // ,"y":
const DIGIT: u32 = 15;
/// a first answer this sure needs no second look
const ENOUGH: f32 = 0.7;
/// an enlarged look this sure ends it
const SETTLED: f32 = 0.8;
/// two looks whose places are fewer pixels apart than this agree, and need no third
const NEAR: f32 = 28.;
/// one look this sure that the thing is missing is enough not to click
const GONE: f32 = 0.9;
/// pixels of the part that the second look enlarges
const CLOSE: f64 = 683. * 384.;
/// most tokens of one question
const WORDS: usize = 40;

/// where the pointer thinks the thing is. All places are 0..1 of the screen
#[derive(Clone, Debug)]
pub struct Point {
    pub xy: [f32; 2],
    /// left, top, right, bottom
    pub area: [f32; 4],
    /// part of the attention that falls inside `area`
    pub sure: f32,
    /// chance that the thing is not on the screen
    pub none: f32,
    /// best cells: place, chance
    pub top: Vec<([f32; 2], f32)>,
}
#[derive(Clone, Debug)]
pub struct Written { pub xy: [f32; 2], pub sure: f32, pub none: f32 }

/// the final answer
#[derive(Clone, Debug)]
pub struct Place { pub xy: [f32; 2], pub area: [f32; 4], pub sure: f32, pub none: f32 }
impl Place {
    /// is it there at all? `sure` is honest: of the answers with 0.3 about one in three is right, with 0.9 nine in ten
    pub fn there(&self, least: f32) -> bool { self.none < 0.5 && self.sure >= least }
}

pub struct Finder { pub net: Net, w: HashMap<String, Vec<f32>>, /// the last picture was also read with its empty parts
    whole: Option<usize>,
    /// enlarged parts of the last picture that were read ahead, left, top, width, height in 0..1; with their numbers for `Net::fetch`
    ahead: Vec<(usize, [f32; 4])>,
    /// sure, none and place of every look of the last `locate`, for tests
    pub trail: Vec<[f32; 4]> }

fn gelu(x: f32) -> f32 { // 0.5 x (1 + erf(x / sqrt 2)), erf after Abramowitz and Stegun 7.1.26
    let z = x.abs() * std::f32::consts::FRAC_1_SQRT_2;
    let t = 1. / (1. + 0.3275911 * z);
    let e = 1. - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * (-z * z).exp();
    0.5 * x * (1. + if x < 0. { -e } else { e })
}
fn dot(a: &[f32], b: &[f32]) -> f32 {
    let mut s = [0f32; 16];
    for (a, b) in a.chunks_exact(16).zip(b.chunks_exact(16)) { for i in 0..16 { s[i] += a[i] * b[i]; } }
    s.iter().sum()
}
fn softmax(v: &mut [f32]) {
    let m = v.iter().copied().fold(f32::MIN, f32::max);
    let mut s = 0.;
    for x in v.iter_mut() { *x = (*x - m).exp(); s += *x; }
    for x in v.iter_mut() { *x /= s; }
}

/// every cell proposes a box; the one that holds the most of the others' middles wins, its place is the middle of those, weighed by their chances
fn vote(s: &Seen, boxes: &[([f32; 2], [f32; 2])], p: &[f32], none: f32) -> Point {
    let n = boxes.len();
    let inside = |a: usize, b: usize| (0..2).all(|k| (boxes[b].0[k] - boxes[a].0[k]).abs() < boxes[a].1[k] / 2.);
    let sc: Vec<f32> = (0..n).map(|a| (0..n).filter(|&b| inside(a, b)).map(|b| p[b]).sum()).collect();
    let g = (0..n).fold(0, |g, a| if sc[a] > sc[g] { a } else { g });
    let (mut w, mut xy) = (1e-9, [0f32; 2]);
    for b in 0..n { if inside(g, b) { w += p[b]; for k in 0..2 { xy[k] += p[b] * boxes[b].0[k]; } } }
    let size = [s.w as f32, s.h as f32];
    let (c, d) = boxes[g];
    Point { xy: [xy[0] / w / size[0], xy[1] / w / size[1]], area: [(c[0] - d[0] / 2.) / size[0], (c[1] - d[1] / 2.) / size[1], (c[0] + d[0] / 2.) / size[0], (c[1] + d[1] / 2.) / size[1]], sure: sc[g], none, top: (0..n).map(|a| ([boxes[a].0[0] / size[0], boxes[a].0[1] / size[1]], p[a])).collect() }
}

impl Finder {
    pub fn load(file: &File, device: i32, max: usize) -> Res<Finder> {
        let mut net = Net::load(file, device, PRE, max)?;
        let w = std::mem::take(&mut net.cpu);
        Ok(Finder { net, w, whole: None, ahead: vec![], trail: vec![] })
    }
    fn lin(&self, n: &str, x: &[f32]) -> Vec<f32> {
        let (w, b) = (&self.w[&format!("heads.{n}.weight")], &self.w[&format!("heads.{n}.bias")]);
        b.iter().enumerate().map(|(i, b)| dot(&w[i * x.len()..][..x.len()], x) + b).collect()
    }
    pub fn question(&mut self, t: &str) -> Vec<u32> {
        let mut q = vec![VE];
        q.extend(self.net.tok.encode(t).into_iter().take(WORDS));
        q.push(END);
        q.extend(TAIL);
        q
    }
    pub fn read(&mut self, p: &Pic) -> Res<Seen> { self.whole = None; self.ahead.clear(); self.net.clear()?; self.net.at = 0; self.net.read(p) }
    /// Reads a picture together with everything that a hard question may need: the whole picture with its empty parts, and enlarged parts on a grid that overlap by half or more.
    /// Takes about ten times as long as `read`, so it belongs in the time while somebody speaks; afterwards `locate` only asks. Gives the number of parts
    pub fn prepare(&mut self, p: &Pic) -> Res<usize> {
        let s = self.read(p)?;
        if self.net.skip.is_some() && s.tiles.len() < s.gw * s.gh {
            self.all(p)?;
        }
        let (size, zoom) = self.part(p);
        let side = (size / (p.w * p.h) as f64).sqrt().min(1.);
        // middles of the parts: the first and last part touch the edges, the others are spread evenly between them
        let mids = |n: usize| -> Vec<f32> { let v = ((n as f64 * side) as usize).max(64).min(n) as f64; let k = if v >= n as f64 { 1 } else { ((n as f64 - v) / (0.612 * v)).ceil() as usize + 1 }; (0..k).map(|i| ((v / 2. + if k > 1 { i as f64 * (n as f64 - v) / (k - 1) as f64 } else { 0. }) / n as f64) as f32).collect() };
        let (xs, ys) = (mids(p.w), mids(p.h));
        for &y in &ys { for &x in &xs {
            self.net.at = 1;
            let k = self.closer(p, [x, y], size, zoom)?;
            self.ahead.push((self.net.keep()?, k));
        } }
        self.net.at = 0;
        let scale = self.w["heads.scale"][0].min(4.6).exp();
        self.net.warm(0..2, scale)?;
        Ok(self.ahead.len())
    }
    /// the whole picture with its empty parts at place 1, put away for the next question
    fn all(&mut self, p: &Pic) -> Res<()> {
        if let Some(j) = self.whole { return self.net.fetch(j); }
        self.net.at = 1;
        let keep = self.net.skip.take();
        let r = self.net.read(p);
        self.net.skip = keep;
        r?;
        self.whole = Some(self.net.keep()?);
        Ok(())
    }
    /// size in pixels of the part that a second look enlarges, and by how much: on a 4K screen the part grows with it
    fn part(&self, p: &Pic) -> (f64, f64) { let size = CLOSE.max((p.w * p.h) as f64 / 8.); (size, 2. * (CLOSE / size).sqrt()) }

    /// The answers from the states of the last row of every question
    pub fn points(&mut self, rows: &[&[f32]]) -> Res<Vec<Point>> {
        let s = self.net.seen[self.net.at].clone().ok_or("read a screen first")?;
        let scale = self.w["heads.scale"][0].min(4.6).exp();
        let (mut q, mut null, mut bq) = (vec![], vec![], vec![]);
        for r in rows {
            let m = r.iter().sum::<f32>() / D as f32;
            let v = (r.iter().map(|x| (x - m) * (x - m)).sum::<f32>() / D as f32 + 1e-5).sqrt();
            let x: Vec<f32> = r.iter().map(|x| (x - m) / v).collect();
            let two = |n: &str| { let h: Vec<f32> = self.lin(&format!("{n}.0"), &x).into_iter().map(gelu).collect(); self.lin(&format!("{n}.2"), &h) };
            let k = two("query");
            let z = scale / dot(&k, &k).sqrt().max(1e-12);
            q.extend(k.iter().map(|x| x * z));
            null.push(two("null")[0] * 4.);
            bq.push(self.lin("bq", &x).into_iter().map(f32::tanh).collect::<Vec<_>>());
        }
        let heat = self.net.alike(&q)?;
        let m = heat.len() / rows.len();
        let mut o = vec![];
        for ((h, null), bq) in heat.chunks(m).zip(null).zip(bq) {
            let mut p = h.to_vec();
            p.push(null);
            softmax(&mut p);
            let none = p.pop().unwrap();
            let mut ix: Vec<usize> = (0..m).collect();
            let n = 24.min(m);
            ix.select_nth_unstable_by(n - 1, |&a, &b| p[b].total_cmp(&p[a]));
            ix.truncate(n);
            ix.sort_by(|&a, &b| p[b].total_cmp(&p[a]));
            // every cell proposes a box; the one that holds the most of the others' middles wins
            let boxes: Vec<([f32; 2], [f32; 2])> = self.net.keys(&ix)?.iter().zip(&ix).map(|(k, &c)| {
                let z: Vec<f32> = self.lin("bk", k).iter().zip(&bq).map(|(a, b)| a.tanh() * b).collect();
                let b = self.lin("box.2", &self.lin("box.0", &z).into_iter().map(gelu).collect::<Vec<_>>());
                let c = s.cell(c);
                ([c[0] + b[0] * 16., c[1] + b[1] * 16.], [4. * b[2].exp2(), 4. * b[3].exp2()])
            }).collect();
            let p: Vec<f32> = ix.iter().map(|&i| p[i]).collect();
            o.push(vote(&s, &boxes, &p, none));
        }
        Ok(o)
    }
    /// chances of the ten digits and of "none" after a row
    fn next(&self, row: &[f32]) -> Vec<f32> { let mut p: Vec<f32> = self.w["digits"].chunks(D).map(|d| dot(d, row)).collect(); softmax(&mut p); p }

    /// one look at all questions: where the pointer points. The pointer head runs on the GPU, right after the layers
    pub fn find(&mut self, t: &[&str]) -> Res<Vec<Point>> {
        let q: Vec<Vec<u32>> = t.iter().map(|t| self.question(t)).collect();
        let s = self.net.seen[self.net.at].clone().ok_or("read a screen first")?;
        let scale = self.w["heads.scale"][0].min(4.6).exp();
        Ok(self.net.point(&q, scale)?.into_iter().map(|(none, top, b)| {
            let boxes: Vec<([f32; 2], [f32; 2])> = top.iter().zip(&b).map(|(&(c, _), b)| { let c = s.cell(c); ([c[0] + b[0] * 16., c[1] + b[1] * 16.], [4. * b[2].exp2(), 4. * b[3].exp2()]) }).collect();
            let p: Vec<f32> = top.iter().map(|x| x.1).collect();
            vote(&s, &boxes, &p, none)
        }).collect())
    }
    /// the same on the CPU, from the states of the last rows: to check the GPU
    pub fn find_cpu(&mut self, t: &[&str]) -> Res<Vec<Point>> {
        let q: Vec<Vec<u32>> = t.iter().map(|t| self.question(t)).collect();
        let (h, n) = self.net.ask(&q)?;
        let rows: Vec<&[f32]> = q.iter().enumerate().map(|(k, q)| &h[(k * n + q.len() - 1) * D..][..D]).collect();
        self.points(&rows)
    }
    /// the places written out digit by digit, six looks
    pub fn write(&mut self, t: &[&str]) -> Res<Vec<Written>> {
        let mut q: Vec<Vec<u32>> = t.iter().map(|t| self.question(t)).collect();
        let mut o = vec![Written { xy: [0.; 2], sure: 1., none: 0. }; q.len()];
        for k in 0..6 {
            let (h, n) = self.net.ask(&q)?;
            for (j, q) in q.iter_mut().enumerate() {
                let p = self.next(&h[(j * n + q.len() - 1) * D..][..D]);
                if k == 0 { o[j].none = p[10]; }
                let d = (0..10).fold(0, |b, i| if p[i] > p[b] { i } else { b });
                o[j].sure *= p[d];
                o[j].xy[k / 3] += d as f32 * [0.1, 0.01, 0.001][k % 3];
                q.push(DIGIT + d as u32);
                if k == 2 { q.extend(THEN_Y); }
            }
        }
        Ok(o)
    }
    /// how likely each place would be written, as log chances: first two digits of both numbers, in one look
    pub fn weigh(&mut self, t: &str, places: &[[f32; 2]]) -> Res<Vec<f32>> {
        let q = self.question(t);
        let a = q.len() - 1;
        let d: Vec<[u32; 6]> = places.iter().map(|p| { let v = p.map(|x| (x * 1000.).round().clamp(0., 999.) as u32); [v[0] / 100, v[0] / 10 % 10, v[0] % 10, v[1] / 100, v[1] / 10 % 10, v[1] % 10] }).collect();
        let all: Vec<Vec<u32>> = d.iter().map(|d| { let mut q = q.clone(); q.extend([d[0] + DIGIT, d[1] + DIGIT, d[2] + DIGIT]); q.extend(THEN_Y); q.push(d[3] + DIGIT); q }).collect();
        let (h, n) = self.net.ask(&all)?;
        Ok(d.iter().enumerate().map(|(k, d)| [(0, 0), (1, 1), (6, 3), (7, 4)].iter().map(|&(r, i)| self.next(&h[(k * n + a + r) * D..][..D])[d[i] as usize].max(1e-9).ln()).sum()).collect())
    }
    /// Reads a part of a picture twice as large, into the second place. Gives the part as left, top, width, height in 0..1
    pub fn closer(&mut self, p: &Pic, mid: [f32; 2], size: f64, zoom: f64) -> Res<[f32; 4]> {
        let part = (size / (p.w * p.h) as f64).sqrt().min(1.);
        let (w, h) = (((p.w as f64 * part) as usize).max(64), ((p.h as f64 * part) as usize).max(64));
        let at = |m: f32, n: usize, k: usize| ((m * n as f32) as isize - k as isize / 2).clamp(0, n as isize - k as isize) as usize;
        let (x, y) = (at(mid[0], p.w, w), at(mid[1], p.h, h));
        let mut d = Vec::with_capacity(w * h * p.ch);
        for r in y..y + h { d.extend_from_slice(&p.data[(r * p.w + x) * p.ch..][..w * p.ch]); }
        self.net.zoom = zoom;
        let r = self.net.read(&Pic { w, h, ch: p.ch, data: &d });
        self.net.zoom = 1.;
        r?;
        Ok([x as f32 / p.w as f32, y as f32 / p.h as f32, w as f32 / p.w as f32, h as f32 / p.h as f32])
    }
    /// The answer to act on. The picture has been read, without its empty parts. When the first answer is not sure, its surroundings are read again, enlarged, and when the two do not agree the whole picture with the empty parts; the surest answer counts
    pub fn locate(&mut self, p: &Pic, t: &str) -> Res<Place> {
        let mut o = self.looks(p, t)?;
        // a look that is nearly certain that the thing is missing outweighs a guess of the others
        let none = self.trail.iter().map(|l| l[1]).fold(0., f32::max);
        if none >= GONE { o.none = none; }
        Ok(o)
    }
    fn looks(&mut self, p: &Pic, t: &str) -> Res<Place> {
        self.net.at = 0;
        let a = self.find(&[t])?.remove(0);
        let a = Place { xy: a.xy, area: a.area, sure: a.sure, none: a.none };
        self.trail = vec![[a.sure, a.none, a.xy[0], a.xy[1]]];
        if a.sure >= ENOUGH { return Ok(a); }
        let r = self.again(p, t, a);
        self.net.at = 0;
        r
    }
    /// for tests: the answer on every part that was read ahead (with the part: left, top, width, height), then on the whole picture if that was read
    pub fn every(&mut self, t: &str) -> Res<Vec<(Place, [f32; 4])>> {
        let mut o = vec![];
        let k = self.ahead.clone();
        for (j, k) in k.into_iter().chain(self.whole.map(|j| (j, [0., 0., 1., 1.]))) {
            self.net.fetch(j)?;
            let b = self.find(&[t])?.remove(0);
            let back = |x: f32, y: f32| [k[0] + x * k[2], k[1] + y * k[3]];
            let (l, r) = (back(b.area[0], b.area[1]), back(b.area[2], b.area[3]));
            o.push((Place { xy: back(b.xy[0], b.xy[1]), area: [l[0], l[1], r[0], r[1]], sure: b.sure, none: b.none }, k));
        }
        self.net.at = 0;
        Ok(o)
    }
    fn again(&mut self, p: &Pic, t: &str, a: Place) -> Res<Place> {
        let k = if self.ahead.is_empty() {
            self.net.at = 1;
            let (size, zoom) = self.part(p);
            self.closer(p, a.xy, size, zoom)?
        } else { // the part read ahead whose middle is nearest
            let far = |k: &[f32; 4]| ((a.xy[0] - k[0] - k[2] / 2.) / k[2]).abs().max(((a.xy[1] - k[1] - k[3] / 2.) / k[3]).abs());
            let (j, k) = *self.ahead.iter().min_by(|a, b| far(&a.1).total_cmp(&far(&b.1))).unwrap();
            self.net.fetch(j)?;
            k
        };
        let b = self.find(&[t])?.remove(0);
        let back = |x: f32, y: f32| [k[0] + x * k[2], k[1] + y * k[3]];
        let (l, r) = (back(b.area[0], b.area[1]), back(b.area[2], b.area[3]));
        let b = Place { xy: back(b.xy[0], b.xy[1]), area: [l[0], l[1], r[0], r[1]], sure: b.sure, none: b.none };
        self.trail.push([b.sure, b.none, b.xy[0], b.xy[1]]);
        let same = a.none < 0.5 && b.none < 0.5 && (a.xy[0] - b.xy[0]).abs() * (p.w as f32) < NEAR && (a.xy[1] - b.xy[1]).abs() * (p.h as f32) < NEAR;
        if same { return Ok(if b.sure > a.sure { b } else { a }); }
        // read ahead without the whole picture: the first look already saw all of it
        if b.sure >= SETTLED || self.net.skip.is_none() || !self.ahead.is_empty() && self.whole.is_none() { return Ok(if b.sure > a.sure { b } else { a }); }
        self.all(p)?;
        let c = self.find(&[t])?.remove(0);
        let c = Place { xy: c.xy, area: c.area, sure: c.sure, none: c.none };
        self.trail.push([c.sure, c.none, c.xy[0], c.xy[1]]);
        Ok([b, c].into_iter().fold(a, |a, b| if b.sure > a.sure { b } else { a }))
    }
}
