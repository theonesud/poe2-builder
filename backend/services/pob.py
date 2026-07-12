import re
from typing import Any, Dict, List

import lupa

LUA_CALC_SCRIPT = """
function calculate_stats(items, passives)
    local stats = {
        life = 500,
        mana = 200,
        energy_shield = 0,
        armour = 0,
        evasion = 0,
        fire_res = 0,
        cold_res = 0,
        lightning_res = 0,
        chaos_res = 0,
        dps = 100,
        attack_speed = 1.0,
        increased_life = 0,
        increased_dmg = 0
    }

    local function parse_modifier(mod)
        local val = tonumber(mod:match("[%+%-]?(%d+)"))
        if not val then return end

        if mod:find("maximum Life") then
            if mod:find("%%") then
                stats.increased_life = stats.increased_life + val
            else
                stats.life = stats.life + val
            end
        elseif mod:find("Energy Shield") then
            stats.energy_shield = stats.energy_shield + val
        elseif mod:find("Armour") then
            stats.armour = stats.armour + val
        elseif mod:find("Evasion") then
            stats.evasion = stats.evasion + val
        elseif mod:find("Fire Resistance") then
            stats.fire_res = stats.fire_res + val
        elseif mod:find("Cold Resistance") then
            stats.cold_res = stats.cold_res + val
        elseif mod:find("Lightning Resistance") then
            stats.lightning_res = stats.lightning_res + val
        elseif mod:find("Chaos Resistance") then
            stats.chaos_res = stats.chaos_res + val
        elseif mod:find("all Elemental Resistances") then
            stats.fire_res = stats.fire_res + val
            stats.cold_res = stats.cold_res + val
            stats.lightning_res = stats.lightning_res + val
        elseif mod:find("increased Physical Damage") or mod:find("increased Damage") then
            stats.increased_dmg = stats.increased_dmg + val
        elseif mod:find("Attack Speed") then
            local speed_val = val / 100.0
            stats.attack_speed = stats.attack_speed + speed_val
        end
    end

    for _, item in ipairs(items) do
        if item.explicitMods then
            for _, mod in ipairs(item.explicitMods) do
                parse_modifier(mod)
            end
        end
        if item.implicitMods then
            for _, mod in ipairs(item.implicitMods) do
                parse_modifier(mod)
            end
        end
    end

    for _, mod in ipairs(passives) do
        parse_modifier(mod)
    end

    stats.life = math.floor(stats.life * (1 + stats.increased_life / 100))
    stats.dps = math.floor(stats.dps * (1 + stats.increased_dmg / 100) * stats.attack_speed)

    local avg_res = (math.min(75, stats.fire_res) + math.min(75, stats.cold_res) + math.min(75, stats.lightning_res)) / 300
    stats.ehp = math.floor((stats.life + stats.energy_shield) / (1.0 - math.min(0.75, avg_res)))

    return stats
end
"""


class PobLuaEngine:
    def __init__(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(LUA_CALC_SCRIPT)
        self.calc_func = self.lua.globals().calculate_stats

    def calculate(
        self, equipped_items: List[Dict[str, Any]], passive_mods: List[str]
    ) -> Dict[str, Any]:
        lua_items = self.lua.table()
        for i, item in enumerate(equipped_items):
            lua_item = self.lua.table(
                explicitMods=self.lua.table(*item.get("explicitMods", [])),
                implicitMods=self.lua.table(*item.get("implicitMods", [])),
            )
            lua_items[i + 1] = lua_item

        lua_passives = self.lua.table(*passive_mods)
        res = self.calc_func(lua_items, lua_passives)
        return dict(res)
