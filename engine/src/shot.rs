//! A picture of the screen for a model that plans: made smaller, as JPEG, as base64.

/// A part of a BGRA picture (left, top, width, height), made smaller until no side is longer than `most`, as rows of RGB. Every new pixel is the mean of what it covers, so small text stays readable
pub fn shrink(px: &[u8], w: usize, part: [usize; 4], most: usize) -> (Vec<u8>, usize, usize) {
    let [x0, y0, pw, ph] = part;
    let k = (most as f64 / pw.max(ph) as f64).min(1.);
    let (nw, nh) = (((pw as f64 * k).round() as usize).max(1), ((ph as f64 * k).round() as usize).max(1));
    // for each new pixel: the first old one and how much of each counts
    let cover = |n: usize, o: usize| -> Vec<(usize, Vec<f32>)> {
        let s = o as f64 / n as f64;
        (0..n).map(|i| { let (a, b) = (i as f64 * s, ((i + 1) as f64 * s).min(o as f64)); let f = a as usize; (f, (f..(b.ceil() as usize).max(f + 1).min(o)).map(|j| (((j + 1) as f64).min(b) - (j as f64).max(a)).max(0.) as f32 / s as f32).collect()) }).collect()
    };
    let (cx, cy) = (cover(nw, pw), cover(nh, ph));
    let mut o = Vec::with_capacity(nw * nh * 3);
    let mut line = vec![0f32; pw * 3];
    for (fy, wy) in &cy {
        line.fill(0.);
        for (j, &k) in wy.iter().enumerate() {
            let r = &px[((y0 + fy + j) * w + x0) * 4..][..pw * 4];
            for (l, p) in line.chunks_exact_mut(3).zip(r.chunks_exact(4)) { l[0] += k * p[2] as f32; l[1] += k * p[1] as f32; l[2] += k * p[0] as f32; }
        }
        for (fx, wx) in &cx {
            let mut s = [0.5f32; 3];
            for (j, &k) in wx.iter().enumerate() { let l = &line[(fx + j) * 3..][..3]; for c in 0..3 { s[c] += k * l[c]; } }
            o.extend(s.map(|v| v as u8));
        }
    }
    (o, nw, nh)
}

const ZIG: [usize; 64] = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28, 35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63];
/// the example tables of the JPEG standard for brightness, used for colour too
const QUANT: [u16; 64] = [16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56, 14, 17, 22, 29, 51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92, 49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99];
const DC: ([u8; 16], [u8; 12]) = ([0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]);
const AC_LENGTHS: [u8; 16] = [0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 125];
fn ac_values() -> Vec<u8> {
    let mut v = vec![0x01, 0x02, 0x03, 0x00, 0x04, 0x11, 0x05, 0x12, 0x21, 0x31, 0x41, 0x06, 0x13, 0x51, 0x61, 0x07, 0x22, 0x71, 0x14, 0x32, 0x81, 0x91, 0xa1, 0x08, 0x23, 0x42, 0xb1, 0xc1, 0x15, 0x52, 0xd1, 0xf0, 0x24, 0x33, 0x62, 0x72, 0x82, 0x09, 0x0a];
    for (a, b) in [(0x16, 0x1a), (0x25, 0x2a), (0x34, 0x3a), (0x43, 0x4a), (0x53, 0x5a), (0x63, 0x6a), (0x73, 0x7a), (0x83, 0x8a), (0x92, 0x9a), (0xa2, 0xaa), (0xb2, 0xba), (0xc2, 0xca), (0xd2, 0xda), (0xe1, 0xea), (0xf1, 0xfa)] { v.extend(a..=b); }
    v
}
fn codes(lengths: &[u8; 16], values: &[u8]) -> [(u16, u8); 256] {
    let (mut t, mut code, mut k) = ([(0, 0); 256], 0u16, 0);
    for (l, &n) in lengths.iter().enumerate() { for _ in 0..n { t[values[k] as usize] = (code, l as u8 + 1); code += 1; k += 1; } code <<= 1; }
    t
}
struct Bits { o: Vec<u8>, acc: u64, n: u32 }
impl Bits {
    fn put(&mut self, v: u32, n: u32) {
        self.acc = self.acc << n | v as u64;
        self.n += n;
        while self.n >= 8 { self.n -= 8; let b = (self.acc >> self.n) as u8; self.o.push(b); if b == 255 { self.o.push(0); } }
    }
}

