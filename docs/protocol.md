# Controller protocol

What `pylux` knows about the Luxtronic binary protocol. It was reverse engineered from the decompiled `wp.jar`
applet that the controller used to serve, and checked against one controller (firmware V1.86.0, heat pump type
code `LWC`). Other models and firmware versions may differ.

## Transport

TCP port **8889**. No encryption and no authentication on this port, so only use it on a trusted network.
All numbers are big-endian 32-bit integers (visibility flags are single bytes).

| Request | Send | Reply |
|---|---|---|
| 3002 store parameter | `3002, index, value` | `3002, index` |
| 3003 read parameters | `3003, 0` | `3003, count, count * int32` |
| 3004 read calculated values | `3004, 0` | `3004, status, count, count * int32` |
| 3005 read visibility flags | `3005, 0` | `3005, count, count * int8` |

(The applet also defines 3001 attributes and 3006 authenticate. `pylux` does not use them.)

## Indexing

* **Parameters** (settings) are indexed by the position of their name in the applet's `ID_Param` enum. The applet
  knows 1086 names, the V1.86.0 controller sends 1123, so a few of the highest indexes have no name.
* **Calculated values** (measurements) are indexed by the position in `ID_Ist` **plus 10**.
* **Visibility flags** say which features this controller has. The flag index is the position in `ID_Visi` minus 2.
* The name tables are in `pylux/data/names.json`.

## Value encodings

| What | Encoding |
|---|---|
| Temperatures | tenths of a degree (`267` = 26.7 °C). The applet's setting "format" gives the factor and unit. |
| Times of day | seconds since midnight |
| Durations, operating hours | seconds (hours = value / 3600) |
| Ventilation timer | one value per slot: start minute in the low 16 bits, end minute in the high 16 bits |
| IP addresses | signed 32-bit integer |
| Software version | one character per calculated value, starting at `ID_WEB_SoftStand1` |
| Outputs, inputs | 0 / 1 |

## Weekly timers (Schaltuhren)

Each timer has a *type* parameter `base`. `base % 3` selects the layout: `0` Mon-Sun, `1` Mon-Fri and Sat-Sun,
`2` each day separately (Sunday first). A value above 2 marks a timer with a second ("night") set of times.

Slots follow the type parameter: `start, end` in seconds per slot, `n` slots per day (3, or 5 for hot water and
circulation). Layout 0 starts at `base + 1`; layout 1 follows after the `n` slots of layout 0; layout 2 follows after
the 2 groups of layout 1; the second set starts 10 groups later. See `pylux/timers.py`.

Whether a slot means *blocked hours*, *day-mode hours* or something else depends on the timer. Hot water slots are
blocked hours, heating slots are day-mode hours (night lowering applies outside). The meaning of the others is not
confirmed.

The controller keeps the other layouts in sync itself in some cases, so layouts that are not active can hold stale
or copied values.

## Heating curves

Per circuit three parameters: end point, foot point, night lowering. The curve gives the setpoint for the outdoor
temperature `ta` (all in °C):

    setpoint = foot + (end - 20) * (foot - ta) / (20 - (ta - foot) / 2)

It passes through (foot, foot). The end point is the design value at -20 °C outdoors; the curve equals it there only
when the foot point is exactly 20 °C. The heating circuit regulates the return temperature, mixer circuits the flow
temperature. Checked against a real controller: end 31.0, foot 20.5, outdoor 2.5 gives 27.33, the controller reported
27.3. A circuit can instead use a fixed value. See `pylux/heating_curve.py`.

## Generic settings

`pylux/data/schema.json` lists every setting the applet declares through its generic settings panels: parameter,
label, visibility flag, required access level, and either a range (`min`, `max`, `step` in raw units, `factor`,
`unit`) or a list of options (the option index is the stored value).

The applet's access levels (user, installer, service, administrator) are enforced only inside the applet. The
controller itself does not check them.

## Not covered

Error memory and shutdown history, the hot water page (temperature, thermal disinfection, circulation), cooling,
swimming pool, parallel operation, priorities, plant configuration, holiday program, date and time.
