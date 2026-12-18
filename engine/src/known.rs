//! Things that somebody has given a name of their own: "the render button" for an icon without words. Each is recognised by the name its program gives it, or else by how it looked.
use crate::called::{fits, Thing};
use serde_json::{json, Value};

/// one thing with the name somebody gave it
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Tag {
    /// what it is called from now on
    pub say: String,
    /// what its program calls it, and the kind of control; empty if it has no name
    pub name: String,
    pub kind: String,
    /// where it was, in pixels of the desktop
    pub at: [i32; 2],
    /// how it looked: rows of RGB, and its width
    pub pic: Vec<u8>,
    pub w: usize,
}
impl Tag {
    pub fn read(v: &Value) -> Option<Tag> {
        let s = |k: &str| v[k].as_str().unwrap_or("").to_string();
        let t = Tag { say: s("say"), name: s("name"), kind: s("kind"), at: [v["at"][0].as_i64()? as i32, v["at"][1].as_i64()? as i32], pic: bytes(&s("pic")), w: v["w"].as_u64().unwrap_or(0) as usize };
        (!t.say.trim().is_empty() && (t.w == 0 || t.pic.len() % (t.w * 3) == 0)).then_some(t)
    }
    pub fn json(&self) -> Value { json!({"say": self.say, "name": self.name, "kind": self.kind, "at": self.at, "pic": crate::shot::base64(&self.pic), "w": self.w}) }
    /// is this what was asked for?
    pub fn means(&self, ask: &str) -> bool { ask.trim().eq_ignore_ascii_case(self.say.trim()) || fits(ask, &self.say) > 0.99 }
    /// the controls with its name; of several, the one nearest to where it was
    pub fn named<'a>(&self, l: &'a [Thing]) -> Option<&'a Thing> {
        if self.name.is_empty() { return None; }
        l.iter().filter(|t| t.name == self.name && t.kind == self.kind).min_by_key(|t| ((t.b[0] + t.b[2]) / 2 - self.at[0]).abs() + ((t.b[1] + t.b[3]) / 2 - self.at[1]).abs())
    }
}
fn bytes(s: &str) -> Vec<u8> {
    let d: Vec<u32> = s.bytes().filter_map(|c| Some(match c { b'A'..=b'Z' => c - b'A', b'a'..=b'z' => c - b'a' + 26, b'0'..=b'9' => c - b'0' + 52, b'+' => 62, b'/' => 63, _ => return None } as u32)).collect();
    d.chunks(4).filter(|c| c.len() > 1).flat_map(|c| { let v = (0..4).fold(0, |v, k| v << 6 | c.get(k).copied().unwrap_or(0)); [(v >> 16) as u8, (v >> 8) as u8, v as u8].into_iter().take(c.len() - 1).collect::<Vec<_>>() }).collect()
}

