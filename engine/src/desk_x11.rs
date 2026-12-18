//! The desktop on Linux with X11: what is on the screen, the mouse, the keyboard, starting programs.
use crate::cuda::Res;
use std::sync::{LazyLock, Mutex};
use std::time::{Duration, Instant};
use x11rb::connection::Connection;
use x11rb::protocol::xproto::{AtomEnum, ConnectionExt as _, ImageFormat, Window};
use x11rb::protocol::xtest::ConnectionExt as _;
use x11rb::rust_connection::RustConnection;

struct X { c: RustConnection, root: Window, w: usize, h: usize, map: Vec<u32>, per: usize, first: u8, spare: u8 }
fn e<T: std::fmt::Display>(x: T) -> String { format!("X11: {x}") }
static DESK: LazyLock<Res<Mutex<X>>> = LazyLock::new(|| {
    let (c, n) = x11rb::connect(None).map_err(e)?;
    let s = &c.setup().roots[n];
    let (root, w, h, a, b) = (s.root, s.width_in_pixels as usize, s.height_in_pixels as usize, c.setup().min_keycode, c.setup().max_keycode);
    let m = c.get_keyboard_mapping(a, b - a + 1).map_err(e)?.reply().map_err(e)?;
    let per = m.keysyms_per_keycode as usize;
    let spare = m.keysyms.chunks(per).rposition(|k| k.iter().all(|&s| s == 0)).ok_or("X11: no free key")? as u8 + a;
    Ok(Mutex::new(X { c, root, w, h, map: m.keysyms, per, first: a, spare }))
});
fn on<T>(f: impl FnOnce(&mut X) -> Res<T>) -> Res<T> { f(&mut DESK.as_ref().map_err(|e| e.clone())?.lock().unwrap()) }
pub fn nap(ms: u64) { std::thread::sleep(Duration::from_millis(ms)) }

