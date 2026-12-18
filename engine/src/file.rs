//! Reader for the model file: b"OWN1" | u32 n | xz(json header)[n] | blobs
use crate::cuda::Res;
use serde_json::Value;
use std::collections::HashMap;

pub fn inflate(b: &[u8]) -> Res<Vec<u8>> {
    miniz_oxide::inflate::decompress_to_vec(b).map_err(|e| format!("model file is damaged: {e}"))
}
fn unxz(b: &[u8]) -> Res<Vec<u8>> {
    let mut o = Vec::new();
    lzma_rs::xz_decompress(&mut &b[..], &mut o).map_err(|e| format!("model file is damaged: {e:?}"))?;
    Ok(o)
}
pub fn bf(f: f32) -> u16 {
    let u = f.to_bits();
    (u.wrapping_add(0x7fff + ((u >> 16) & 1)) >> 16) as u16
}
pub fn unbf(u: u16) -> f32 { f32::from_bits((u as u32) << 16) }
fn range(v: &Value) -> (usize, usize) { (v[0].as_u64().unwrap() as usize, v[1].as_u64().unwrap() as usize) }
pub fn u16s(b: &[u8]) -> Vec<u16> { b.chunks_exact(2).map(|c| u16::from_le_bytes([c[0], c[1]])).collect() }

pub struct Quant { pub chunks: Vec<(usize, usize)>, pub scales: (usize, usize), pub smax: f32, pub bits: usize, pub out: usize, pub inp: usize }
pub struct Kernel { pub ptx: usize, pub func: String, pub shared: u32, pub warps: u32 }

pub struct File { raw: Vec<u8>, off: usize, h: Value }

impl File {
    pub fn open(path: &str) -> Res<File> {
        let raw = std::fs::read(path).map_err(|e| format!("cannot read {path}: {e}"))?;
        if raw.len() < 8 || &raw[..4] != b"OWN1" { return Err(format!("{path} is not a model file of this program")); }
        let n = u32::from_le_bytes(raw[4..8].try_into().unwrap()) as usize;
        let h: Value = serde_json::from_slice(&unxz(raw.get(8..8 + n).ok_or("model file is cut off")?)?).map_err(|e| e.to_string())?;
        Ok(File { raw, off: 8 + n, h })
    }
    pub fn b(&self, r: (usize, usize)) -> Res<&[u8]> { self.raw.get(self.off + r.0..self.off + r.0 + r.1).ok_or_else(|| "model file is cut off".into()) }
    pub fn quant(&self) -> HashMap<String, Quant> {
        self.h["q"].as_object().unwrap().iter().map(|(k, v)| (k.clone(), Quant { chunks: v[0].as_array().unwrap().iter().map(range).collect(), scales: range(&v[1]), smax: v[2].as_f64().unwrap() as f32, bits: v[3].as_u64().unwrap() as usize, out: v[4].as_u64().unwrap() as usize, inp: v[5].as_u64().unwrap() as usize })).collect()
    }
    /// plain bf16 tensors
    pub fn dense(&self) -> Res<HashMap<String, Vec<f32>>> {
        self.h["d"].as_object().unwrap().iter().map(|(k, v)| Ok((k.clone(), u16s(self.b(range(&v[0]))?).into_iter().map(unbf).collect()))).collect()
    }
    /// position table of the picture tower, 48 x 48 x 768
    pub fn pos(&self) -> Res<Vec<f32>> {
        let p = &self.h["pos"];
        let (q, s) = (self.b(range(&p[0]))?, u16s(self.b(range(&p[1]))?));
        Ok(q.iter().enumerate().map(|(i, &x)| x as i8 as f32 * unbf(s[i / 768])).collect())
    }
    /// the tagger of spoken words: rows of bytes with a scale, or bf16
    pub fn speech(&self) -> Res<HashMap<String, Vec<f32>>> {
        let Some(t) = self.h["txt"].as_object() else { return Ok(HashMap::new()) };
        t.iter().map(|(k, v)| {
            let b = self.b(range(&v[0]))?;
            if v[1].is_null() { return Ok((k.clone(), u16s(b).into_iter().map(unbf).collect())); }
            let s = u16s(self.b(range(&v[1]))?);
            let n = b.len() / s.len();
            Ok((k.clone(), b.iter().enumerate().map(|(i, &x)| x as i8 as f32 * unbf(s[i / n])).collect()))
        }).collect()
    }
    pub fn kernels(&self) -> Res<(Vec<String>, HashMap<String, Kernel>)> {
        let k = &self.h["kern"];
        let src = serde_json::from_slice(&unxz(self.b(range(&k["b"]))?)?).map_err(|e| e.to_string())?;
        Ok((src, k["k"].as_object().unwrap().iter().map(|(n, v)| (n.clone(), Kernel { ptx: v[0].as_u64().unwrap() as usize, func: v[1].as_str().unwrap().into(), shared: v[2].as_u64().unwrap() as u32, warps: v[3].as_u64().unwrap() as u32 })).collect()))
    }
    pub fn tile(&self, n: &str) -> usize { let t = &self.h["tiles"][n]; t.as_u64().or(t[0].as_u64()).unwrap_or(64) as usize }
    /// token byte strings in id order, and the special tokens
    pub fn tokens(&self) -> Res<(Vec<Box<[u8]>>, Vec<(String, u32)>)> {
        let t = &self.h["tok"];
        let mut raw = Vec::new();
        lzma_rs::lzma2_decompress(&mut &self.b(range(&t["b"]))?[..], &mut raw).map_err(|e| format!("model file is damaged: {e:?}"))?;
        let n = t["n"].as_u64().unwrap() as usize;
        let mut p = n;
        let l = (0..n).map(|i| { let a = p; p += raw[i] as usize; raw[a..p].into() }).collect();
        Ok((l, t["sp"].as_object().unwrap().iter().map(|(k, v)| (k.clone(), v.as_u64().unwrap() as u32)).collect()))
    }
    pub fn words(&self) -> Res<Words> {
        let e = &self.h["emb"];
        let blocks = e["blocks"].as_array().unwrap().iter().map(|r| Ok(self.b(range(r))?.to_vec())).collect::<Res<Vec<_>>>()?;
        let sv = u16s(self.b(range(&e["spv"]))?);
        let rows = e["sp"].as_array().unwrap().iter().enumerate().map(|(i, v)| (v.as_u64().unwrap() as u32, sv[i * 1024..][..1024].into())).collect();
        let d = e["d"].as_u64().unwrap_or(0) as usize;
        let (mut rest, mut cb, mut gain) = (vec![], vec![], vec![]);
        if d > 0 {
            rest = e["rest"].as_array().unwrap().iter().map(|r| Ok(self.b(range(r))?.to_vec())).collect::<Res<Vec<_>>>()?;
            cb = u16s(self.b(range(&e["cb"]))?).into_iter().map(unbf).collect();
            gain = u16s(self.b(range(&e["gain"]))?).into_iter().map(unbf).collect();
        }
        Ok(Words { d, rest, cb, gain, top: e["top"].as_u64().unwrap() as usize, smax: e["smax"].as_f64().unwrap() as f32, scales: inflate(self.b(range(&e["sc"]))?)?, blocks, rows, cache: None })
    }
}

