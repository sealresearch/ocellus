//! Speech text -> steps. A small tagger marks each spoken word: start of a step, thing, second thing, literal text or filler. Things and typed text are copied from what was said, so no words can be invented.
//! It does not see the screen.
use crate::cuda::Res;
use crate::file::{unbf, File, Words};
use crate::tok::Tok;
use regex_lite::Regex;
use serde_json::{json, Value};
use crate::daily;
use std::collections::HashMap;
use std::sync::LazyLock;

/// what "search for ..." clicks first
pub const FIELD: &str = "the search field";

/// where a drag ends
#[derive(Clone, Debug, PartialEq)]
pub enum Goal { Thing(String), /// 0..1 along the slider
    Part(f32), /// so much further along the slider
    By(f32) }
#[derive(Clone, Debug, PartialEq)]
pub enum Step {
    Click(String), Double(String), Right(String), Hold(String), Hover(String),
    Drag(String, Goal),
    /// turns of the wheel, up is positive
    Scroll(i32),
    /// in this direction until the thing is there
    ScrollTo(i32, String),
    Type(String),
    Keys(Vec<String>),
    Wait(f32),
    App(String),
    /// a program that is known here
    Start(Program),
    Site(String),
}
/// a program as the start menu knows it
#[derive(Clone, Debug, PartialEq)]
pub struct Program {
    pub name: String,
    /// its id in the list of programs
    pub id: String,
    /// its file, empty if that says nothing about whose window it is
    pub exe: String,
    /// What somebody said, if that may just as well be something on the screen ("settings"): a control with that name goes first. Otherwise empty
    pub look: String,
}
impl Step {
    pub fn json(&self) -> Value {
        match self {
            Step::Click(t) => json!({"do": "click", "what": t}),
            Step::Double(t) => json!({"do": "double-click", "what": t}),
            Step::Right(t) => json!({"do": "right-click", "what": t}),
            Step::Hold(t) => json!({"do": "hold", "what": t}),
            Step::Hover(t) => json!({"do": "hover", "what": t}),
            Step::Drag(t, Goal::Thing(g)) => json!({"do": "drag", "what": t, "to": g}),
            Step::Drag(t, Goal::Part(p)) => json!({"do": "drag", "what": t, "part": p}),
            Step::Drag(t, Goal::By(p)) => json!({"do": "drag", "what": t, "by": p}),
            Step::Scroll(n) => json!({"do": "scroll", "turns": n}),
            Step::ScrollTo(d, t) => json!({"do": "scroll", "way": if *d > 0 { "up" } else { "down" }, "until": t}),
            Step::Type(t) => json!({"do": "type", "text": t}),
            Step::Keys(k) => json!({"do": "keys", "keys": k}),
            Step::Wait(s) => json!({"do": "wait", "seconds": s}),
            Step::App(a) => json!({"do": "open", "app": a}),
            Step::Start(p) => json!({"do": "open", "app": p.name, "id": p.id, "exe": p.exe, "look": p.look}),
            Step::Site(a) => json!({"do": "open", "site": a}),
        }
    }
    /// the other way round: a step as `json` writes it
    pub fn read(v: &Value) -> Option<Step> {
        let s = |k: &str| v[k].as_str().map(str::to_string);
        let f = |k: &str| v[k].as_f64().map(|n| n as f32);
        let what = s("what").filter(|t| !t.trim().is_empty());
        Some(match v["do"].as_str()? {
            "click" => Step::Click(what?), "double-click" => Step::Double(what?), "right-click" => Step::Right(what?), "hold" => Step::Hold(what?), "hover" => Step::Hover(what?),
            "drag" => Step::Drag(what?, if let Some(t) = s("to") { Goal::Thing(t) } else if let Some(p) = f("part") { Goal::Part(p) } else { Goal::By(f("by")?) }),
            "scroll" => if let Some(t) = s("until") { Step::ScrollTo(if s("way")? == "up" { 1 } else { -1 }, t) } else { Step::Scroll(v["turns"].as_i64()?.clamp(-200, 200) as i32) },
            "type" => Step::Type(s("text")?),
            "keys" => Step::Keys(v["keys"].as_array()?.iter().map(|k| k.as_str().map(str::to_string)).collect::<Option<Vec<_>>>().filter(|k| !k.is_empty())?),
            "wait" => Step::Wait(f("seconds")?.clamp(0., 600.)),
            "open" => if let Some(a) = s("site") { Step::Site(a) } else if let Some(id) = s("id") { Step::Start(Program { name: s("app")?, id, exe: s("exe").unwrap_or_default(), look: s("look").unwrap_or_default() }) } else { Step::App(s("app")?) },
            _ => return None,
        })
    }
}

