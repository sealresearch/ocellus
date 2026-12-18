use ocellus::{file::File, find::Finder, net::Pic, speech::Brain};
use std::io::{Read, Write};
use std::time::Instant;

const HELP: &str = "ocellus \"open settings and turn on dark mode\"   do it
ocellus                                         listen: one request per line, see README
ocellus plan \"...\"                            only say the steps
ocellus find \"the search field\"               say where it is on the screen
ocellus mcp                                     eyes and hands for an AI agent such as Claude Code, see README
ocellus shot now.jpg                            the screen as a picture, for the first message to an agent: codex -i now.jpg \"...\"
ocellus bench                                   measure the speed here
options: --model file  --device n  --screen n  --dry (say where, do not touch)  --ready (read the screen whenever it changes)
Hold Escape or move the mouse to stop.";

fn main() {
    if let Err(e) = run() {
        // the process in front tells it to the agent
        if std::env::args().nth(1).as_deref() == Some("mcp-worker") { println!("{}", serde_json::json!({"fail": e})); }
        eprintln!("{e}");
        std::process::exit(1);
    }
}

fn run() -> Result<(), String> {
    let mut a: Vec<String> = std::env::args().skip(1).collect();
    let mut opt = |n: &str| -> Result<Option<String>, String> { Ok(match a.iter().position(|x| x == n) { Some(i) => { a.remove(i); if i >= a.len() { return Err(format!("{n} needs a value")); } Some(a.remove(i)) } None => None }) };
    let model = opt("--model")?.map(Ok).unwrap_or_else(|| { let p = std::env::current_exe().map_err(|e| e.to_string())?.with_file_name("model.bin"); Ok::<_, String>(p.to_string_lossy().into_owned()) })?;
    let num = |v: Option<String>| v.map(|v| v.parse::<usize>().map_err(|_| format!("{v} is not a number"))).transpose();
    let (device, screen) = (num(opt("--device")?)?.unwrap_or(0) as i32, num(opt("--screen")?)?);
    let mut flag = |n: &str| { let k = a.len(); a.retain(|x| x != n); a.len() < k };
    let (dry, ready) = (flag("--dry"), flag("--ready"));
    let l: Vec<&str> = a.iter().map(String::as_str).collect();
    if matches!(l.first(), Some(&("help" | "-h" | "--help"))) { println!("{HELP}"); return Ok(()); }
    #[cfg(any(windows, target_os = "linux"))]
    if l[..] == ["mcp"] { return ocellus::mcp::serve(std::env::args().skip(1).filter(|x| x != "mcp").collect()); }
    #[cfg(any(windows, target_os = "linux"))]
    if let ["shot", path] = l[..] { println!("{}", ocellus::mcp::shot(screen, path)?); return Ok(()); }
    let f = File::open(&model)?;
    match l[..] {
        ["plan", t] => { for s in Brain::new(&f)?.plan(t, false)? { println!("{}", s.json()); } Ok(()) }
        ["plans", path] => { // one request per line, for tests
            let mut b = Brain::new(&f)?;
            for l in std::fs::read_to_string(path).map_err(|e| e.to_string())?.lines() { let h: Vec<_> = b.heard(l)?.iter().map(|h| serde_json::json!([h.act, h.thing, h.to, h.text])).collect(); println!("{}", serde_json::json!({"heard": h, "plan": b.plan(l, false)?.iter().map(|s| s.json()).collect::<Vec<_>>()})); }
            Ok(())
        }
        ["test", tasks, out] => { let n = Finder::load(&f, device, 2040)?; drop(f); test(n, tasks, out) },
        ["bench"] => { let t = Instant::now(); let n = Finder::load(&f, device, 2040)?; drop(f); bench(n, t) }
        _ => desktop(f, device, screen, dry, ready, &l),
    }
}
#[cfg(not(any(windows, target_os = "linux")))]
fn desktop(_: File, _: i32, _: Option<usize>, _: bool, _: bool, _: &[&str]) -> Result<(), String> { Err(format!("the mouse and the screen work on Windows and Linux only\n{HELP}")) }
#[cfg(any(windows, target_os = "linux"))]
fn desktop(f: File, device: i32, screen: Option<usize>, dry: bool, ready: bool, l: &[&str]) -> Result<(), String> {
    use ocellus::{run::Hand, speech::Step};
    use serde_json::{json, Value};
    let mut h = Hand::new(Finder::load(&f, device, 2040)?, Brain::new(&f)?, screen, dry)?;
    drop(f); // 380 MB that nothing needs any more
    let say = |v: Value| { println!("{v}"); let _ = std::io::stdout().flush(); };
    let place = |h: &mut Hand, t: &str| -> Result<Value, String> { let a = std::mem::replace(&mut h.ahead, false); let r = h.look().and_then(|_| h.locate(t)); h.ahead = a; let p = r?; let ((x0, y0), (x1, y1)) = (h.at([p.area[0], p.area[1]]), h.at([p.area[2], p.area[3]])); Ok(json!({"find": t, "place": p.xy, "area": p.area, "box": [x0, y0, x1, y1], "sure": p.sure, "there": p.there(0.25)})) };
    match l {
        ["mcp-worker"] => return ocellus::mcp::work(h),
        ["find", t] => { say(place(&mut h, t)?); return Ok(()); }
        [t] => return h.run(t, &mut |v| say(v)).map(|_| ()),
        [] => {}
        _ => return Err(HELP.into()),
    }
    // Listen. A line is a request, or JSON: {"look":true} as soon as somebody starts to speak, {"do":"..."}, {"find":"..."}, {"plan":"..."}, {"stop":true}
    // {"do":[...]} does steps as "plan" gives them. {"tag":"name","at":[x,y]} tells what is at that place, to know it again; {"know":[...]} gives such things back
    // {"shot":true} gives a picture of the screen for a model that plans, {"steps":[...]} turns the steps of such a model ({"click":"save"}) into the form that "do" takes, and {"do":[...],"planned":true} gives up sooner on what is not there; "hasty" does that for the first step, and "after" is the step before it if this goes on where the last request ended. "more" says that this will happen, so it ends without waiting for what it opened
    // "id":7 comes back in everything that is said about that request
    let (tx, rx) = std::sync::mpsc::channel::<Value>();
    let stop = h.stop.clone();
    std::thread::spawn(move || for l in std::io::stdin().lines().map_while(Result::ok).filter(|l| !l.trim().is_empty()) {
        let v = serde_json::from_str::<Value>(&l).ok().filter(|v| v.is_object()).unwrap_or_else(|| json!({"do": l.trim()}));
        if v.get("stop").is_some() { stop.store(true, std::sync::atomic::Ordering::Relaxed); } else { stop.store(false, std::sync::atomic::Ordering::Relaxed); if tx.send(v).is_err() { break; } }
    });
    h.ahead = true;
    h.look()?;
    say(json!({"ready": true, "gpu": h.finder.net.info(), "screen": h.info()}));
    loop {
        let v = match rx.recv_timeout(std::time::Duration::from_millis(if ready { 100 } else { 3_600_000 })) {
            Ok(v) => v,
            Err(std::sync::mpsc::RecvTimeoutError::Timeout) => { if ready { h.look()?; } continue; }
            Err(_) => return Ok(()),
        };
        let s = |k: &str| v[k].as_str().map(str::to_string);
        let say = |mut o: Value| { if let Some(id) = v.get("id") { o["id"] = id.clone(); } say(o) };
        let r = if let Some(t) = s("do") { let r = h.run(&t, &mut |v| say(v)); let _ = h.look(); r.map(|n| json!({"done": true, "steps": n})) }
            else if let Some(l) = v["do"].as_array() {
                let usual = (h.patience, h.quiet, h.first);
                // somebody else can have a look at it if this is not there
                if v["hasty"] == json!(true) { h.first = 0.3; }
                (h.after, h.more) = (Step::read(&v["after"]), v["more"] == json!(true));
                if v["planned"] == json!(true) { (h.patience, h.quiet) = ocellus::mcp::PATIENCE; }
                let r = match l.iter().map(Step::read).collect::<Option<Vec<_>>>() { Some(l) if !l.is_empty() => h.go_through(&l, &mut |v| say(v)), _ => Err("these are not steps".into()) };
                (h.patience, h.quiet, h.first) = usual;
                // who plans these steps wants a picture now; the screen is read again once nothing is asked
                if v["planned"] != json!(true) && !h.more { let _ = h.look(); }
                r.map(|n| json!({"done": true, "steps": n}))
            }
            else if let Some(t) = s("tag") { match (v["at"][0].as_i64(), v["at"][1].as_i64()) { (Some(x), Some(y)) => h.tag(&t, x as i32, y as i32).map(|t| json!({"tag": t.json()})), _ => Err("at needs two numbers".into()) } }
            else if let Some(l) = v["know"].as_array() { h.known = l.iter().filter_map(ocellus::known::Tag::read).collect(); Ok(json!({"know": h.known.len()})) }
            else if let Some(t) = s("find") { place(&mut h, &t) }
            else if let Some(t) = s("plan") { h.brain.plan(&t, ocellus::desk::browsing()).map(|p| json!({"plan": p.iter().map(|s| s.json()).collect::<Vec<_>>()})) }
            else if v.get("shot").is_some() { ocellus::mcp::picture(&mut h).map(|p| json!({"shot": p})) }
            else if v.get("steps").is_some() { ocellus::mcp::steps(&v).map(|l| json!({"plan": l.iter().map(|s| s.json()).collect::<Vec<_>>()})) }
            else if v.get("look").is_some() { h.look().map(|n| json!({"look": n})) }
            else { Err("say do, find, plan, look, shot, steps or stop".into()) };
        say(r.unwrap_or_else(|e| json!({"done": false, "error": e})));
    }
}
/// tasks: u32 w, h, n, text[n], rgb[w*h*3], one after the other -> one JSON line each
fn test(mut f: Finder, tasks: &str, out: &str) -> Result<(), String> {
    eprintln!("{}", f.net.info());
    if let Ok(t) = std::env::var("SKIP") { f.net.skip = t.parse().ok(); }
    let e = |e: std::io::Error| e.to_string();
    let (mut r, mut o) = (std::io::BufReader::new(std::fs::File::open(tasks).map_err(e)?), std::io::BufWriter::new(std::fs::File::create(out).map_err(e)?));
    let mut h = [0u8; 12];
    while r.read_exact(&mut h).is_ok() {
        let u = |i: usize| u32::from_le_bytes(h[i * 4..][..4].try_into().unwrap()) as usize;
        let (w, hh, n) = (u(0), u(1), u(2));
        let (mut t, mut p) = (vec![0u8; n], vec![0u8; w * hh * 3]);
        r.read_exact(&mut t).map_err(e)?;
        r.read_exact(&mut p).map_err(e)?;
        let t = String::from_utf8_lossy(&t).into_owned();
        let t0 = Instant::now();
        if std::env::var("TRACE").is_ok() { f.net.trace = Some(Default::default()); }
        if std::env::var("READY").is_ok() { f.prepare(&Pic { w, h: hh, ch: 3, data: &p })?; } else { f.read(&Pic { w, h: hh, ch: 3, data: &p })?; }
        f.net.sync()?;
        let t1 = Instant::now();
        if std::env::var("DUMP").is_ok() { // states of the question, keys of the first cells: to compare with the original network
            let q = f.question(&t);
            let h = f.net.ask(&[q])?.0;
            if let Some(t) = &f.net.trace { // raw numbers, one file per mark
                for (k, v) in t.borrow().iter().enumerate() { std::fs::write(format!("{out}.{k:02}"), v.iter().flat_map(|x| x.to_le_bytes()).collect::<Vec<u8>>()).map_err(e)?; }
                return Ok(());
            }
            writeln!(o, "{}", serde_json::json!({"h": h, "k": f.net.keys(&(0..64).collect::<Vec<_>>())?})).map_err(e)?;
            continue;
        }
        let a = f.find(&[&t])?.remove(0);
        let t2 = Instant::now();
        let b = f.write(&[&t])?.remove(0);
        let t3 = Instant::now();
        let mut c: Vec<[f32; 2]> = a.top.iter().take(8).map(|x| x.0).collect();
        c.push(b.xy);
        let l = f.weigh(&t, &c)?;
        let t4 = Instant::now();
        let z = f.locate(&Pic { w, h: hh, ch: 3, data: &p }, &t)?;
        let t5 = Instant::now();
        let mut more = vec![];
        if std::env::var("MORE").is_ok() { // other looks, to find out which help
            let pic = Pic { w, h: hh, ch: 3, data: &p };
            let far = |x: &[f32; 2]| ((x[0] - a.xy[0]) * w as f32).abs() > 40. || ((x[1] - a.xy[1]) * hh as f32).abs() > 24.;
            let other = a.top.iter().map(|x| x.0).find(far).unwrap_or(a.xy);
            f.net.at = 1;
            for (c, size, zoom) in [(a.xy, 683. * 384., 2.), (other, 683. * 384., 2.), (a.xy, 480. * 270., 3.), (a.xy, 960. * 540., 1.5), (b.xy, 683. * 384., 2.), ([0.5, 0.5], 1e9, 1.)] {
                let keep = f.net.skip;
                if size > 1e8 { f.net.skip = if keep.is_some() { None } else { Some(2) }; }
                let k = f.closer(&pic, c, size, zoom)?;
                let r = f.find(&[&t])?.remove(0);
                f.net.skip = keep;
                let back = |v: [f32; 2]| [k[0] + v[0] * k[2], k[1] + v[1] * k[3]];
                more.push(serde_json::json!({"xy": back(r.xy), "sure": r.sure, "none": r.none, "top": r.top.iter().take(8).map(|x| { let y = back(x.0); [y[0], y[1], x.1] }).collect::<Vec<_>>()}));
            }
            f.net.at = 0;
        }
        if std::env::var("PARTS").is_ok() { // the answer on every part that was read ahead, to find the best way to combine looks
            for (z, k) in f.every(&t)? { more.push(serde_json::json!([z.xy[0], z.xy[1], z.sure, z.none, k[0], k[1], k[2], k[3]])); }
        }
        let ms = |a: Instant, b: Instant| (b - a).as_secs_f64() * 1e3;
        writeln!(o, "{}", serde_json::json!({"point": a.xy, "area": a.area, "sure": a.sure, "none": a.none, "top": a.top.iter().map(|x| [x.0[0], x.0[1], x.1]).collect::<Vec<_>>(), "digits": b.xy, "dsure": b.sure, "dnone": b.none, "weigh": l, "place": z.xy, "psure": z.sure, "pnone": z.none, "looks": f.trail, "more": more, "ms": [ms(t0, t1), ms(t1, t2), ms(t2, t3), ms(t3, t4), ms(t4, t5)]})).map_err(e)?;
    }
    Ok(())
}
fn bench(mut f: Finder, t: Instant) -> Result<(), String> {
    println!("loaded in {:.2} s, {}", t.elapsed().as_secs_f64(), f.net.info());
    for (w, h, empty) in [(1366, 768, 0), (1366, 768, 4), (1920, 1080, 0), (1920, 1080, 3), (1920, 1080, 5), (2560, 1440, 0), (2560, 1440, 5)] {
        // noise, with so many empty tiles out of ten
        let p: Vec<u8> = (0..w * h * 4).map(|i| if (i / 4 % w / 40 * 7 + i / 4 / w / 40 * 3) % 10 < empty { 200 } else { (i * 7919 >> 5) as u8 }).collect();
        f.net.skip = Some(2);
        let (mut a, mut b, mut c) = (vec![], vec![], vec![]);
        for _ in 0..40 {
            let t0 = Instant::now();
            f.read(&Pic { w, h, ch: 4, data: &p })?;
            f.net.sync()?;
            let t1 = Instant::now();
            f.find(&["Click the \"Sign in\" button in the top right corner"])?;
            let t2 = Instant::now();
            f.find(&["Click the \"Sign in\" button in the top right corner"; 8])?;
            a.push((t1 - t0).as_secs_f64() * 1e3);
            b.push((t2 - t1).as_secs_f64() * 1e3);
            c.push(t2.elapsed().as_secs_f64() * 1e3);
        }
        for v in [&mut a, &mut b, &mut c] { v.sort_by(f64::total_cmp); }
        if std::env::var("PROF").is_ok() {
            let (mut x, mut y) = (vec![], vec![]);
            for _ in 0..40 {
                let t0 = Instant::now();
                let q = f.question("Click the \"Sign in\" button in the top right corner");
                let (hs, n) = f.net.ask(&[q.clone()])?;
                let t1 = Instant::now();
                let r: Vec<&[f32]> = vec![&hs[(q.len() - 1) * ocellus::net::D..][..ocellus::net::D]];
                let _ = n; f.points(&r)?;
                x.push((t1 - t0).as_secs_f64() * 1e3); y.push(t1.elapsed().as_secs_f64() * 1e3);
            }
            x.sort_by(f64::total_cmp); y.sort_by(f64::total_cmp);
            println!("  ask {:.2} ms, points {:.2} ms", x[20], y[20]);
            let (x, y) = f.net.issue()?; println!("  launching {x:.2} ms, done after {y:.2} ms");
            if w == 1366 && empty == 0 && std::env::var("PROF").as_deref() == Ok("2") { let mut tot = 0.; for (n, ms, c) in f.net.profile(1)? { tot += ms; println!("    read: {n:28} {c:4} x  {ms:.3} ms"); } println!("    read total {tot:.2} ms"); }
            if w == 1366 && empty == 0 { let mut tot = 0.; for (n, us) in f.net.profile2()? { tot += us; println!("    {n:50} {us:7.1} us"); } println!("    sum of kinds {tot:.0} us"); }
            { // the GPU pointer head against the CPU one
                let t = ["Click the \"Sign in\" button in the top right corner", "search", "the third tab from the left in the browser window"];
                let (a, b) = (f.find(&t)?, f.find_cpu(&t)?);
                for (a, b) in a.iter().zip(&b) { println!("  gpu {:?} {:.4} {:.4} | cpu {:?} {:.4} {:.4}", a.xy, a.sure, a.none, b.xy, b.sure, b.none); }
                let (mut x, mut y) = (vec![], vec![]);
                for _ in 0..40 { let t0 = Instant::now(); f.find(&t[..1])?; x.push(t0.elapsed().as_secs_f64() * 1e3); let t0 = Instant::now(); f.find_cpu(&t[..1])?; y.push(t0.elapsed().as_secs_f64() * 1e3); }
                x.sort_by(f64::total_cmp); y.sort_by(f64::total_cmp);
                println!("  one look: gpu head {:.2} ms, cpu head {:.2} ms", x[20], y[20]);
            }
            // the same answers as the old kernels?
            for k in [1usize, 8] {
                let q: Vec<Vec<u32>> = (0..k).map(|j| f.question(["Click the \"Sign in\" button in the top right corner", "search", "the third tab from the left in the browser window"][j % 3])).collect();
                let a = f.net.ask(&q)?.0;
                f.net.slow = true; f.net.forget();
                let b = f.net.ask(&q)?.0;
                f.net.slow = false; f.net.forget();
                let (mut d, mut m) = (0f32, 0f32);
                for (x, y) in a.iter().zip(&b) { d = d.max((x - y).abs()); m = m.max(y.abs()); }
                println!("  {k} questions: largest difference {d:.4} of values up to {m:.1}");
            }
        }
        println!("{w}x{h}, {} of {} tiles: read {:.1} ms, one question {:.1} ms, eight {:.1} ms", f.net.seen[0].as_ref().unwrap().tiles.len(), f.net.seen[0].as_ref().map(|s| s.gw * s.gh).unwrap(), a[20], b[20], c[20]);
        // read ahead, then requests: on noise nothing is sure, so every request takes all three looks, the slowest case
        let pic = Pic { w, h, ch: 4, data: &p };
        let t0 = Instant::now();
        let parts = f.prepare(&pic)?;
        f.net.sync()?;
        let ready = t0.elapsed().as_secs_f64() * 1e3;
        let mut l = vec![];
        for k in 0..30 { let t0 = Instant::now(); f.locate(&pic, ["Click the \"Sign in\" button in the top right corner", "the search field", "close this window"][k % 3])?; l.push(t0.elapsed().as_secs_f64() * 1e3); }
        let looks = f.trail.len();
        l.sort_by(f64::total_cmp);
        println!("  read ahead ({parts} enlarged parts) {ready:.0} ms, then a request with {looks} looks {:.1} ms", l[15]);
    }
    Ok(())
}
