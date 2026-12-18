//! Carries out spoken requests on the desktop: look, find, act, wait until the screen is still, next step.
use crate::cuda::Res;
use crate::desk::{self, nap, Clock, Screen};
use crate::find::{Finder, Place};
use crate::net::Pic;
use crate::known::{self, Tag};
use crate::speech::{Brain, Goal, Step, FIELD};
use serde_json::{json, Value};
use std::sync::atomic::{AtomicBool, Ordering::Relaxed};
use std::sync::Arc;

/// below this nothing is clicked
pub const SURE: f32 = 0.25;
/// what is this clear can be clicked while the rest of the screen is still moving
const CLEAR: f32 = 0.8;
pub const STOP: &str = "stopped";
pub const MOVED: &str = "stopped, because the mouse was moved by hand";

/// "614,340": a position in pixels, as `at` gives them, in place of a name. For what cannot be seen, such as the edge between two columns
fn spot(s: &str) -> Option<(i32, i32)> {
    let (x, y) = s.trim().trim_start_matches(['(', '[']).trim_end_matches([')', ']']).split_once(',')?;
    Some((x.trim().parse().ok()?, y.trim().parse().ok()?))
}
/// keys that people hold down or press many times. No waiting for the screen between these
fn often(s: &Step) -> bool { matches!(s, Step::Keys(k) if k.last().is_some_and(|k| ["left", "right", "up", "down", "tab", "backspace", "delete", "=", "-", "+"].contains(&k.as_str()))) }

/// Steps that look for their own thing on the screen, so that they can begin while the rest is still loading
fn looks(s: &Step) -> bool { matches!(s, Step::Click(t) | Step::Double(t) | Step::Right(t) | Step::Hold(t) | Step::Hover(t) | Step::Drag(t, _) if spot(t).is_none()) }

/// Something that opens when it is clicked and does nothing else, so that a second click does no harm
fn opens(t: &str) -> bool { t.to_lowercase().split(|c: char| !c.is_alphabetic()).any(|w| ["dropdown", "drop", "menu", "combobox", "combo", "selector", "picker"].contains(&w)) }

/// After this a window or page may come that was not there yet
fn brings(s: &Step) -> bool { match s { Step::Type(t) => t.ends_with('\n'), Step::Keys(k) => k.iter().any(|k| k == "enter" || k == "win"), _ => false } }

/// Keys that open something to type in
fn asks(k: &[String]) -> bool { matches!(k.iter().map(String::as_str).collect::<Vec<_>>()[..], ["win"] | ["win", "r" | "s" | "q"]) }

/// Something that came while it was waited for. It may still be sliding in, and a click on it is lost then
#[derive(Default)]
struct Held { first: Option<f32>, at: Option<([f32; 2], f32)> }
impl Held {
    /// whether it has been at the same place for a moment. What never stops moving is taken as it is
    fn still(&mut self, xy: [f32; 2], t: f32) -> bool {
        let first = *self.first.get_or_insert(t);
        match self.at {
            Some((q, s)) if (q[0] - xy[0]).abs() + (q[1] - xy[1]).abs() < 0.003 => t - s >= 0.2,
            _ => { self.at = Some((xy, t)); t - first > 0.8 }
        }
    }
}

/// Seconds: until something changes, then without any change, and all together
#[derive(Clone, Copy)]
struct Waits { first: f32, still: f32, most: f32 }
const fn waits(first: f32, still: f32, most: f32) -> Waits { Waits { first, still, most } }

/// Keys that do their work at once, also if nothing is seen of it
fn instant(k: &[String]) -> bool { matches!(k.iter().map(String::as_str).collect::<Vec<_>>()[..], ["ctrl", "a" | "c" | "l" | "t" | "v" | "x" | "z" | "end" | "home"] | ["home" | "end"]) }

/// Tells when the screen has come to rest. What keeps changing at one place, such as a video or a moving wallpaper, does not count after a second
struct Rest { last: Vec<u8>, prev: Vec<u8>, moved: bool, since: f32, busy: Vec<(f32, f32, u16)>,
    /// cells per row, and the only part that counts: the window this is about, left, top, right, bottom in cells
    wide: usize, part: Option<[i32; 4]> }
impl Rest {
    fn new(now: Vec<u8>) -> Rest { Rest { wide: 1, part: None, busy: vec![(0., -1., 0); now.len()], prev: now.clone(), last: now, moved: false, since: 0. } }
    /// the screen at this moment, in seconds since the beginning
    fn saw(&mut self, new: Vec<u8>, t: f32) {
        let (mut n, mut all) = (0, 0);
        for (i, v) in new.iter().enumerate() {
            if self.part.is_some_and(|p| { let (x, y) = ((i % self.wide) as i32, (i / self.wide) as i32); x < p[0] || y < p[1] || x >= p[2] || y >= p[3] }) { continue; }
            all += 1;
            let b = &mut self.busy[i]; // begin, latest change, number of changes
            if v.abs_diff(self.prev[i]) > 4 { if t - b.1 > 0.3 { *b = (t, t, 0); } b.1 = t; b.2 += 1; }
            let playing = b.2 >= 8 && b.1 - b.0 > 1. && t - b.1 < 0.3;
            n += (v.abs_diff(self.last[i]) > 10 && !playing) as usize;
        }
        if n * 1000 > all { (self.moved, self.since) = (true, t); self.last.clone_from(&new); }
        self.prev = new;
    }
    /// up to `first` seconds until something changes, then until nothing has changed for a moment
    fn over(&self, t: f32, w: Waits) -> bool { t - self.since > if self.moved { w.still } else { w.first } || t > w.most }
}
/// A program or page that was just opened and may still be drawing itself
struct Coming { rest: Rest, t: Clock, waits: Waits, before: Option<Vec<u8>>, seen: Option<([f32; 2], f32)> }
impl Coming {
    /// Whether this thing can be used already: it is clear, and it has been at the same place for a moment. A page also has to look different from what was there before it
    fn ready(&mut self, p: &Place, now: &[u8]) -> bool {
        let t = self.t.s();
        let new = self.before.as_ref().is_none_or(|b| now.iter().zip(b).filter(|(a, b)| a.abs_diff(**b) > 10).count() * 5 > now.len());
        if !new || !p.there(CLEAR) { self.seen = None; return false; }
        match self.seen {
            Some((q, s)) if (q[0] - p.xy[0]).abs() + (q[1] - p.xy[1]).abs() < 0.006 => t - s >= if self.before.is_some() { 0.25 } else { 0.12 },
            _ => { self.seen = Some((p.xy, t)); false }
        }
    }
}