const ACT: [&str; 14] = ["click", "double", "right", "hold", "hover", "drag", "down", "up", "type", "key", "search", "close", "wait", "do"];
const KIND: &str = " button link tab menu icon field checkbox option dropdown box toggle switch slider image card row panel item bar window page section column list video file folder message picture photo ";
const PLAIN: &str = " first second third fourth fifth sixth last latest newest next previous top bottom middle left right other blue red green yellow orange purple pink grey gray black white big small large little round search email password name message text address login back close x arrow cross plus gear three-dot hamburger profile help user ";
const WIDGET: &str = " button link tab menu icon field checkbox option dropdown box toggle switch slider bar ";
const PLACE: &str = " desktop popup pop-up dialog cart trash window page screen cursor sidebar toolbar taskbar item items ";
const COLOR: &str = " blue red green yellow orange purple black white grey gray big small first second third last ";
const UNIT: [&str; 20] = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"];
const TENS: [&str; 8] = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"];
/// longest names first
const KEYS: [(&str, &str); 25] = [("print screen", "print_screen"), ("right arrow", "right"), ("arrow right", "right"), ("arrow down", "down"), ("left arrow", "left"), ("down arrow", "down"), ("arrow left", "left"), ("back space", "backspace"), ("space bar", "space"), ("caps lock", "caps_lock"), ("page down", "page_down"), ("arrow up", "up"), ("up arrow", "up"), ("spacebar", "space"), ("page up", "page_up"), ("control", "ctrl"), ("command", "win"), ("windows", "win"), ("option", "alt"), ("return", "enter"), ("escape", "esc"), ("cmd", "win"), ("super", "win"), ("del", "delete"), ("ins", "insert")];
const SITES: &str = "|youtube|google|facebook|instagram|twitter|reddit|amazon|netflix|linkedin|github|ebay|pinterest|tiktok|whatsapp|dropbox|paypal|airbnb|booking|etsy|walmart|bing|yahoo|stackoverflow|quora|medium|imdb|soundcloud|hulu|canva|figma|notion|chatgpt|";
const SITE: [(&str, &str); 15] = [("spotify", "open.spotify.com"), ("gmail", "mail.google.com"), ("google maps", "maps.google.com"), ("google drive", "drive.google.com"), ("google docs", "docs.google.com"), ("google calendar", "calendar.google.com"), ("youtube music", "music.youtube.com"), ("wikipedia", "wikipedia.org"), ("twitch", "twitch.tv"), ("stack overflow", "stackoverflow.com"), ("hugging face", "huggingface.co"), ("x", "x.com"), ("outlook", "outlook.live.com"), ("claude", "claude.ai"), ("discord", "discord.com")];
const BROWSERS: &str = "|chrome|google chrome|firefox|edge|microsoft edge|safari|brave|opera|";
const APPS: &str = "|notepad|calculator|word|excel|powerpoint|paint|slack|discord|steam|zoom|teams|terminal|file explorer|finder|task manager|control panel|spotify|vs code|visual studio code|photoshop|blender|obs|vlc|telegram|signal|outlook|onenote|powershell|command prompt|";

