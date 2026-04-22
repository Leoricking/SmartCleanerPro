use std::fs;
use std::path::Path;

fn scan_dir(path: &Path) {
    if let Ok(entries) = fs::read_dir(path) {
        for entry in entries {
            if let Ok(entry) = entry {
                let path = entry.path();

                if path.is_dir() {
                    scan_dir(&path);
                } else {
                    if let Ok(metadata) = fs::metadata(&path) {
                        println!("{}|{}", path.display(), metadata.len());
                    }
                }
            }
        }
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let target = &args[1];

    scan_dir(Path::new(target));
}