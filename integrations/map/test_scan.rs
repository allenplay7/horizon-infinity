//! Exercise the shipped scanner against a small, deterministic file service.
//! No game, real world directory, SDK or external crates are required.
use std::cell::{Cell, RefCell};

#[macro_export]
macro_rules! note {
    ($($t:tt)*) => {{ let _ = format_args!($($t)*); }}
}

mod log {
    pub use crate::note as info;
    pub use crate::note as warn;
}

#[derive(Default)]
struct State {
    scanned: bool,
    scan_pages: Vec<(String, Option<String>)>,
    scan_retries: usize,
    scan_missed: usize,
    scan_calls: usize,
    scan_peak_ms: u64,
    loose: Vec<String>,
    entries: usize,
}

#[derive(Debug)]
enum ConfigFileError { NotFound, Busy }

struct ConfigPath(String);

impl ConfigPath {
    fn new(s: &str) -> Result<Self, ConfigFileError> {
        Ok(Self(s.to_owned()))
    }
}

#[derive(PartialEq)]
enum ConfigEntryKind { Folder, File }
struct Stat { kind: ConfigEntryKind, len: u64 }
struct Entry { name: String, stat: Stat }

mod container {
    pub fn parse(kind: &str, name: &str) -> Option<()> {
        name.starts_with(&format!("{kind}.")).then_some(())
    }
}

#[derive(Default)]
struct Files {
    calls: Cell<usize>,
    failures: Cell<usize>,
    deleted: RefCell<Vec<String>>,
}

impl Files {
    fn list(&self, p: &ConfigPath, after: Option<&str>, limit: u32)
        -> Result<Vec<Entry>, ConfigFileError>
    {
        use ConfigEntryKind::{File, Folder};
        self.calls.set(self.calls.get() + 1);
        assert_eq!(limit, 16);
        let mut names = Vec::new();
        match p.0.as_str() {
            "worlds" => names.extend(["a", "b", "c"].map(|x| (x.to_owned(), Folder, 0))),
            "worlds/a" => names.extend((0..65).map(|x| (format!("t.{x:03}.0.bin"), File, 2048))),
            "worlds/b" => {
                if self.failures.get() > 0 {
                    self.failures.set(self.failures.get() - 1);
                    return Err(ConfigFileError::Busy);
                }
                names.extend([("r.0.0.bin".into(), File, 6), ("r.1.0.bin".into(), File, 7)]);
            }
            _ => return Err(ConfigFileError::NotFound),
        }
        Ok(names.into_iter()
            .filter(|(name, _, _)| after.is_none_or(|a| name.as_str() > a))
            .take(limit as usize)
            .map(|(name, kind, len)| Entry { name, stat: Stat { kind, len } })
            .collect())
    }

    fn delete(&self, p: &ConfigPath) -> Result<(), ConfigFileError> {
        self.deleted.borrow_mut().push(p.0.clone());
        Ok(())
    }
}

trait ClientHost {
    fn millis(&self) -> u64;
    fn data_files(&self) -> &Files;
}

impl ClientHost for Files {
    fn millis(&self) -> u64 { self.calls.get() as u64 }
    fn data_files(&self) -> &Files { self }
}

include!("scan.rs");

fn main() {
    for faults in [0, 1, 2, 3, 100] {
        let host = Files::default();
        host.failures.set(faults);
        let mut state = State::default();
        while !state.scanned {
            let n = host.calls.get();
            assert!(n < 32, "scan failed to finish");
            scan_page(&host, &mut state);
            assert_eq!(host.calls.get(), n + 1);
        }
        assert_eq!(state.scan_peak_ms, 1);
        assert_eq!(state.scan_missed, usize::from(faults >= 3));
        let expected: Vec<_> = (0..65).map(|x| format!("worlds/a/t.{x:03}.0.bin")).collect();
        assert_eq!(state.loose, expected);
        assert_eq!(state.entries, if faults >= 3 { 68 } else { 69 });
        if faults < 3 {
            assert_eq!(&*host.deleted.borrow(), &["worlds/b/r.0.0.bin"]);
        } else {
            assert!(host.deleted.borrow().is_empty());
        }
    }
}
