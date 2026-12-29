-- CockpitPad Web — Lightweight Standalone Flight Export for DCS World
-- Sends aircraft position, flight phase telemetry, switch/mech states, and mission waypoints
-- over local UDP (127.0.0.1:5012) without modifying DCS-BIOS.
-- All DCS API calls are wrapped in pcall() so this script never interrupts DCS or multiplayer.

local CockpitPadExport = {}
CockpitPadExport.host = "127.0.0.1"
CockpitPadExport.port = 5012
CockpitPadExport.interval = 0.15
CockpitPadExport.route_interval = 2.0
CockpitPadExport.last_sent = 0
CockpitPadExport.last_route_sent = 0
CockpitPadExport.udp = nil

local function json_escape(s)
    s = tostring(s or "")
    s = s:gsub("\\", "\\\\")
    s = s:gsub('"', '\\"')
    s = s:gsub("\n", " ")
    s = s:gsub("\r", " ")
    return s
end

local function safe_num(v, default)
    local n = tonumber(v)
    if n == nil or n ~= n or n == math.huge or n == -math.huge then
        return default or 0
    end
    return n
end

local function encode_waypoints(route_tbl)
    if type(route_tbl) ~= "table" or type(route_tbl.route) ~= "table" then
        return "null"
    end
    local items = {}
    local idx = 0
    for _, wp in ipairs(route_tbl.route) do
        if type(wp) == "table" and type(wp.world_point) == "table" then
            local ok_geo, geo = pcall(function()
                return LoLoCoordinatesToGeoCoordinates(wp.world_point.x, wp.world_point.z)
            end)
            if ok_geo and type(geo) == "table" and geo.latitude and geo.longitude then
                local name = wp.name or ("WP " .. tostring(idx))
                local alt_m = safe_num(wp.world_point.y, 0)
                items[#items + 1] = string.format(
                    '{"index":%d,"name":"%s","lat":%.6f,"lon":%.6f,"alt_m":%.1f}',
                    idx,
                    json_escape(name),
                    safe_num(geo.latitude, 0),
                    safe_num(geo.longitude, 0),
                    alt_m
                )
                idx = idx + 1
            end
        end
    end
    if #items == 0 then
        return "null"
    end
    return "[" .. table.concat(items, ",") .. "]"
end

function CockpitPadExport.start()
    local ok, socket = pcall(function()
        package.path = package.path .. ";.\\LuaSocket\\?.lua"
        package.cpath = package.cpath .. ";.\\LuaSocket\\?.dll"
        return require("socket")
    end)
    if ok and socket and socket.udp then
        local udp = socket.udp()
        if udp then
            udp:settimeout(0)
            pcall(function() udp:setpeername(CockpitPadExport.host, CockpitPadExport.port) end)
            CockpitPadExport.udp = udp
        end
    end
end

function CockpitPadExport.step()
    if not CockpitPadExport.udp then
        return
    end
    local ok_t, now = pcall(LoGetModelTime)
    if not ok_t or type(now) ~= "number" then
        return
    end
    if (now - CockpitPadExport.last_sent) < CockpitPadExport.interval then
        return
    end
    CockpitPadExport.last_sent = now

    local aircraft = ""
    local lat, lon, hdg_deg = 0, 0, 0
    local ok_self, self_data = pcall(LoGetSelfData)
    if ok_self and type(self_data) == "table" then
        aircraft = tostring(self_data.Name or "")
        if type(self_data.LatLongAlt) == "table" then
            lat = safe_num(self_data.LatLongAlt.Lat, 0)
            lon = safe_num(self_data.LatLongAlt.Long, 0)
        end
        if self_data.Heading then
            hdg_deg = (safe_num(self_data.Heading, 0) * 180.0 / math.pi) % 360.0
        end
    end

    local ias_ms = 0
    local ok_ias, v_ias = pcall(LoGetIndicatedAirSpeed)
    if ok_ias then ias_ms = safe_num(v_ias, 0) end

    local alt_agl_m = 0
    local ok_agl, v_agl = pcall(LoGetAltitudeAboveGroundLevel)
    if ok_agl then alt_agl_m = safe_num(v_agl, 0) end

    local rpm_left, rpm_right = 0, 0
    local ok_eng, eng = pcall(LoGetEngineInfo)
    if ok_eng and type(eng) == "table" and type(eng.RPM) == "table" then
        rpm_left = safe_num(eng.RPM.left, 0)
        rpm_right = safe_num(eng.RPM.right, 0)
    end

    local gear, flaps, canopy = 1.0, 0.0, 0.0
    local ok_mech, mech = pcall(LoGetMechInfo)
    if ok_mech and type(mech) == "table" then
        if type(mech.gear) == "table" then gear = safe_num(mech.gear.value, 1.0) end
        if type(mech.flaps) == "table" then flaps = safe_num(mech.flaps.value, 0.0) end
        if type(mech.canopy) == "table" then canopy = safe_num(mech.canopy.value, 0.0) end
    end

    local waypoints_json = "null"
    if (now - CockpitPadExport.last_route_sent) >= CockpitPadExport.route_interval or CockpitPadExport.last_route_sent == 0 then
        CockpitPadExport.last_route_sent = now
        local ok_route, route_tbl = pcall(LoGetRoute)
        if ok_route and type(route_tbl) == "table" then
            waypoints_json = encode_waypoints(route_tbl)
        end
    end

    local payload = string.format(
        '{"aircraft":"%s","ias_ms":%.2f,"alt_agl_m":%.2f,"hdg_deg":%.2f,"lat":%.6f,"lon":%.6f,"rpm_left":%.1f,"rpm_right":%.1f,"gear":%.2f,"flaps":%.2f,"canopy":%.2f,"waypoints":%s}',
        json_escape(aircraft),
        ias_ms,
        alt_agl_m,
        hdg_deg,
        lat,
        lon,
        rpm_left,
        rpm_right,
        gear,
        flaps,
        canopy,
        waypoints_json
    )

    pcall(function() CockpitPadExport.udp:send(payload) end)
end

function CockpitPadExport.stop()
    if CockpitPadExport.udp then
        pcall(function() CockpitPadExport.udp:close() end)
        CockpitPadExport.udp = nil
    end
end

local _prevLuaExportStart = LuaExportStart
function LuaExportStart()
    if _prevLuaExportStart then pcall(_prevLuaExportStart) end
    pcall(CockpitPadExport.start)
end

local _prevLuaExportAfterNextFrame = LuaExportAfterNextFrame
function LuaExportAfterNextFrame()
    if _prevLuaExportAfterNextFrame then pcall(_prevLuaExportAfterNextFrame) end
    pcall(CockpitPadExport.step)
end

local _prevLuaExportStop = LuaExportStop
function LuaExportStop()
    pcall(CockpitPadExport.stop)
    if _prevLuaExportStop then pcall(_prevLuaExportStop) end
end
