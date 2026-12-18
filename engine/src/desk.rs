//! The desktop: what is on the screen, the mouse, the keyboard, starting programs. Windows only.
use crate::cuda::Res;
use std::ffi::c_void;
use std::time::{Duration, Instant};
use windows::core::{w, Interface, HSTRING, PCWSTR, PWSTR};
use windows::Win32::Foundation::{CloseHandle, HMODULE, HWND, LPARAM, POINT, RECT};
use windows::Win32::Graphics::{Direct3D::*, Direct3D11::*, Dxgi::*, Gdi::*};
use windows::Win32::System::Threading::*;
use windows::Win32::UI::{HiDpi::*, Input::KeyboardAndMouse::*, Shell::ShellExecuteW, WindowsAndMessaging::*};

fn e(x: windows::core::Error) -> String { x.message() }
pub fn nap(ms: u64) { std::thread::sleep(Duration::from_millis(ms)) }

/// copies of the screen made by the graphics card; says by itself whether anything changed
struct Dup { ctx: ID3D11DeviceContext, dup: IDXGIOutputDuplication, copy: ID3D11Texture2D }
/// the older way, works everywhere
struct Gdi { dc: HDC, mem: HDC, bmp: HBITMAP, bits: *const u8 }

pub struct Screen { pub x: i32, pub y: i32, pub w: usize, pub h: usize, pub px: Vec<u8>, dup: Option<Dup>, gdi: Gdi, fresh: bool }

extern "system" fn each(m: HMONITOR, _: HDC, _: *mut RECT, l: LPARAM) -> windows::core::BOOL {
    unsafe { (*(l.0 as *mut Vec<HMONITOR>)).push(m) };
    true.into()
}
impl Screen {
    /// n: which screen, counted from 0; None: the one with the window in front
    pub fn open(n: Option<usize>) -> Res<Screen> {
        unsafe {
            let _ = SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
            let mut all: Vec<HMONITOR> = vec![];
            let _ = EnumDisplayMonitors(None, None, Some(each), LPARAM(&mut all as *mut _ as isize));
            let m = match n { Some(n) => *all.get(n).ok_or(format!("there are {} screens", all.len()))?, None => MonitorFromWindow(GetForegroundWindow(), MONITOR_DEFAULTTOPRIMARY) };
            let mut i = MONITORINFO { cbSize: size_of::<MONITORINFO>() as u32, ..Default::default() };
            if !GetMonitorInfoW(m, &mut i).as_bool() { return Err("no screen found".into()); }
            let r = i.rcMonitor;
            let (w, h) = ((r.right - r.left) as usize, (r.bottom - r.top) as usize);
            let dc = GetDC(None);
            let mem = CreateCompatibleDC(Some(dc));
            let mut bits: *mut c_void = std::ptr::null_mut();
            let b = BITMAPINFO { bmiHeader: BITMAPINFOHEADER { biSize: size_of::<BITMAPINFOHEADER>() as u32, biWidth: w as i32, biHeight: -(h as i32), biPlanes: 1, biBitCount: 32, biCompression: BI_RGB.0, ..Default::default() }, ..Default::default() };
            let bmp = CreateDIBSection(Some(dc), &b, DIB_RGB_COLORS, &mut bits, None, 0).map_err(e)?;
            SelectObject(mem, bmp.into());
            Ok(Screen { x: r.left, y: r.top, w, h, px: vec![0; w * h * 4], dup: Dup::open(m).ok(), gdi: Gdi { dc, mem, bmp, bits: bits as *const u8 }, fresh: false })
        }
    }
    pub fn how(&self) -> &'static str { if self.dup.is_some() { "graphics card" } else { "GDI" } }
    /// Take a new picture into `px` (BGRA). False: nothing on the screen changed since the last one
    pub fn grab(&mut self) -> Res<bool> {
        if let Some(d) = &self.dup {
            match d.grab(&mut self.px, self.w, self.h, if self.fresh { 0 } else { 100 }) {
                Ok(Some(c)) => { self.fresh = true; return Ok(c); }
                Ok(None) if self.fresh => return Ok(false),
                Ok(None) => {}
                Err(_) => { self.dup = None; self.fresh = false; } // screen locked, size changed, or taken over by a game
            }
        }
        unsafe {
            BitBlt(self.gdi.mem, 0, 0, self.w as i32, self.h as i32, Some(self.gdi.dc), self.x, self.y, SRCCOPY).map_err(e)?;
            let _ = GdiFlush();
            let new = std::slice::from_raw_parts(self.gdi.bits, self.px.len());
            let same = new == &self.px[..];
            if !same { self.px.copy_from_slice(new); }
            Ok(!same)
        }
    }
    /// one number per 8 x 8 pixels, to see how much of the screen moves
    pub fn rough(&self) -> Vec<u8> {
        (0..self.h / 8).flat_map(|y| (0..self.w / 8).map(move |x| (x, y))).map(|(x, y)| { let p = &self.px[((y * 8 + 4) * self.w + x * 8 + 4) * 4..][..4]; ((p[0] as u32 + 2 * p[1] as u32 + p[2] as u32) / 4) as u8 }).collect()
    }
}
impl Drop for Screen { fn drop(&mut self) { unsafe { let _ = DeleteDC(self.gdi.mem); let _ = DeleteObject(self.gdi.bmp.into()); ReleaseDC(None, self.gdi.dc); } } }

