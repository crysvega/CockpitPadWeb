/**
 * Aircraft-specific interactive checklists & in-flight quick-reference kneeboard cards.
 * Each step may optionally declare a live auto-completion `signal` from state.flight.signals:
 *   battery_on, canopy_closed, apu_on, left_engine_started, right_engine_started,
 *   engines_running, flaps_set, parking_brake_off, gear_up, gear_down,
 *   master_arm_on, ext_lights_on, airborne
 */

export const STAGE_ORDER = [
  { id: "power", label: "Cold start: power" },
  { id: "engines", label: "Cold start: engines" },
  { id: "checks", label: "Checks & alignment" },
  { id: "taxi", label: "Taxi & take-off" },
  { id: "nav", label: "Navigation & autopilot" },
  { id: "combat", label: "Combat" },
  { id: "landing", label: "Landing" },
  { id: "shutdown", label: "Shut down" },
];

export const QUICKREF_TABS = [
  { id: "nav", label: "Navigation & autopilot" },
  { id: "combat", label: "Combat" },
  { id: "landing", label: "Landing" },
  { id: "emergency", label: "Emergencies" },
];

const COMMON_LANDING = [
  { title: "Airspeed below 250 kt", hint: "Reduce throttle and extend speedbrake as needed.", action: "Throttle" },
  { title: "Landing gear down", hint: "Verify three green indicators.", action: "G / Switch", signal: "gear_down" },
  { title: "Flaps to FULL / LAND", hint: "Confirm on-speed AoA before final.", action: "Switch", signal: "flaps_set" },
  { title: "Master Arm SAFE", hint: "Confirm weapons safe before touchdown.", action: "Switch" },
  { title: "Exterior lights ON", hint: "Landing / taxi light illuminated.", action: "Switch", signal: "ext_lights_on" },
  { title: "Touchdown & aerobreak", hint: "Idle throttle, apply smooth wheel brakes below 100 kt.", action: "Brakes" },
];

const COMMON_SHUTDOWN = [
  { title: "Parking brake SET", hint: "Come to a full stop on the ramp.", action: "Switch" },
  { title: "Master Arm SAFE & radar OFF", hint: "Disable emitters before ground crew approach.", action: "Click" },
  { title: "Throttles to OFF / CUTOFF", hint: "Shut down engines and wait for RPM spool-down.", action: "Right Alt/Ctrl + End" },
  { title: "Open the canopy", hint: "Verify full stop before opening.", action: "Left Ctrl + C" },
  { title: "Battery & generators OFF", hint: "Power down aircraft electrical buses.", action: "Click" },
];

const COMMON_NAV = [
  { title: "Select Waypoint / Steerpoint", hint: "Verify active waypoint bearing on the moving map.", action: "UFC / HSI" },
  { title: "Engage autopilot mode", hint: "Altitude hold, heading select, or route follow.", action: "A/P" },
  { title: "Check fuel & bingo", hint: "Monitor fuel remaining vs distance to Home.", action: "IFEI / Fuel" },
  { title: "Set TACAN / ILS if needed", hint: "Tune home airfield or tanker channel.", action: "UFC / Radios" },
];

const COMMON_COMBAT = [
  { title: "Master Arm ARM", hint: "Verify weapon mode (A/A or A/G).", action: "Switch", signal: "master_arm_on" },
  { title: "Countermeasures ready", hint: "Set dispenser to MAN, SEMI, or AUTO.", action: "CMS" },
  { title: "Radar / TGP active", hint: "Confirm scan volume and elevation.", action: "HOTAS" },
  { title: "Fence-in lights", hint: "Exterior lights OFF or NVG compatible.", action: "Switch" },
];

