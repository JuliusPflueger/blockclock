# Bitcoin Blockclock

A simple fullscreen blockclock for Bitcoin data. The app shows the current block height prominently in the center, with additional network information below it, such as difficulty, halving progress, mempool data, fees, and hashrate.

## Starting

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the app:

```bash
python main.py
```

If `python` points to an older version on your system, use:

```bash
python3 main.py
```

The app requires an internet connection because Bitcoin data is loaded from external APIs.

## Controls

- `F11`: Toggle fullscreen mode
- `Escape`: Exit the app
- Click the Bitcoin logo in the top-right corner: Open settings
- Click the lower area of the screen: Exit the app

Data is refreshed automatically about every 20 seconds. The time of the last update is shown at the bottom of the screen.

## Settings

Open the settings by clicking the Bitcoin logo in the top-right corner.

### Info

In the `Info` tab, you can choose which detail values are shown on the main screen:

- `Txs Last Block`
- `Fees Last Block`
- `Mempool Fees`
- `Mempool Txs`
- `Difficulty`
- `Halving`
- `Next Adjustment`
- `Hashrate`

Enabled switches are shown on the main screen. Click `Apply` after changing the selection.

### Colors

In the `Colors` tab, you can customize the display colors:

- `background`: Background color
- `text`: Detail text color
- `blockheight`: Large block height color

Click a color swatch, choose a color, then click `Apply`.

Note: Current settings are only applied for the running app session. After restarting the app, the default colors and default info values are used again.

## Raspberry Pi

Python 3.9 or newer is recommended.

Check your Python version:

```bash
python --version
python3 --version
```

If `python main.py` causes issues but `python3` shows a suitable version, start the app with:

```bash
python3 main.py
```

For fullscreen use on a Raspberry Pi, start the app from a graphical desktop session, not from a plain SSH-only terminal.

## Troubleshooting

The display keeps the last values during an outage and shows `retrying`. A single background process reuses HTTP connections. Each request has a 4-second connect timeout and an 8-second read timeout. If an entire refresh stalls for 90 seconds, the app stops the worker and starts a fresh one on the next attempt. Retry delays increase from 20 seconds to 5 minutes, then reset after a successful refresh.

Block details are cached by hash. The price refreshes about once a minute and the hashrate about every ten minutes. For long-running installations, check the last successful refresh time and system health from another terminal or via SSH:

```bash
cat /tmp/blockclock-status.json
free -h
df -h /
vcgencmd get_throttled
vcgencmd measure_temp
journalctl -k -b | grep -Ei 'oom|out of memory|under.?voltage|throttl|mmc|I/O error'
```

The status file path can be overridden with `BLOCKCLOCK_STATUS_FILE`. If the whole Pi stopped responding and you had to reboot, use `journalctl -k -b -1` to inspect the previous boot if persistent logs are available.

For connection or startup problems, check:

- Internet connection
- Whether the dependencies are installed
- Whether the app was started from the project folder, so `assets/bitcoin_logo.png` can be found
