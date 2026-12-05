@echo off
rem RUST-X Windows runner (cmd). Run in the package dir containing native\ and xvec.tsv. Offline, -j2.
set PATH=%USERPROFILE%\.cargo\bin;%PATH%
set CARGO_NET_OFFLINE=true
cd native
rustc -vV | findstr /B "rustc host"
cargo --version
for %%M in (release debug cpunative) do call :run %%M
goto :eof
:run
set RUSTFLAGS=
set F=--release
set T=target-%1
if %1==debug set F=
if %1==cpunative set RUSTFLAGS=-C target-cpu=native
echo === %1 (RUSTFLAGS=%RUSTFLAGS%)
echo %TIME%
set CARGO_TARGET_DIR=%T%
cargo test -j2 %F% --offline 2>&1 | findstr /B /C:"test result" /C:"error" /C:"FAILED" /C:"panicked"
cargo run -q -j2 %F% --offline --example xvec -- ..\xvec.tsv 2>&1 | findstr /C:"mismatches" /C:"digest" /C:"target" /C:"FIRST" /C:"expected" /C:"got"
echo %TIME%
goto :eof