const CHECKLISTS = {
  fa18c: {
    name: "F/A-18C Hornet",
    stages: {
      power: [
        { title: "Battery switch ON", hint: "Right console electrical panel.", action: "Click", signal: "battery_on" },
        { title: "Fire test A & B", hint: "Hold test switch and confirm voice warnings.", action: "Click" },
        { title: "APU switch ON", hint: "Wait for green APU READY light.", action: "Switch", signal: "apu_on" },
        { title: "DDI Left, Right & AMPCD ON", hint: "Rotate brightness knobs to DAY or NIGHT.", action: "Click" },
        { title: "HUD & UFC brightness ON", hint: "Confirm scratchpad and HUD symbology visible.", action: "Click" },
        { title: "INS knob to GND (or CV)", hint: "Select STD HDG on HSI for fast alignment.", action: "Click" },
      ],
      engines: [
        { title: "Engine Crank switch RIGHT", hint: "Hold until right engine N2 passes 25%.", action: "Click" },
        { title: "Right throttle to IDLE", hint: "Advance right throttle over cutoff detent.", action: "Right Shift + Home", signal: "right_engine_started" },
        { title: "Wait for Right engine 63% RPM", hint: "Confirm oil pressure and hydraulic pressure rise.", action: "Monitor" },
        { title: "Engine Crank switch LEFT", hint: "Wait for left engine N2 to pass 25%.", action: "Click" },
        { title: "Left throttle to IDLE", hint: "Advance left throttle over cutoff detent.", action: "Right Alt + Home", signal: "left_engine_started" },
        { title: "Close the canopy", hint: "Hold canopy switch closed until sealed.", action: "Left Ctrl + C", signal: "canopy_closed" },
        { title: "BLEED AIR knob NORM & FCS RESET", hint: "Clear FCS cautions on the left DDI.", action: "Click" },
      ],
      checks: [
        { title: "Flaps to HALF", hint: "Required for takeoff configuration.", action: "Switch", signal: "flaps_set" },
        { title: "Press T/O TRIM button", hint: "Center stabilator trim to 12° nose up.", action: "Click" },
        { title: "INS knob to IFA / NAV", hint: "Once alignment reaches OK on HSI.", action: "Click" },
        { title: "Radar to OPR & RWR / CMS ON", hint: "Verify EW page active.", action: "Click" },
        { title: "Arm ejection seat", hint: "Rotate seat arming handle down.", action: "Click" },
      ],
      taxi: [
        { title: "Exterior & taxi lights ON", hint: "Enable strobes and LDG/TAXI light.", action: "Switch", signal: "ext_lights_on" },
        { title: "Release parking brake", hint: "Stow E-Brake handle to REL.", action: "Switch", signal: "parking_brake_off" },
        { title: "Engage NWS & taxi to runway", hint: "Keep taxi speed under 15 kt in turns.", action: "S" },
        { title: "Advance throttles to MIL / AB", hint: "Rotate smoothly at 140–150 kt.", action: "Throttle" },
        { title: "Gear UP & Flaps AUTO", hint: "Retract gear below 250 kt once climbing.", action: "G / Switch", signal: "gear_up" },
      ],
      nav: COMMON_NAV,
      combat: COMMON_COMBAT,
      landing: COMMON_LANDING,
      shutdown: COMMON_SHUTDOWN,
    },
    quickref: {
      nav: [
        { label: "Autopilot menu", key: "UFC A/P" },
        { label: "Barometric alt hold", key: "UFC ON/OFF + BALT" },
        { label: "Waypoint cycle", key: "HSI WYPT ▲/▼" },
        { label: "TACAN / ILS", key: "UFC TCN / ILS" },
        { label: "HUD declutter", key: "HUD Panel" },
        { label: "Course / Heading set", key: "MPCD CRS / HDG" },
      ],
      combat: [
        { label: "A/A or A/G master mode", key: "Left DDI / UFC" },
        { label: "TDC designate", key: "Enter / HOTAS" },
        { label: "Undesignate / NWS", key: "S" },
        { label: "Countermeasures", key: "CMS Aft / Fwd" },
        { label: "Cage / Uncage seeker", key: "C" },
        { label: "Master Arm", key: "Switches Tab" },
      ],
      landing: [
        { label: "Gear down (< 250 kt)", key: "G" },
        { label: "Flaps FULL", key: "Left Console" },
        { label: "On-speed AoA", key: "8.1° (E-bracket)" },
        { label: "Tailhook down (carrier)", key: "H" },
        { label: "Anti-skid (field)", key: "ON (OFF on CV)" },
        { label: "Speedbrake", key: "B" },
      ],
      emergency: [
        { label: "Master Caution reset", key: "UFC / Left Glare" },
        { label: "Fire extinguisher", key: "Fire L/R + Disch" },
        { label: "FCS Reset", key: "Left Console" },
        { label: "Emergency Jettison", key: "Left Instrument" },
        { label: "Eject (3×)", key: "Left Ctrl + E" },
        { label: "Bingo fuel adjust", key: "IFEI ▲ / ▼" },
      ],
    },
  },

  f16c: {
    name: "F-16C Viper",
    stages: {
      power: [
        { title: "MAIN PWR switch to BATT → MAIN PWR", hint: "Left console electrical panel.", action: "Click", signal: "battery_on" },
        { title: "Close & lock the canopy", hint: "Close canopy then pull yellow spider lock.", action: "Left Ctrl + C", signal: "canopy_closed" },
        { title: "Avionics power switches ON", hint: "MMC, ST STA, MFD, UFC, GPS, DL, MAP.", action: "Click" },
        { title: "INS knob to STOR HDG", hint: "Fast 90-second alignment on DED.", action: "Click" },
      ],
      engines: [
        { title: "JFS switch to START 2", hint: "Wait for green JFS RUN light and RPM 20%.", action: "Click", signal: "apu_on" },
        { title: "Throttle from OFF to IDLE", hint: "Advance over cutoff detent at 20% RPM.", action: "Right Shift + Home", signal: "left_engine_started" },
        { title: "Confirm engine stabilizes ~70% RPM", hint: "SEC caution light extinguishes.", action: "Monitor" },
        { title: "EPU safety pin removed & NORM", hint: "Verify HYD/OIL normal.", action: "Click" },
      ],
      checks: [
        { title: "INS knob to NAV", hint: "When DED shows RDY flashing (10/10).", action: "Click" },
        { title: "CAT I / CAT III stores config", hint: "Match your loadout weight.", action: "Switch" },
        { title: "HMCS & HUD symbology ON", hint: "Adjust brightness on ICP.", action: "Click" },
        { title: "Arm ejection seat", hint: "Lower seat arming lever on left.", action: "Click" },
      ],
      taxi: [
        { title: "Exterior & taxi lights ON", hint: "Set anti-collision and taxi lights.", action: "Switch", signal: "ext_lights_on" },
        { title: "Engage NWS & release brakes", hint: "Verify green NWS AR/NWS light.", action: "S", signal: "parking_brake_off" },
        { title: "Takeoff MIL / AB & rotate 155 kt", hint: "Hold 10° pitch attitude.", action: "Throttle" },
        { title: "Landing gear UP (< 300 kt)", hint: "Verify gear lights out.", action: "G", signal: "gear_up" },
      ],
      nav: COMMON_NAV,
      combat: COMMON_COMBAT,
      landing: COMMON_LANDING,
      shutdown: COMMON_SHUTDOWN,
    },
    quickref: {
      nav: [
        { label: "Steerpoint next/prev", key: "ICP ▲ / ▼" },
        { label: "Autopilot Roll/Pitch", key: "MISC Panel" },
        { label: "DED Return to CNI", key: "DCS Left" },
        { label: "T-ILS / TACAN", key: "ICP 1 (T-ILS)" },
        { label: "Bingo fuel", key: "ICP 2 (ALOW)" },
        { label: "HSI Mode", key: "M" },
      ],
      combat: [
        { label: "A-A / A-G master mode", key: "ICP A-A / A-G" },
        { label: "Dogfight override", key: "3" },
        { label: "TMS Up (Lock)", key: "HOTAS" },
        { label: "CMS Up (Program)", key: "HOTAS" },
        { label: "Master Arm", key: "Left Aux Panel" },
        { label: "Missile step", key: "NWS / MSL Step" },
      ],
      landing: [
        { label: "Gear down (< 300 kt)", key: "G" },
        { label: "On-speed AoA", key: "11°–13°" },
        { label: "Aerobrake pitch", key: "Hold 13° till 100 kt" },
        { label: "Speedbrake", key: "B" },
        { label: "NWS engage (< 70 kt)", key: "S" },
        { label: "Landing light", key: "Left Aux" },
      ],
      emergency: [
        { label: "Master Caution", key: "Left Glare" },
        { label: "EPU ON (eng out)", key: "Left Console" },
        { label: "Stores Jettison", key: "SMS S-J" },
        { label: "FLCS Reset", key: "Left Console" },
        { label: "Eject (3×)", key: "Left Ctrl + E" },
        { label: "Fuel transfer", key: "FUEL Panel" },
      ],
    },
  },

  fc3: {
    name: "Su-25T / Su-33 / FC3",
    stages: {
      power: [
        { title: "Electrical power ON", hint: "Powers HUD, displays, and navigation.", action: "Right Shift + L", signal: "battery_on" },
        { title: "Close the canopy", hint: "Verify canopy warning light goes out.", action: "Left Ctrl + C", signal: "canopy_closed" },
        { title: "Navigation lights ON", hint: "Cycle nav/strobe lights for ramp safety.", action: "Right Ctrl + L", signal: "ext_lights_on" },
      ],
      engines: [
        { title: "Start left engine", hint: "Wait for left engine RPM to stabilize ~65%.", action: "Right Alt + Home", signal: "left_engine_started" },
        { title: "Start right engine", hint: "Wait for right engine RPM to stabilize ~65%.", action: "Right Ctrl + Home", signal: "right_engine_started" },
        { title: "Both engines running", hint: "Confirm hydraulic pressure and no caution lights.", action: "Monitor", signal: "engines_running" },
      ],
      checks: [
        { title: "Flaps to TAKEOFF", hint: "Confirm green takeoff flap light.", action: "Left Shift + F", signal: "flaps_set" },
        { title: "Trim neutral & controls check", hint: "Verify full stick and rudder travel.", action: "Left Ctrl + T" },
        { title: "Select Navigation mode", hint: "Verify Waypoint 1 selected on HUD.", action: "1" },
      ],
      taxi: [
        { title: "Release wheel brakes & taxi", hint: "Keep taxi speed smooth.", action: "W", signal: "parking_brake_off" },
        { title: "Full throttle on runway", hint: "Rotate smoothly at 260–280 km/h.", action: "Throttle" },
        { title: "Landing gear UP", hint: "Retract gear once positive climb established.", action: "G", signal: "gear_up" },
        { title: "Flaps UP", hint: "Retract flaps above 350 km/h.", action: "Left Ctrl + F" },
      ],
      nav: [
        { title: "Navigation mode", hint: "Cycles ENR / RTN / LNDG sub-modes.", action: "1" },
        { title: "Next / previous waypoint", hint: "Step through mission route.", action: "Left Ctrl + `" },
        { title: "Autopilot: follow route", hint: "Tracks active waypoint automatically.", action: "Left Alt + 6" },
        { title: "Autopilot: altitude hold", hint: "Holds current barometric altitude.", action: "H" },
        { title: "Level wings recovery", hint: "Instant recovery to level flight.", action: "Left Alt + 3" },
      ],
      combat: [
        { title: "Air-to-Ground / Air-to-Air mode", hint: "7 = A/G, 2 = BVR, 4 = Vertical Scan.", action: "7 / 2 / 4" },
        { title: "Shkval / Radar ON", hint: "O for Shkval TV, I for Radar.", action: "O / I" },
        { title: "Laser designator ON", hint: "Required for Vikhr / Kh-25ML guidance.", action: "Right Shift + O" },
        { title: "Chaff & Flares", hint: "Insert = Chaff, Delete = Flares, Q = Program.", action: "Ins / Del / Q" },
      ],
      landing: COMMON_LANDING,
      shutdown: COMMON_SHUTDOWN,
    },
    quickref: {
      nav: [
        { label: "Navigation mode", key: "1" },
        { label: "Next / prev waypoint", key: "LCtrl+` / LShift+`" },
        { label: "Autopilot: route", key: "Left Alt + 6" },
        { label: "Autopilot: alt hold", key: "H" },
        { label: "Autopilot: level wings", key: "Left Alt + 3" },
        { label: "Autopilot OFF", key: "Left Alt + 9" },
      ],
      combat: [
        { label: "A/G mode / BVR", key: "7 / 2" },
        { label: "Shkval TV / Radar", key: "O / I" },
        { label: "Laser ON", key: "Right Shift + O" },
        { label: "Target lock / unlock", key: "Enter / Backspace" },
        { label: "Weapon cycle", key: "D" },
        { label: "Cannon", key: "C" },
      ],
      landing: [
        { label: "Return / ILS mode", key: "1 (cycle)" },
        { label: "Gear down", key: "G" },
        { label: "Flaps landing", key: "Left Shift + F" },
        { label: "Airbrake", key: "B" },
        { label: "Drag chute", key: "P" },
        { label: "Wheel brakes", key: "W" },
      ],
      emergency: [
        { label: "Level wings recovery", key: "Left Alt + 3" },
        { label: "ECM Jammer", key: "E" },
        { label: "Jettison weapons", key: "Left Ctrl + W" },
        { label: "Fuel dump", key: "R" },
        { label: "Eject (3×)", key: "Left Ctrl + E" },
        { label: "Master warning mute", key: "Right Shift + N" },
      ],
    },
  },
};

