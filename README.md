# pylux: Luxtronic Heatpump Settings

Unofficial desktop app and command line tool for **Luxtronic** heat pump controllers (made by alpha innotec and
fitted to heat pumps sold under several brand names). It replaces the old Java applet (`wp.jar`) that these
controllers used to serve for their expert settings, and which modern browsers can no longer run.

It talks to the controller directly over the network. No cloud, no relay server, no dependencies besides Python.

> **Use at your own risk.** This project is not affiliated with or endorsed by the manufacturer. The protocol was
> reverse engineered from the manufacturer's applet and checked against a single controller. Wrong settings can
> damage a heat pump or void a warranty. The app starts read-only; read [Safety](#safety) before you write anything.

## Features

* **Overview:** operating mode, outdoor / flow / return / hot water temperatures, which pumps and heaters are running,
  operating hours, and a trend chart.
* **Live:** all measurements the applet shows (about 150), refreshed every 2 seconds, with a history chart for each.
* **Heating curves:** edit end point, foot point, night lowering and the heating limit, with a chart of the curve.
* **Timers:** weekly schedules for heating, hot water and ventilation, with a 24-hour bar per slot.
* **Settings:** about 120 generic settings (system, temperatures, ventilation, pumps) with the applet's ranges,
  units and option names, staged and written in one go.
* **Command line:** dump everything with names, back up and compare parameters, change one parameter.
* **Built-in fake controller** to try everything without hardware.

## Screenshots

Taken against a real controller, in read-only mode.

**Overview:** key values, what is running, system information and a trend.

![Overview](docs/screenshots/overview.png)

**Live:** every measurement the applet shows, with a history chart for the selected one.

![Live values](docs/screenshots/live.png)

**Heating curves:** end point, foot point, night lowering and the heating limit, with the curve and the live setpoint.

![Heating curves](docs/screenshots/heating-curves.png)

**Timers:** weekly schedules with a 24-hour bar (hot water: red hours are blocked).

![Hot water timer](docs/screenshots/timers.png)

**Settings:** the applet's generic settings with their ranges, units and parameter numbers.

![Settings](docs/screenshots/settings.png)

## Requirements

* Python 3.8 or newer with `tkinter` (on Debian / Ubuntu: `sudo apt install python3-tk`)
* A Luxtronic controller reachable on your network (TCP port 8889). The app and the CLI only read from it unless you
  explicitly enable writing.

## Run

```sh
git clone https://github.com/saperlot/pylux.git
cd pylux
python3 -m pylux 192.168.1.50          # the controller's address; leave out to type it in the window
```

Or install it: `pip install .` gives you the commands `pylux` and `pylux-cli`.

Without a controller:

```sh
python3 -m pylux.cli mock              # fake controller on 127.0.0.1:8889
python3 -m pylux 127.0.0.1             # in another terminal
```

### Command line

```sh
python3 -m pylux.cli HOST dump                    # parameters, measurements and visibility, with names
python3 -m pylux.cli HOST backup backup.txt       # parameters in the applet's index=value format
python3 -m pylux.cli HOST diff backup.txt         # compare the controller with a backup
python3 -m pylux.cli HOST set 29 1                # dry run
python3 -m pylux.cli HOST set 29 1 --write        # actually write ONE parameter
```

## Safety

* The window starts **read-only**. A green `READ-ONLY` label shows it. Tick **Allow writing** to enable the write
  buttons; the label turns red.
* Every write shows a before-and-after list, asks for confirmation, **saves a full backup of all parameters first**
  to `~/.pylux/backups/`, writes only the changed values, and reads them back to check.
* Values are checked against the ranges the applet uses. The applet's cross-setting conflict checks are **not**
  ported, so incompatible combinations are not blocked.
* The settings tab has an access level selector (user, installer, service, administrator) like the applet. The
  levels were only enforced by the applet, not by the controller. Service and administrator settings are
  manufacturer-level protections (compressor, defrost, safety limits); changing them can damage the heat pump.
* The protocol has **no encryption or authentication**. Use it on a trusted network only and never expose the
  controller to the internet.
* Keep your backups private: they contain the controller's serial number, network settings and web password.
  The `.gitignore` excludes them.

## How it works

See [docs/protocol.md](docs/protocol.md) for the protocol, value encodings, the timer layout and the heating curve
formula. In short: the controller answers four simple requests on TCP port 8889 (read parameters, read measurements,
read visibility flags, write one parameter), and the names, ranges and labels come from the applet.

## Project layout

```
pylux/
  protocol.py       client for the binary protocol, name lookup
  cli.py            command line tool and the fake controller
  gui.py            main window, shared live poller
  tab_*.py          one module per tab
  timers.py, heating_curve.py, settings_model.py, live_data.py    logic without GUI (tested)
  data/             names.json, schema.json, info.json: extracted from the applet
tools/              scripts that regenerate pylux/data from a decompiled applet
tests/              unit tests (python -m unittest discover -s tests -t .)
docs/protocol.md
```

## Regenerating the data files

`pylux/data/*.json` hold parameter names, labels, ranges and units that were extracted from the manufacturer's
applet for interoperability. To regenerate them you need your own `wp.jar` (from your controller) and a decompiler
such as [CFR](https://github.com/leibnitz27/cfr):

```sh
java -jar cfr.jar wp.jar --outputdir src
unzip -d wp wp.jar                      # for the language files
python3 tools/build_names.py src
python3 tools/build_schema.py src wp/language/lang_en.properties
python3 tools/build_info.py src wp/language/lang_en.properties
```

The `.gitignore` keeps the jar and the decompiled sources out of the repository.

## Development

```sh
python3 -m unittest discover -s tests -t .
```

The logic modules do not import `tkinter`, so the tests run without a display. Windows, Linux and macOS should work
wherever `tkinter` does, but it has only been run on Linux so far.

## Status

Early. Tested against one controller (firmware V1.86.0, heat pump type code `LWC`). Not covered yet: error memory
and shutdown history, the hot water page (temperatures, thermal disinfection, circulation), cooling, swimming pool,
parallel operation, priorities, plant configuration, holiday program, date and time. Contributions and reports from
other models are welcome.

## License

[MIT](LICENSE). The files in `pylux/data/` were extracted from the manufacturer's applet; the MIT license covers
this project's own code, not any rights the manufacturer may hold in that data.

Luxtronic and alpha innotec are names of their respective owners and are used here only to describe compatibility.