/// quality 1..100. Colours at full sharpness, for coloured text
pub fn jpeg(rgb: &[u8], w: usize, h: usize, quality: u32) -> Vec<u8> {
    let k = if quality < 50 { 5000 / quality.max(1) } else { 200 - 2 * quality.min(99) };
    let q: [u16; 64] = QUANT.map(|v| ((v as u32 * k + 50) / 100).clamp(1, 255) as u16);
    let ac = ac_values();
    let mut o = vec![0xff, 0xd8, 0xff, 0xe0, 0, 16, b'J', b'F', b'I', b'F', 0, 1, 1, 0, 0, 1, 0, 1, 0, 0, 0xff, 0xdb, 0, 67, 0];
    o.extend(ZIG.map(|i| q[i] as u8));
    o.extend([0xff, 0xc0, 0, 17, 8, (h >> 8) as u8, h as u8, (w >> 8) as u8, w as u8, 3, 1, 0x11, 0, 2, 0x11, 0, 3, 0x11, 0]);
    o.extend([0xff, 0xc4, 0, 31, 0]); o.extend(DC.0); o.extend(DC.1);
    o.extend([0xff, 0xc4, 0, 181, 0x10]); o.extend(AC_LENGTHS); o.extend(&ac);
    o.extend([0xff, 0xda, 0, 12, 3, 1, 0, 2, 0, 3, 0, 0, 63, 0]);
    let (dct, act) = (codes(&DC.0, &DC.1), codes(&AC_LENGTHS, &ac));
    let c: [[f32; 8]; 8] = std::array::from_fn(|u| std::array::from_fn(|x| (if u == 0 { 0.125f32.sqrt() } else { 0.5 }) * ((2 * x + 1) as f32 * u as f32 * std::f32::consts::PI / 16.).cos()));
    let mut b = Bits { o, acc: 0, n: 0 };
    let mut last = [0i32; 3];
    for by in (0..h).step_by(8) { for bx in (0..w).step_by(8) {
        let mut s = [[[0f32; 8]; 8]; 3];
        for y in 0..8 { for x in 0..8 { // the edge repeats
            let p = &rgb[((by + y).min(h - 1) * w + (bx + x).min(w - 1)) * 3..][..3];
            let (r, g, l) = (p[0] as f32, p[1] as f32, p[2] as f32);
            s[0][y][x] = 0.299 * r + 0.587 * g + 0.114 * l - 128.;
            s[1][y][x] = -0.168736 * r - 0.331264 * g + 0.5 * l;
            s[2][y][x] = 0.5 * r - 0.418688 * g - 0.081312 * l;
        } }
        for (s, last) in s.iter().zip(&mut last) {
            let mut t = [[0f32; 8]; 8];
            for y in 0..8 { for u in 0..8 { let mut a = 0.; for x in 0..8 { a += s[y][x] * c[u][x]; } t[y][u] = a; } }
            let mut z = [0f32; 64];
            for v in 0..8 { for y in 0..8 { let k = c[v][y]; for u in 0..8 { z[v * 8 + u] += t[y][u] * k; } } }
            let z: [i32; 64] = std::array::from_fn(|i| (z[ZIG[i]] / q[ZIG[i]] as f32).round() as i32);
            let mut num = |t: &[(u16, u8); 256], run: u32, v: i32| {
                let n = 32 - v.unsigned_abs().leading_zeros();
                let (code, l) = t[(run << 4 | n) as usize];
                b.put(code as u32, l as u32);
                if n > 0 { b.put((if v < 0 { v - 1 } else { v }) as u32 & ((1 << n) - 1), n); }
            };
            num(&dct, 0, z[0] - *last);
            *last = z[0];
            let mut run = 0;
            for &v in &z[1..] {
                if v == 0 { run += 1; continue; }
                while run > 15 { num(&act, 15, 0); run -= 16; }
                num(&act, run, v);
                run = 0;
            }
            if run > 0 { num(&act, 0, 0); }
        }
    } }
    b.put(127, 7);
    b.o.extend([0xff, 0xd9]);
    b.o
}

pub fn base64(b: &[u8]) -> String {
    const A: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut o = String::with_capacity(b.len().div_ceil(3) * 4);
    for c in b.chunks(3) {
        let v = (c[0] as u32) << 16 | (*c.get(1).unwrap_or(&0) as u32) << 8 | *c.get(2).unwrap_or(&0) as u32;
        for i in 0..4 { o.push(if i <= c.len() { A[(v >> (18 - 6 * i) & 63) as usize] as char } else { '=' }); }
    }
    o
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn text() { for (a, b) in [("", ""), ("f", "Zg=="), ("fo", "Zm8="), ("foo", "Zm9v"), ("foob", "Zm9vYg==")] { assert_eq!(base64(a.as_bytes()), b); } }
    #[test]
    fn sizes() {
        let px: Vec<u8> = (0..100 * 60 * 4).map(|i| (i % 251) as u8).collect();
        let (o, w, h) = shrink(&px, 100, [10, 5, 80, 50], 40);
        assert_eq!((w, h, o.len()), (40, 25, 40 * 25 * 3));
        let (o, w, h) = shrink(&px, 100, [0, 0, 100, 60], 200); // never larger, and then nothing changes
        assert!((w, h) == (100, 60) && o[0] == px[2] && o[3 * 777 + 1] == px[4 * 777 + 1]);
        assert_eq!(ac_values().len(), 162);
    }
}