function makeStandardProfile(name, specifics) {
  return {
    name,
    stages: {
      power: specifics.power,
      engines: specifics.engines,
      checks: specifics.checks,
      taxi: specifics.taxi || [
        { title: "Exterior lights ON", hint: "Verify taxi & anti-collision lights.", action: "Switch", signal: "ext_lights_on" },
        { title: "Release parking brake & taxi", hint: "Confirm steering active.", action: "Switch", signal: "parking_brake_off" },
        { title: "Takeoff & climb out", hint: "Advance throttles smoothly to takeoff power.", action: "Throttle", signal: "airborne" },
        { title: "Landing gear UP", hint: "Retract gear once positive climb rate confirmed.", action: "G", signal: "gear_up" },
      ],
      nav: COMMON_NAV,
      combat: COMMON_COMBAT,
      landing: COMMON_LANDING,
      shutdown: COMMON_SHUTDOWN,
    },
    quickref: specifics.quickref || CHECKLISTS.fa18c.quickref,
  };
}

CHECKLISTS.a10c = makeStandardProfile("A-10C II Tank Killer", {
  power: [
    { title: "Battery & Inverter ON", hint: "Right console electrical power panel.", action: "Click", signal: "battery_on" },
    { title: "APU Start & APU GEN ON", hint: "Wait for APU EGT & RPM to stabilize.", action: "Switch", signal: "apu_on" },
    { title: "CDU, EGI, MFCDs & CICU ON", hint: "Start INS alignment (takes ~4 min).", action: "Click" },
  ],
  engines: [
    { title: "Boost pumps & AC Generators ON", hint: "Fuel panel + electrical panel.", action: "Click" },
    { title: "Left throttle to IDLE", hint: "Wait for core RPM ~60% and ITT normal.", action: "Right Alt + Home", signal: "left_engine_started" },
    { title: "Right throttle to IDLE", hint: "Wait for core RPM ~60% and ITT normal.", action: "Right Ctrl + Home", signal: "right_engine_started" },
    { title: "APU OFF & Close canopy", hint: "Turn APU generator and APU switch OFF.", action: "Left Ctrl + C", signal: "canopy_closed" },
  ],
  checks: [
    { title: "EAC & RDR ALTM ON", hint: "After CDU alignment reaches 4.0 0.8 and NAV selected.", action: "Click" },
    { title: "Flaps to MVR (7°)", hint: "Verify takeoff flap position.", action: "Switch", signal: "flaps_set" },
    { title: "Arm ejection seat & CMSP ON", hint: "Set countermeasures to SEMI or MAN.", action: "Click" },
  ],
});

