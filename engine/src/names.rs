//! What Windows itself knows about the controls on the screen: their names and places, also of buttons that show only an icon. Programs tell this for screen readers.
//! Read in a thread of its own, because a program that hangs would hold the answer up; then there simply is no list.
#![allow(non_upper_case_globals)] // the names of Windows
use crate::called::{Thing, BAR};
use crate::cuda::Res;
use std::sync::mpsc::{channel, Sender};
use std::sync::{Arc, Condvar, Mutex};
use std::time::{Duration, Instant};
use windows::core::Interface;
use windows::Win32::Foundation::{HWND, LPARAM, POINT, RECT};
use windows::Win32::System::Com::*;
use windows::Win32::UI::Accessibility::*;
use windows::Win32::UI::WindowsAndMessaging::*;

/// most windows that are read, from the front to the back
const WINDOWS: usize = 6;
/// no new window is started after this
const LONG: Duration = Duration::from_millis(1500);
/// a program that needs longer than this many milliseconds for its list is left out
const SLOW: u32 = 600;

fn kind(k: UIA_CONTROLTYPE_ID) -> Option<&'static str> {
    Some(match k {
        UIA_ButtonControlTypeId | UIA_SplitButtonControlTypeId => "button", UIA_EditControlTypeId => "field", UIA_TabItemControlTypeId => "tab", UIA_HyperlinkControlTypeId => "link", UIA_ListItemControlTypeId | UIA_DataItemControlTypeId | UIA_TreeItemControlTypeId => "item",
        UIA_CheckBoxControlTypeId => "checkbox", UIA_RadioButtonControlTypeId => "option", UIA_MenuItemControlTypeId => "menu item", UIA_ComboBoxControlTypeId => "dropdown", UIA_SliderControlTypeId => "slider", _ => return None,
    })
}
const KINDS: [UIA_CONTROLTYPE_ID; 13] = [UIA_ButtonControlTypeId, UIA_SplitButtonControlTypeId, UIA_EditControlTypeId, UIA_TabItemControlTypeId, UIA_HyperlinkControlTypeId, UIA_ListItemControlTypeId, UIA_DataItemControlTypeId, UIA_TreeItemControlTypeId, UIA_CheckBoxControlTypeId, UIA_RadioButtonControlTypeId, UIA_MenuItemControlTypeId, UIA_ComboBoxControlTypeId, UIA_SliderControlTypeId];

/// visible windows, front first
fn windows() -> Vec<HWND> {
    unsafe extern "system" fn each(h: HWND, l: LPARAM) -> windows::core::BOOL {
        let v = unsafe { &mut *(l.0 as *mut Vec<HWND>) };
        let mut r = RECT::default();
        if unsafe { IsWindowVisible(h).as_bool() && !IsIconic(h).as_bool() && GetWindowRect(h, &mut r).is_ok() } && r.right - r.left > 8 && r.bottom - r.top > 8 { v.push(h); }
        true.into()
    }
    let mut v: Vec<HWND> = vec![];
    unsafe { let _ = EnumWindows(Some(each), LPARAM(&mut v as *mut _ as isize)); }
    v
}

/// is any of it in sight? Tried at 49 spots; the desktop behind everything can take seconds to read
fn seen(h: HWND) -> bool {
    let mut r = RECT::default();
    if unsafe { GetWindowRect(h, &mut r) }.is_err() { return false; }
    let at = |a: i32, b: i32, k: i32| a + (b - a) * (2 * k + 1) / 14;
    (0..49).any(|k| unsafe { GetAncestor(WindowFromPoint(POINT { x: at(r.left, r.right, k % 7), y: at(r.top, r.bottom, k / 7) }), GA_ROOT) == h })
}