macro_rules! re { ($n:ident, $s:expr) => { static $n: LazyLock<Regex> = LazyLock::new(|| Regex::new($s).unwrap()); } }
re!(WHERE, r"\s(?:(?:in|on|at|from|of|under|below|above|next to|near|beside|inside|for)\s(?:the|a|my|this)?|to the (?:right|left) of(?: the)?|next to(?: the)?|under|below|above|that says|called|named|labell?ed|saying)\s");
re!(MAIL, r"\sat\s.*\sdot\s\w+$");
re!(DOT, r"(\w)\sdot\s(com|org|net|io|edu|gov|co|txt|pdf|docx?|xlsx?|png|jpe?g|csv|py|zip)\b");
re!(DET, r"(?i)^(the|a|an|that|this|my)\s+(\S.*)$");
re!(GO, r"(go to|open|open up|launch|start|start up|fire up|visit|navigate to|head to|bring up|load|jump to|switch to)$");
re!(NEED_SEARCH, r"\b(search|look up|look for|looking for|google|find|find me)\b");
re!(SEEK, r"\b(?:find|locate|look for)$");
re!(NEED_WAIT, r"\b(wait|pause|sleep|hold on|give it)\b");
re!(ME, r"(?i)^(log|sign) me (in|out)$");
re!(LEAD, r"(?i)^(?:make it|open|click|press|hit|select|choose|turn (?:on|off)|go to)\s(\S.*)$");
re!(APPWORD, r"\s(app|application|program|website|site|web page|page)$");
re!(URL, r"^[\w-]+(\.[\w-]+)*\.(com|org|net|io|edu|gov|co|tv|ai|nl|de|uk|eu)$");
re!(FILLER, r"\b(the|key|keys|plus|and|button|together)\b");
re!(SECTION, r" (section|button|link|heading|part)$");
re!(IT, r"(?i)^\w+ (it|that)$");
re!(FAR, r"^(?:all the way )?(?:to )?(?:the )?(?:far |very )?(right|left|up|down|end|start|beginning|top|bottom|middle|center|half|halfway|max\w*|min\w*)$");
re!(BIT, r"^(?:a (?:bit|little) )(?:to the )?(right|left|up|down|higher|lower)$");

fn has(set: &str, w: &str) -> bool { set.contains(&format!(" {w} ")) }
fn among(set: &str, w: &str) -> bool { set.contains(&format!("|{w}|")) }
fn unit(w: &str) -> Option<u32> { UNIT.iter().position(|x| *x == w).map(|i| i as u32) }

/// "one hundred twenty" -> 120
fn number(words: &[&str]) -> Option<u32> {
    let (mut t, mut c, mut seen) = (0u32, 0u32, false);
    for w in words {
        if *w == "and" { continue; }
        if let Ok(n) = w.parse::<u32>() { c = c.checked_add(n)?; }
        else if let Some(n) = unit(w) { c += n; }
        else if let Some(i) = TENS.iter().position(|x| x == w) { c += 20 + 10 * i as u32; }
        else if *w == "hundred" { c = c.max(1).checked_mul(100)?; }
        else if *w == "thousand" { t = t.checked_add(c.max(1).checked_mul(1000)?)?; c = 0; }
        else if matches!(*w, "a" | "an") { c += 1; }
        else if *w == "few" { c += 2; }
        else { return None; }
        seen = true;
    }
    seen.then_some(t.checked_add(c)?)
}
/// emails, web addresses and rows of digits as they would be typed
fn spoken(t: &str) -> String {
    let w: Vec<&str> = t.split_whitespace().collect();
    if w.len() > 1 && w.iter().all(|x| unit(x).is_some_and(|n| n < 10)) { return w.iter().map(|x| unit(x).unwrap().to_string()).collect(); }
    if MAIL.is_match(t) && w.len() < 10 {
        return w.iter().map(|x| match *x { "at" => "@", "dot" => ".", "dash" | "hyphen" => "-", "underscore" => "_", x => x }).collect();
    }
    DOT.replace_all(t, "$1.$2").into_owned()
}
/// words for a thing -> how the model likes things named: what is written on it in quotes, then its kind, then where it is
fn describe(t: &str) -> String {
    let mut t = spoken(t);
    let mut det = String::new();
    if let Some(m) = DET.captures(&t) {
        det = m[1].to_lowercase();
        if det != "my" { t = m[2].to_string(); }
    }
    let low = format!(" {}", t.to_lowercase());
    let cut = WHERE.find(&low).map(|m| m.start()).filter(|&s| s > 1 && t.is_char_boundary(s - 1)).map_or(t.len(), |s| s - 1);
    let (head, rest) = (&t[..cut], &t[cut..]);
    let w: Vec<&str> = head.split_whitespace().collect();
    let l: Vec<String> = w.iter().map(|x| x.to_lowercase()).collect();
    if w.is_empty() { return t; }
    if det == "my" { return format!("{head}{rest}"); }
    let kind = |x: &str| has(KIND, x);
    if w.len() == 1 {
        let thing = has(PLACE, &l[0]) || kind(&l[0]);
        return if thing && (!det.is_empty() || !rest.is_empty()) || has(PLAIN, &l[0]) && !det.is_empty() { format!("the {head}{rest}") } else { format!("\"{head}\"{rest}") };
    }
    let end = &l[l.len() - 1];
    if has(WIDGET, end) || kind(end) && !det.is_empty() {
        if l[..l.len() - 1].iter().all(|x| has(PLAIN, x)) { return format!("the {head}{rest}"); }
        let mut k = 0;
        while k + 2 < w.len() && has(COLOR, &l[k]) { k += 1; }
        let col = if k > 0 { w[..k].join(" ") + " " } else { String::new() };
        return format!("the {col}\"{}\" {}{rest}", w[k..w.len() - 1].join(" "), w[w.len() - 1]);
    }
    if !det.is_empty() && has(PLAIN, &l[0]) || w.len() > 5 { return format!("the {head}{rest}"); }
    format!("\"{head}\"{rest}")
}
/// "fifty percent" -> 0.5
fn goal(u: &str) -> Goal {
    let l = u.to_lowercase();
    let l = l.trim();
    if let Some(m) = BIT.captures(l) { return Goal::By(if matches!(&m[1], "right" | "up" | "higher") { 0.15 } else { -0.15 }); }
    if let Some(m) = FAR.captures(l) {
        let w = &m[1];
        return Goal::Part(if w.starts_with("max") || matches!(w, "right" | "up" | "end" | "top") { 1. } else if matches!(w, "middle" | "center" | "half" | "halfway") { 0.5 } else { 0. });
    }
    let w: Vec<&str> = l.split_whitespace().collect();
    if let Some(p) = l.strip_suffix('%').and_then(|x| x.trim().parse::<f32>().ok()) { return Goal::Part((p / 100.).clamp(0., 1.)); }
    if w.last() == Some(&"percent") { if let Some(n) = number(&w[..w.len() - 1]) { return Goal::Part((n as f32 / 100.).clamp(0., 1.)); } }
    Goal::Thing(describe(u))
}
fn keys(t: &str) -> Vec<String> {
    let t = FILLER.replace_all(t, " ").into_owned();
    let mut t = format!(" {} ", t.split_whitespace().collect::<Vec<_>>().join(" "));
    for (a, b) in KEYS { t = t.replace(&format!(" {a} "), &format!(" {b} ")); }
    let w: Vec<&str> = t.split_whitespace().collect();
    let (mut o, mut i) = (vec![], 0);
    while i < w.len() {
        if w[i] == "f" { if let Some(n) = w.get(i + 1).and_then(|x| number(&[x])) { o.push(format!("f{n}")); i += 2; continue; } }
        o.push(match unit(w[i]) { Some(n) if n < 10 => n.to_string(), _ => w[i].to_string() });
        i += 1;
    }
    o
}