impl Dup {
    unsafe fn open(m: HMONITOR) -> windows::core::Result<Dup> {
        let f: IDXGIFactory1 = CreateDXGIFactory1()?;
        for a in 0.. {
            let a = f.EnumAdapters1(a)?; // ends with an error when there are no more
            for o in 0.. {
                let Ok(o) = a.EnumOutputs(o) else { break };
                if o.GetDesc()?.Monitor != m { continue; }
                let (mut dev, mut ctx) = (None, None);
                D3D11CreateDevice(&a, D3D_DRIVER_TYPE_UNKNOWN, HMODULE::default(), D3D11_CREATE_DEVICE_BGRA_SUPPORT, None, D3D11_SDK_VERSION, Some(&mut dev), None, Some(&mut ctx))?;
                let (dev, ctx) = (dev.unwrap(), ctx.unwrap());
                let dup = o.cast::<IDXGIOutput1>()?.DuplicateOutput(&dev)?;
                let d = dup.GetDesc();
                if d.Rotation.0 > 1 || d.ModeDesc.Format != Common::DXGI_FORMAT_B8G8R8A8_UNORM { return Err(windows::core::Error::from_hresult(DXGI_ERROR_UNSUPPORTED)); } // turned or HDR screens: the older way
                let t = D3D11_TEXTURE2D_DESC { Width: d.ModeDesc.Width, Height: d.ModeDesc.Height, MipLevels: 1, ArraySize: 1, Format: d.ModeDesc.Format, SampleDesc: Common::DXGI_SAMPLE_DESC { Count: 1, Quality: 0 }, Usage: D3D11_USAGE_STAGING, BindFlags: 0, CPUAccessFlags: D3D11_CPU_ACCESS_READ.0 as u32, MiscFlags: 0 };
                let mut copy = None;
                dev.CreateTexture2D(&t, None, Some(&mut copy))?;
                return Ok(Dup { ctx, dup, copy: copy.unwrap() });
            }
        }
        unreachable!()
    }
    /// None: no new picture within `wait` ms
    fn grab(&self, px: &mut [u8], w: usize, h: usize, wait: u32) -> windows::core::Result<Option<bool>> {
        unsafe {
            let (mut i, mut r) = (DXGI_OUTDUPL_FRAME_INFO::default(), None);
            match self.dup.AcquireNextFrame(wait, &mut i, &mut r) {
                Err(x) if x.code() == DXGI_ERROR_WAIT_TIMEOUT => return Ok(None),
                x => x?,
            }
            let only_mouse = i.LastPresentTime == 0;
            if only_mouse { self.dup.ReleaseFrame()?; return Ok(None); }
            let t: ID3D11Texture2D = r.unwrap().cast()?;
            self.ctx.CopyResource(&self.copy, &t);
            self.dup.ReleaseFrame()?;
            let mut m = D3D11_MAPPED_SUBRESOURCE::default();
            self.ctx.Map(&self.copy, 0, D3D11_MAP_READ, 0, Some(&mut m))?;
            let mut same = true;
            for y in 0..h {
                let s = std::slice::from_raw_parts((m.pData as *const u8).add(y * m.RowPitch as usize), w * 4);
                let d = &mut px[y * w * 4..][..w * 4];
                if s != d { same = false; d.copy_from_slice(s); }
            }
            self.ctx.Unmap(&self.copy, 0);
            Ok(Some(!same))
        }
    }
}

