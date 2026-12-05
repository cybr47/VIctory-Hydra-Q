//! What ran, at the top of each run's log, so two runs of an A/B can be told
//! apart from their logs alone (docs/rig-5600-3060.md): the build (its git
//! revision, and whether the tree had changes), the monitor's size, the
//! `VICTORY_*` switches in effect once the F1 menu's file is applied, and how
//! much the cache folder already holds (a cold run starts with no translated
//! shaders). The output size, DLSS's render size and the swap chain's size
//! follow in their own lines (`display ...` on the console, `DLSS: upscaling
//! recorded` and `swap chain: made` in the log).

use std::path::Path;

/// The revision `build.rs` read from git (`unknown` outside a checkout).
const REVISION: &str = env!("VICTORY_GIT_REV");

/// Files and bytes under `dir`, counted up to `limit` entries (the shader
/// cache can hold tens of thousands): `None` when it cannot be read.
fn holds(dir: &Path, limit: usize) -> Option<(usize, u64, bool)> {
    let mut stack = vec![dir.to_path_buf()];
    let (mut files, mut bytes, mut seen) = (0usize, 0u64, 0usize);
    std::fs::read_dir(dir).ok()?;
    while let Some(d) = stack.pop() {
        for entry in std::fs::read_dir(&d).into_iter().flatten().flatten() {
            seen += 1;
            if seen > limit {
                return Some((files, bytes, true));
            }
            match entry.file_type() {
                Ok(t) if t.is_dir() => stack.push(entry.path()),
                Ok(_) => {
                    files += 1;
                    bytes += entry.metadata().map_or(0, |m| m.len());
                }
                Err(_) => {}
            }
        }
    }
    Some((files, bytes, false))
}

/// The `VICTORY_*` variables, sorted, as `NAME=value` joined by spaces.
fn switches() -> String {
    let mut all: Vec<(String, String)> = std::env::vars_os()
        .filter_map(|(k, v)| Some((k.into_string().ok()?, v.to_string_lossy().into_owned())))
        .filter(|(k, _)| k.starts_with("VICTORY_"))
        .collect();
    all.sort();
    all.into_iter().map(|(k, v)| format!("{k}={v}")).collect::<Vec<_>>().join(" ")
}

pub(super) fn log(cache_dir: &Path, console: &str, monitor: Option<(u32, u32)>) {
    let cache = match holds(cache_dir, 200_000) {
        Some((0, _, _)) => "empty (cold)".to_owned(),
        Some((files, bytes, more)) => {
            format!("{}{files} files, {} MB", if more { "over " } else { "" }, bytes >> 20)
        }
        None => "missing (cold)".to_owned(),
    };
    let monitor = monitor.map_or_else(|| "unknown".to_owned(), |(w, h)| format!("{w}x{h}"));
    victory_hle::log_info(&format!(
        "run header: victory {} revision {REVISION}, console {console}, monitor {monitor}, cache {} ({cache}), switches: {}",
        env!("CARGO_PKG_VERSION"),
        cache_dir.display(),
        switches()
    ));
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn counts_a_folders_files_and_calls_a_missing_one_cold() {
        let dir = tempfile::tempdir().unwrap();
        assert_eq!(holds(dir.path(), 10), Some((0, 0, false)));
        std::fs::create_dir(dir.path().join("a")).unwrap();
        std::fs::write(dir.path().join("a").join("x"), [0u8; 10]).unwrap();
        std::fs::write(dir.path().join("y"), [0u8; 5]).unwrap();
        assert_eq!(holds(dir.path(), 10), Some((2, 15, false)));
        assert_eq!(holds(dir.path(), 1).map(|h| h.2), Some(true));
        assert_eq!(holds(&dir.path().join("none"), 10), None);
    }
}