CHECKLISTS.f14b = makeStandardProfile("F-14B Tomcat", {
  power: [
    { title: "Request ground power & air", hint: "Comms menu F8 Ground Crew.", action: "\\ → F8" },
    { title: "ICS & Oxygen ON, Canopy CLOSED", hint: "Seal canopy before engine crank.", action: "Left Ctrl + C", signal: "canopy_closed" },
    { title: "ICS / Jester: Start INS alignment", hint: "Ask Jester for Coarse or Fine align.", action: "A → Jester" },
  ],
  engines: [
    { title: "Engine Crank RIGHT → Throttle IDLE", hint: "At 20% RPM move right throttle to IDLE.", action: "Right Shift + Home", signal: "right_engine_started" },
    { title: "Engine Crank LEFT → Throttle IDLE", hint: "At 20% RPM move left throttle to IDLE.", action: "Right Alt + Home", signal: "left_engine_started" },
    { title: "Disconnect ground air & power", hint: "Confirm generators online.", action: "\\ → F8" },
  ],
  checks: [
    { title: "AFCS Pitch/Roll/Yaw & Master Reset", hint: "Left console AFCS panel.", action: "Click" },
    { title: "Wings AUTO & Flaps FULL", hint: "Verify wing sweep 20° forward.", action: "Switch", signal: "flaps_set" },
    { title: "Arm ejection seat", hint: "Top of ejection seat.", action: "Click" },
  ],
});