// ---- mouse and keyboard ----
fn send(i: &[INPUT]) -> Res<()> { if unsafe { SendInput(i, size_of::<INPUT>() as i32) } as usize == i.len() { Ok(()) } else { Err("Windows refused the mouse or keyboard action. Programs that run as administrator can only be controlled by a program that does too".into()) } }
fn mouse(f: MOUSE_EVENT_FLAGS, dx: i32, dy: i32, data: i32) -> INPUT { INPUT { r#type: INPUT_MOUSE, Anonymous: INPUT_0 { mi: MOUSEINPUT { dx, dy, mouseData: data as u32, dwFlags: f, time: 0, dwExtraInfo: 0 } } } }
fn key(vk: u16, scan: u16, f: KEYBD_EVENT_FLAGS) -> INPUT { INPUT { r#type: INPUT_KEYBOARD, Anonymous: INPUT_0 { ki: KEYBDINPUT { wVk: VIRTUAL_KEY(vk), wScan: scan, dwFlags: f, time: 0, dwExtraInfo: 0 } } } }
pub fn cursor() -> (i32, i32) { let mut p = POINT::default(); unsafe { let _ = GetCursorPos(&mut p); } (p.x, p.y) }
pub fn go(x: i32, y: i32) -> Res<()> {
    let m = |i| unsafe { GetSystemMetrics(i) };
    let (l, t, w, h) = (m(SM_XVIRTUALSCREEN), m(SM_YVIRTUALSCREEN), m(SM_CXVIRTUALSCREEN), m(SM_CYVIRTUALSCREEN));
    let f = |v: i32, n: i32| ((v as i64 * 65536 + 32768) / n as i64) as i32;
    send(&[mouse(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK, f(x - l, w), f(y - t, h), 0)])
}
pub fn press(right: bool, down: bool) -> Res<()> { send(&[mouse(match (right, down) { (false, true) => MOUSEEVENTF_LEFTDOWN, (false, false) => MOUSEEVENTF_LEFTUP, (true, true) => MOUSEEVENTF_RIGHTDOWN, (true, false) => MOUSEEVENTF_RIGHTUP }, 0, 0, 0)]) }
pub fn click(right: bool, times: usize) -> Res<()> {
    for k in 0..times { if k > 0 { nap(40); } press(right, true)?; nap(15); press(right, false)?; }
    Ok(())
}
/// turns of the wheel, up is positive
pub fn wheel(n: i32) -> Res<()> {
    for _ in 0..n.abs() { send(&[mouse(MOUSEEVENTF_WHEEL, 0, 0, 120 * n.signum())])?; nap(if n.abs() > 20 { 2 } else { 8 }); }
    Ok(())
}
pub fn write(t: &str) -> Res<()> {
    for c in t.encode_utf16() {
        if c == 10 { strike(&["enter".into()])?; continue; }
        send(&[key(0, c, KEYEVENTF_UNICODE), key(0, c, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)])?;
        nap(2);
    }
    Ok(())
}
fn code(k: &str) -> Option<u16> {
    let v = match k {
        "ctrl" => VK_CONTROL, "shift" => VK_SHIFT, "alt" => VK_MENU, "win" => VK_LWIN, "enter" => VK_RETURN, "esc" => VK_ESCAPE, "tab" => VK_TAB, "space" => VK_SPACE, "backspace" => VK_BACK, "delete" => VK_DELETE, "insert" => VK_INSERT,
        "home" => VK_HOME, "end" => VK_END, "page_up" => VK_PRIOR, "page_down" => VK_NEXT, "up" => VK_UP, "down" => VK_DOWN, "left" => VK_LEFT, "right" => VK_RIGHT, "caps_lock" => VK_CAPITAL, "print_screen" => VK_SNAPSHOT,
        "play" | "pause" => VK_MEDIA_PLAY_PAUSE, "mute" => VK_VOLUME_MUTE, "volume_up" => VK_VOLUME_UP, "volume_down" => VK_VOLUME_DOWN, "next_track" => VK_MEDIA_NEXT_TRACK, "previous_track" => VK_MEDIA_PREV_TRACK,
        _ => {
            if let Some(n) = k.strip_prefix('f').and_then(|n| n.parse::<u16>().ok()).filter(|n| (1..=24).contains(n)) { return Some(VK_F1.0 + n - 1); }
            let mut c = k.encode_utf16();
            let (Some(a), None) = (c.next(), c.next()) else { return None };
            let s = unsafe { VkKeyScanW(a) };
            return (s != -1).then_some(s as u16 & 255);
        }
    };
    Some(v.0)
}
/// keys held down together
pub fn strike(k: &[String]) -> Res<()> {
    let c: Vec<u16> = k.iter().map(|k| code(k).ok_or(format!("there is no key called {k}"))).collect::<Res<_>>()?;
    let far = |v: u16| if [VK_INSERT, VK_DELETE, VK_HOME, VK_END, VK_PRIOR, VK_NEXT, VK_UP, VK_DOWN, VK_LEFT, VK_RIGHT, VK_LWIN, VK_SNAPSHOT].iter().any(|x| x.0 == v) { KEYEVENTF_EXTENDEDKEY } else { KEYBD_EVENT_FLAGS(0) };
    let scan = |v: u16| unsafe { MapVirtualKeyW(v as u32, MAPVK_VK_TO_VSC) as u16 };
    for &v in &c { send(&[key(v, scan(v), far(v))])?; nap(8); }
    for &v in c.iter().rev() { send(&[key(v, scan(v), far(v) | KEYEVENTF_KEYUP)])?; nap(4); }
    Ok(())
}
/// the window that gets what is typed, and whether it is a small one that asks something, such as Run
pub fn typing() -> (isize, bool) { unsafe { let (h, mut b) = (GetForegroundWindow(), [0u16; 16]); let n = GetClassNameW(h, &mut b); (h.0 as isize, String::from_utf16_lossy(&b[..n.max(0) as usize]) == "#32770") } }
/// is Escape held down right now?
pub fn escape() -> bool { unsafe { GetAsyncKeyState(VK_ESCAPE.0 as i32) as u16 & 0x8000 != 0 } }
/// seconds since the last touch of mouse or keyboard
pub fn idle() -> f32 {
    let mut l = LASTINPUTINFO { cbSize: size_of::<LASTINPUTINFO>() as u32, dwTime: 0 };
    unsafe { if GetLastInputInfo(&mut l).as_bool() { windows::Win32::System::SystemInformation::GetTickCount().wrapping_sub(l.dwTime) as f32 / 1e3 } else { 0. } }
}

// ---- programs ----
fn start(what: &str) -> bool { unsafe { ShellExecuteW(None, w!("open"), &HSTRING::from(what), PCWSTR::null(), PCWSTR::null(), SW_SHOWNORMAL).0 as usize > 32 } }
fn front() -> String {
    unsafe {
        let (mut p, mut b, mut n) = (0u32, [0u16; 512], 512u32);
        GetWindowThreadProcessId(GetForegroundWindow() as HWND, Some(&mut p));
        let Ok(h) = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, false, p) else { return String::new() };
        let _ = QueryFullProcessImageNameW(h, PROCESS_NAME_WIN32, PWSTR(b.as_mut_ptr()), &mut n);
        let _ = CloseHandle(h);
        String::from_utf16_lossy(&b[..n as usize]).rsplit('\\').next().unwrap_or("").trim_end_matches(".exe").to_lowercase()
    }
}
/// is a browser in front?
pub fn browsing() -> bool { matches!(front().as_str(), "chrome" | "msedge" | "firefox" | "brave" | "opera" | "vivaldi" | "arc" | "zen") }
pub fn site(url: &str) -> Res<()> {
    if browsing() { // stay in the same tab
        strike(&["ctrl".into(), "l".into()])?;
        nap(80);
        write(url)?;
        return strike(&["enter".into()]);
    }
    if start(&if url.contains("://") { url.into() } else { format!("https://{url}") }) { Ok(()) } else { Err(format!("could not open {url}")) }
}
pub fn app(name: &str) -> Res<()> {
    let web = if name == "browser" { crate::apps::browser().unwrap_or("msedge".into()) } else { String::new() };
    let exe = match name {
        "browser" => &web, "chrome" | "google chrome" => "chrome", "firefox" => "firefox", "edge" | "microsoft edge" => "msedge", "brave" => "brave", "opera" => "opera",
        "notepad" => "notepad", "calculator" => "calc", "paint" => "mspaint", "word" => "winword", "excel" => "excel", "powerpoint" => "powerpnt", "outlook" => "outlook", "onenote" => "onenote", "file explorer" => "explorer", "task manager" => "taskmgr", "control panel" => "control", "terminal" => "wt", "powershell" => "powershell", "command prompt" => "cmd", "settings" => "ms-settings:", _ => "",
    };
    if !exe.is_empty() && start(exe) { return Ok(()); }
    // anything else: as a person would, through the start menu
    strike(&["win".into()])?;
    nap(500);
    write(name)?;
    nap(900);
    strike(&["enter".into()])
}
pub struct Clock(Instant);
impl Clock { pub fn new() -> Clock { Clock(Instant::now()) } pub fn s(&self) -> f32 { self.0.elapsed().as_secs_f32() } }
impl Default for Clock { fn default() -> Self { Self::new() } }
