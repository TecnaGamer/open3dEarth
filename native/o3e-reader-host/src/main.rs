#![forbid(unsafe_code)]
mod canonical;
mod site;

use brotli_decompressor::{BrotliDecompressStream, BrotliResult, BrotliState, StandardAlloc};
use o3e_reader::{
    container::MAX_OBJECT,
    digest::sha256,
    error::Code,
    tile::{Options, Tile},
};
use std::{
    env,
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    path::{Path, PathBuf},
    process::ExitCode,
};
use Error::*;

#[derive(Debug)]
enum Error {
    Usage,
    Integrity(&'static str),
    Unsupported(&'static str),
    Core(Code),
    Io(io::ErrorKind),
}

type Result<T> = std::result::Result<T, Error>;

impl From<io::Error> for Error {
    fn from(e: io::Error) -> Self {
        Io(e.kind())
    }
}
impl From<o3e_reader::error::Error> for Error {
    fn from(e: o3e_reader::error::Error) -> Self {
        Core(e.code)
    }
}

impl Error {
    fn report(self) -> ExitCode {
        let (status, class, detail) = match self {
            Usage => (
                2,
                "USAGE",
                "o3e-reader-host SITE AREA L_X_Y 0|2 OUT [--manifest HEX] [--frame sha256:HEX]"
                    .into(),
            ),
            Io(kind) => (3, "TRANSIENT", format!("{kind:?}")),
            Integrity(reason) => (4, "INTEGRITY", reason.to_owned()),
            Unsupported(reason) => (5, "UNSUPPORTED", reason.to_owned()),
            Core(code) => {
                let (status, class) = match code {
                    Code::Version | Code::RulesVersion | Code::Critical | Code::FrameError => {
                        (5, "UNSUPPORTED")
                    }
                    Code::Allocation => (3, "TRANSIENT"),
                    _ => (4, "INTEGRITY"),
                };
                (status, class, format!("{code:?} {}", code as u16))
            }
        };
        let _ = writeln!(io::stderr().lock(), "{class} {detail}");
        ExitCode::from(status)
    }
}

struct Request {
    site: PathBuf,
    area: String,
    id: String,
    layout: u8,
    output: PathBuf,
    manifest: Option<String>,
    frame: Option<String>,
}

impl Request {
    fn parse() -> Result<Self> {
        let mut args = env::args_os().skip(1);
        let mut next = || args.next().ok_or(Usage);
        let site = PathBuf::from(next()?).canonicalize()?;
        let area = next()?.into_string().map_err(|_| Usage)?;
        if area.is_empty()
            || !area
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-'))
        {
            return Err(Usage);
        }
        let id = next()?.into_string().map_err(|_| Usage)?;
        let layout = match next()?.to_str() {
            Some("0") => 0,
            Some("2") => 2,
            _ => return Err(Usage),
        };
        let output = PathBuf::from(next()?);
        let mut manifest = None;
        let mut frame = None;
        while let Some(flag) = args.next() {
            let value = args.next().ok_or(Usage)?.into_string().map_err(|_| Usage)?;
            match flag.to_str() {
                Some("--manifest") if manifest.is_none() => manifest = Some(value),
                Some("--frame") if frame.is_none() => frame = Some(value),
                _ => return Err(Usage),
            }
        }
        Ok(Self {
            site,
            area,
            id,
            layout,
            output,
            manifest,
            frame,
        })
    }

    // Only constants, the validated area and verified lowercase digests enter paths.
    fn read(&self, relative: &str) -> Result<Vec<u8>> {
        let mut path = self.site.clone();
        for part in relative.split('/') {
            path.push(part);
            if fs::symlink_metadata(&path)?.is_symlink() {
                return Err(Integrity("symlink"));
            }
        }
        if !path.is_file() {
            return Err(Integrity("file-type"));
        }
        let mut bytes = Vec::new();
        File::open(path)?
            .take(MAX_OBJECT as u64 + 1)
            .read_to_end(&mut bytes)?;
        if bytes.len() > MAX_OBJECT {
            return Err(Integrity("size"));
        }
        Ok(bytes)
    }

    fn decode(&self) -> Result<(String, Vec<u8>)> {
        let release = site::resolve(self)?;
        let object = &release.object;
        let stored = self.read(&format!(
            "objects/{}/{}.o3i.br",
            &object.sha[..2],
            object.sha
        ))?;
        if stored.len() != object.bytes || hex(&sha256(&stored)) != object.sha {
            return Err(Integrity("stored"));
        }
        let bytes = decompress(&stored, object.raw)?;
        let opts = Options {
            level: object.level,
            layout: self.layout,
            max_groups: if self.layout == 2 { 24 } else { 0 },
            limit: 524288,
            no_fac: false,
            origin: object.origin,
        };
        let (tile, info) = Tile::read_at(&bytes, &object.root, opts, &release.tables, object.xy)?;
        if (info.flags & 4 != 0) != object.origin.is_some() || (info.flags & 3 != 0) != object.geo {
            return Err(Integrity("classes"));
        }
        Ok((release.pin, tile.finish()?))
    }

    fn publish(&self, pin: &str, blob: &[u8]) -> Result<()> {
        let parent = self.output.parent().ok_or(Usage)?;
        let parent = if parent.as_os_str().is_empty() {
            Path::new(".")
        } else {
            parent
        };
        let parent = parent.canonicalize()?;
        if parent.starts_with(&self.site) {
            return Err(Usage);
        }
        let output = parent.join(self.output.file_name().ok_or(Usage)?);
        // Link a closed, complete file. Unlike rename, this cannot overwrite
        // another host's result, even if it appeared during the write.
        let tmp = parent.join(format!(".o3e-{}.tmp", std::process::id()));
        if tmp == output {
            return Err(Usage);
        }
        let mut f = OpenOptions::new().write(true).create_new(true).open(&tmp)?;
        let result = (|| -> Result<()> {
            f.write_all(blob)?;
            f.sync_all()?;
            drop(f);
            if pin != site::latest(self)? {
                return Err(Integrity("changed"));
            }
            Ok(fs::hard_link(&tmp, output)?)
        })();
        let _ = fs::remove_file(tmp);
        result
    }
}

fn hex(bytes: &[u8; 32]) -> String {
    use std::fmt::Write;
    let mut s = String::with_capacity(64);
    for b in bytes {
        write!(s, "{b:02x}").expect("string write");
    }
    s
}

fn decompress(stored: &[u8], raw: usize) -> Result<Vec<u8>> {
    let mut state = BrotliState::new_strict(
        StandardAlloc::default(),
        StandardAlloc::default(),
        StandardAlloc::default(),
    );
    let mut data = vec![0; raw];
    let mut remaining = stored.len();
    let mut available = data.len();
    let mut written = 0;
    let status = BrotliDecompressStream(
        &mut remaining,
        &mut 0,
        stored,
        &mut available,
        &mut written,
        &mut data,
        &mut 0,
        &mut state,
    );
    if !matches!(status, BrotliResult::ResultSuccess) || remaining != 0 || written != raw {
        return Err(Integrity("brotli"));
    }
    Ok(data)
}

fn run() -> Result<()> {
    let request = Request::parse()?;
    let (pin, blob) = request.decode()?;
    request.publish(&pin, &blob)?;
    writeln!(io::stdout().lock(), "{}", hex(&sha256(&blob)))?;
    Ok(())
}

fn main() -> ExitCode {
    match std::panic::catch_unwind(run).unwrap_or(Err(Core(Code::Panic))) {
        Ok(()) => ExitCode::SUCCESS,
        Err(err) => err.report(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exactly_one_complete_brotli_stream_of_the_declared_size() {
        let stream = b"\x0b\x01\x80abc\x03";
        assert_eq!(decompress(stream, 3).unwrap(), b"abc");
        for end in 0..stream.len() {
            assert!(decompress(&stream[..end], 3).is_err());
        }
        assert!(decompress(&stream.repeat(2), 3).is_err());
        assert!(decompress(stream, 2).is_err());
        assert!(decompress(stream, 4).is_err());
    }
}
