//! Two opinions about where a thing is: what the network sees, and the names that programs give their controls. The list knows buttons that show only an icon; the network knows everything that has no name there.
use crate::find::Place;

/// a control with the name its program gives it. Windows only, see names.rs
#[derive(Clone, Debug, PartialEq)]
pub struct Thing {
    pub name: String,
    /// "button", "field", ... as a person would call it
    pub kind: &'static str,
    /// left, top, right, bottom in pixels of the desktop
    pub b: [i32; 4],
}
/// the kind of everything in the task bar
pub const BAR: &str = "taskbar button";
/// With a list that does not know the thing, this chance that it is missing is enough not to click
const DOUBT: f32 = 0.2;
/// a list with fewer things says little about what is missing
const FEW: usize = 8;
/// a worse fit than this is none: a name of twenty words has nearly every word in it
const LEAST: f32 = 0.3;
/// what somebody wants to do with the thing. Part of some names ("Open folder"), but a name need not have it
const VERBS: [&str; 14] = ["start", "open", "make", "go", "select", "choose", "pick", "see", "use", "turn", "switch", "get", "view", "give"];

const SMALL: [&str; 22] = ["the", "a", "an", "my", "this", "that", "on", "in", "of", "to", "for", "with", "at", "and", "please", "click", "press", "glass", "three", "button", "icon", "symbol"];
/// may stand in a request without being part of the name
const KINDS: [&str; 17] = ["field", "box", "bar", "tab", "link", "item", "menu", "checkbox", "option", "dropdown", "slider", "list", "browser", "app", "program", "window", "taskbar"];
/// other words for the same, the first stands for all
const SAME: [&[&str]; 22] = [
    &["toggle", "show", "hide", "collapse", "expand"],
    &["settings", "setting", "gear", "cog", "cogwheel", "preferences", "instellingen"], &["delete", "trash", "bin", "remove", "verwijderen"], &["search", "find", "magnifying", "magnifier", "zoeken"], &["close", "x", "cross", "dismiss", "sluiten"],
    &["new", "plus", "add", "create", "nieuw", "nieuwe", "toevoegen"], &["more", "dots", "ellipsis", "kebab", "meer"], &["home", "house", "start"], &["notifications", "notification", "bell", "alerts", "meldingen"], &["menu", "hamburger"], &["edit", "pencil", "bewerken"],
    &["profile", "account", "avatar"], &["maximize", "maximise", "maximaliseren"], &["minimize", "minimise", "minimaliseren"], &["volume", "sound", "speaker", "geluid"], &["network", "wifi", "internet", "netwerk"], &["bookmark", "favorite", "favourite", "star"],
    &["back", "previous", "terug", "vorige"], &["forward", "next", "volgende"], &["refresh", "reload", "vernieuwen"], &["terminal", "console"], &["attach", "paperclip", "attachment", "upload"],
];
fn cut(s: &str) -> Vec<String> { s.to_lowercase().split(|c: char| !c.is_alphanumeric()).filter(|w| !w.is_empty()).map(str::to_string).collect() }
fn same(a: &str, b: &str) -> bool {
    let of = |w: &str| SAME.iter().position(|l| l.contains(&w));
    of(a).is_some() && of(a) == of(b)
}
/// 1: the same word, 0.8: another word for it, 0: something else
fn alike(a: &str, b: &str) -> f32 {
    let one = |w: &str| w.strip_suffix('s').filter(|w| w.len() > 2).unwrap_or(w).to_string();
    if a == b || one(a) == one(b) { 1. } else if same(a, b) { 0.8 } else { 0. }
}
/// How well a request fits a name: 1 when it says just that, less with every word of the name that was not said, 0 when it asks for something the name does not have
pub fn fits(ask: &str, name: &str) -> f32 {
    let (ask, name) = (cut(ask), cut(name));
    let rest: Vec<&String> = ask.iter().filter(|w| !SMALL.contains(&w.as_str())).collect();
    // "the menu button": with nothing else said, the kind is the name
    let must: Vec<&String> = { let m: Vec<&String> = rest.iter().copied().filter(|w| !KINDS.contains(&w.as_str())).collect(); if m.is_empty() { rest.clone() } else { m } };
    let must: Vec<&String> = match must[..] { [v, _, ..] if VERBS.contains(&v.as_str()) => must[1..].to_vec(), _ => must };
    if must.is_empty() { return 0.; }
    let (mut sum, mut used) = (0., vec![false; name.len()]);
    for w in &must {
        let (k, v) = name.iter().enumerate().map(|(k, n)| (k, alike(w, n))).fold((0, 0.), |a, b| if b.1 > a.1 { b } else { a });
        if v == 0. { return 0.; }
        sum += v;
        used[k] = true;
    }
    // numbers in a name are counts and versions
    let extra = name.iter().zip(&used).filter(|(n, u)| !**u && !SMALL.contains(&n.as_str()) && !rest.contains(n) && !n.chars().all(|c| c.is_ascii_digit())).count();
    let f = sum / (must.len() + extra) as f32;
    // the rest of a name that begins with what was asked is mostly its state: "Update 0.1.17 ready to download"
    if used.iter().take(must.len()).all(|u| *u) { f.max(0.5 * sum / must.len() as f32) } else { f }
}

