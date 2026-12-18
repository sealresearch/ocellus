//! Programs of this computer: which window belongs to which, bringing one to the front, starting one by the name Windows keeps for it. Windows only.
use crate::desk::{nap, strike};
use windows::core::{w, BOOL, HSTRING, PCWSTR, PWSTR};
use windows::Win32::Foundation::{CloseHandle, HWND, LPARAM, WPARAM};
use windows::Win32::Graphics::Dwm::{DwmGetWindowAttribute, DWMWA_CLOAKED};
use windows::Win32::Storage::{EnhancedStorage::PKEY_AppUserModel_ID, Packaging::Appx::GetApplicationUserModelId};
use windows::Win32::System::{Com::{CoInitializeEx, COINIT_MULTITHREADED}, Threading::*};
use windows::Win32::UI::{Shell::{AssocQueryStringW, PropertiesSystem::{IPropertyStore, SHGetPropertyStoreForWindow}, ShellExecuteW, ASSOCF_NONE, ASSOCSTR_EXECUTABLE}, WindowsAndMessaging::*};

/// windows that a person would see in the task bar, front first
fn windows() -> Vec<HWND> {
    unsafe extern "system" fn each(h: HWND, l: LPARAM) -> BOOL {
        unsafe {
            let mut hidden = 0u32;
            let _ = DwmGetWindowAttribute(h, DWMWA_CLOAKED, &mut hidden as *mut _ as *mut _, 4);
            let tool = GetWindowLongW(h, GWL_EXSTYLE) as u32 & WS_EX_TOOLWINDOW.0 != 0;
            if IsWindowVisible(h).as_bool() && hidden == 0 && !tool && GetWindowTextLengthW(h) > 0 && GetWindow(h, GW_OWNER).map_or(true, |o| o.is_invalid()) { (*(l.0 as *mut Vec<HWND>)).push(h); }
        }
        true.into()
    }
    let mut v: Vec<HWND> = vec![];
    unsafe { let _ = EnumWindows(Some(each), LPARAM(&mut v as *mut _ as isize)); }
    v
}
/// the name that Windows groups this window under, if it has one, and the file of its program
fn whose(h: HWND) -> (String, String) {
    unsafe {
        let mut id = SHGetPropertyStoreForWindow::<IPropertyStore>(h).and_then(|s| s.GetValue(&PKEY_AppUserModel_ID)).map(|v| v.to_string()).unwrap_or_default();
        let (mut p, mut b, mut n) = (0u32, [0u16; 1024], 1024u32);
        GetWindowThreadProcessId(h, Some(&mut p));
        let Ok(q) = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, false, p) else { return (id, String::new()) };
        let exe = if QueryFullProcessImageNameW(q, PROCESS_NAME_WIN32, PWSTR(b.as_mut_ptr()), &mut n).is_ok() { String::from_utf16_lossy(&b[..n as usize]) } else { String::new() };
        if id.is_empty() {
            let mut n = b.len() as u32;
            if GetApplicationUserModelId(q, &mut n, Some(PWSTR(b.as_mut_ptr()))).is_ok() { id = String::from_utf16_lossy(&b[..(n as usize).saturating_sub(1)]); }
        }
        let _ = CloseHandle(q);
        (id, exe)
    }
}
/// Whether a window that says `own` is of the program that the start menu calls `id`. Browsers put the name of the profile behind it, and take some letters out of the middle if it gets too long
fn same(id: &str, own: &str) -> bool {
    let (id, own) = (id.to_lowercase(), own.to_lowercase());
    if own == id || own.starts_with(&format!("{id}.")) { return true; }
    let (a, b): (Vec<&str>, Vec<&str>) = (id.split('.').collect(), own.split('.').collect());
    // an app made of a web page is another program
    if own.contains("_crx_") || b.len() <= a.len() || a.len() < 2 { return false; }
    a.iter().zip(&b).all(|(a, b)| a == b || b.len() >= 16 && b.len() < a.len() && {
        let front = a.bytes().zip(b.bytes()).take_while(|(x, y)| x == y).count();
        let back = a.bytes().rev().zip(b.bytes().rev()).take_while(|(x, y)| x == y).count();
        front + back >= b.len()
    })
}
/// the window in front, if it is one that a person would see in the task bar
pub fn front() -> Option<isize> { let f = unsafe { GetForegroundWindow() }; windows().contains(&f).then_some(f.0 as isize) }
/// Whether the program in file `own` is a helper of the one in file `exe`, which shows its windows for it: Steam and Discord do that
fn helps(exe: &str, own: &str) -> bool {
    let (exe, own) = (exe.to_lowercase(), own.to_lowercase());
    let Some((folder, _)) = exe.rsplit_once('\\') else { return false };
    folder.split('\\').count() > 2 && !folder.starts_with("c:\\windows") && !own.contains("\\steamapps\\") && own.strip_prefix(folder).is_some_and(|o| o.starts_with('\\') && o.matches('\\').count() > 1)
}
/// The front window of the program with this id or, for a window that says no id, with this file
pub fn window(id: &str, exe: &str) -> Option<isize> {
    unsafe { let _ = CoInitializeEx(None, COINIT_MULTITHREADED); }
    let exe = if id == "Microsoft.Windows.Explorer" { "C:\\Windows\\explorer.exe" } else { exe };
    let l: Vec<_> = windows().into_iter().map(|h| (h, whose(h))).collect();
    let own = l.iter().find(|(_, (i, e))| if i.is_empty() { !exe.is_empty() && e.eq_ignore_ascii_case(exe) } else { same(id, i) });
    own.or_else(|| l.iter().find(|(_, (_, e))| helps(exe, e))).map(|(h, _)| h.0 as isize)
}
/// left, top, right, bottom of a window on the desktop
pub fn area(h: isize) -> Option<[i32; 4]> { let mut r = Default::default(); unsafe { GetWindowRect(HWND(h as *mut _), &mut r) }.ok()?; Some([r.left, r.top, r.right, r.bottom]) }
/// Waits until the program takes what is typed, at most this many milliseconds
pub fn awake(h: isize, ms: u32) -> bool { unsafe { SendMessageTimeoutW(HWND(h as *mut _), WM_NULL, WPARAM(0), LPARAM(0), SMTO_ABORTIFHUNG, ms, None).0 != 0 } }
pub fn in_front(h: isize) -> bool { unsafe { GetForegroundWindow().0 as isize == h } }
/// brings a window to the front, also when it is folded away
pub fn bring(h: isize) -> bool {
    let w = HWND(h as *mut _);
    unsafe {
        if IsIconic(w).as_bool() { let _ = ShowWindow(w, SW_RESTORE); }
        for k in 0..6 {
            if in_front(h) { return true; }
            // Windows keeps the front for the program that somebody uses. While Alt is down it lets go
            if k == 1 { let _ = strike(&["alt".into()]); }
            if !SetForegroundWindow(w).as_bool() || k > 1 { SwitchToThisWindow(w, true); }
            nap(40);
        }
    }
    in_front(h)
}
/// starts a program by the id from the list of programs in the start menu
pub fn start(id: &str) -> bool { unsafe { ShellExecuteW(None, w!("open"), &HSTRING::from(format!("shell:AppsFolder\\{id}")), PCWSTR::null(), PCWSTR::null(), SW_SHOWNORMAL).0 as usize > 32 } }
/// the file of the program that opens web pages here
pub fn browser() -> Option<String> {
    let (mut b, mut n) = ([0u16; 1024], 1024u32);
    unsafe { AssocQueryStringW(ASSOCF_NONE, ASSOCSTR_EXECUTABLE, w!("https"), w!("open"), Some(PWSTR(b.as_mut_ptr())), &mut n).ok().ok()?; }
    let s = String::from_utf16_lossy(&b[..(n as usize).saturating_sub(1)]);
    (!s.is_empty()).then_some(s)
}