struct Reader { ui: IUIAutomation, want: IUIAutomationCondition, ask: IUIAutomationCacheRequest }
impl Reader {
    fn new() -> windows::core::Result<Reader> {
        unsafe {
            let _ = CoInitializeEx(None, COINIT_MULTITHREADED);
            let ui: IUIAutomation = CoCreateInstance(&CUIAutomation, None, CLSCTX_INPROC_SERVER)?;
            if let Ok(u) = ui.cast::<IUIAutomation2>() { let _ = u.SetConnectionTimeout(SLOW); let _ = u.SetTransactionTimeout(SLOW); }
            let ask = ui.CreateCacheRequest()?;
            for p in [UIA_NamePropertyId, UIA_ControlTypePropertyId, UIA_BoundingRectanglePropertyId] { ask.AddProperty(p)?; }
            ask.SetAutomationElementMode(AutomationElementMode_None)?;
            let mut any = vec![];
            for k in KINDS { any.push(Some(ui.CreatePropertyCondition(UIA_ControlTypePropertyId, &k.0.into())?)); }
            let want = ui.CreateAndCondition(&ui.CreateOrConditionFromNativeArray(&any)?, &ui.CreatePropertyCondition(UIA_IsOffscreenPropertyId, &false.into())?)?;
            Ok(Reader { ui, want, ask })
        }
    }
    fn read(&self) -> Vec<Thing> {
        let (t, mut o, mut n) = (Instant::now(), vec![], 0);
        for h in windows() {
            if n == WINDOWS || t.elapsed() > LONG { break; }
            if !seen(h) { continue; }
            let k = o.len();
            let _ = self.window(h, &mut o);
            if o.len() > k { n += 1; }
        }
        o
    }
    fn window(&self, h: HWND, o: &mut Vec<Thing>) -> windows::core::Result<()> {
        unsafe {
            let mut c = [0u16; 32];
            let bar = { let n = GetClassNameW(h, &mut c) as usize; String::from_utf16_lossy(&c[..n]).ends_with("TrayWnd") };
            let l = self.ui.ElementFromHandle(h)?.FindAllBuildCache(TreeScope_Descendants, &self.want, &self.ask)?;
            for i in 0..l.Length()? {
                let e = l.GetElement(i)?;
                let (Ok(name), Ok(r), Some(kind)) = (e.CachedName(), e.CachedBoundingRectangle(), e.CachedControlType().ok().and_then(kind)) else { continue };
                let name = String::from_utf16_lossy(&name).split_whitespace().collect::<Vec<_>>().join(" ");
                // the task bar adds its own remarks: "T3 Code - 1 running window pinned"
                let name = if bar { let n = name.strip_suffix(" pinned").unwrap_or(&name); match n.rsplit_once(" - ") { Some((a, b)) if b.contains("running window") => a, _ => n }.to_string() } else { name };
                if name.is_empty() || r.right - r.left < 6 || r.bottom - r.top < 6 { continue; }
                // another window may lie over it
                let m = POINT { x: (r.left + r.right) / 2, y: (r.top + r.bottom) / 2 };
                if GetAncestor(WindowFromPoint(m), GA_ROOT) != h { continue; }
                let kind = if bar { BAR } else { kind };
                o.push(Thing { name, kind, b: [r.left, r.top, r.right, r.bottom] });
            }
        }
        Ok(())
    }
}

type Shelf = Arc<(Mutex<(u64, Vec<Thing>)>, Condvar)>;
pub struct Names { ask: Sender<u64>, shelf: Shelf, n: u64 }
impl Names {
    pub fn new() -> Res<Names> {
        let (ask, rx) = channel::<u64>();
        let shelf: Shelf = Default::default();
        let s = shelf.clone();
        std::thread::Builder::new().name("names".into()).spawn(move || {
            let Ok(r) = Reader::new() else { return };
            while let Ok(mut n) = rx.recv() {
                while let Ok(m) = rx.try_recv() { n = m; } // only the newest screen counts
                let v = r.read();
                *s.0.lock().unwrap() = (n, v);
                s.1.notify_all();
            }
        }).map_err(|e| e.to_string())?;
        Ok(Names { ask, shelf, n: 0 })
    }
    /// the screen has changed: read the list again, without waiting for it
    pub fn fresh(&mut self) { self.n += 1; let _ = self.ask.send(self.n); }
    /// the list of the last `fresh`, or nothing when it takes longer than this
    pub fn get(&self, wait: Duration) -> Option<Vec<Thing>> {
        let (g, _) = self.shelf.1.wait_timeout_while(self.shelf.0.lock().unwrap(), wait, |s| s.0 < self.n).unwrap();
        (g.0 >= self.n && self.n > 0).then(|| g.1.clone())
    }
}
