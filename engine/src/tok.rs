//! Qwen byte-level BPE. Same ids as the original tokenizer.json.
use std::collections::HashMap;
use unicode_general_category::{get_general_category, GeneralCategory as G};
use unicode_normalization::UnicodeNormalization;

pub struct Tok { ranks: HashMap<Box<[u8]>, u32>, special: Vec<(String, u32)>, memo: HashMap<String, Vec<u32>> }

/// character classes of the split rule; ASCII stays itself so that the contraction rule sees real letters
fn class(c: char) -> u8 {
    if c.is_ascii() {
        return match c as u8 { b @ (b'\t' | b'\n' | 0x0b | 0x0c | b'\r') => b, b if b < b' ' => b'#', b => b };
    }
    if c == '\u{85}' { return 0x0b; }
    match get_general_category(c) {
        G::UppercaseLetter | G::LowercaseLetter | G::TitlecaseLetter | G::ModifierLetter | G::OtherLetter => b'z',
        G::NonspacingMark | G::SpacingMark | G::EnclosingMark => 1,
        G::DecimalNumber | G::LetterNumber | G::OtherNumber => b'0',
        G::SpaceSeparator | G::LineSeparator | G::ParagraphSeparator => 0x0b,
        _ => b'#',
    }
}
fn letter(c: u8) -> bool { c.is_ascii_alphabetic() || c == 1 }
fn space(c: u8) -> bool { matches!(c, b' ' | 9..=13) }
fn nl(c: u8) -> bool { c == b'\r' || c == b'\n' }
fn other(c: u8) -> bool { !space(c) && !c.is_ascii_digit() && !letter(c) }

/// length of the next piece of m, which is not empty. The rules are tried in the order of the original pattern
fn piece(m: &[u8]) -> usize {
    let at = |i: usize| m.get(i).copied();
    let run = |mut i: usize, f: fn(u8) -> bool| { while at(i).is_some_and(f) { i += 1; } i };
    let c = m[0];
    // '(s|t|m|d|re|ve|ll)
    if c == b'\'' {
        if let Some(a) = at(1).map(|x| x.to_ascii_lowercase()) {
            if matches!(a, b's' | b't' | b'm' | b'd') { return 2; }
            if let Some(b) = at(2).map(|x| x.to_ascii_lowercase()) { if matches!((a, b), (b'r', b'e') | (b'v', b'e') | (b'l', b'l')) { return 3; } }
        }
    }
    // [^\r\na-zA-Z0-9]?[letters]+
    if !nl(c) && !c.is_ascii_alphanumeric() { let e = run(1, letter); if e > 1 { return e; } }
    if letter(c) { return run(0, letter); }
    if c.is_ascii_digit() { return 1; }
    // ' '?[other]+[\r\n]*
    let s = (c == b' ') as usize;
    let e = run(s, other);
    if e > s { return run(e, nl); }
    // only white space is left: \s*[\r\n]+ | \s+(?!\S) | \s+
    let e = run(0, space);
    if let Some(k) = m[..e].iter().rposition(|&x| nl(x)) { return k + 1; }
    if e < m.len() && e > 1 { e - 1 } else { e }
}

impl Tok {
    pub fn new(tokens: Vec<Box<[u8]>>, mut special: Vec<(String, u32)>) -> Tok {
        special.sort_by_key(|s| std::cmp::Reverse(s.0.len()));
        Tok { ranks: tokens.into_iter().enumerate().map(|(i, t)| (t, i as u32)).collect(), special, memo: HashMap::new() }
    }
    fn bpe(&self, b: &[u8]) -> Vec<u32> {
        let mut cut: Vec<usize> = (0..=b.len()).collect();
        while cut.len() > 2 {
            let Some((_, i)) = (0..cut.len() - 2).filter_map(|i| self.ranks.get(&b[cut[i]..cut[i + 2]]).map(|r| (*r, i))).min() else { break };
            cut.remove(i + 1);
        }
        cut.windows(2).map(|w| self.ranks[&b[w[0]..w[1]]]).collect()
    }
    fn plain(&mut self, t: &str, o: &mut Vec<u32>) {
        let q: Vec<char> = t.nfc().collect();
        let m: Vec<u8> = q.iter().map(|&c| class(c)).collect();
        let mut i = 0;
        while i < m.len() {
            let n = piece(&m[i..]);
            let w: String = q[i..i + n].iter().collect();
            i += n;
            if !self.memo.contains_key(&w) {
                if self.memo.len() > 20000 { self.memo.clear(); }
                let v = self.bpe(w.as_bytes());
                self.memo.insert(w.clone(), v);
            }
            o.extend(&self.memo[&w]);
        }
    }
    pub fn encode(&mut self, t: &str) -> Vec<u32> {
        let (mut o, mut a, mut i) = (vec![], 0, 0);
        while i < t.len() {
            if t.as_bytes()[i] == b'<' {
                if let Some((s, id)) = self.special.iter().find(|s| t[i..].starts_with(s.0.as_str())).cloned() {
                    self.plain(&t[a..i], &mut o);
                    o.push(id);
                    i += s.len();
                    a = i;
                    continue;
                }
            }
            i += 1;
        }
        self.plain(&t[a..], &mut o);
        o
    }
}
