use walkdir::WalkDir;
use std::env;
use std::io::{self, Write};

fn main() {
    let args: Vec<String> = env::args().collect();

    if args.len() < 2 {
        eprintln!("usage: scanner <path>");
        return;
    }

    let target = &args[1];

    let stdout = io::stdout();
    let mut handle = stdout.lock();

    let mut count = 0;

    for entry in WalkDir::new(target).into_iter().filter_map(|e| e.ok()) {

        count += 1;

        if count % 100 == 0 {
            writeln!(handle, "PROGRESS|{}", count).unwrap();
            handle.flush().unwrap();
        }

        if entry.file_type().is_file() {
            if let Ok(meta) = entry.metadata() {
                let size = meta.len() as f64 / 1024.0 / 1024.0;
                writeln!(handle, "FILE|{}|{}", size, entry.path().display()).unwrap();
            }
        }
    }

    writeln!(handle, "DONE").unwrap();
}