/// The answer of the network `p`, checked against the list. `to`: from pixels of the desktop to 0..1 of the screen that was read
pub fn settle(ask: &str, p: Place, l: &[Thing], to: impl Fn(i32, i32) -> [f32; 2]) -> Place {
    let area = |t: &Thing| { let (a, b) = (to(t.b[0], t.b[1]), to(t.b[2], t.b[3])); [a[0], a[1], b[0], b[1]] };
    let holds = |a: &[f32; 4]| a[0] <= p.xy[0] && p.xy[0] <= a[2] && a[1] <= p.xy[1] && p.xy[1] <= a[3];
    // a slider or a field is never a button; tabs and dropdowns often are, underneath
    let said = cut(ask);
    let said = |k: &str| said.iter().any(|w| w == k);
    let (slider, field, bar) = (said("slider"), said("field"), said("taskbar"));
    let fit = |t: &Thing| if bar && t.kind != BAR || slider && t.kind != "slider" || field && !matches!(t.kind, "field" | "dropdown") { 0. } else { fits(ask, &t.name) };
    let mut c: Vec<(f32, [f32; 4])> = l.iter().map(|t| (fit(t), area(t))).filter(|(f, a)| *f >= LEAST && a[0] >= 0. && a[1] >= 0. && a[2] <= 1. && a[3] <= 1.).collect();
    c.sort_by(|a, b| b.0.total_cmp(&a.0));
    let Some(&(best, _)) = c.first() else {
        // nobody knows the name: then a real doubt of the network counts
        return if l.len() >= FEW && p.none >= DOUBT { Place { none: p.none.max(0.5), ..p } } else { p };
    };
    // both say the same
    if let Some((f, a)) = c.iter().find(|(_, a)| holds(a)) { if *f >= best - 0.01 || best < 0.99 && p.there(0.7) { return Place { area: *a, sure: p.sure.max(0.5 + f / 2.), none: 0., ..p }; } }
    let top = c.iter().filter(|(f, _)| *f >= best - 0.01).count();
    // one control fits best: the surer of the two opinions counts
    let sure = 0.5 + best / 2.1;
    if top == 1 && !p.there(sure) {
        let a = c[0].1;
        return Place { xy: [(a[0] + a[2]) / 2., (a[1] + a[3]) / 2.], area: a, sure, none: 0. };
    }
    p
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn names() {
        for (ask, name, least, most) in [
            ("the Pull requests button", "Pull requests", 1., 1.), ("click pull request", "Pull requests", 1., 1.), ("the gear icon", "Settings", 0.79, 0.81), ("the magnifying glass", "Search", 0.79, 0.81), ("new thread in skydrive", "New thread in skydrive", 1., 1.),
            ("the new thread button", "New thread in skydrive", 0.6, 0.7), ("the trash icon", "Delete message", 0.3, 0.5), ("the update button", "Update 0.1.17-nightly.2026 ready to download", 0.5, 0.5), ("hide the sidebar", "Toggle main sidebar", 0.59, 0.61), ("the search field", "Search threads", 0.4, 0.6), ("the menu button", "Menu", 1., 1.), ("the file menu", "File", 1., 1.),
            ("the second result", "Results", 0., 0.), ("the save button", "Save as", 0.4, 0.6), ("the button", "Button", 0., 0.), ("the purple elephant", "Elephant", 0., 0.), ("helium browser", "Helium", 1., 1.), ("the helium window", "Helium", 1., 1.), ("the browser", "Helium", 0., 0.), ("helium in the taskbar", "Helium", 1., 1.), ("log out", "Log in", 0., 0.), ("start a new thread in china-app", "New thread in china-app", 1., 1.), ("open the folder", "Open folder", 1., 1.), ("start", "Start", 1., 1.), ("the reply button", "Ran a test with the save button, the reply button and many more words than that", 0., 0.15),
        ] { let f = fits(ask, name); assert!((least - 0.001..=most + 0.001).contains(&f), "{ask} | {name}: {f}"); }
    }
    #[test]
    fn opinions() {
        let t = |n: &str, b| Thing { name: n.into(), kind: "button", b };
        let mut l = vec![t("Issues", [0, 0, 10, 10]), t("Usage", [20, 0, 30, 10]), t("Copy", [40, 0, 50, 10]), t("Copy", [60, 0, 70, 10]), t("Save file", [80, 0, 90, 10])];
        let to = |x: i32, y: i32| [x as f32 / 100., y as f32 / 100.];
        let p = |x: f32, sure: f32, none: f32| Place { xy: [x, 0.05], area: [x, 0., x, 0.1], sure, none };
        let go = |ask: &str, q: Place, l: &[Thing]| { let r = settle(ask, q, l, to); (r.there(0.25), (r.xy[0] * 100.).round() as i32) };
        assert_eq!(go("the issues icon", p(0.95, 0.04, 0.9), &l), (true, 5)); // only the list knows it
        assert_eq!(go("the issues icon", p(0.95, 0.86, 0.0), &l), (true, 5)); // the network is wrong
        assert_eq!(go("the usage button", p(0.22, 0.6, 0.1), &l), (true, 22)); // both
        assert_eq!(go("the copy button", p(0.63, 0.5, 0.3), &l), (true, 63)); // two with that name: the network chooses
        assert_eq!(go("the save button", p(0.5, 0.9, 0.0), &l), (true, 50)); // the name fits only in part: the network is sure
        assert_eq!(go("the save button", p(0.5, 0.1, 0.8), &l), (true, 85));
        assert_eq!(go("the pay button", p(0.5, 0.6, 0.3), &l), (true, 50)); // a short list says little
        l.push(t("Volume 44%", [0, 80, 10, 90]));
        assert_eq!(go("the volume slider", p(0.5, 0.1, 0.7), &l).0, false); // that is a button
        assert_eq!(go("the volume icon", p(0.5, 0.1, 0.7), &l).0, true);
        l.push(t("Open in Files", [50, 80, 60, 90]));
        l.push(t("Files", [70, 80, 80, 90]));
        assert_eq!(settle("files", Place { xy: [0.55, 0.85], area: [0.; 4], sure: 0.83, none: 0. }, &l, to).xy[0], 0.75); // a whole name before a half one
        l.push(t("Helium", [80, 0, 90, 10]));
        l.push(Thing { kind: BAR, ..t("Helium", [40, 90, 50, 99]) });
        assert_eq!(go("helium in the taskbar", p(0.85, 0.7, 0.0), &l), (true, 45)); // a button in the window has the same name
        for k in 0..9 { l.push(t(&format!("row {k}"), [0, 50, 10, 60])); }
        assert_eq!(go("the pay button", p(0.5, 0.6, 0.3), &l).0, false); // nobody knows it
        assert_eq!(go("the pay button", p(0.5, 0.6, 0.1), &l), (true, 50));
    }
}