CHECKLISTS.ah64d = makeStandardProfile("AH-64D Apache", {
  power: [
    { title: "Master Ignition BATT", hint: "Left console power panel.", action: "Click", signal: "battery_on" },
    { title: "APU Start button", hint: "Wait for APU ON light and MPDs active.", action: "Switch", signal: "apu_on" },
    { title: "Close canopy door", hint: "Confirm door latched.", action: "Left Ctrl + C", signal: "canopy_closed" },
  ],
  engines: [
    { title: "Engine 1 Start → Power Lever IDLE", hint: "Verify Ng > 63% and oil pressure green.", action: "Click", signal: "left_engine_started" },
    { title: "Engine 2 Start → Power Lever IDLE", hint: "Verify Ng > 63%.", action: "Click", signal: "right_engine_started" },
    { title: "Both Power Levers to FLY", hint: "Advance smoothly to 101% Nr.", action: "PgUp", signal: "engines_running" },
    { title: "APU OFF", hint: "Once both generators are online.", action: "Click" },
  ],
  checks: [
    { title: "IHADSS Boresight", hint: "WPN → BORESIGHT → IHADSS.", action: "MPD" },
    { title: "George AI / TSD Map check", hint: "Confirm waypoints on TSD.", action: "MPD" },
  ],
});

