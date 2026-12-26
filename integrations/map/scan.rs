/// Horizon Infinity: keep the original migration rules but visit one page per tick.
/// A large collection of other worlds must not consume the current hook budget.
fn scan_page(host: &dyn ClientHost, s: &mut State) {
    const PAGE: usize = 16;
    if s.scan_calls == 0 {
        s.scan_pages.push(("worlds".into(), None));
    }
    let start = host.millis();
    if let Some((folder, after)) = s.scan_pages.pop() {
        s.scan_calls += 1;
        match ConfigPath::new(&folder).and_then(|path| host.data_files().list(&path, after.as_deref(), PAGE as _)) {
            Err(ConfigFileError::NotFound) => { s.scan_retries = 0; }
            Err(err) => {
                if s.scan_retries < 2 {
                    s.scan_retries += 1;
                    s.scan_pages.push((folder, after));
                } else {
                    s.scan_missed += 1;
                    s.scan_retries = 0;
                    log::warn!("chunkmap: incomplete folder scan after retries: {err:?}");
                }
            }
            Ok(page) => {
                s.scan_retries = 0;
                if let Some(last) = page.last() {
                    // An API page can be short. An empty page means the directory is done.
                    s.scan_pages.push((folder.clone(), Some(last.name.clone())));
                }
                s.entries += page.len();
                for e in &page {
                    let path = format!("{folder}/{}", e.name);
                    if e.stat.kind == ConfigEntryKind::Folder {
                        s.scan_pages.push((path, None));
                    } else if container::parse("t", &e.name).is_some() {
                        s.loose.push(path);
                    } else if container::parse("r", &e.name).is_some() && e.stat.len <= 6 {
                        if let Ok(path) = ConfigPath::new(&path) {
                            if host.data_files().delete(&path).is_ok() {
                                s.entries -= 1;
                            }
                        }
                    }
                }
            }
        }
    }
    s.scan_peak_ms = s.scan_peak_ms.max((host.millis() - start) as u64);
    if s.scan_pages.is_empty() {
        s.scanned = true;
        if s.scan_missed > 0 {
            log::warn!("chunkmap: folder scan incomplete: {} pages skipped", s.scan_missed);
            return;
        }
        log::info!("chunkmap: folder scan ready: {} entries, {} pages, longest {} ms, {} loose files left",
            s.entries, s.scan_calls, s.scan_peak_ms, s.loose.len());
    }
}
