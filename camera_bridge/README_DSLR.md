# WedSnap DSLR Bridge (folder-based)

This bridge works with Canon EOS Utility and other tethering tools that automatically save captured photographs into a Windows folder. It does **not** communicate with every Canon camera model directly. Camera USB compatibility is handled by Canon's software; WedSnap watches the resulting folder.

## Supported uploads

- JPEG / JPG
- PNG
- WebP

Canon RAW files such as CR2 and CR3 are not uploaded. Configure EOS Utility to transfer JPEG files, or RAW+JPEG and point WedSnap at the folder containing the JPEG copies.

## Windows setup

1. Register a new device in WedSnap Admin → Devices → Register device → choose **DSLR bridge**. Use a distinct device for each computer.
2. Keep the device token private. The administrator must prepare `camera_bridge/.env` using `.env.example`, with `API_BASE_URL=https://wedsnap-production.onrender.com/api`, the one-time device token, and the DSLR watch folder. Do not send the token in chat or commit it to Git.
3. Extract this project on the photographer's Windows laptop.
4. Install Python 3.11 or newer if it is not already installed. During setup, enable **Add Python to PATH**.
5. Double-click `INSTALL_DSLR_BRIDGE.bat` once.
6. In Canon EOS Utility, enable automatic transfer/download after capture and set its destination to `C:\Users\Public\Pictures\WedSnap-DSLR-Inbox` (or the folder configured in `.env`). Menu wording varies by EOS Utility version.
7. Double-click `START_DSLR_BRIDGE.bat`. Keep its window open during the event.
8. Take one new JPEG photo. The bridge waits until the file size stops changing, then uploads it. Verify it appears in the selected WedSnap gallery.

## How it works

Canon DSLR → USB → EOS Utility → local transfer folder → WedSnap DSLR Bridge → Render `/api/device/photos` → Supabase → public gallery.

The bridge uses the same authenticated device upload endpoint as the Android bridge. It maintains a separate `dslr_state.json` queue, retries temporary network errors with backoff, and uses a unique client job ID so a repeated request is idempotent on the server.

## Important first-run behavior

Files already present in the watched folder when the bridge first starts are treated as the baseline and are **not** uploaded. Start the bridge before the event or before taking the first test photo. New files are uploaded after they are stable.

## Troubleshooting

- **No photos detected:** Confirm EOS Utility is saving to the exact folder configured in `.env`; confirm the bridge window says `Watching folder:`.
- **Token rejected / HTTP 401:** The administrator must register a new DSLR device and configure its token. A revoked token cannot be reused.
- **RAW files skipped:** Configure JPEG transfer or RAW+JPEG and watch the JPEG output folder.
- **Uploads retrying:** Keep the bridge running and restore internet access. Do not delete `dslr_state.json` or `downloads` while jobs are pending.
- **Check logs:** `camera_bridge/logs/dslr_bridge.log`.

## Current testing boundary

The folder watcher and HTTP upload flow can be tested without a camera by placing a valid JPEG into the watched folder after the bridge starts. Actual camera-to-folder transfer must still be verified on the specific Canon model and EOS Utility version before the event.