/// a part of a BGRA picture as rows of RGB
pub fn cut(px: &[u8], w: usize, [x, y, pw, ph]: [usize; 4]) -> Vec<u8> {
    (y..y + ph).flat_map(|r| px[(r * w + x) * 4..][..pw * 4].chunks_exact(4).flat_map(|p| [p[2], p[1], p[0]])).collect()
}
/// mean difference per colour that still counts as the same; a button under the mouse changes a little
const SAME: i32 = 12;
/// Where in a BGRA picture something looks like this: left and top. Of several places the one nearest to `near`. Nothing for a patch of one colour, which is everywhere
pub fn spot(px: &[u8], w: usize, pic: &[u8], pw: usize, near: [i32; 2]) -> Option<[usize; 2]> {
    let h = px.len() / 4 / w.max(1);
    if pw == 0 || pic.len() < pw * 3 { return None; }
    let ph = pic.len() / 3 / pw;
    if pw > w || ph > h { return None; }
    let at = |i: usize| [pic[i * 3] as i32, pic[i * 3 + 1] as i32, pic[i * 3 + 2] as i32];
    let off = |a: [i32; 3], p: &[u8]| (a[0] - p[2] as i32).abs() + (a[1] - p[1] as i32).abs() + (a[2] - p[0] as i32).abs();
    // the ground: the colour that is there most. What differs most from it tells the most
    let mut seen = std::collections::HashMap::<[i32; 3], u32>::new();
    for i in 0..pw * ph { *seen.entry(at(i).map(|v| v / 8)).or_default() += 1; }
    let ground = seen.into_iter().max_by_key(|s| (s.1, s.0))?.0.map(|v| v * 8 + 4);
    let far = |i: usize| at(i).iter().zip(&ground).map(|(a, b)| (a - b).abs()).sum::<i32>();
    let mut l: Vec<usize> = (0..pw * ph).collect();
    l.sort_by_key(|&i| -far(i));
    if l.iter().filter(|&&i| far(i) > 60).count() < 12 { return None; }
    // some of the drawing, spread over it, and some of the ground
    let n = l.iter().take_while(|&&i| far(i) > 60).count();
    let probe: Vec<([i32; 3], usize)> = (0..12).map(|k| l[k * (n - 1) / 11]).chain((0..6).map(|k| (k * 2 + 1) * pw * ph / 12 + pw / 2).filter(|i| *i < pw * ph)).map(|i| (at(i), (i / pw * w + i % pw) * 4)).collect();
    let most = SAME * 3 * 2 * probe.len() as i32;
    let mut best: Option<(i32, [usize; 2])> = None;
    for y in 0..=h - ph {
        'place: for x in 0..=w - pw {
            let (o, mut d) = ((y * w + x) * 4, 0);
            for (a, i) in &probe { d += off(*a, &px[o + i..]); if d > most { continue 'place; } }
            let all: i64 = (0..pw * ph).map(|i| off(at(i), &px[o + (i / pw * w + i % pw) * 4..]) as i64).sum();
            if all > (SAME * 3) as i64 * (pw * ph) as i64 { continue; }
            // a place that looks clearly more like it wins, otherwise the nearest
            let s = (all / (pw * ph) as i64) as i32 * 1000 + ((x as i32 - near[0]).abs() + (y as i32 - near[1]).abs()) / 4;
            if best.is_none_or(|b| s < b.0) { best = Some((s, [x, y])); }
        }
    }
    best.map(|b| b.1)
}

#[cfg(test)]
mod tests {
    use super::*;
    /// a screen with noise, and an icon at these places
    fn screen(w: usize, h: usize, at: &[[usize; 2]]) -> Vec<u8> {
        let mut px: Vec<u8> = (0..w * h).flat_map(|i| { let v = 30 + (i * 7919 % 13) as u8; [v, v, v + 4, 255] }).collect();
        for &[x, y] in at { for j in 0..24 { for i in 0..24 { let on = (i as i32 - 12).pow(2) + (j as i32 - 12).pow(2) < 90 && i != j; if on { px[((y + j) * w + x + i) * 4..][..3].copy_from_slice(&[40, 200, 240]); } } } }
        px
    }
    #[test]
    fn finds_by_look() {
        let a = screen(640, 360, &[[100, 50]]);
        let pic = cut(&a, 640, [96, 46, 32, 32]);
        assert_eq!(spot(&a, 640, &pic, 32, [0, 0]), Some([96, 46]));
        let b = screen(640, 360, &[[500, 300], [20, 200]]);
        assert_eq!(spot(&b, 640, &pic, 32, [480, 280]), Some([496, 296])); // moved, and there are two
        assert_eq!(spot(&b, 640, &pic, 32, [0, 180]), Some([16, 196]));
        assert_eq!(spot(&screen(640, 360, &[]), 640, &pic, 32, [96, 46]), None); // gone
        assert_eq!(spot(&a, 640, &cut(&a, 640, [300, 200, 32, 32]), 32, [0, 0]), None); // a piece of nothing
        let lit: Vec<u8> = a.chunks_exact(4).flat_map(|p| [p[0] + 9, p[1].saturating_add(9), p[2].saturating_add(9), 255]).collect();
        assert_eq!(spot(&lit, 640, &pic, 32, [0, 0]), Some([96, 46])); // the mouse is on it
    }
    #[test]
    fn keeps_tags() {
        let t = Tag { say: "render button".into(), name: "Helium".into(), kind: "button".into(), at: [-40, 1050], pic: (0..4 * 3 * 2).collect(), w: 4 };
        assert_eq!(Tag::read(&t.json()), Some(t.clone()));
        assert!(t.means("the render button") && t.means("\"render\" button") && !t.means("the save button") && !t.means("render all"));
        assert!(Tag { say: "the icon".into(), ..t.clone() }.means("the icon")); // only words that say little
        let l = [[0, 0, 10, 10], [-50, 1040, -30, 1060]].map(|b| Thing { name: "Helium".into(), kind: "button", b });
        assert_eq!(t.named(&l).unwrap().b[1], 1040);
        assert_eq!(Tag::read(&json!({"say": " ", "at": [0, 0]})), None);
    }
}