pub struct Screen { pub x: i32, pub y: i32, pub w: usize, pub h: usize, pub px: Vec<u8> }
impl Screen {
    pub fn open(_: Option<usize>) -> Res<Screen> { on(|x| Ok(Screen { x: 0, y: 0, w: x.w, h: x.h, px: vec![0; x.w * x.h * 4] })) }
    pub fn how(&self) -> &'static str { "X11" }
    /// Take a new picture into `px` (BGRA). False: nothing on the screen changed since the last one
    pub fn grab(&mut self) -> Res<bool> {
        let d = on(|x| Ok(x.c.get_image(ImageFormat::Z_PIXMAP, x.root, 0, 0, x.w as u16, x.h as u16, !0).map_err(e)?.reply().map_err(e)?.data))?;
        if d.len() != self.px.len() { return Err("X11: only screens with 32 bits per pixel work".into()); }
        let same = d == self.px;
        self.px = d;
        Ok(!same)
    }
    /// one number per 8 x 8 pixels, to see how much of the screen moves
    pub fn rough(&self) -> Vec<u8> {
        (0..self.h / 8).flat_map(|y| (0..self.w / 8).map(move |x| (x, y))).map(|(x, y)| { let p = &self.px[((y * 8 + 4) * self.w + x * 8 + 4) * 4..][..4]; ((p[0] as u32 + 2 * p[1] as u32 + p[2] as u32) / 4) as u8 }).collect()
    }
}
fn fake(x: &X, kind: u8, detail: u8, at: (i32, i32)) -> Res<()> { x.c.xtest_fake_input(kind, detail, 0, x.root, at.0 as i16, at.1 as i16, 0).map_err(e)?.check().map_err(e) }
pub fn cursor() -> (i32, i32) { on(|x| { let p = x.c.query_pointer(x.root).map_err(e)?.reply().map_err(e)?; Ok((p.root_x as i32, p.root_y as i32)) }).unwrap_or((0, 0)) }
pub fn go(a: i32, b: i32) -> Res<()> { on(|x| fake(x, 6, 0, (a, b))) }
fn button(n: u8, down: bool) -> Res<()> { on(|x| fake(x, if down { 4 } else { 5 }, n, (0, 0))) }
pub fn press(right: bool, down: bool) -> Res<()> { button(if right { 3 } else { 1 }, down) }
pub fn click(right: bool, times: usize) -> Res<()> {
    for k in 0..times { if k > 0 { nap(40); } press(right, true)?; nap(15); press(right, false)?; }
    Ok(())
}
/// turns of the wheel, up is positive
pub fn wheel(n: i32) -> Res<()> {
    for _ in 0..n.abs() { let b = if n > 0 { 4 } else { 5 }; button(b, true)?; button(b, false)?; nap(if n.abs() > 20 { 2 } else { 8 }); }
    Ok(())
}
/// the key with this sign, and whether shift is needed. A sign that no key has is put on a free key
fn key(x: &mut X, sym: u32) -> Res<(u8, bool)> {
    for l in 0..2 { if let Some(k) = x.map.chunks(x.per).position(|s| s.get(l) == Some(&sym)) { return Ok((x.first + k as u8, l == 1)); } }
    let v = vec![sym; x.per];
    x.c.change_keyboard_mapping(1, x.spare, x.per as u8, &v).map_err(e)?.check().map_err(e)?;
    nap(30);
    Ok((x.spare, false))
}
const SHIFT: u32 = 0xffe1;
fn sign(c: char) -> u32 { match c { '\n' => 0xff0d, '\t' => 0xff09, c if (c as u32) < 256 => c as u32, c => 0x0100_0000 | c as u32 } }
pub fn write(t: &str) -> Res<()> {
    for c in t.chars() {
        on(|x| {
            let (k, up) = key(x, sign(c))?;
            let s = key(x, SHIFT)?.0;
            if up { fake(x, 2, s, (0, 0))?; }
            fake(x, 2, k, (0, 0))?;
            fake(x, 3, k, (0, 0))?;
            if up { fake(x, 3, s, (0, 0))?; }
            Ok(())
        })?;
        nap(2);
    }
    Ok(())
}
fn code(k: &str) -> Option<u32> {
    Some(match k {
        "ctrl" => 0xffe3, "shift" => SHIFT, "alt" => 0xffe9, "win" => 0xffeb, "enter" => 0xff0d, "esc" => 0xff1b, "tab" => 0xff09, "space" => 32, "backspace" => 0xff08, "delete" => 0xffff, "insert" => 0xff63,
        "home" => 0xff50, "end" => 0xff57, "page_up" => 0xff55, "page_down" => 0xff56, "up" => 0xff52, "down" => 0xff54, "left" => 0xff51, "right" => 0xff53, "caps_lock" => 0xffe5, "print_screen" => 0xff61, "play" | "pause" => 0x1008ff14, "mute" => 0x1008ff12, "volume_up" => 0x1008ff13, "volume_down" => 0x1008ff11, "next_track" => 0x1008ff17, "previous_track" => 0x1008ff16,
        _ => {
            if let Some(n) = k.strip_prefix('f').and_then(|n| n.parse::<u32>().ok()).filter(|n| (1..=24).contains(n)) { return Some(0xffbe + n - 1); }
            let mut c = k.chars();
            let (Some(a), None) = (c.next(), c.next()) else { return None };
            sign(a)
        }
    })
}
/// keys held down together
pub fn strike(k: &[String]) -> Res<()> {
    let c: Vec<u8> = k.iter().map(|k| { let s = code(k).ok_or(format!("there is no key called {k}"))?; on(|x| key(x, s)).map(|k| k.0) }).collect::<Res<_>>()?;
    for &v in &c { on(|x| fake(x, 2, v, (0, 0)))?; nap(8); }
    for &v in c.iter().rev() { on(|x| fake(x, 3, v, (0, 0)))?; nap(4); }
    Ok(())
}
/// the window that gets what is typed: not known here
pub fn typing() -> (isize, bool) { (0, true) }
/// is Escape held down right now?
pub fn escape() -> bool { on(|x| { let k = key(x, 0xff1b)?.0 as usize; Ok(x.c.query_keymap().map_err(e)?.reply().map_err(e)?.keys[k / 8] >> (k % 8) & 1 == 1) }).unwrap_or(false) }
/// is a browser in front?
pub fn browsing() -> bool {
    on(|x| {
        let mut w = x.c.get_input_focus().map_err(e)?.reply().map_err(e)?.focus;
        while w > 1 && w != x.root {
            let p = x.c.get_property(false, w, AtomEnum::WM_CLASS, AtomEnum::STRING, 0, 64).map_err(e)?.reply().map_err(e)?;
            let n = String::from_utf8_lossy(&p.value).to_lowercase();
            if !n.is_empty() { return Ok(["chrom", "firefox", "edge", "brave", "opera", "vivaldi"].iter().any(|b| n.contains(b))); }
            w = x.c.query_tree(w).map_err(e)?.reply().map_err(e)?.parent;
        }
        Ok(false)
    }).unwrap_or(false)
}
fn start(what: &str, arg: Option<&str>) -> bool { std::process::Command::new(what).args(arg).stdin(std::process::Stdio::null()).stdout(std::process::Stdio::null()).stderr(std::process::Stdio::null()).spawn().is_ok() }
pub fn site(url: &str) -> Res<()> {
    if browsing() { // stay in the same tab
        strike(&["ctrl".into(), "l".into()])?;
        nap(80);
        write(url)?;
        return strike(&["enter".into()]);
    }
    if start("xdg-open", Some(&if url.contains("://") { url.into() } else { format!("https://{url}") })) { Ok(()) } else { Err(format!("could not open {url}")) }
}
pub fn app(name: &str) -> Res<()> {
    if name == "browser" { return site("www.google.com"); }
    let l = name.to_lowercase();
    for n in [l.replace(' ', "-"), l.replace(' ', "")] { if start(&n, None) { return Ok(()); } }
    strike(&["win".into()])?;
    nap(500);
    write(name)?;
    nap(900);
    strike(&["enter".into()])
}
pub struct Clock(Instant);
impl Clock { pub fn new() -> Clock { Clock(Instant::now()) } pub fn s(&self) -> f32 { self.0.elapsed().as_secs_f32() } }
impl Default for Clock { fn default() -> Self { Self::new() } }
