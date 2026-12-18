//! how long a look at the screen takes, and how long until the network has read it. Keeps nothing
use std::time::Instant;
fn main() -> Result<(), String> {
    #[cfg(windows)] {
        let mut s = ocellus::desk::Screen::open(None)?;
        let (mut new, mut old) = (vec![], vec![]);
        for _ in 0..300 { let t = Instant::now(); let n = s.grab()?; let d = t.elapsed().as_secs_f64() * 1e3; if n { &mut new } else { &mut old }.push(d); std::thread::sleep(std::time::Duration::from_millis(10)); }
        for v in [&mut new, &mut old] { v.sort_by(f64::total_cmp); }
        println!("{}x{} through {}: {} new pictures, median {:?} ms, worst {:?}; {} times nothing new, median {:?} ms; idle {:.0} s", s.w, s.h, s.how(), new.len(), new.get(new.len() / 2), new.last(), old.len(), old.get(old.len() / 2), ocellus::desk::idle());
        let t = Instant::now(); let r = s.rough(); println!("rough {} in {:.2} ms, not black: {}", r.len(), t.elapsed().as_secs_f64() * 1e3, r.iter().any(|&x| x > 0));
    }
    Ok(())
}
