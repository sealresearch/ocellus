//! Everyday commands that need no look at the screen: shortcuts ("open a new tab", "undo that") and searches on well-known sites. Surer and faster than finding a button.
use crate::speech::Step;
use regex_lite::Regex;
use std::sync::LazyLock;

/// where it makes sense
#[derive(Clone, Copy, PartialEq)]
enum At { Any, Web, Else }
use At::*;
const TABLE: [(&str, &str, At); 57] = [
    (r"(?:reload|refresh)(?: (?:the|this) (?:web ?)?(?:page|site|website|tab|screen)| it| that)?", "f5", Any),
    (r"(?:go|navigate|take me|move) back(?: (?:a|one) page| to the (?:previous|last) (?:page|site|website|screen))?", "alt left", Any),
    (r"(?:go|navigate|take me|move) forward(?: (?:a|one) page| to the next page)?", "alt right", Any),
    (r"(?:(?:open|make|start|create|give me) )?(?:up )?(?:a |another |one more )?new tab|open another tab", "ctrl t", Any),
    (r"(?:(?:open|make|start|create|give me) )?(?:up )?(?:a |another )?new window|open another window", "ctrl n", Any),
    (r"(?:open )?(?:up )?(?:a |another )?(?:new )?(?:incognito|private)(?: browsing)? (?:window|tab)", "ctrl shift n", Any),
    (r"(?:reopen|restore|bring back) (?:the |my )?(?:last |closed |last closed )?tab(?: i (?:just )?closed)?", "ctrl shift t", Any),
    (r"close (?:the |this |that |my )?(?:current |open )?tab", "ctrl w", Any),
    (r"(?:(?:go|switch|move|change) to (?:the |my )?)?next tab", "ctrl tab", Any),
    (r"(?:(?:go|switch|move|change) (?:back )?to (?:the |my )?)?previous tab", "ctrl shift tab", Any),
    (r"(?:go|switch|move) to (?:the |my )?last tab", "ctrl 9", Web),
    (r"(?:go|switch|move) to (?:the |my )?first tab", "ctrl 1", Web),
    (r"(?:go|switch|move) to (?:the |my )?second tab", "ctrl 2", Web),
    (r"(?:go|switch|move) to (?:the |my )?third tab", "ctrl 3", Web),
    (r"(?:go|switch|move) to (?:the |my )?fourth tab", "ctrl 4", Web),
    (r"(?:go to|click|click on|select|focus) (?:the |my )?(?:address|url|location) bar", "ctrl l", Web),
    (r"(?:bookmark|favorite) (?:this|the|that)(?: (?:web ?)?(?:page|site|website|tab))?|bookmark it", "ctrl d", Web),
    (r"zoom in(?: a (?:bit|little))?(?: more)?", "ctrl +", Any),
    (r"zoom out(?: a (?:bit|little))?(?: more)?", "ctrl -", Any),
    (r"reset (?:the )?zoom(?: level)?|zoom back to normal", "ctrl 0", Any),
    (r"(?:(?:make (?:it|this|that|the (?:video|window|page|browser|app))|go|enter|exit|leave|close|switch to|turn on|turn off|toggle) )?(?:the )?full ?screen(?: mode)?", "f11", Any),
    (r"(?:press|hit|push|strike) (?:the )?up arrow(?: key)?", "up", Any),
    (r"(?:press|hit|push|strike) (?:the )?down arrow(?: key)?", "down", Any),
    (r"(?:press|hit|push|strike) (?:the )?left arrow(?: key)?", "left", Any),
    (r"(?:press|hit|push|strike) (?:the )?right arrow(?: key)?", "right", Any),
    (r"minimi[sz]e (?:the |this |that |my )?(?:current )?(?:window|app|program|browser|it|this)", "win down", Any),
    (r"maximi[sz]e (?:the |this |that |my )?(?:current )?(?:window|app|program|browser|it|this)", "win up", Any),
    (r"(?:show|go to|show me|take me to) (?:me )?(?:the |my )?desktop|minimi[sz]e (?:everything|all(?: the| my)?(?: windows)?)", "win d", Any),
    (r"(?:switch|go|change) (?:back )?(?:to )?(?:the |my )?(?:other |previous |last |next )?(?:window|windows|app|apps|program)", "alt tab", Any),
    (r"(?:open|show|click|click on|press|hit|close)(?: up)? (?:the |my )?(?:start (?:menu|button)|windows (?:menu|button|icon|logo))", "win", Any),
    (r"(?:open|show|go to)(?: up)? (?:the |my )?(?:windows|taskbar) search|(?:click|click on) (?:the )?(?:search (?:icon|button|box|bar|field) in the taskbar|taskbar search)", "win s", Any),
    (r"(?:open|show|go to|click|click on)(?: me)?(?: up)? (?:the )?task view(?: button| icon)?|show (?:me )?all(?: my| the)? (?:open )?windows", "win tab", Any),
    (r"(?:open|show|check|click|click on)(?: me)?(?: up)? (?:the |my )?(?:notification cent(?:er|re)|(?:windows|system) notifications|(?:bell|notification icon) in the taskbar)", "win n", Any),
    (r"(?:open|show)(?: me)?(?: up)? (?:the )?quick settings", "win a", Any),
    (r"(?:open|go to|show)(?: me)?(?: up)? (?:the |my )?(?:windows|system|computer|pc) settings", "win i", Any),
    (r"(?:open|show)(?: me)?(?: up)? (?:the )?(?:emoji|emojis|emoji (?:menu|picker|panel|keyboard))", "win .", Any),
    (r"(?:snap|move|put) (?:the |this |that |my )?(?:window|app|browser|it|this) (?:to |on )?(?:the )?left(?: side)?", "win left", Any),
    (r"(?:snap|move|put) (?:the |this |that |my )?(?:window|app|browser|it|this) (?:to |on )?(?:the )?right(?: side)?", "win right", Any),
    (r"(?:open|show|start)(?: up)? (?:the )?task manager", "ctrl shift esc", Any),
    (r"undo(?: (?:that|this|it|the last (?:step|change|action|thing)|my last (?:step|change|action)))?", "ctrl z", Any),
    (r"redo(?: (?:that|this|it|the last (?:step|change|action)))?", "ctrl y", Any),
    (r"copy(?: (?:this|that|it|the (?:selected )?(?:text|selection)|the selected part))?(?: to (?:the|my) clipboard)?", "ctrl c", Any),
    (r"cut(?: (?:this|that|it|the (?:selected )?(?:text|selection)))?", "ctrl x", Any),
    (r"paste(?: (?:this|that|it|the text))?(?: (?:in )?(?:here|there))?", "ctrl v", Any),
    (r"select (?:all|everything)(?: (?:of )?the text| of it)?", "ctrl a", Any),
    (r"save (?:it|this|that|(?:the|this|my) (?:file|document|work|project))", "ctrl s", Else),
    (r"print(?: (?:it|this|that|(?:the|this|my) (?:web ?)?(?:page|file|document)))", "ctrl p", Any),
    (r"(?:take|make|grab) (?:a |one )?screen ?(?:shot|capture)(?: of (?:this|the screen|my screen))?", "win print_screen", Any),
    (r"(?:un)?mute(?: (?:the |my )?(?:sound|audio|volume|music|computer|pc|it))?|turn (?:off |on )?the sound(?: off| on)?", "mute", Any),
    (r"(?:turn|make) (?:the )?(?:volume|sound|music|it) (?:up|louder)|(?:turn|crank) up (?:the )?(?:volume|sound|music)|(?:volume up|louder)(?: please)?", "volume_up volume_up volume_up volume_up volume_up", Any),
    (r"(?:turn|make) (?:the )?(?:volume|sound|music|it) (?:up|louder) a (?:bit|little)|a (?:bit|little) louder", "volume_up volume_up", Any),
    (r"(?:turn|make) (?:the )?(?:volume|sound|music|it) (?:down|quieter|softer)|turn down (?:the )?(?:volume|sound|music)|(?:volume down|quieter|softer)(?: please)?", "volume_down volume_down volume_down volume_down volume_down", Any),
    (r"(?:turn|make) (?:the )?(?:volume|sound|music|it) (?:down|quieter|softer) a (?:bit|little)|a (?:bit|little) (?:quieter|softer)", "volume_down volume_down", Any),
    (r"(?:pause|resume|stop|continue|unpause)(?: playing)? (?:the |this |my )?(?:music|song|track|playback|audio)|play (?:the |my |some )?music", "play", Any),
    (r"(?:(?:play|go to) (?:the )?)?next (?:song|track)|skip (?:this |the |to the next )?(?:song|track)", "next_track", Any),
    (r"(?:(?:play|go to|go back to) (?:the )?)?(?:previous|last) (?:song|track)", "previous_track", Any),
    (r"(?:open|show)(?: me)? (?:the |my )?clipboard(?: history)?", "win v", Any),
];
/// where a search on a site ends up: names, its address, the address with the words behind it
const SEARCH: [(&str, &str, &str); 20] = [
    ("|google|", "google.com", "www.google.com/search?q="), ("|youtube|", "youtube.com", "www.youtube.com/results?search_query="), ("|amazon|", "amazon.com", "www.amazon.com/s?k="), ("|wikipedia|", "wikipedia.org", "en.wikipedia.org/w/index.php?search="),
    ("|reddit|", "reddit.com", "www.reddit.com/search/?q="), ("|github|", "github.com", "github.com/search?q="), ("|ebay|", "ebay.com", "www.ebay.com/sch/i.html?_nkw="), ("|bing|", "bing.com", "www.bing.com/search?q="), ("|duckduckgo|duck duck go|", "duckduckgo.com", "duckduckgo.com/?q="),
    ("|google maps|maps|", "maps.google.com", "www.google.com/maps/search/"), ("|google images|images|google image|", "images.google.com", "www.google.com/search?udm=2&q="), ("|spotify|", "open.spotify.com", "open.spotify.com/search/"), ("|twitch|", "twitch.tv", "www.twitch.tv/search?term="),
    ("|etsy|", "etsy.com", "www.etsy.com/search?q="), ("|imdb|", "imdb.com", "www.imdb.com/find/?q="), ("|pinterest|", "pinterest.com", "www.pinterest.com/search/pins/?q="), ("|stack overflow|stackoverflow|", "stackoverflow.com", "stackoverflow.com/search?q="), ("|walmart|", "walmart.com", "www.walmart.com/search?q="), ("|x|twitter|", "x.com", "x.com/search?q="), ("|youtube music|", "music.youtube.com", "music.youtube.com/search?q="),
];
static RULES: LazyLock<Vec<(Regex, Vec<String>, At)>> = LazyLock::new(|| TABLE.iter().map(|(p, k, a)| (Regex::new(&format!("^(?:{p})$")).unwrap(), k.split(' ').map(String::from).collect(), *a)).collect());
static JOINT: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)[,;.]?\s+(?:and then|and after that|and also|after that|then|and)\s+|[,;.]\s+").unwrap());
static LEAD: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^(?:(?:please|now|um+|uh+|okay|ok|hey|so|well|just|and|then|also|can you|could you|would you|will you|can we|i want you to|i want to|i would like to|i'd like to|i need to|let's|lets|go ahead and|quickly)[, ]+)+").unwrap());
static TAIL: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?:[, ]+(?:please|for me|now|again|thanks|thank you|right now|real quick|quickly))+$").unwrap());
static ONPAGE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^(?:find|look for|search for|search|look up) (?:the (?:word|words|text) )?(.+?) (?:on|in) (?:this|the) (?:web ?)?(?:page|document|text|file)$").unwrap());
static TEXT: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)\b(?:type|write|enter|say|reply|dictate|search|google|look up|look for|find|note|call it|name it|rename)\b").unwrap());

