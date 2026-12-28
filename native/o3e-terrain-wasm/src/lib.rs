//! The terrain decoder for the browser, `compiler/instr/js/terrain_worker.mjs`.
//! The page asks for room, writes a tile and its parent's posts there, calls
//! `decode` and reads the heights. One tile at a time.
use o3e_terrain::{decode, Error};
use std::sync::{Mutex, MutexGuard, PoisonError};

struct Room {
    tile: Vec<u8>,
    base: Vec<i32>,
    heights: Vec<i32>,
}
static ROOM: Mutex<Room> = Mutex::new(Room {
    tile: Vec::new(),
    base: Vec::new(),
    heights: Vec::new(),
});
/// More than any tile or parent needs. Larger requests are cut to this.
const MOST: usize = 1 << 22;

fn room() -> MutexGuard<'static, Room> {
    ROOM.lock().unwrap_or_else(PoisonError::into_inner)
}

/// Changes with the meaning of these functions.
#[no_mangle]
pub extern "C" fn terrain_abi() -> u32 {
    1
}

/// Where to write the bytes of a tile.
#[no_mangle]
pub extern "C" fn terrain_tile(bytes: usize) -> *mut u8 {
    let mut r = room();
    r.tile = vec![0; bytes.min(MOST)];
    r.tile.as_mut_ptr()
}

/// Where to write the parent's posts. 0 posts: a tile without a parent.
#[no_mangle]
pub extern "C" fn terrain_base(posts: usize) -> *mut i32 {
    let mut r = room();
    r.base = vec![0; posts.min(MOST)];
    r.base.as_mut_ptr()
}

/// The number of heights, or a negative number: see `code`.
#[no_mangle]
pub extern "C" fn terrain_decode() -> i32 {
    let r = &mut *room();
    let base = (!r.base.is_empty()).then_some(&r.base[..]);
    match decode(&r.tile, base) {
        Ok((_, h)) => {
            r.heights = h;
            r.heights.len() as i32
        }
        Err(e) => {
            r.heights.clear();
            code(e)
        }
    }
}

/// Where the heights lie, until the next call.
#[no_mangle]
pub extern "C" fn terrain_heights() -> *const i32 {
    room().heights.as_ptr()
}

fn code(e: Error) -> i32 {
    match e {
        Error::Short => -1,
        Error::Header => -2,
        Error::Base => -3,
        Error::Size => -4,
        Error::Range => -5,
        Error::Tail => -6,
    }
}