pub struct Hand {
    /// names that programs give their controls, if this system has such a list
    #[cfg(windows)]
    names: Option<crate::names::Names>,
    pub finder: Finder,
    pub brain: Brain,
    eye: Screen,
    /// the picture in `eye` is the one the network has read
    read: bool,
    /// where the mouse was put last
    mouse: Option<(i32, i32)>,
    /// while waiting for a request: read each new screen with everything a hard question needs, so that the answer takes only questions (see `Finder::prepare`)
    pub ahead: bool,
    /// set from outside to end the request that is running
    pub stop: Arc<AtomicBool>,
    /// only say what would be done
    pub dry: bool,
    /// seconds to wait for the things of later steps, because a page may still be loading
    pub patience: f32,
    /// the same for the first step, whose thing should be there already
    pub first: f32,
    /// seconds without any change on the screen after which waiting is given up before `patience` is over
    pub quiet: f32,
    /// the part of the screen that the last step changed, in pixels of the picture: a menu or list that opened
    opened: Option<[i32; 4]>,
    /// the next step looks for its own thing, so this one does not have to wait for the whole screen
    hurry: bool,
    /// the next step goes to the window in front, whatever the screen looks like
    keys: bool,
    /// the next step types
    types: bool,
    coming: Option<Coming>,
    /// the step before the first one, if these steps go on where the last request ended
    pub after: Option<Step>,
    /// more steps follow in the next request, so do not wait for the screen after the last one
    pub more: bool,
    /// this is the last step, and nothing has to wait for it
    end: bool,
    /// the program that was opened last was not open before
    fresh: bool,
    /// the step before this one may have opened something
    brought: bool,
    /// the menu or list that the last step clicked, and where
    clicked: Option<(String, [f32; 2])>,
    /// things with names that somebody gave them
    pub known: Vec<Tag>,
}
/// the part of the picture that differs: left, top, right, bottom in pixels. `wide`: cells of 8 pixels per row
fn part(new: &[u8], last: &[u8], wide: usize) -> Option<[i32; 4]> {
    let mut b: Option<[i32; 4]> = None;
    for (i, _) in new.iter().zip(last).enumerate().filter(|(_, (a, b))| a.abs_diff(**b) > 10) {
        let (x, y) = ((i % wide) as i32 * 8, (i / wide) as i32 * 8);
        b = Some(b.map_or([x, y, x + 8, y + 8], |b| [b[0].min(x), b[1].min(y), b[2].max(x + 8), b[3].max(y + 8)]));
    }
    b
}
/// turns of the wheel that move a list of this height on without skipping a row, when one turn moves it by `per` pixels
fn turns(high: i32, per: f32) -> i32 { ((high as f32 * 0.7 / per) as i32).clamp(1, 15) }
/// How many pixels the content of this part has moved up (`way` -1) or down between two pictures (BGRA, `w` wide)
fn shift(new: &[u8], last: &[u8], w: usize, b: [i32; 4], way: i32) -> Option<i32> {
    let (x, y, high) = (b[0].max(0) as usize, b[1].max(0) as usize, (b[3] - b[1]) as usize);
    let cols: Vec<usize> = (x..(b[2] as usize).min(w)).step_by(3).collect();
    let (from, to) = if way < 0 { (last, new) } else { (new, last) }; // a row of `from` is `s` higher in `to`
    let get = |p: &[u8], c: usize, r: usize| p.get((r * w + c) * 4 + 1).map_or(0, |v| *v as i32);
    let off = |s: usize| {
        let (mut d, mut n) = (0i64, 0i64);
        for r in (y + s..y + high).step_by(5) { for &c in &cols { d += (get(from, c, r) - get(to, c, r - s)).abs() as i64; n += 1; } }
        if n == 0 { f32::MAX } else { d as f32 / n as f32 }
    };
    let still = off(0);
    let (s, d) = (4..high * 9 / 10).map(|s| (s, off(s))).min_by(|a, b| a.1.total_cmp(&b.1))?;
    (d < still * 0.4).then_some(s as i32)
}
/// whether the screen really changed; a blinking text cursor is less than this
fn stirred(new: &[u8], last: &[u8]) -> bool { new.iter().zip(last).filter(|(a, b)| a.abs_diff(**b) > 10).count() * 1000 > new.len() }
/// Where the bar of a slider begins and ends, from a point on it (its handle), along x: the longest thin line in another colour than its surroundings. `at` gives the colour of a pixel
fn bar(at: &dyn Fn(i32, i32) -> Option<[u8; 3]>, x: i32, y: i32) -> Option<(i32, i32)> {
    let far = |a: [u8; 3], b: [u8; 3]| a.iter().zip(&b).map(|(a, b)| a.abs_diff(*b)).max().unwrap();
    // the surroundings: the colour that is there most
    let mut seen = std::collections::HashMap::<[u8; 3], u32>::new();
    for j in (-32..=32).step_by(4) { for i in (-240..=240).step_by(6) { if let Some(c) = at(x + i, y + j) { *seen.entry(c).or_default() += 1; } } }
    let ground = seen.into_iter().max_by_key(|s| (s.1, s.0))?.0;
    let line = |x: i32, y: i32| at(x, y).is_some_and(|c| far(c, ground) > 6);
    let mut best: Option<(i32, i32)> = None;
    for y in (-8..=8).map(|j| y + j) {
        let end = |way: i32| { // gaps of a few pixels: marks on the bar, the edge of the handle
            let (mut last, mut k) = (x, 0);
            while (x + way * k - last).abs() <= 7 { if line(x + way * k, y) { last = x + way * k; } k += 1; }
            last
        };
        let (a, b) = (end(-1), end(1));
        if b - a < 60 || best.is_some_and(|o| o.1 - o.0 >= b - a) { continue; }
        // thin: above and below it is mostly the surroundings again, otherwise this is a box
        let thin = (1..10).map(|k| a + (b - a) * k / 10).filter(|x| !line(*x, y - 18) && !line(*x, y + 18)).count();
        if thin >= 6 { best = Some((a, b)); }
    }
    best
}
impl Hand {
    pub fn new(finder: Finder, brain: Brain, screen: Option<usize>, dry: bool) -> Res<Hand> {
        let mut finder = finder;
        finder.net.skip = Some(2);
        Ok(Hand {
            #[cfg(windows)]
            names: if std::env::var("OCELLUS_NAMES").is_ok_and(|v| v == "0") { None } else { crate::names::Names::new().ok() },
            finder, brain, eye: Screen::open(screen)?, read: false, mouse: None, ahead: false, stop: Default::default(), dry, patience: 8., first: 1.5, quiet: 8., opened: None, hurry: false, keys: false, types: false, coming: None, after: None, more: false, end: false, fresh: false, brought: false, clicked: None, known: vec![] })
    }
    pub fn info(&self) -> String { format!("{}x{} screen through {}", self.eye.w, self.eye.h, self.eye.how()) }