fn keys(k: &[&str]) -> Step { Step::Keys(k.iter().map(|k| k.to_string()).collect()) }
/// one command, if it is of this kind
pub fn command(c: &str, browsing: bool) -> Option<Vec<Step>> {
    let c = c.trim().trim_matches(|c: char| ".,;!?".contains(c)).to_lowercase().replace('\u{2019}', "'");
    let c = c.split_whitespace().collect::<Vec<_>>().join(" ");
    let c = LEAD.replace(&c, "");
    let c = TAIL.replace(&c, "");
    if let Some(m) = ONPAGE.captures(&c) { return Some(vec![keys(&["ctrl", "f"]), Step::Type(m[1].to_string()), keys(&["enter"])]); }
    RULES.iter().find(|(r, _, a)| (*a == Any || (*a == Web) == browsing) && r.is_match(&c)).map(|(_, k, _)| vec![Step::Keys(k.clone())])
}
pub enum Part { Words(String), Steps(Vec<Step>) }
/// takes the everyday commands out of a request; the words between them go to the tagger
pub fn split(text: &str, browsing: bool) -> Vec<Part> {
    let mut cut = vec![(0, 0)];
    cut.extend(JOINT.find_iter(text).map(|m| (m.start(), m.end())));
    cut.push((text.len(), text.len()));
    let (mut o, mut from, mut web) = (vec![], 0, browsing);
    for w in cut.windows(2) {
        let (a, b) = (w[0].1, w[1].0);
        let c = &text[a..b];
        // "search for copy and paste": one word behind something to type belongs to it
        let dictated = c.split_whitespace().count() < 2 && TEXT.is_match(&text[from..a]);
        if let Some(s) = (!dictated).then(|| command(c, web)).flatten() {
            if !text[from..w[0].0.max(from)].trim().is_empty() { o.push(Part::Words(text[from..w[0].0].to_string())); }
            if matches!(&s[..], [Step::Keys(k)] if k[0] == "ctrl" && ["t", "n"].contains(&k[k.len() - 1].as_str())) { web = true; }
            o.push(Part::Steps(s));
            from = w[1].1;
        }
    }
    if !text[from..].trim().is_empty() { o.push(Part::Words(text[from..].to_string())); }
    o
}
/// the page with the results, for a site by name or address
pub fn results(site: &str, words: &str) -> Option<String> {
    let s = site.trim().to_lowercase();
    let s = s.strip_prefix("the ").unwrap_or(&s);
    let s = s.strip_suffix(" website").or(s.strip_suffix(" site")).unwrap_or(s);
    let u = SEARCH.iter().find(|x| !s.is_empty() && (x.0.contains(&format!("|{s}|")) || x.1 == s || s.strip_prefix("www.") == Some(x.1)))?.2;
    let mut q = String::new();
    for b in words.trim().bytes() { match b { b' ' => q.push_str(if u.ends_with('/') { "%20" } else { "+" }), b'a'..=b'z' | b'A'..=b'Z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => q.push(b as char), b => q.push_str(&format!("%{b:02X}")) } }
    Some(format!("{u}{q}"))
}
/// can these be struck?
pub fn real(k: &[String]) -> bool {
    !k.is_empty() && k.iter().all(|k| k.chars().count() == 1 || "|ctrl|shift|alt|win|enter|esc|tab|space|backspace|delete|insert|home|end|page_up|page_down|up|down|left|right|caps_lock|print_screen|play|pause|mute|volume_up|volume_down|next_track|previous_track|".contains(&format!("|{k}|")) || k.strip_prefix('f').and_then(|n| n.parse::<u32>().ok()).is_some_and(|n| (1..=24).contains(&n)))
}

#[cfg(test)]
mod tests {
    use super::*;
    fn show(t: &str, web: bool) -> String { split(t, web).iter().map(|p| match p { Part::Words(w) => format!("[{w}]"), Part::Steps(s) => s.iter().map(|s| match s { Step::Keys(k) => k.join("+"), Step::Type(t) => format!("'{t}'"), _ => "?".into() }).collect::<Vec<_>>().join(" ") }).collect::<Vec<_>>().join(" ") }
    #[test]
    fn commands() {
        assert_eq!(show("um can you reload the page please", true), "f5");
        assert_eq!(show("Open a new tab and search for cat videos", false), "ctrl+t [search for cat videos]");
        assert_eq!(show("select all, copy and then go to the next tab and paste it here", true), "ctrl+a ctrl+c ctrl+tab ctrl+v");
        assert_eq!(show("search for copy and paste", true), "[search for copy and paste]");
        assert_eq!(show("click save and go back", true), "[click save] alt+left");
        assert_eq!(show("type go back and press enter", true), "[type go back and press enter]");
        assert_eq!(show("save the file", true), "[save the file]");
        assert_eq!(show("save the file", false), "ctrl+s");
        assert_eq!(show("find the word budget on this page", true), "ctrl+f 'budget' enter");
        assert_eq!(show("hit the up arrow and make the video full screen", true), "up f11");
        assert_eq!(show("open the start menu then open windows settings and snap it to the left", false), "win win+i win+left");
        assert_eq!(show("click the undo button", true), "[click the undo button]");
        assert_eq!(show("turn the volume up to fifty percent", true), "[turn the volume up to fifty percent]");
        assert_eq!(results("amazon", "red shoes & socks").unwrap(), "www.amazon.com/s?k=red+shoes+%26+socks");
        assert!(results("the sidebar", "x").is_none());
    }
}
