//! Finds things on a screen. Reads the screen once, then answers any number of questions about it.
#![allow(clippy::excessive_precision, clippy::needless_range_loop, clippy::type_complexity)]
#[cfg(windows)]
pub mod apps;
#[cfg(windows)]
pub mod names;
pub mod called;
pub mod cuda;
pub mod daily;
#[cfg(windows)]
pub mod desk;
#[cfg(target_os = "linux")]
#[path = "desk_x11.rs"]
pub mod desk;
pub mod file;
pub mod find;
pub mod known;
#[cfg(any(windows, target_os = "linux"))]
pub mod mcp;
pub mod net;
#[cfg(any(windows, target_os = "linux"))]
pub mod run;
pub mod shot;
pub mod speech;
pub mod tok;