#[cfg(test)]
mod tests {
    #[test]
    fn knows_its_own_windows() {
        let h = "Helium.64MHG6Y5U2WHHNXBLJTVUDOAP4";
        for own in [h, "helium.64mhg6y5u2whhnxbljtvudoap4", "Helium.64MHG6Y5U2WHHNXBLJTVUDOAP4.UserData.Profile3", "Helium.64MHG6Y5WHHNXBLJTVUDOAP4.UserData.Profile3"] { assert!(super::same(h, own), "{own}"); }
        for own in ["Helium", "Helium._crx_abcdefghijklmnopqrst.UserData", "Helium.Other.UserData.Profile3", "Chrome.64MHG6Y5U2WHHNXBLJTVUDOAP4.UserData", ""] { assert!(!super::same(h, own), "{own}"); }
        assert!(super::same("Chrome", "Chrome.UserData.Profile1") && !super::same("Microsoft.Word", "Microsoft.Excel.x"));
    }
    #[test]
    fn knows_helpers() {
        let steam = r"C:\Program Files (x86)\Steam\Steam.exe";
        assert!(super::helps(steam, r"C:\Program Files (x86)\Steam\bin\cef\cef.win64\steamwebhelper.exe"));
        for own in [r"C:\Program Files (x86)\Steam\steamapps\common\Game\game.exe", r"C:\Program Files (x86)\Steam\other.exe", r"C:\Program Files (x86)\SteamVR\bin\vr.exe"] { assert!(!super::helps(steam, own), "{own}"); }
        assert!(!super::helps(r"C:\Windows\System32\cmd.exe", r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe") && !super::helps("", "c:\\x\\y\\z.exe"));
    }
    /// which programs the windows on this desktop say they belong to
    #[test]
    #[ignore]
    fn tells_whose_windows() {
        unsafe { let _ = super::CoInitializeEx(None, super::COINIT_MULTITHREADED); }
        let t = std::time::Instant::now();
        let l: Vec<_> = super::windows().into_iter().map(super::whose).collect();
        println!("{:?}", t.elapsed());
        for (id, exe) in l { println!("{id} <- {exe}"); }
        // ID and EXE: a program from the start menu
        let of = |k: &str| std::env::var(k).unwrap_or_default();
        let t = std::time::Instant::now();
        println!("{} is open: {} {:?}", of("ID"), super::window(&of("ID"), &of("EXE")).is_some(), t.elapsed());
    }
}