/// The table that turns a token into a row of numbers. Stays compressed in memory, 256 rows per block
/// `top` rows have 4 bits per number; of the rest every `d` numbers are one of 256 patterns
pub struct Words { d: usize, rest: Vec<Vec<u8>>, cb: Vec<f32>, gain: Vec<f32>, top: usize, smax: f32, scales: Vec<u8>, blocks: Vec<Vec<u8>>, rows: HashMap<u32, Box<[u16]>>, cache: Option<(usize, Vec<u8>)> }
impl Words {
    pub fn row(&mut self, id: u32) -> Res<&[u16]> {
        if !self.rows.contains_key(&id) {
            let i = id as usize;
            let j = i.wrapping_sub(self.top);
            if i >= self.top {
                if j >= self.gain.len() { return Err(format!("the model does not know token {id}")); }
                let (d, n) = (self.d, 1024 / self.d);
                let k = self.blocks.len() + j / 256;
                if self.cache.as_ref().map(|c| c.0) != Some(k) { self.cache = Some((k, inflate(&self.rest[j / 256])?)); }
                let c = &self.cache.as_ref().unwrap().1[(j % 256) * n..][..n];
                let o: Vec<u16> = (0..1024).map(|a| bf(self.cb[(a / d * 256 + c[a / d] as usize) * d + a % d] * self.gain[j])).collect();
                self.rows.insert(id, o.into());
                return Ok(&self.rows[&id]);
            }
            let k = i / 256;
            if self.cache.as_ref().map(|c| c.0) != Some(k) { self.cache = Some((k, inflate(&self.blocks[k])?)); }
            let q = &self.cache.as_ref().unwrap().1[(i % 256) * 512..][..512];
            let mut o = vec![0u16; 1024];
            for g in 0..16 {
                let z = self.scales[i * 16 + g];
                let s = ((self.smax - (z & 127) as f32) / 8.).exp2() * if z >> 7 != 0 { -1. } else { 1. };
                for j in 0..64 { let a = g * 64 + j; let c = (q[a / 2] >> ((a & 1) * 4)) & 15; o[a] = bf((c as i32 - 8) as f32 * s); }
            }
            self.rows.insert(id, o.into());
        }
        Ok(&self.rows[&id])
    }
}