CHECKLISTS.f15e = makeStandardProfile("F-15E Strike Eagle", {
  power: [
    { title: "Battery & JFS ON", hint: "Left console electrical panel.", action: "Click", signal: "battery_on" },
    { title: "Close canopy", hint: "Lock canopy handle.", action: "Left Ctrl + C", signal: "canopy_closed" },
    { title: "MPDs, HUD & INS GC Align", hint: "Set INS knob to GC and enter coords.", action: "Click" },
  ],
  engines: [
    { title: "Right engine start → IDLE", hint: "Wait for 20% RPM then advance throttle.", action: "Right Shift + Home", signal: "right_engine_started" },
    { title: "Left engine start → IDLE", hint: "Wait for 20% RPM then advance throttle.", action: "Right Alt + Home", signal: "left_engine_started" },
    { title: "Confirm both engines stabilized", hint: "Generators online, cautions clear.", action: "Monitor", signal: "engines_running" },
  ],
  checks: [
    { title: "INS to NAV & Flaps DOWN", hint: "Confirm takeoff trim centered.", action: "Switch", signal: "flaps_set" },
    { title: "Arm ejection seat & Radar OPR", hint: "Confirm A/A or A/G master mode.", action: "Click" },
  ],
});

CHECKLISTS.av8b = makeStandardProfile("AV-8B Harrier", {
  power: [
    { title: "Battery & Generators ON", hint: "Right console electrical panel.", action: "Click", signal: "battery_on" },
    { title: "Close canopy", hint: "Lock canopy handle.", action: "Left Ctrl + C", signal: "canopy_closed" },
    { title: "INS to GND & MPCDs ON", hint: "Enter alignment if required.", action: "Click" },
  ],
  engines: [
    { title: "DECS, Fuel pumps & Eng Start ON", hint: "Wait for RPM rise.", action: "Click", signal: "apu_on" },
    { title: "Throttle to IDLE", hint: "Advance over cutoff stop.", action: "Right Shift + Home", signal: "left_engine_started" },
  ],
  checks: [
    { title: "Flaps AUTO / STOL & Nozzles 10°", hint: "Match conventional or STO takeoff.", action: "Switch", signal: "flaps_set" },
    { title: "INS to IFA & Seat ARMED", hint: "Clear master caution.", action: "Click" },
  ],
});