    /// Takes in the screen if it changed. Called while somebody is still speaking, the answer to the request then needs only one short look
    pub fn look(&mut self) -> Res<bool> {
        let new = self.eye.grab()?;
        if new { self.read = false; }
        if !self.read {
            #[cfg(windows)]
            if let Some(n) = &mut self.names { n.fresh(); }
            let p = Pic { w: self.eye.w, h: self.eye.h, ch: 4, data: &self.eye.px };
            if self.ahead { self.finder.prepare(&p)?; } else { self.finder.read(&p)?; }
            self.read = true;
        }
        Ok(new)
    }
    /// the screen as it is now, without reading it: BGRA, width, height
    pub fn picture(&mut self) -> Res<(&[u8], usize, usize)> {
        if self.eye.grab()? { self.read = false; }
        Ok((&self.eye.px, self.eye.w, self.eye.h))
    }
    pub fn locate(&mut self, what: &str) -> Res<Place> {
        if let Some((x, y)) = spot(what) {
            let p = [(x - self.eye.x) as f32 + 0.5, (y - self.eye.y) as f32 + 0.5];
            let p = [p[0] / self.eye.w as f32, p[1] / self.eye.h as f32];
            let on = p.iter().all(|v| (0. ..1.).contains(v));
            return Ok(Place { xy: p, area: [p[0], p[1], p[0], p[1]], sure: on as u8 as f32, none: !on as u8 as f32 });
        }
        if let Some(p) = self.tagged(what) { return Ok(p); }
        let p = self.finder.locate(&Pic { w: self.eye.w, h: self.eye.h, ch: 4, data: &self.eye.px }, what)?;
        #[cfg(windows)]
        if let Some(l) = self.names.as_ref().and_then(|n| n.get(std::time::Duration::from_millis(60))) {
            let e = [self.eye.x as f32, self.eye.y as f32, self.eye.w as f32, self.eye.h as f32];
            return Ok(crate::called::settle(what, p, &l, |x, y| [(x as f32 - e[0]) / e[2], (y as f32 - e[1]) / e[3]]));
        }
        Ok(p)
    }
    /// the place of a thing that was given this name, if it is on the screen now
    fn tagged(&self, what: &str) -> Option<Place> {
        let t = self.known.iter().find(|t| t.means(what))?;
        let (w, h) = (self.eye.w as f32, self.eye.h as f32);
        let place = |b: [i32; 4]| { // left, top, right, bottom in pixels of the picture
            let a = [b[0] as f32 / w, b[1] as f32 / h, b[2] as f32 / w, b[3] as f32 / h];
            let xy = [(a[0] + a[2]) / 2., (a[1] + a[3]) / 2.];
            xy.iter().all(|v| (0. ..1.).contains(v)).then_some(Place { xy, area: a, sure: 1., none: 0. })
        };
        #[cfg(windows)]
        if let Some(b) = self.names.as_ref().and_then(|n| n.get(std::time::Duration::from_millis(700))).and_then(|l| t.named(&l).map(|t| t.b)) {
            if let Some(p) = place([b[0] - self.eye.x, b[1] - self.eye.y, b[2] - self.eye.x, b[3] - self.eye.y]) { return Some(p); }
        }
        let high = if t.w == 0 { 0 } else { t.pic.len() / 3 / t.w } as i32;
        let [x, y] = known::spot(&self.eye.px, self.eye.w, &t.pic, t.w, [t.at[0] - self.eye.x - t.w as i32 / 2, t.at[1] - self.eye.y - high / 2])?.map(|v| v as i32);
        place([x, y, x + t.w as i32, y + high])
    }
    /// The thing at this place of the desktop, to know it again under this name
    pub fn tag(&mut self, say: &str, x: i32, y: i32) -> Res<Tag> {
        self.look()?;
        let (w, h) = (self.eye.w as i32, self.eye.h as i32);
        if !(self.eye.x..self.eye.x + w).contains(&x) || !(self.eye.y..self.eye.y + h).contains(&y) { return Err("that is on another screen".into()); }
        let mut t = Tag { say: say.into(), at: [x, y], ..Default::default() };
        let mut b = [x - 20, y - 20, x + 20, y + 20];
        #[cfg(windows)]
        if let Some(l) = self.names.as_ref().and_then(|n| n.get(std::time::Duration::from_millis(1500))) {
            let on = |t: &&crate::called::Thing| t.b[0] <= x && x < t.b[2] && t.b[1] <= y && y < t.b[3];
            if let Some(c) = l.iter().filter(on).min_by_key(|t| (t.b[2] - t.b[0]) as i64 * (t.b[3] - t.b[1]) as i64) {
                (t.name, t.kind, t.at) = (c.name.clone(), c.kind.into(), [(c.b[0] + c.b[2]) / 2, (c.b[1] + c.b[3]) / 2]);
                if c.b[2] - c.b[0] <= 96 && c.b[3] - c.b[1] <= 96 { b = c.b; }
            }
        }
        let (l, t_, r, u) = ((b[0] - self.eye.x).max(0), (b[1] - self.eye.y).max(0), (b[2] - self.eye.x).min(w), (b[3] - self.eye.y).min(h));
        if r - l >= 8 && u - t_ >= 8 { t.w = (r - l) as usize; t.pic = known::cut(&self.eye.px, self.eye.w, [l as usize, t_ as usize, t.w, (u - t_) as usize]); }
        if t.name.is_empty() && known::spot(&self.eye.px, self.eye.w, &t.pic, t.w, [l, t_]).is_none() { return Err("there is nothing there that I could know again".into()); }
        Ok(t)
    }
    /// what its program calls the control at this place, when that has nothing to do with what was asked
    pub fn called(&self, ask: &str, p: &Place) -> Option<String> {
        #[cfg(windows)]
        if spot(ask).is_none() && !self.known.iter().any(|t| t.means(ask)) {
            let (x, y) = self.at(p.xy);
            let l = self.names.as_ref()?.get(std::time::Duration::ZERO)?;
            let t = l.iter().filter(|t| t.b[0] <= x && x < t.b[2] && t.b[1] <= y && y < t.b[3]).min_by_key(|t| (t.b[2] - t.b[0]) as i64 * (t.b[3] - t.b[1]) as i64)?;
            return (crate::called::fits(ask, &t.name) == 0.).then(|| t.name.chars().take(60).collect());
        }
        let _ = (ask, p);
        None
    }
    fn check(&self) -> Res<()> {
        if self.stop.load(Relaxed) || desk::escape() { return Err(STOP.into()); }
        if let Some(m) = self.mouse { let c = desk::cursor(); if (c.0 - m.0).abs() + (c.1 - m.1).abs() > 60 { return Err(MOVED.into()); } }
        Ok(())
    }
    /// waits for things that are not there yet
    fn find(&mut self, what: &str, patience: f32) -> Res<Place> {
        if let Some(mut c) = self.coming.take() {
            loop {
                self.check()?;
                self.look()?;
                let now = self.eye.rough();
                let p = self.locate(what)?;
                if c.ready(&p, &now) { return Ok(p); }
                c.rest.saw(now, c.t.s());
                if c.rest.over(c.t.s(), c.waits) { break; }
                nap(15);
            }
        }
        let (t, mut still, mut last, mut quiet) = (Clock::new(), Clock::new(), self.eye.rough(), self.quiet);
        let (mut late, mut held) = (std::mem::take(&mut self.brought), Held::default());
        loop {
            self.check()?;
            self.look()?;
            let p = self.locate(what)?;
            if p.there(SURE) {
                if !late || spot(what).is_some() || held.still(p.xy, t.s()) { return Ok(p); }
                nap(15);
                continue;
            }
            held = Held::default();
            loop { // nothing there: look again as soon as the screen changes
                // it may be further down in the list that has just opened
                if still.s() > 0.6 { if let Some(b) = self.opened.take() { if let Some(p) = self.below(what, b)? { return Ok(p); } quiet = quiet.min(0.6); still = Clock::new(); last = self.eye.rough(); break; } }
                // the click on the menu that has this came too early: it did not open
                if still.s() > 0.6 { if let Some((m, at)) = self.clicked.take() {
                    self.look()?;
                    let p = self.locate(&m)?;
                    if !self.dry && p.there(CLEAR) && (p.xy[0] - at[0]).abs() + (p.xy[1] - at[1]).abs() < 0.003 { self.go(p.xy)?; desk::click(false, 1)?; self.settle(0.5, 0.15)?; still = Clock::new(); last = self.eye.rough(); break; }
                } }
                if t.s() > patience || still.s() > quiet { return Err(format!("cannot see {what}")); }
                self.check()?;
                nap(40);
                if self.eye.grab()? {
                    (self.read, late) = (false, true);
                    let new = self.eye.rough();
                    if stirred(&new, &last) { still = Clock::new(); last = new; }
                    break;
                }
            }
        }
    }
    /// looks for this further down in a list, and puts the list back if it is not there
    fn below(&mut self, what: &str, b: [i32; 4]) -> Res<Option<Place>> {
        let (w, h) = (b[2] - b[0], b[3] - b[1]);
        if self.dry || spot(what).is_some() || w < 60 || h < 60 || w as i64 * h as i64 * 10 > (self.eye.w * self.eye.h) as i64 * 6 { return Ok(None); }
        self.go([(b[0] + w / 2) as f32 / self.eye.w as f32, (b[1] + h / 2) as f32 / self.eye.h as f32])?;
        self.settle(0.1, 0.1)?;
        let (p, n) = self.roll(what, -1, h, SURE.max(0.5))?;
        if p.is_none() && n > 0 { desk::wheel(n)?; self.settle(0.3, 0.1)?; }
        Ok(p)
    }
    /// turns the wheel until this is on the screen or nothing moves any more: the thing, and how many turns that took
    fn roll(&mut self, what: &str, way: i32, high: i32, sure: f32) -> Res<(Option<Place>, i32)> {
        // a turn is 100 to 120 pixels with most programs, sometimes less
        let (mut per, mut gone) = (110f32, 0f32);
        let mut n = turns(high, per);
        for _ in 0..150 {
            self.check()?;
            self.look()?;
            let p = self.locate(what)?;
            let back = (gone / per).round() as i32;
            if p.there(sure) { return Ok((Some(p), back)); }
            let (before, old) = (self.eye.rough(), self.eye.px.clone());
            desk::wheel(n * way)?;
            self.settle(0.35, 0.1)?;
            if !stirred(&self.eye.rough(), &before) { self.settle(0.5, 0.1)?; } // more may be loading
            let Some(b) = part(&self.eye.rough(), &before, self.eye.w / 8) else { break };
            match shift(&self.eye.px, &old, self.eye.w, b, way) {
                Some(s) => { if s as f32 >= per * n as f32 * 0.9 || gone == 0. { per = (s as f32 / n as f32).max(10.); } gone += s as f32; }
                None => gone += per * n as f32,
            }
            n = turns(b[3] - b[1], per);
        }
        Ok((None, (gone / per).round() as i32))
    }
    /// Waits for what an action does: up to `first` seconds until something changes, then until the screen has been still for a moment
    fn settle(&mut self, first: f32, still: f32) -> Res<()> { self.calm(waits(first, still, first + 3.), None) }
    /// the same after a step, unless nobody looks at what comes of it
    fn after(&mut self, first: f32, still: f32) -> Res<()> { if self.end { Ok(()) } else { self.settle(first, still) } }
    fn rest(&self, part: Option<[i32; 4]>) -> Rest {
        let (w, h) = (self.eye.w as i32 / 8, self.eye.h as i32 / 8);
        let cells = part.map(|p| [((p[0] - self.eye.x) / 8).max(0), ((p[1] - self.eye.y) / 8).max(0), ((p[2] - self.eye.x) / 8).min(w), ((p[3] - self.eye.y) / 8).min(h)]);
        // a window on another screen, or one that is still tiny: then everything counts
        Rest { wide: w as usize, part: cells.filter(|p| p[2] - p[0] > 12 && p[3] - p[1] > 8), ..Rest::new(self.eye.rough()) }
    }
    fn calm(&mut self, w: Waits, part: Option<[i32; 4]>) -> Res<()> {
        let (t, mut r) = (Clock::new(), self.rest(part));
        loop {
            self.check()?;
            nap(15);
            if self.eye.grab()? { self.read = false; r.saw(self.eye.rough(), t.s()); }
            if r.over(t.s(), w) { return Ok(()); }
        }
    }
    /// The same after something was opened. If the next step looks for its own thing, that goes on waiting, and begins as soon as it is there. `before`: the screen before a page was opened, `part`: the window
    fn arrive(&mut self, w: Waits, before: Option<Vec<u8>>, part: Option<[i32; 4]>) -> Res<()> {
        if !self.hurry { return self.calm(w, part); }
        self.coming = Some(Coming { rest: self.rest(part), t: Clock::new(), waits: w, before, seen: None });
        Ok(())
    }
    /// The same for steps that came later: most of the waiting is over by then. They go to the window in front, whatever the screen looks like
    fn came(&mut self, mut c: Coming) -> Res<()> {
        let w = waits(c.waits.first / 4., c.waits.still / 4., c.waits.most / 3.);
        loop {
            self.check()?;
            if self.eye.grab()? { self.read = false; c.rest.saw(self.eye.rough(), c.t.s()); }
            if c.rest.over(c.t.s(), w) { return Ok(()); }
            nap(15);
        }
    }
    /// where this is on the desktop, in pixels
    pub fn at(&self, p: [f32; 2]) -> (i32, i32) { (self.eye.x + (p[0] * self.eye.w as f32) as i32, self.eye.y + (p[1] * self.eye.h as f32) as i32) }
    fn go(&mut self, p: [f32; 2]) -> Res<()> {
        let (x, y) = self.at(p);
        if self.dry { return Ok(()); }
        desk::go(x, y)?;
        self.mouse = Some((x, y));
        nap(12);
        Ok(())
    }
    fn step(&mut self, s: &Step, patience: f32, again: bool) -> Res<Value> {
        self.check()?;
        let mut o = json!({});
        let note = |p: &Place, me: &Hand| { let (x, y) = me.at(p.xy); json!({"x": x, "y": y, "sure": (p.sure * 100.).round() / 100.}) };
        let wet = !self.dry;
        match s {
            Step::Click(t) if t == FIELD => match self.find(t, patience.min(3.)) {
                Ok(p) => { o = note(&p, self); self.go(p.xy)?; if wet { desk::click(false, 1)?; self.after(0.4, 0.1)?; } }
                Err(e) if e == STOP || e == MOVED || !wet => return Err(e),
                // no field in sight: many pages show one after a click on the magnifying glass
                Err(e) => match self.find("the search icon", 0.3) {
                    Ok(p) => {
                        o = note(&p, self);
                        self.go(p.xy)?;
                        desk::click(false, 1)?;
                        self.settle(0.8, 0.2)?;
                        // mostly it can be typed in at once
                        if let Ok(p) = self.find(FIELD, 0.8) { self.go(p.xy)?; desk::click(false, 1)?; self.settle(0.3, 0.1)?; }
                    }
                    Err(_) if desk::browsing() => { desk::strike(&["ctrl".into(), "l".into()])?; nap(80); o["instead"] = json!("address bar"); }
                    Err(_) => return Err(e),
                },
            },
            Step::Click(t) | Step::Double(t) | Step::Right(t) | Step::Hold(t) | Step::Hover(t) => {
                let p = self.find(t, patience)?;
                self.clicked = (matches!(s, Step::Click(_)) && opens(t)).then(|| (t.clone(), p.xy));
                o = note(&p, self);
                if let Some(n) = self.called(t, &p) { o["called"] = json!(n); }
                self.go(p.xy)?;
                if wet {
                    match s { Step::Click(_) => desk::click(false, 1)?, Step::Double(_) => desk::click(false, 2)?, Step::Right(_) => desk::click(true, 1)?, Step::Hold(_) => { desk::press(false, true)?; nap(1000); desk::press(false, false)?; } _ => {} }
                    self.after(0.5, 0.15)?;
                }
            }
            Step::Drag(t, g) => {
                let p = self.find(t, patience)?;
                o = note(&p, self);
                let mut a = p.area;
                if !matches!(g, Goal::Thing(_)) { // the bar itself, as exactly as the picture shows it
                    let (w, h) = (self.eye.w as i32, self.eye.h as i32);
                    let px = &self.eye.px;
                    let dot = |x: i32, y: i32| (x >= 0 && y >= 0 && x < w && y < h).then(|| { let q = &px[((y * w + x) * 4) as usize..][..3]; [q[0], q[1], q[2]] });
                    let (x, y) = ((p.xy[0] * w as f32) as i32, (p.xy[1] * h as f32) as i32);
                    let (across, down) = (bar(&dot, x, y), bar(&|x, y| dot(y, x), y, x));
                    let long = |b: Option<(i32, i32)>| b.map_or(0, |b| b.1 - b.0);
                    let half = |n: i32| 0.5 / n as f32;
                    if long(across) >= long(down) { if let Some((l, r)) = across { a = [l as f32 / w as f32 + half(w), a[1], r as f32 / w as f32 + half(w), (a[1] + half(h)).max(a[3].min(a[1] + 1. / h as f32))]; } }
                    else if let Some((t, b)) = down { a = [a[0], t as f32 / h as f32 + half(h), (a[0] + half(w)).max(a[2].min(a[0] + 1. / w as f32)), b as f32 / h as f32 + half(h)]; }
                }
                let to = match g {
                    Goal::Thing(g) => {
                        let mut q = self.find(g, patience)?;
                        // "the done column" is found by its heading; things are dropped under that
                        let (h, line) = (q.area[3] - q.area[1], 32. / self.eye.h as f32);
                        if h < 5. * line && ["column", "list", "section", "area", "panel", "board", "lane"].iter().any(|k| g.ends_with(k)) { q.xy[1] = (q.area[3] + line).min(0.99); }
                        o["to"] = note(&q, self);
                        q.xy
                    }
                    Goal::Part(k) | Goal::By(k) => { // along the length of the slider
                        let side = ((a[3] - a[1]) * self.eye.h as f32 > (a[2] - a[0]) * self.eye.w as f32 * 1.5) as usize;
                        if (a[side + 2] - a[side]) * [self.eye.w, self.eye.h][side] as f32 <= 40. { return Err(format!("cannot see how long {t} is")); }
                        let k = if side == 1 { -k } else { *k };
                        let mut q = p.xy;
                        q[side] = if matches!(g, Goal::By(_)) { (p.xy[side] + k * (a[side + 2] - a[side])).clamp(a[side], a[side + 2]) } else if side == 1 { a[3] + k * (a[3] - a[1]) } else { a[0] + k * (a[2] - a[0]) };
                        q
                    }
                };
                if o["to"].is_null() { let (x, y) = self.at(to); o["to"] = json!({"x": x, "y": y}); }
                self.go(p.xy)?;
                if wet {
                    desk::press(false, true)?;
                    nap(60);
                    for i in 1..=15 { let k = i as f32 / 15.; let r = self.go([p.xy[0] + (to[0] - p.xy[0]) * k, p.xy[1] + (to[1] - p.xy[1]) * k]); if r.is_err() { desk::press(false, false)?; return Err(r.unwrap_err()); } }
                    nap(80);
                    desk::press(false, false)?;
                    self.after(0.5, 0.15)?;
                }
            }
            Step::Scroll(n) => if wet { desk::wheel(*n)?; self.after(0.5, 0.15)?; },
            Step::ScrollTo(way, t) => {
                if !wet { self.look()?; let p = self.locate(t)?; if p.there(0.5) { o = note(&p, self); } }
                else { o = note(&self.roll(t, *way, 0, 0.5)?.0.ok_or(format!("scrolled to the end without seeing {t}"))?, self); }
            }
            Step::Type(t) => if wet { desk::write(t)?; if self.keys { self.settle(0.05, 0.03)? } else { self.after(0.3, 0.1)? } },
            Step::Keys(k) if wet && self.types && asks(k) => {
                let (was, t) = (desk::typing(), Clock::new());
                desk::strike(k)?;
                // what is typed must not end up in the window that was in front
                while !was.1 && matches!(desk::typing().0, h if h == was.0 || h == 0) { if t.s() > 2. { return Err("nothing opened to type in".into()); } self.check()?; nap(15); }
                self.calm(waits(0.2, 0.1, 0.8), None)?;
            }
            Step::Keys(k) => if wet { desk::strike(k)?; if again { nap(30); } else if self.keys && instant(k) { self.settle(0.12, 0.05)?; } else if self.keys { self.calm(waits(0.6, 0.2, 1.2), None)?; } else { self.after(0.6, 0.2)?; } },
            // a short wait is for the screen to come to rest, and a longer one for the clock
            Step::Wait(s) if *s <= 2. => if wet { let t = Clock::new(); while t.s() < *s { let k = t.s(); self.calm(waits(0.3f32.min(*s - k), 0.2, *s - k), None)?; if !self.eye.grab()? { break; } self.read = false; } },
            Step::Wait(s) => { let t = Clock::new(); while wet && t.s() < *s { self.check()?; nap(30); } }
            Step::App(a) => if wet { let b = self.eye.rough(); desk::app(a)?; self.arrive(waits(4., 0.5, 7.), Some(b), None)?; },
            Step::Start(p) => if wet { o = self.start(p)?; },
            Step::Site(a) => if wet { let b = self.eye.rough(); desk::site(a)?; self.arrive(waits(4., 0.5, 7.), Some(b), None)?; },
        }
        Ok(o)
    }
    /// Brings a program to the front, or starts it
    fn start(&mut self, p: &crate::speech::Program) -> Res<Value> {
        #[cfg(windows)]
        {
            if !p.look.is_empty() {
                self.look()?;
                let (x, y, w, h) = (self.eye.x, self.eye.y, self.eye.w as i32, self.eye.h as i32);
                let l = self.names.as_ref().and_then(|n| n.get(std::time::Duration::from_millis(700))).unwrap_or_default();
                let on = |t: &&crate::called::Thing| { let (a, b) = ((t.b[0] + t.b[2]) / 2 - x, (t.b[1] + t.b[3]) / 2 - y); (0..w).contains(&a) && (0..h).contains(&b) };
                if let Some(t) = l.iter().filter(on).find(|t| crate::called::fits(&p.look, &t.name) > 0.99) {
                    let (a, b) = ((t.b[0] + t.b[2]) / 2, (t.b[1] + t.b[3]) / 2);
                    self.go([(a - x) as f32 / w as f32, (b - y) as f32 / h as f32])?;
                    desk::click(false, 1)?;
                    self.arrive(if self.keys { waits(0.5, 0.15, 1.) } else { waits(1., 0.3, 2.5) }, None, None)?;
                    return Ok(json!({"x": a, "y": b, "sure": 1}));
                }
            }
            let was = crate::apps::front();
            self.fresh = false;
            if let Some(h) = crate::apps::window(&p.id, &p.exe) { crate::apps::bring(h);
                crate::apps::awake(h, 1000);
                self.arrive(if self.keys { waits(0.1, 0.05, 0.4) } else { waits(0.4, 0.2, 1.5) }, None, crate::apps::area(h))?;
                return Ok(json!({"was": "open"})); }
            if !crate::apps::start(&p.id) { return Err(format!("could not start {}", p.name)); }
            self.fresh = true;
            let (t, mut own) = (Clock::new(), None);
            while t.s() < 10. { // a big program needs some time for its first window
                self.check()?;
                nap(30);
                // some windows say another name than the start menu, but the one that comes to the front now must be it
                let new = || crate::apps::front().filter(|h| Some(*h) != was && t.s() > 0.2);
                if let Some(h) = crate::apps::window(&p.id, &p.exe).or_else(new) { crate::apps::bring(h); crate::apps::awake(h, 3000); own = crate::apps::area(h); break; }
                // its windows may not tell whose they are
                if t.s() > 3. && self.eye.grab()? { self.read = false; break; }
            }
            self.arrive(if self.keys { waits(0.8, 0.25, 1.5) } else { waits(1.5, 0.5, 4.) }, None, own)?;
            Ok(json!({"was": "closed"}))
        }
        #[cfg(not(windows))]
        { let b = self.eye.rough(); desk::app(&p.name)?; self.arrive(waits(4., 0.5, 7.), Some(b), None)?; Ok(json!({})) }
    }
    /// does these steps and tells about every one
    pub fn go_through(&mut self, steps: &[Step], tell: &mut dyn FnMut(Value)) -> Res<usize> {
        let ahead = std::mem::replace(&mut self.ahead, false);
        let r = self.act(steps, tell);
        self.ahead = ahead;
        r
    }
    /// does what was said and tells about every step
    pub fn run(&mut self, text: &str, tell: &mut dyn FnMut(Value)) -> Res<usize> {
        // during a request the screen changes after every step: plain reads are quicker then
        let ahead = std::mem::replace(&mut self.ahead, false);
        let r = self.steps(text, tell);
        self.ahead = ahead;
        r
    }
    fn steps(&mut self, text: &str, tell: &mut dyn FnMut(Value)) -> Res<usize> {
        let steps = self.brain.plan(text, desk::browsing())?;
        self.act(&steps, tell)
    }
    /// does these steps one after the other, up to the first that does not work, and tells about each. Whoever sets `stop` clears it before the next request
    pub fn act(&mut self, steps: &[Step], tell: &mut dyn FnMut(Value)) -> Res<usize> {
        self.mouse = None;
        self.opened = None;
        self.clicked = None;
        let after = self.after.take();
        if after.is_none() { self.coming = None; }
        if let Some(c) = self.coming.take_if(|_| !steps.first().is_some_and(looks)) { self.came(c)?; }
        for (k, s) in steps.iter().enumerate() {
            let t = Clock::new();
            let before = if k == 0 { self.eye.grab()?.then(|| self.read = false); self.eye.rough() } else { self.eye.rough() };
            // the first thing should be on the screen already; later ones may still be loading
            let again = often(s) && steps.get(k + 1) == Some(s);
            // a browser that was just brought to the front shows a page that somebody may still need
            let past = if k > 0 { Some(&steps[k - 1]) } else { after.as_ref() };
            let address = match s { Step::Site(_) => true, Step::Keys(k) => k[..] == ["ctrl", "l"], _ => false };
            if !self.dry && !self.fresh && address && matches!(past, Some(Step::Start(_))) && desk::browsing() { desk::strike(&["ctrl".into(), "t".into()])?; nap(200); }
            self.hurry = steps.get(k + 1).map_or(self.more, looks);
            self.end = self.more && k + 1 == steps.len();
            self.keys = matches!(steps.get(k + 1), Some(Step::Keys(_) | Step::Type(_) | Step::Site(_)));
            self.types = matches!(steps.get(k + 1), Some(Step::Type(_)));
            self.brought = past.is_some_and(brings);
            if !looks(s) { self.clicked = None; }
            match self.step(s, if past.is_none() || k == 0 && self.first < 1. { self.first } else { self.patience }, again) {
                Ok(mut o) => {
                    // a wait or a key in between does not close what is open
                    if let Some(b) = part(&self.eye.rough(), &before, self.eye.w / 8) { self.opened = Some(b); }
                    o["step"] = s.json(); o["ms"] = json!((t.s() * 1e3) as i32); tell(o); }
                Err(e) => { tell(json!({"step": s.json(), "error": e})); return Err(e); }
            }
        }
        Ok(steps.len())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn sees_what_opened() {
        let (a, mut b) = (vec![0u8; 100 * 50], vec![0u8; 100 * 50]);
        assert_eq!(part(&b, &a, 100), None);
        for y in 10..20 { for x in 30..45 { b[y * 100 + x] = 200; } }
        assert_eq!(part(&b, &a, 100), Some([240, 80, 360, 160]));
        assert_eq!([turns(0, 110.), turns(200, 110.), turns(400, 110.), turns(1080, 100.), turns(400, 53.)], [1, 1, 2, 7, 5]);
    }
    /// when the screen comes to rest, with 60 pictures per second of 100 x 50 cells
    fn rests(first: f32, still: f32, at: impl Fn(f32, usize, usize) -> u8) -> f32 {
        let pic = |t: f32| (0..5000).map(|i| at(t, i % 100, i / 100)).collect::<Vec<u8>>();
        let mut r = Rest::new(pic(0.));
        (1..).map(|k| k as f32 / 60.).find(|t| { r.saw(pic(*t), *t); r.over(*t, waits(first, still, first + 3.)) }).unwrap()
    }
    #[test]
    fn knows_when_the_screen_rests() {
        let near = |a: f32, b: f32| assert!((a - b).abs() < 0.06, "{a} and not {b}");
        // what a video shows: something else in every picture
        let film = |t: f32, x: usize, y: usize| ((t * 60.).round() as usize * 37 + x * 11 + y * 7) as u8;
        near(rests(0.4, 0.2, |_, _, _| 9), 0.4); // nothing happens
        near(rests(1.5, 0.5, |t, _, _| if t < 0.3 { 0 } else { 200 }), 0.8); // a window appears
        near(rests(1.5, 0.5, |t, _, y| if y as f32 > t * 40. { 0 } else { 200 }), 1.75); // a page that comes in from the top for 1.25 s
        // a window that fades in is not at rest before it is all there
        near(rests(1.5, 0.15, |t, _, _| (t.min(0.3) * 800.) as u8), 0.45);
        // a video in a part of the screen: that took the full 5.5 s before
        let t = rests(1.5, 0.5, |t, x, y| if x < 40 && y < 30 { film(t, x, y) } else if t < 0.3 { 0 } else { 200 });
        assert!(t > 0.8 && t < 1.7, "{t}");
        // a page is still coming in next to it
        let t = rests(1.5, 0.5, |t, x, y| if x < 40 { film(t, x, y) } else if y as f32 > t * 20. { 0 } else { 200 });
        assert!(t > 2.9 && t < 3.1, "{t}");
    }
    #[test]
    fn minds_only_the_window() {
        // something moves all the time, but next to the window
        let pic = |t: usize| (0..5000).map(|i| if i % 100 < 40 { (t * 37 + i) as u8 } else { 9 }).collect::<Vec<u8>>();
        let rest = |part| { let mut r = Rest { wide: 100, part, ..Rest::new(pic(0)) }; (1..).find(|k| { let t = *k as f32 / 60.; r.saw(pic(*k), t); r.over(t, waits(0.4, 0.2, 3.)) }).unwrap() as f32 / 60. };
        assert!((rest(Some([40, 0, 100, 50])) - 0.4).abs() < 0.05);
        assert!(rest(None) > 1.);
        for (k, at_once) in [(&["ctrl", "l"][..], true), (&["ctrl", "t"], true), (&["enter"], false), (&["ctrl", "o"], false), (&["win"], false)] { assert_eq!(instant(&k.iter().map(|k| k.to_string()).collect::<Vec<_>>()), at_once, "{k:?}"); }
    }
    #[test]
    fn begins_before_the_rest_is_there() {
        let at = |x: f32, sure: f32| Place { xy: [x, 0.5], area: [x, 0.5, x, 0.5], sure, none: 1. - sure };
        let come = |before| Coming { rest: Rest::new(vec![0; 100]), t: Clock::new(), waits: waits(1.5, 0.5, 4.), before, seen: None };
        let mut c = come(None);
        assert!(!c.ready(&at(0.3, 0.9), &[0; 100]));
        nap(140);
        assert!(!c.ready(&at(0.5, 0.9), &[0; 100])); // it moved
        nap(140);
        assert!(!c.ready(&at(0.5, 0.5), &[0; 100])); // not clear any more
        assert!(!c.ready(&at(0.5, 0.9), &[0; 100]));
        nap(140);
        assert!(c.ready(&at(0.5, 0.9), &[0; 100]));
        // the page from before is still there, with the same thing on it
        let mut c = come(Some(vec![0; 100]));
        for _ in 0..3 { assert!(!c.ready(&at(0.5, 0.95), &[0; 100])); nap(150); }
        assert!(!c.ready(&at(0.5, 0.95), &[90; 100]));
        nap(270);
        assert!(c.ready(&at(0.5, 0.95), &[90; 100]));
    }
    #[test]
    fn waits_for_what_slides_in() {
        // 60 looks per second at something that comes up 100 of 1440 pixels in 0.3 s
        let when = |at: &dyn Fn(f32) -> f32| { let mut h = Held::default(); (0..200).map(|k| k as f32 / 60.).find(|t| h.still([0.5, at(*t)], *t)).unwrap() };
        let t = when(&|t| 0.5 + 0.07 * (1. - (t / 0.3).min(1.)).powi(2));
        assert!(t > 0.4 && t < 0.52, "{t}");
        assert!((when(&|_| 0.5) - 0.2).abs() < 0.03); // it was there at once
        assert!((when(&|t| t * 0.5) - 0.82).abs() < 0.03); // it never stops
        for (t, o) in [("the 'Choose your mode' dropdown", true), ("the File menu", true), ("the Light drop-down", true), ("the Send button", false), ("the Dropbox icon", false)] { assert_eq!(opens(t), o, "{t}"); }
        assert!(brings(&Step::Type("ms-settings:colors\n".into())) && !brings(&Step::Type("hello".into())) && brings(&Step::Keys(vec!["win".into(), "i".into()])));
    }
    #[test]
    fn sees_how_far_it_scrolled() {
        // rows of 30 pixels that all look different, 106 pixels further, in a list inside a page
        let page = |off: usize| { let mut p = vec![255u8; 300 * 400 * 4]; for y in 50..350 { for x in 40..260 { let r = (y + off) / 30; if (y + off) % 30 > 8 && (y + off) % 30 < 22 && (x * (r * 7 + 3) / 11) % 5 < 2 { p[(y * 300 + x) * 4 + 1] = 0; } } } p };
        let (a, b) = (page(0), page(106));
        assert_eq!(shift(&b, &a, 300, [40, 48, 264, 352], -1), Some(106));
        assert_eq!(shift(&a, &b, 300, [40, 48, 264, 352], 1), Some(106));
        assert_eq!(shift(&a, &a, 300, [40, 48, 264, 352], -1), None);
    }
    #[test]
    fn measures_bars() {
        // a grey bar from 100 to 500 with a blue part, a round handle at 260 and a box around everything
        let at = |x: i32, y: i32| (x >= 0 && y >= 0 && x < 640 && y < 200).then(|| if (x - 260).pow(2) + (y - 90).pow(2) < 100 { [20, 90, 200] } else if (100..=500).contains(&x) && (88..=92).contains(&y) { if x < 260 { [20, 90, 200] } else { [245, 245, 245] } } else if x == 60 || x == 580 { [200; 3] } else { [255; 3] });
        assert_eq!(bar(&at, 262, 91), Some((100, 500)));
        assert_eq!(bar(&|x, y| at(y, x), 91, 262), None); // not the other way
        // a button is no slider
        assert_eq!(bar(&|x, y| Some(if (100..300).contains(&x) && (60..120).contains(&y) { [0, 0, 255] } else { [255; 3] }), 200, 90), None);
    }
    #[test]
    fn reads_positions() { for (a, b) in [("614,340", Some((614, 340))), ("(614, 340)", Some((614, 340))), (" [-1200,5] ", Some((-1200, 5))), ("the 2nd, 3rd", None), ("1,234 likes", None), ("save", None)] { assert_eq!(spot(a), b, "{a}"); } }
}
