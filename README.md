# Set volume (quiet hours)

A small Windows example of running a Python script as a service with [NSSM](https://github.com/korygill/nssm) (the Non-Sucking Service Manager). The original NSSM home is [nssm.cc](http://nssm.cc/); that site is largely unmaintained. Build `nssm.exe` from [github.com/korygill/nssm](https://github.com/korygill/nssm) — no prebuilt binaries.

I used to run a one-liner from Jenkins at 11pm:

```text
0 23 * * *
0 0-5 * * *
```

so the PC would not blast audio overnight. That works, but Jenkins is a heavy way to set a speaker volume. NSSM runs the same idea as a normal Windows service: start at login, restart if it dies, logs on disk, no extra scheduler.

This repo is the public example. The original script still exists as a one-shot CLI; the service checks about once a minute and enforces a quiet volume during a configured window.

## What it does

- **Manual:** `python -m setvolume 0` (or any level 0–100). Speaks the change when it can, same behavior as the old script.
- **Service:** about every 60 seconds, if the clock is inside quiet hours, set volume to the configured level (default **0**). Does not have to fire on `:00`.
- **Status:** [http://127.0.0.1:7654/](http://127.0.0.1:7654/) — localhost only. Button to apply the quiet level immediately. Buttons to **ignore** quiet hours for 15 / 30 / 60 minutes (or resume).
- **Ignore:** while a snooze is active the loop still ticks every minute, but it **does not** change the volume. Hitting ignore again restarts the timer from now. Pulse still applies the quiet level if you want silence immediately.

Outside the window the service **does nothing** to the volume (so daytime listening is untouched). Pulse / the button always applies the quiet level, which is useful for testing.

Jenkins used to re-mute every few minutes if you rolled the volume back up after 11. This loop is about once a minute, which is worse if you are still listening. Ignore is the friendly way out:

```text
python -m setvolume ignore
python -m setvolume ignore 30
python -m setvolume resume
```

`ignore` / `jam` / `snooze` talk to the running service on localhost (they do not set the volume themselves). Cap is 24 hours.

## Schedule (not cron)

Overnight windows are awkward in cron (two lines, midnight wrap). This service uses three settings instead:

| Setting | Example | Meaning |
|---|---|---|
| `VOLUME_DAYS` | `MoTuWeThFrSaSu` | Days to enforce (two-letter tokens) |
| `VOLUME_START` | `23:00` | Start of quiet hours |
| `VOLUME_END` | `06:00` | End (exclusive). `23:00`–`06:00` wraps midnight |
| `VOLUME_LEVEL` | `0` | Target percent |
| `VOLUME_INTERVAL` | `60` | Seconds between checks |
| `VOLUME_SNOOZE_MINUTES` | `15` | Default for `python -m setvolume ignore` |
| `VOLUME_TZ` | empty | Empty = machine local time; or an IANA name such as `America/Los_Angeles` |

`MoTuWeThFrSaSu` is Monday–Sunday. Omit days you do not want, e.g. `MoTuWeThFr` for weeknights only. A window that starts Friday 23:00 still covers Saturday 01:00 even if Saturday is not listed, so overnight does not drop at midnight.

## Install

Python 3.11+ on Windows.

```text
cd SetVolumeService
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Stay in the venv for `python -m setvolume`. A fresh venv gets current **pycaw**, which wraps speakers as `AudioDevice` (`EndpointVolume`). Older system-wide pycaw still uses COM `Activate()`. This project supports both. If get/set fails, it raises — it does not pretend the volume is 0%.

One-shot (no service):

```text
python -m setvolume 40
python -m setvolume 0 --quiet
```

Foreground service (status at port 7654):

```text
python -m setvolume serve
```

### NSSM service

Put `nssm.exe` on `PATH`. \
Build it from [github.com/korygill/nssm](https://github.com/korygill/nssm) (Visual Studio; see that repo’s README). \
Historical docs: [nssm.cc](http://nssm.cc/).

Then, from an **Administrator** command prompt (`install` / `reinstall` / `remove` / `start` / `stop` write the service database). `status` is fine unelevated.

If you use a venv, call **that** interpreter while elevated so the service’s `ImagePath` is the venv Python, not system Python:

```text
.venv\Scripts\python.exe -m setvolume nssm install
.venv\Scripts\python.exe -m setvolume nssm start
python -m setvolume nssm status
.venv\Scripts\python.exe -m setvolume nssm stop
.venv\Scripts\python.exe -m setvolume nssm reinstall
.venv\Scripts\python.exe -m setvolume nssm remove
```

NSSM starts `python -m setvolume serve` with this folder as `AppDirectory`. Service name: `SetVolume`.

Do **not** let NSSM rotate logs on start (this installer sets `AppRotateFiles=0`). Timestamp-on-start produces dozens of cut-off files. Python rotates after a completed cycle instead.

## Logs

Poll output: `logs/service.err.log` and `logs/service.out.log`.

| Rule | Default |
|---|---|
| Keep archives | 4 days (Friday still readable Monday) |
| Rotate live file | 100 KB or 1000 lines, after a finished cycle |
| Crash-loop cap | 40 timestamped files |

NSSM bootstrap only: `logs/nssm.err.log`. Env: `VOLUME_LOG_RETAIN_DAYS`, `VOLUME_LOG_MAX_BYTES`, `VOLUME_LOG_MAX_LINES`, `VOLUME_LOG_MAX_FILES`.

## Layout

```text
setvolume/
  volume.py      Core Audio get/set
  speech.py      optional TTS
  apply.py       one-shot change (CLI and service)
  schedule.py    quiet window
  service.py     1-minute loop
  http_app.py    localhost status
  client.py      CLI talk to the running service (ignore / resume)
  nssm_ctl.py    nssm install/start/stop
  log_policy.py  rotate + prune
```

## License

Public domain, same spirit as NSSM: you may unconditionally use this code for any purpose. See [LICENSE](LICENSE).

NSSM is also public domain. \
Original: [nssm.cc](http://nssm.cc/). \
Source used here: [github.com/korygill/nssm](https://github.com/korygill/nssm).
