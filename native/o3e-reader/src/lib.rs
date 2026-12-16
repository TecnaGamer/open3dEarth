#![deny(unsafe_code)]
#![deny(
    clippy::indexing_slicing,
    clippy::unwrap_used,
    clippy::arithmetic_side_effects
)]
#[cfg(any(target_endian = "big", target_arch = "x86"))]
compile_error!("Reader requires little endian without x87 return registers");

#[allow(unsafe_code)]
pub mod abi;
pub mod bytes;
pub mod container;
pub mod digest;
pub mod error;
pub mod fmath;