CHECKLISTS.m2000c = makeStandardProfile("Mirage 2000C", {
  power: [
    { title: "Battery & Alternators ON", hint: "Right console electrical panel.", action: "Click", signal: "battery_on" },
    { title: "Close & lock canopy", hint: "Pull lock lever forward.", action: "Left Ctrl + C", signal: "canopy_closed" },
    { title: "INS ALN & PCN check", hint: "Validate waypoint coordinates.", action: "Click" },
  ],
  engines: [
    { title: "Fuel pumps & Starter button", hint: "Hold starter cover open and press.", action: "Click", signal: "apu_on" },
    { title: "Throttle to IDLE", hint: "Confirm engine stabilizes ~48% N.", action: "Right Shift + Home", signal: "left_engine_started" },
  ],
  checks: [
    { title: "INS to NAV & FBW test", hint: "Confirm no red flight control warnings.", action: "Click" },
    { title: "Radar Warmup & Seat ARMED", hint: "Verify HUD ON.", action: "Click" },
  ],
});

CHECKLISTS.ka50 = makeStandardProfile("Ka-50 Black Shark III", {
  power: [
    { title: "Batteries 1 & 2 ON", hint: "Right wall electrical panel.", action: "Click", signal: "battery_on" },
    { title: "Close cockpit door", hint: "Confirm door latched.", action: "Left Ctrl + C", signal: "canopy_closed" },
    { title: "INU, ABRIS & EKRAN ON", hint: "Wait for ABRIS map boot.", action: "Click" },
  ],
  engines: [
    { title: "APU start", hint: "Fuel shutoff valve open, start APU.", action: "Click", signal: "apu_on" },
    { title: "Start Left & Right engines", hint: "Open fuel cutoff levers at 20% RPM.", action: "Click", signal: "engines_running" },
    { title: "Throttle levers to AUTO", hint: "Rotor RPM stabilizes at ~90%.", action: "PgUp" },
  ],
  checks: [
    { title: "Autopilot Bank/Pitch/HDG ON", hint: "Right panel blue AP buttons.", action: "Click" },
    { title: "Ejection seat armed & Shkval ON", hint: "Verify laser standby.", action: "Click" },
  ],
});

CHECKLISTS.generic = makeStandardProfile("Generic DCS Aircraft", {
  power: [
    { title: "Battery / Electrical power ON", hint: "Verify cockpit buses powered.", action: "Switch", signal: "battery_on" },
    { title: "Close the canopy", hint: "Confirm canopy sealed.", action: "Left Ctrl + C", signal: "canopy_closed" },
    { title: "APU / Ground power ON", hint: "Prepare for engine start.", action: "Switch", signal: "apu_on" },
  ],
  engines: [
    { title: "Start Left / Main engine", hint: "Wait for RPM stabilization.", action: "Right Alt + Home", signal: "left_engine_started" },
    { title: "Start Right engine (if twin)", hint: "Wait for RPM stabilization.", action: "Right Ctrl + Home", signal: "right_engine_started" },
    { title: "Generators ON & APU OFF", hint: "Confirm normal electrical load.", action: "Click" },
  ],
  checks: [
    { title: "Set takeoff flaps & trim", hint: "Verify flight controls free and correct.", action: "Switch", signal: "flaps_set" },
    { title: "Navigation / INS aligned", hint: "Confirm Waypoint 1 on map.", action: "Click" },
  ],
});

export function getChecklistProfile(aircraftId) {
  return CHECKLISTS[aircraftId] || CHECKLISTS.generic;
}
