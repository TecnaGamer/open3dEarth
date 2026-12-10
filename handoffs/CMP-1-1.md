# CMP-1 checkpoint 1 (2026-12-10)

Done
- Read AGENTS.md. Level coordinates: frame origin = release bbox centre (UTM 18N 362580 E, 4349475 N); level x,y = frame
  basis applied to ECEF offsets (DEDUCED from features.arrow frame_record; checked: the Pendry front pose lands on the
  Thames Street frontage of the Pendry).
- Ten viewpoints defined (private data dir cmp1/viewpoints.json, aerials.txt). The owner's private area was kept out of every
  viewpoint and aerial frame (details withheld here on purpose).
- Google references captured by normal interactive viewing (Street View x7 incl. one user photosphere, Google Earth 3D
  x3), stored only in <data>/cmp1/google/ with INDEX.txt (pano positions, capture dates). Nothing in the repo.
- No consent wall, login wall or CAPTCHA appeared.

In progress
- Viewer build + headless shots of the newest built level (script <data>/cmp1/run_viewer.sh picks the newest zip
  among out/{mark2,pav1,hgt1}); queued behind other tasks on /tmp/o3e-heavy.lock. A first queued run (old aerial poses)
  was stopped by me before it took the lock (own PID).

Remaining
- Compare pairs, read pipeline handoffs for causes, write research/places/cmp1/REPORT.md, run tools/check_public_text.py,
  close the browser tab, hand back.