/// what the tagger heard: one step with its words
#[derive(Clone, Debug, Default)]
pub struct Heard { pub act: &'static str, pub thing: String, pub to: String, pub text: String, verb: String }
#[derive(Clone, Default)]
struct Raw { act: &'static str, w: [Vec<String>; 3], verb: Vec<String>, gap: bool }

pub struct Planner { p: HashMap<String, Vec<f32>>, cache: HashMap<String, Vec<f32>>, d: usize }

fn dot(a: &[f32], b: &[f32]) -> f32 {
    let mut s = [0f32; 16];
    for (a, b) in a.chunks_exact(16).zip(b.chunks_exact(16)) { for i in 0..16 { s[i] += a[i] * b[i]; } }
    s.iter().sum()
}
fn best(v: &[f32]) -> usize { (0..v.len()).fold(0, |b, i| if v[i] > v[b] { i } else { b }) }

/// gives the number rows of the tokens of a word
pub type Rows<'a> = &'a mut dyn FnMut(&str) -> Res<Vec<Vec<f32>>>;

impl Planner {
    pub fn new(p: HashMap<String, Vec<f32>>) -> Planner { let d = p["inp.bias"].len(); Planner { p, cache: HashMap::new(), d } }
    fn lin(&self, n: &str, x: &[f32], i: usize) -> Vec<f32> {
        let (w, b) = (&self.p[&format!("{n}.weight")], &self.p[&format!("{n}.bias")]);
        x.chunks_exact(i).flat_map(|r| b.iter().enumerate().map(move |(k, b)| dot(&w[k * i..][..i], r) + b)).collect()
    }
    fn ln(&self, n: &str, x: &[f32]) -> Vec<f32> {
        let (w, b) = (&self.p[&format!("{n}.weight")], &self.p[&format!("{n}.bias")]);
        x.chunks_exact(self.d).flat_map(|r| {
            let m = r.iter().sum::<f32>() / r.len() as f32;
            let s = (r.iter().map(|x| (x - m) * (x - m)).sum::<f32>() / r.len() as f32 + 1e-5).sqrt();
            r.iter().zip(w.iter().zip(b)).map(move |(x, (w, b))| (x - m) / s * w + b)
        }).collect()
    }
    /// (kind of word, start of a step) for every word
    fn tag(&mut self, words: &[String], rows: Rows) -> Res<Vec<(usize, usize)>> {
        let mut e = vec![];
        for w in words {
            if !self.cache.contains_key(w) {
                if self.cache.len() > 5000 { self.cache.clear(); }
                let r = rows(&format!(" {w}"))?;
                let mut v = vec![0f32; crate::net::D];
                for r in &r { for (a, b) in v.iter_mut().zip(r) { *a += b; } }
                let n = r.len().max(1) as f32;
                let z = (v.iter().map(|x| x / n * x / n).sum::<f32>() / v.len() as f32).sqrt() + 1e-6;
                v.iter_mut().for_each(|x| *x /= n * z);
                self.cache.insert(w.clone(), v);
            }
            e.extend_from_slice(&self.cache[w]);
        }
        let (n, d) = (words.len(), self.d);
        let mut x = self.lin("inp", &e, crate::net::D);
        for l in 0.. {
            let Some(rel) = self.p.get(&format!("l.{l}.rel")) else { break };
            let h = rel.len() / 33;
            let c = d / h;
            let qkv = self.lin(&format!("l.{l}.qkv"), &self.ln(&format!("l.{l}.n1"), &x), d);
            let at = |i: usize, p: usize, k: usize| &qkv[i * 3 * d + p * d + k * c..][..c];
            let mut o = vec![0f32; n * d];
            for k in 0..h {
                for i in 0..n {
                    let mut a: Vec<f32> = (0..n).map(|j| at(i, 0, k).iter().zip(at(j, 1, k)).map(|(a, b)| a * b).sum::<f32>() / (c as f32).sqrt() + rel[k * 33 + ((j as i32 - i as i32).clamp(-16, 16) + 16) as usize]).collect();
                    let m = a.iter().copied().fold(f32::MIN, f32::max);
                    a.iter_mut().for_each(|x| *x = (*x - m).exp());
                    let s: f32 = a.iter().sum();
                    for j in 0..n { for (o, v) in o[i * d + k * c..][..c].iter_mut().zip(at(j, 2, k)) { *o += a[j] / s * v; } }
                }
            }
            for (x, y) in x.iter_mut().zip(self.lin(&format!("l.{l}.o"), &o, d)) { *x += y; }
            let m: Vec<f32> = self.lin(&format!("l.{l}.a"), &self.ln(&format!("l.{l}.n2"), &x), d).into_iter().map(|x| x.max(0.)).collect();
            for (x, y) in x.iter_mut().zip(self.lin(&format!("l.{l}.b"), &m, 3 * d)) { *x += y; }
        }
        let x = self.ln("n", &x);
        Ok(self.lin("role", &x, d).chunks(4).zip(self.lin("act", &x, d).chunks(ACT.len() + 1)).map(|(r, a)| (best(r), best(a))).collect())
    }
    pub fn heard(&mut self, text: &str, rows: Rows) -> Res<Vec<Heard>> {
        let word = |c: char| c.is_alphanumeric() || c == '_';
        let text = text.replace('\u{2019}', "'");
        let raw: Vec<&str> = text.split_whitespace().map(|w| w.trim_start_matches(|c| !word(c) && !"$#@&'".contains(c)).trim_end_matches(|c| !word(c) && !"%'+".contains(c))).filter(|w| !w.is_empty()).collect();
        let mut out: Vec<Raw> = vec![];
        for part in raw.chunks(60) { // very long speech in pieces
            let low: Vec<String> = part.iter().map(|w| w.to_lowercase()).collect();
            for (j, (r, a)) in self.tag(&low, rows)?.into_iter().enumerate() {
                let w = low[j].as_str();
                if let Some(s) = out.last().filter(|s| a == 0 && r == 0 && s.w.iter().any(|w| !w.is_empty())).cloned() { // "... twice", "... three times"
                    let n = if w == "twice" { Some(2) } else if w == "times" && j > 0 { number(&[&low[j - 1]]) } else { None };
                    if let Some(n) = n.filter(|n| (2..=10).contains(n)) { for _ in 1..n { out.push(s.clone()); } }
                }
                if a > 0 { out.push(Raw { act: ACT[a - 1], ..Default::default() }); }
                let Some(s) = out.last_mut() else { continue };
                if r == 0 && s.w.iter().all(|w| w.is_empty()) { s.verb.push(w.into()); }
                if r == 1 && s.act == "click" && !s.w[0].is_empty() && s.gap { out.push(Raw { act: "click", ..Default::default() }); } // "turn on this and <missed start> that"
                let s = out.last_mut().unwrap();
                s.gap = r == 0 && (matches!(w, "and" | "then") || s.gap);
                if r > 0 { s.w[r - 1].push(part[j].into()); }
            }
        }
        // talk that only sounds like a request ("that looks good") has no real command word
        let lead = |t: String| {
            let t = ME.replace(&t, "$1 $2").into_owned();
            if t.eq_ignore_ascii_case("go back") { return "back".into(); }
            LEAD.captures(&t).map(|m| m[1].to_string()).unwrap_or(t)
        };
        Ok(out.into_iter().map(|s| { let [t, u, x] = s.w.map(|w| w.join(" ")); Heard { act: s.act, thing: lead(t), to: u, text: x, verb: s.verb.join(" ") } })
            .filter(|s| match s.act { "search" => NEED_SEARCH.is_match(&s.verb), "wait" => NEED_WAIT.is_match(&s.verb), _ => true }).collect())
    }
    /// "open chrome", "go to spotify": nothing to click may be on the screen. None: not such a step
    fn opening(s: &Heard, browsing: bool) -> Option<Step> {
        if s.act != "click" { return None; }
        let verb = GO.captures(&s.verb)?[1].to_string();
        let t = spoken(&s.thing).to_lowercase();
        let mut n = t.as_str();
        for p in ["the ", "my ", "a "] { if let Some(x) = n.strip_prefix(p) { n = x; break; } }
        let n = APPWORD.replace(n, "").into_owned();
        let kind = t.split_whitespace().last().unwrap_or("").to_string();
        if matches!(n.as_str(), "browser" | "web browser" | "internet" | "internet browser") { return Some(Step::App("browser".into())); }
        let url = if URL.is_match(&n) { Some(n.clone()) } else { SITE.iter().find(|x| x.0 == n).map(|x| x.1.to_string()).or_else(|| among(SITES, &n).then(|| n.replace(' ', "") + ".com")) };
        let app = (among(BROWSERS, &n) || among(APPS, &n)) && (among(BROWSERS, &n) || url.is_none() || matches!(kind.as_str(), "app" | "application" | "program") || !browsing && matches!(verb.as_str(), "open" | "launch" | "start" | "start up" | "fire up"));
        if app && !matches!(verb.as_str(), "visit" | "navigate to" | "switch to") { return Some(Step::App(n)); }
        url.map(Step::Site)
    }
    /// browsing: a browser is in front
    pub fn plan(&mut self, text: &str, mut browsing: bool, rows: Rows) -> Res<Vec<Step>> {
        let mut o: Vec<Step> = vec![];
        for p in daily::split(text, browsing) {
            match p {
                daily::Part::Steps(s) => { if matches!(&s[0], Step::Keys(k) if k[0] == "ctrl" && k[k.len() - 1] == "t") { browsing = true; } o.extend(s); }
                daily::Part::Words(t) => browsing = self.words(&t, browsing, &mut o, rows)?,
            }
        }
        Ok(o)
    }
    /// steps for what is not an everyday command. Tells whether a browser is in front afterwards
    fn words(&mut self, text: &str, mut browsing: bool, o: &mut Vec<Step>, rows: Rows) -> Res<bool> {
        let (mut last, mut sought) = (String::new(), String::new());
        for s in self.heard(text, rows)? {
            if matches!(s.act, "click" | "do" | "key" | "close") && s.to.is_empty() && s.text.is_empty() { if let Some(k) = daily::command(&format!("{} {}", s.verb, s.thing), browsing) { o.extend(k); continue; } }
            if let Some(k) = Self::opening(&s, browsing) {
                browsing = match &k { Step::App(a) => a == "browser" || among(BROWSERS, a), _ => true };
                o.push(k);
                continue;
            }
            let (mut t, mut u, x) = (s.thing.clone(), s.to.clone(), s.text.clone());
            // "find the contact page and open it": something on the screen, not words to search for
            if s.act == "click" && matches!(t.to_lowercase().as_str(), "it" | "that") {
                if let [.., Step::Click(f), Step::Type(q), Step::Keys(_)] = &o[..] {
                    if f == FIELD && *q == sought { t = q.clone(); o.truncate(o.len() - 3); } else if f == FIELD { t = "the first result".into(); }
                }
            }
            if matches!(t.to_lowercase().as_str(), "it" | "that" | "this" | "them" | "there") && !last.is_empty() { t = last.clone(); }
            if matches!(u.to_lowercase().as_str(), "it" | "that" | "there") && !last.is_empty() { u = last.clone(); }
            let d = if t.is_empty() { String::new() } else { describe(&t) };
            match s.act {
                "click" | "double" | "right" | "hold" | "hover" | "close" | "do" if t.is_empty() => continue,
                "click" => o.push(Step::Click(d)),
                "double" => o.push(Step::Double(d)),
                "right" => o.push(Step::Right(d)),
                "hold" => o.push(Step::Hold(d)),
                "hover" => o.push(Step::Hover(d)),
                "close" => {
                    let l = t.to_lowercase();
                    let w = l.split_whitespace().last().unwrap_or("");
                    let this = l.split_whitespace().count() < 3;
                    o.push(match w { "window" | "app" | "program" | "browser" if this => Step::Keys(vec!["alt".into(), "f4".into()]), "tab" if this => Step::Keys(vec!["ctrl".into(), "w".into()]), _ => Step::Click(format!("the close button of {d}")) });
                }
                "do" if IT.is_match(&t) => o.push(Step::Click(format!("\"{}\"", t.split_whitespace().next().unwrap()))),
                "do" => { let l = t.to_lowercase(); o.push(Step::Click(if t.split_whitespace().count() < 3 && !l.ends_with(" it") && !l.ends_with(" that") { format!("\"{t}\"") } else { format!("to {t}") })) }
                "drag" => if !t.is_empty() && !u.is_empty() { o.push(Step::Drag(d, goal(&u))); },
                "down" | "up" => {
                    let way = if s.act == "up" { 1 } else { -1 };
                    let f = if u.is_empty() { &t } else { &u };
                    let l = f.to_lowercase();
                    o.push(if l.is_empty() { Step::Scroll(5 * way) } else if matches!(l.as_str(), "the top" | "the bottom" | "top" | "bottom") { Step::Scroll(100 * way) } else {
                        let f = DET.captures(f).filter(|m| matches!(m[1].to_lowercase().as_str(), "the" | "a")).map(|m| m[2].to_string()).unwrap_or(f.clone());
                        Step::ScrollTo(way, format!("\"{}\"", SECTION.replace(&f, "").trim()))
                    });
                }
                "type" => {
                    if !u.is_empty() && !x.is_empty() { o.push(Step::Click(describe(&u))); }
                    if !x.is_empty() { o.push(Step::Type(spoken(&x))); }
                }
                "search" => if !x.is_empty() {
                    let q = spoken(&x);
                    let site = if u.is_empty() && s.verb.to_lowercase().ends_with("google") { "google".into() } else if let (Some(Step::Site(h)), true) = (o.last(), u.is_empty()) { h.clone() } else { u.clone() };
                    if let Some(page) = daily::results(&site, &q) { // straight to the results
                        if matches!(o.last(), Some(Step::Site(_))) { o.pop(); }
                        browsing = true;
                        o.push(Step::Site(page));
                        continue;
                    }
                    let fresh = match o.last() { Some(Step::App(a)) => a == "browser" || among(BROWSERS, a), Some(Step::Keys(k)) => k[0] == "ctrl" && matches!(k[k.len() - 1].as_str(), "t" | "n" | "l"), _ => false };
                    if fresh { o.push(Step::Keys(vec!["ctrl".into(), "l".into()])); o.push(Step::Type(q)); o.push(Step::Keys(vec!["enter".into()])); continue; }
                    let there = matches!(o.last(), Some(Step::Click(c)) if c.to_lowercase().contains("search"));
                    if !there { o.push(Step::Click(if u.to_lowercase().contains("search") { describe(&u) } else { FIELD.into() })); }
                    sought = if SEEK.is_match(&s.verb) { spoken(&x) } else { String::new() };
                    o.push(Step::Type(spoken(&x)));
                    o.push(Step::Keys(vec!["enter".into()]));
                },
                "key" => { let k = keys(&if x.is_empty() { &t } else { &x }.to_lowercase()); if daily::real(&k) { o.push(Step::Keys(k)); } else if !d.is_empty() { o.push(Step::Click(d)); } }
                "wait" => {
                    let x = x.to_lowercase();
                    let w: Vec<&str> = x.split_whitespace().filter(|w| !w.starts_with("sec")).collect();
                    o.push(Step::Wait(number(&w).unwrap_or(1).clamp(1, 60) as f32));
                }
                _ => {}
            }
            if !matches!(s.act, "type" | "key" | "search" | "wait" | "close" | "do") && !(t.is_empty() && u.is_empty()) { last = if t.is_empty() { u } else { t }; }
        }
        Ok(browsing)
    }
}

/// the planner with the word table it needs. Runs without a graphics card
pub struct Brain { tok: Tok, words: Words, p: Planner }
impl Brain {
    pub fn new(f: &File) -> Res<Brain> {
        let (mut t, sp) = f.tokens()?;
        t.truncate(32768); // the tagger learned with rarer words in pieces
        let p = f.speech()?;
        if p.is_empty() { return Err("this model file has no speech part".into()); }
        Ok(Brain { tok: Tok::new(t, sp), words: f.words()?, p: Planner::new(p) })
    }
    pub fn plan(&mut self, text: &str, browsing: bool) -> Res<Vec<Step>> {
        let (tok, words) = (&mut self.tok, &mut self.words);
        self.p.plan(text, browsing, &mut |w| tok.encode(w).into_iter().map(|i| Ok(words.row(i)?.iter().map(|&x| unbf(x)).collect())).collect())
    }
    pub fn heard(&mut self, text: &str) -> Res<Vec<Heard>> {
        let (tok, words) = (&mut self.tok, &mut self.words);
        self.p.heard(text, &mut |w| tok.encode(w).into_iter().map(|i| Ok(words.row(i)?.iter().map(|&x| unbf(x)).collect())).collect())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn reads_back() {
        let t = |s: &str| s.to_string();
        for s in [Step::Click(t("a")), Step::Double(t("a")), Step::Right(t("a")), Step::Hold(t("a")), Step::Hover(t("a")), Step::Drag(t("a"), Goal::Thing(t("b"))), Step::Drag(t("a"), Goal::Part(0.5)), Step::Drag(t("a"), Goal::By(-0.25)), Step::Scroll(-5), Step::ScrollTo(1, t("a")), Step::ScrollTo(-1, t("a")), Step::Type(t(" a\n")), Step::Keys(vec![t("ctrl"), t("s")]), Step::Wait(1.5), Step::App(t("word")), Step::Site(t("a.com")), Step::Start(Program { name: t("Helium"), id: t("Helium.64"), exe: t("c:/h.exe"), look: t("helium") })] { assert_eq!(Step::read(&s.json()), Some(s.clone())); }
        for v in [json!({}), json!({"do": "click"}), json!({"do": "click", "what": " "}), json!({"do": "fly"}), json!({"do": "keys", "keys": []}), json!("click")] { assert_eq!(Step::read(&v), None, "{v}"); }
    }
    #[test]
    fn words() {
        assert_eq!(number(&["one", "hundred", "twenty"]), Some(120));
        assert_eq!(number(&["two", "thousand", "and", "five"]), Some(2005));
        assert_eq!(number(&["fish"]), None);
        assert_eq!(spoken("john dot smith at gmail dot com"), "john.smith@gmail.com");
        assert_eq!(spoken("five five one two"), "5512");
        assert_eq!(spoken("budget final dot xlsx"), "budget final.xlsx");
        assert_eq!(describe("the save button"), "the \"save\" button");
        assert_eq!(describe("settings"), "\"settings\"");
        assert_eq!(describe("the blue sign in button in the top right corner"), "the blue \"sign in\" button in the top right corner");
        assert_eq!(describe("the search box"), "the search box");
        assert_eq!(describe("the first result"), "the first result");
        assert_eq!(describe("my account"), "my account");
        assert_eq!(keys("control shift t"), ["ctrl", "shift", "t"]);
        assert_eq!(keys("the escape key"), ["esc"]);
        assert_eq!(keys("f five"), ["f5"]);
        assert_eq!(keys("page down"), ["page_down"]);
        assert_eq!(goal("fifty percent"), Goal::Part(0.5));
        assert_eq!(goal("all the way to the right"), Goal::Part(1.));
        assert_eq!(goal("a bit to the left"), Goal::By(-0.15));
        assert_eq!(goal("the trash"), Goal::Thing("the trash".into()));
    }
}
