"use client";

import { Activity, Heart, Loader2, Plus, RefreshCw, Shield, Sword, Trash2 } from "lucide-react";

import { useCallback, useEffect, useState } from "react";

const ACTIVE_GEMS = [
  "Spark",
  "Frostbolt",
  "Cleave",
  "Slam",
  "Ice Shot",
  "Sniper's Mark",
  "Fireball",
  "Lightning Arrow",
  "Raise Zombie",
  "Summon Skeletons",
  "Arc",
  "Cyclone",
  "Righteous Fire",
];

const SUPPORT_GEMS = [
  "Added Lightning Damage Support",
  "Added Cold Damage Support",
  "Added Fire Damage Support",
  "Elemental Focus Support",
  "Faster Attacks Support",
  "Controlled Destruction Support",
  "Minion Damage Support",
  "Concentrated Effect Support",
  "Pierce Support",
  "Fork Support",
];

interface Item {
  baseType: string;
  inventoryId: string;
  explicitMods: string[];
  implicitMods: string[];
}

interface SkillSetup {
  name: string;
  level: number;
  quality: number;
  supportGems: string[];
}

interface BuildMetadata {
  id: string;
  name: string;
  class: string;
  level: number;
  updated_at: string;
}

export default function BuildPlannerPage() {
  const [activeTab, setActiveTab] = useState<"skills" | "gear" | "tree">("skills");
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [activeGems, setActiveGems] = useState<string[]>(ACTIVE_GEMS);
  const [supportGemsList, setSupportGemsList] = useState<string[]>(SUPPORT_GEMS);

  const [showBuildDropdown, setShowBuildDropdown] = useState(false);
  const [buildId, setBuildId] = useState<string | null>(null);
  const [buildName, setBuildName] = useState("unsaved build");
  const [charClass, setCharClass] = useState("Mercenary");
  const [charLevel, setCharLevel] = useState(42);

  const [activeWeaponSet, setActiveWeaponSet] = useState("Set I");
  const [activeLeague, setActiveLeague] = useState("Standard");

  const [classes, setClasses] = useState<string[]>([
    "Mercenary",
    "Witch",
    "Ranger",
    "Warrior",
    "Monk",
    "Sorcerer",
  ]);
  const [slots, setSlots] = useState<string[]>([
    "Weapon",
    "Offhand",
    "Helmet",
    "Chest",
    "Gloves",
    "Boots",
    "Belt",
    "Amulet",
    "Ring1",
    "Ring2",
    "Flask1",
    "Flask2",
    "Flask3",
    "Flask4",
  ]);
  const [baseTypes, setBaseTypes] = useState<Record<string, string[]>>({});
  const [modifiers, setModifiers] = useState<string[]>([]);
  const [cachedTreeNodes, setCachedTreeNodes] = useState<any[]>([]);

  const [equippedItems, setEquippedItems] = useState<Item[]>([
    {
      baseType: "Steel Crossbow",
      inventoryId: "Weapon",
      explicitMods: ["Adds 100 to Physical Damage"],
      implicitMods: [],
    },
  ]);
  const [skillSetups, setSkillSetups] = useState<SkillSetup[]>([
    { name: "Spark", level: 1, quality: 0, supportGems: [] },
  ]);
  const [allocatedPassives, setAllocatedPassives] = useState<string[]>([]);
  const [targetPreferences, setTargetPreferences] = useState<Record<string, number>>({
    life: 1500,
    fire_res: 75,
    cold_res: 75,
    lightning_res: 75,
  });

  const [calculatedStats, setCalculatedStats] = useState<any>({
    life: 500,
    mana: 200,
    energy_shield: 0,
    armour: 0,
    evasion: 0,
    fire_res: 0,
    cold_res: 0,
    lightning_res: 0,
    chaos_res: 0,
    dps: 100,
    ehp: 500,
    strength: 50,
    dexterity: 50,
    intelligence: 50,
  });
  const [recommendations, setRecommendations] = useState<any>({ skills: [], gear: [], tree: [] });

  const [savedBuilds, setSavedBuilds] = useState<BuildMetadata[]>([]);

  const [selectedGearSlot, setSelectedGearSlot] = useState("Helmet");
  const [selectedBaseType, setSelectedBaseType] = useState("");
  const [customModsText, setCustomModsText] = useState("");

  const [selectedActiveGem, setSelectedActiveGem] = useState("");
  const [newSupportGem, setNewSupportGem] = useState("");

  const [treeSearch, setTreeSearch] = useState("");

  const loadSavedBuildsList = useCallback(async () => {
    try {
      const res = await fetch("http://127.0.0.1:8000/api/v1/build/list");
      if (res.ok) {
        const list = await res.json();
        setSavedBuilds(list);
      }
    } catch (e) {
      console.error(e);
    }
  }, []);

  const triggerSync = useCallback(
    async (
      currentId = buildId,
      name = buildName,
      cls = charClass,
      lvl = charLevel,
      items = equippedItems,
      setups = skillSetups,
      passives = allocatedPassives,
      prefs = targetPreferences,
      wSet = activeWeaponSet,
      league = activeLeague
    ) => {
      setLoading(true);
      try {
        const res = await fetch("http://127.0.0.1:8000/api/v1/build/sync", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            id: currentId,
            name,
            character_class: cls,
            character_level: lvl,
            active_weapon_set: wSet,
            active_league: league,
            target_preferences: prefs,
            equipped_items: items,
            skill_setups: setups,
            allocated_passives: passives,
          }),
        });
        if (res.ok) {
          const result = await res.json();
          if (result.stats) setCalculatedStats(result.stats);
          if (result.recommendations) setRecommendations(result.recommendations);
        }
      } catch (e) {
        console.error(e);
      } finally {
        setLoading(false);
      }
    },
    [
      buildId,
      buildName,
      charClass,
      charLevel,
      equippedItems,
      skillSetups,
      allocatedPassives,
      targetPreferences,
      activeWeaponSet,
      activeLeague,
    ]
  );

  useEffect(() => {
    async function loadMetadata() {
      try {
        const res = await fetch("http://127.0.0.1:8000/api/v1/build/options");
        if (res.ok) {
          const data = await res.json();
          if (data.classes) setClasses(data.classes);
          if (data.slots) setSlots(data.slots);
          if (data.base_types) setBaseTypes(data.base_types);
          if (data.modifiers) setModifiers(data.modifiers);
          if (data.active_gems) setActiveGems(data.active_gems);
          if (data.support_gems) setSupportGemsList(data.support_gems);
        }

        const treeRes = await fetch("http://127.0.0.1:8000/api/v1/build/tree");

        if (treeRes.ok) {
          const treeData = await treeRes.json();
          const list: any[] = [];
          Object.entries(treeData.nodes || {}).forEach(([id, n]: [string, any]) => {
            if (n.name && n.stats) {
              list.push({ id, name: n.name, stats: n.stats, isAscendancy: !!n.ascendancyName });
            }
          });
          setCachedTreeNodes(list);
        }
      } catch (e) {
        console.error(e);
      }
    }
    loadMetadata();
    loadSavedBuildsList();
  }, [loadSavedBuildsList]);

  useEffect(() => {
    const handler = setTimeout(() => {
      triggerSync();
    }, 400);
    return () => clearTimeout(handler);
  }, [triggerSync]);

  const handleRefreshCache = useCallback(async () => {
    setRefreshing(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/api/v1/build/refresh-cache", {
        method: "POST",
      });
      if (res.ok) {
        const data = await res.json();
        if (data.options) {
          if (data.options.classes) setClasses(data.options.classes);
          if (data.options.slots) setSlots(data.options.slots);
          if (data.options.base_types) setBaseTypes(data.options.base_types);
          if (data.options.modifiers) setModifiers(data.options.modifiers);
          if (data.options.active_gems) setActiveGems(data.options.active_gems);
          if (data.options.support_gems) setSupportGemsList(data.options.support_gems);
        }
      }
    } catch (e) {
      console.error(e);
    } finally {
      setRefreshing(false);
    }
  }, []);

  const handleSaveBuild = useCallback(
    async (forcedName?: string) => {
      const finalName = forcedName || buildName || "unsaved build";
      setSaving(true);
      try {
        const res = await fetch("http://127.0.0.1:8000/api/v1/build/save", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            id: buildId,
            name: finalName,
            character_class: charClass,
            character_level: charLevel,
            active_weapon_set: activeWeaponSet,
            active_league: activeLeague,
            target_preferences: targetPreferences,
            equipped_items: equippedItems,
            skill_setups: skillSetups,
            allocated_passives: allocatedPassives,
          }),
        });
        if (res.ok) {
          const data = await res.json();
          setBuildId(data.id);
          setBuildName(finalName);
          loadSavedBuildsList();
        }
      } catch (e) {
        console.error(e);
      } finally {
        setSaving(false);
      }
    },
    [
      buildId,
      buildName,
      charClass,
      charLevel,
      activeWeaponSet,
      activeLeague,
      targetPreferences,
      equippedItems,
      skillSetups,
      allocatedPassives,
      loadSavedBuildsList,
    ]
  );

  const handleSaveBuildWithPrompt = useCallback(() => {
    const name = prompt("Enter build name:", "My New Build");
    if (name) {
      handleSaveBuild(name);
    }
  }, [handleSaveBuild]);

  const handleNewBuildClick = useCallback(() => {
    setBuildId(null);
    setBuildName("unsaved build");
    setCharClass("Mercenary");
    setCharLevel(42);
    setEquippedItems([]);
    setSkillSetups([]);
    setAllocatedPassives([]);
    setTargetPreferences({ life: 1500, fire_res: 75, cold_res: 75, lightning_res: 75 });
    setShowBuildDropdown(false);
  }, []);

  useEffect(() => {
    if (!buildId) return;
    const handler = setTimeout(() => {
      handleSaveBuild();
    }, 800);
    return () => clearTimeout(handler);
  }, [buildId, handleSaveBuild]);

  const handleCreateNewBuild = (cName: string, cClass: string, cLevel: number) => {
    setBuildId(null);
    setBuildName(cName);
    setCharClass(cClass);
    setCharLevel(cLevel);
    setEquippedItems([]);
    setSkillSetups([]);
    setAllocatedPassives([]);
    setTargetPreferences({ life: 1500, fire_res: 75, cold_res: 75, lightning_res: 75 });
    setShowModal(false);
  };

  const handleLoadBuild = async (id: string) => {
    setLoading(true);
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/v1/build/load/${id}`);
      if (res.ok) {
        const data = await res.json();
        setBuildId(data.id);
        setBuildName(data.name);
        setCharClass(data.character_class);
        setCharLevel(data.character_level);
        setActiveWeaponSet(data.active_weapon_set || "Set I");
        setActiveLeague(data.active_league || "Standard");
        setTargetPreferences(data.target_preferences || {});
        setEquippedItems(data.equipped_items || []);
        setSkillSetups(data.skill_setups || []);
        setAllocatedPassives(data.allocated_passives || []);
        setShowModal(false);
        triggerSync(
          data.id,
          data.name,
          data.character_class,
          data.character_level,
          data.equipped_items,
          data.skill_setups,
          data.allocated_passives,
          data.target_preferences,
          data.active_weapon_set,
          data.active_league
        );
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  const renderSkillsTab = () => {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between border-b border-zinc-800 pb-4">
          <h2 className="text-xl font-bold text-zinc-100">Skills & Sockets Configuration</h2>
          <div className="flex items-center gap-2">
            <input
              type="text"
              placeholder="e.g. Spark, Frostbolt"
              list="active-gems-list"
              value={selectedActiveGem}
              onChange={(e) => setSelectedActiveGem(e.target.value)}
              className="rounded border border-zinc-800 bg-zinc-950 px-3 py-1.5 text-sm text-zinc-200 focus:outline-none"
            />
            <datalist id="active-gems-list">
              {activeGems.map((gem, i) => (
                <option key={i} value={gem} />
              ))}
            </datalist>

            <button
              onClick={() => {
                if (selectedActiveGem) {
                  setSkillSetups([
                    ...skillSetups,
                    { name: selectedActiveGem, level: 1, quality: 0, supportGems: [] },
                  ]);
                  setSelectedActiveGem("");
                }
              }}
              className="flex items-center gap-1 rounded bg-amber-600 px-3 py-1.5 text-xs font-semibold text-zinc-950 hover:bg-amber-500"
            >
              <Plus className="h-3.5 w-3.5" /> Add Active Gem
            </button>
          </div>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          <div className="space-y-4">
            {skillSetups.length === 0 ? (
              <p className="text-sm text-zinc-500">
                No active skills configured yet. Add one to begin socketing support gems.
              </p>
            ) : (
              skillSetups.map((setup, idx) => (
                <div key={idx} className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-4">
                  <div className="flex items-center justify-between border-b border-zinc-800 pb-2">
                    <span className="font-semibold text-amber-500">{setup.name}</span>
                    <button
                      onClick={() => setSkillSetups(skillSetups.filter((_, i) => i !== idx))}
                      className="text-zinc-500 hover:text-red-500"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  <div className="mt-3 grid grid-cols-2 gap-4">
                    <div>
                      <label className="text-xs text-zinc-400">Gem Level</label>
                      <input
                        type="number"
                        min="1"
                        max="20"
                        value={setup.level}
                        onChange={(e) => {
                          const updated = [...skillSetups];
                          updated[idx].level = Number(e.target.value);
                          setSkillSetups(updated);
                        }}
                        className="mt-1 w-full rounded border border-zinc-800 bg-zinc-950 p-1 text-sm text-zinc-200"
                      />
                    </div>
                    <div>
                      <label className="text-xs text-zinc-400">Gem Quality (%)</label>
                      <input
                        type="number"
                        min="0"
                        max="20"
                        value={setup.quality}
                        onChange={(e) => {
                          const updated = [...skillSetups];
                          updated[idx].quality = Number(e.target.value);
                          setSkillSetups(updated);
                        }}
                        className="mt-1 w-full rounded border border-zinc-800 bg-zinc-950 p-1 text-sm text-zinc-200"
                      />
                    </div>
                  </div>

                  <div className="mt-4">
                    <label className="text-xs text-zinc-400">Linked Support Gems</label>
                    <div className="mt-2 flex flex-wrap gap-2">
                      {setup.supportGems.map((sup, sIdx) => (
                        <span
                          key={sIdx}
                          className="flex items-center gap-1 rounded bg-zinc-850 px-2 py-0.5 text-xs text-zinc-300"
                        >
                          {sup}
                          <button
                            onClick={() => {
                              const updated = [...skillSetups];
                              updated[idx].supportGems = setup.supportGems.filter(
                                (_, i) => i !== sIdx
                              );
                              setSkillSetups(updated);
                            }}
                            className="text-zinc-500 hover:text-red-400"
                          >
                            ×
                          </button>
                        </span>
                      ))}
                    </div>
                    <div className="mt-2 flex gap-2">
                      <input
                        type="text"
                        placeholder="Support Gem name..."
                        list="support-gems-list"
                        value={newSupportGem}
                        onChange={(e) => setNewSupportGem(e.target.value)}
                        className="w-full rounded border border-zinc-855 bg-zinc-950 p-1 text-xs text-zinc-300"
                      />
                      <datalist id="support-gems-list">
                        {supportGemsList.map((sup, i) => (
                          <option key={i} value={sup} />
                        ))}
                      </datalist>

                      <button
                        onClick={() => {
                          if (newSupportGem) {
                            const updated = [...skillSetups];
                            updated[idx].supportGems.push(newSupportGem);
                            setSkillSetups(updated);
                            setNewSupportGem("");
                          }
                        }}
                        className="rounded bg-zinc-800 px-2 py-1 text-xs text-zinc-300 hover:bg-zinc-700"
                      >
                        Link
                      </button>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="rounded-lg border border-zinc-800 bg-zinc-900/20 p-4">
            <h3 className="text-sm font-semibold text-zinc-300">Recommended Gem Support links</h3>
            <div className="mt-3 space-y-2">
              {recommendations.skills?.map((rec: string, i: number) => (
                <div
                  key={i}
                  className="rounded border border-zinc-800/60 bg-zinc-900/30 p-2.5 text-xs text-zinc-300"
                >
                  {rec}
                </div>
              )) || (
                <p className="text-xs text-zinc-600">No active skill recommendations available.</p>
              )}
            </div>
          </div>
        </div>
      </div>
    );
  };

  const renderGearTab = () => {
    const activeBases = baseTypes[selectedGearSlot] || [];
    const activeItem = equippedItems.find((i) => i.inventoryId === selectedGearSlot);

    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between border-b border-zinc-800 pb-4">
          <h2 className="text-xl font-bold text-zinc-100">Gear Editor & Mod Crafting</h2>
          <div className="flex items-center gap-2">
            <label className="text-xs text-zinc-400">Weapon Set</label>
            <select
              value={activeWeaponSet}
              onChange={(e) => setActiveWeaponSet(e.target.value)}
              className="rounded border border-zinc-800 bg-zinc-950 px-2 py-1 text-xs text-zinc-200"
            >
              <option value="Set I">Set I (Main)</option>
              <option value="Set II">Set II (Secondary Swap)</option>
            </select>
          </div>
        </div>

        <div className="grid gap-6 md:grid-cols-3">
          <div className="space-y-2 rounded-lg border border-zinc-800 bg-zinc-900/40 p-4">
            <h3 className="text-sm font-semibold text-zinc-300">Equipped Gear Slots</h3>
            <div className="mt-3 space-y-1">
              {slots.map((s) => {
                const item = equippedItems.find((i) => i.inventoryId === s);
                return (
                  <button
                    key={s}
                    onClick={() => {
                      setSelectedGearSlot(s);
                      setSelectedBaseType(baseTypes[s]?.[0] || "");
                      setCustomModsText("");
                    }}
                    className={`flex w-full items-center justify-between rounded px-3 py-2 text-left text-xs ${
                      selectedGearSlot === s
                        ? "bg-amber-600/10 text-amber-500"
                        : "text-zinc-400 hover:bg-zinc-850"
                    }`}
                  >
                    <span>{s}</span>
                    <span className="text-[10px] text-zinc-500 truncate max-w-[120px]">
                      {item ? item.baseType : "Empty"}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-4 space-y-4">
            <h3 className="text-sm font-semibold text-zinc-300">
              Craft / Edit: <span className="text-amber-500">{selectedGearSlot}</span>
            </h3>

            <div>
              <label className="text-xs text-zinc-400">Base Type</label>
              <select
                value={selectedBaseType}
                onChange={(e) => setSelectedBaseType(e.target.value)}
                className="mt-1 w-full rounded border border-zinc-800 bg-zinc-950 p-2 text-xs text-zinc-200"
              >
                {activeBases.map((b) => (
                  <option key={b} value={b}>
                    {b}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="text-xs text-zinc-400">Modifier List</label>
              <div className="mt-2 space-y-1">
                {activeItem?.explicitMods.map((m, i) => (
                  <div
                    key={i}
                    className="flex items-center justify-between rounded bg-zinc-950 px-2 py-1 text-xs text-zinc-300"
                  >
                    <span>{m}</span>
                    <button
                      onClick={() => {
                        const updated = equippedItems.map((item) => {
                          if (item.inventoryId === selectedGearSlot) {
                            return {
                              ...item,
                              explicitMods: item.explicitMods.filter((_, idx) => idx !== i),
                            };
                          }
                          return item;
                        });
                        setEquippedItems(updated);
                      }}
                      className="text-zinc-500 hover:text-red-400"
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="space-y-2">
              <label className="text-xs text-zinc-400">Add Custom Modifier</label>
              <input
                type="text"
                placeholder="Search or write mod..."
                list="modifiers-list"
                value={customModsText}
                onChange={(e) => setCustomModsText(e.target.value)}
                className="w-full rounded border border-zinc-800 bg-zinc-950 p-2 text-xs text-zinc-300 focus:outline-none"
              />
              <datalist id="modifiers-list">
                {modifiers.map((m, i) => (
                  <option key={i} value={m} />
                ))}
              </datalist>
              <button
                onClick={() => {
                  if (customModsText) {
                    const exists = equippedItems.some((i) => i.inventoryId === selectedGearSlot);
                    if (exists) {
                      const updated = equippedItems.map((item) => {
                        if (item.inventoryId === selectedGearSlot) {
                          return { ...item, explicitMods: [...item.explicitMods, customModsText] };
                        }
                        return item;
                      });
                      setEquippedItems(updated);
                    } else {
                      setEquippedItems([
                        ...equippedItems,
                        {
                          baseType: selectedBaseType,
                          inventoryId: selectedGearSlot,
                          explicitMods: [customModsText],
                          implicitMods: [],
                        },
                      ]);
                    }
                    setCustomModsText("");
                  }
                }}
                className="w-full rounded bg-zinc-800 py-1.5 text-xs font-semibold text-zinc-300 hover:bg-zinc-700"
              >
                Add Modifier
              </button>
            </div>
          </div>

          <div className="space-y-4">
            <div className="rounded-lg border border-zinc-800 bg-zinc-900/20 p-4">
              <h3 className="text-sm font-semibold text-zinc-300">
                Contextual Craft Recommendations
              </h3>
              <div className="mt-3 space-y-2">
                {recommendations.gear?.map((rec: any, i: number) => (
                  <div
                    key={i}
                    className="rounded border border-zinc-800 bg-zinc-900/40 p-2.5 text-xs text-zinc-300"
                  >
                    <div className="font-semibold text-amber-500">{rec.item || rec.slot}</div>
                    <div className="mt-1 text-zinc-400">{rec.action}</div>
                  </div>
                )) || <p className="text-xs text-zinc-600">No craft options available.</p>}
              </div>
            </div>

            <div className="rounded-lg border border-zinc-800 bg-zinc-900/20 p-4">
              <h3 className="text-sm font-semibold text-zinc-300">Target Preference Goals</h3>
              <div className="mt-3 space-y-3">
                {["life", "fire_res", "cold_res", "lightning_res"].map((stat) => (
                  <div key={stat}>
                    <div className="flex items-center justify-between text-xs text-zinc-400">
                      <span className="capitalize">{stat.replace("_", " ")}</span>
                      <span>Target: {targetPreferences[stat]}</span>
                    </div>
                    <input
                      type="range"
                      min="0"
                      max={stat === "life" ? "5000" : "100"}
                      step={stat === "life" ? "100" : "5"}
                      value={targetPreferences[stat]}
                      onChange={(e) =>
                        setTargetPreferences({
                          ...targetPreferences,
                          [stat]: Number(e.target.value),
                        })
                      }
                      className="mt-1 w-full accent-amber-500"
                    />
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  };

  const renderTreeTab = () => {
    const filteredNodes = cachedTreeNodes.filter(
      (n) =>
        n.name.toLowerCase().includes(treeSearch.toLowerCase()) ||
        n.stats.some((s: string) => s.toLowerCase().includes(treeSearch.toLowerCase()))
    );

    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between border-b border-zinc-800 pb-4">
          <h2 className="text-xl font-bold text-zinc-100">Passive Skill Tree & Jewels</h2>
          <div className="flex items-center gap-3">
            <span className="text-xs text-zinc-400">
              Allocated Nodes: {allocatedPassives.length}
            </span>
            <input
              type="text"
              placeholder="Search Life, Armor, Damage..."
              list="tree-nodes-list"
              value={treeSearch}
              onChange={(e) => setTreeSearch(e.target.value)}
              className="rounded border border-zinc-850 bg-zinc-950 px-3 py-1.5 text-xs text-zinc-350 focus:outline-none"
            />
            <datalist id="tree-nodes-list">
              {Array.from(new Set(cachedTreeNodes.map((n) => n.name)))
                .slice(0, 100)
                .map((name, i) => (
                  <option key={i} value={name} />
                ))}
            </datalist>
          </div>
        </div>

        <div className="grid gap-6 md:grid-cols-3">
          <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-4 md:col-span-2 space-y-3">
            <h3 className="text-sm font-semibold text-zinc-300">Allocate Passive Nodes</h3>
            <div className="max-h-[400px] overflow-y-auto space-y-1 pr-2">
              {filteredNodes.slice(0, 100).map((n) => {
                const allocated = allocatedPassives.includes(n.id);
                return (
                  <button
                    key={n.id}
                    onClick={() => {
                      if (allocated) {
                        setAllocatedPassives(allocatedPassives.filter((id) => id !== n.id));
                      } else {
                        setAllocatedPassives([...allocatedPassives, n.id]);
                      }
                    }}
                    className={`flex w-full items-start justify-between rounded p-2 text-left text-xs transition-colors ${
                      allocated
                        ? "bg-amber-600/10 border border-amber-600/30"
                        : "bg-zinc-900/20 hover:bg-zinc-850"
                    }`}
                  >
                    <div>
                      <div className="font-semibold text-zinc-200">{n.name}</div>
                      <div className="mt-0.5 text-zinc-500 text-[10px]">{n.stats.join(", ")}</div>
                    </div>
                    <span
                      className={`text-[10px] px-1.5 py-0.5 rounded ${allocated ? "bg-amber-600/20 text-amber-500" : "bg-zinc-850 text-zinc-500"}`}
                    >
                      {allocated ? "Allocated" : "Allocate"}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="space-y-4">
            <div className="rounded-lg border border-zinc-800 bg-zinc-900/20 p-4">
              <h3 className="text-sm font-semibold text-zinc-300">Tree Recommendations</h3>
              <div className="mt-3 space-y-2">
                {recommendations.tree?.map((rec: string, i: number) => (
                  <div
                    key={i}
                    className="rounded border border-zinc-800 bg-zinc-900/40 p-2.5 text-xs text-zinc-300"
                  >
                    {rec}
                  </div>
                )) || (
                  <p className="text-xs text-zinc-600">
                    No passive tree recommendations available.
                  </p>
                )}
              </div>
            </div>

            <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-4">
              <h3 className="text-sm font-semibold text-zinc-300">Passive Jewel Sockets</h3>
              <div className="mt-3 space-y-2">
                <p className="text-xs text-zinc-500">
                  Insert jewels directly into the tree to gain custom modifications.
                </p>
                <div className="space-y-2 mt-2">
                  <input
                    type="text"
                    placeholder="Jewel mod: +20 to Life"
                    className="w-full rounded border border-zinc-800 bg-zinc-950 p-2 text-xs text-zinc-300"
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        const target = e.currentTarget;
                        if (target.value) {
                          setAllocatedPassives([...allocatedPassives, target.value]);
                          target.value = "";
                        }
                      }
                    }}
                  />
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="flex h-screen bg-zinc-950 font-sans text-zinc-200">
      <div className="w-64 border-r border-zinc-900 bg-zinc-950 flex flex-col p-4 justify-between">
        <div className="space-y-6">
          <div className="border-b border-zinc-900 pb-4 relative">
            <h1 className="text-lg font-bold text-amber-500 mb-2">PoE2 Build Planner</h1>

            {/* Build Dropdown */}
            <div className="relative">
              <button
                onClick={() => setShowBuildDropdown(!showBuildDropdown)}
                className="flex w-full items-center justify-between rounded border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-xs font-semibold text-zinc-300 hover:bg-zinc-800"
              >
                <span className="truncate">Build: {buildId ? buildName : "unsaved build"}</span>
                <span className="text-[10px] text-zinc-500">▼</span>
              </button>

              {showBuildDropdown && (
                <div className="absolute left-0 right-0 z-50 mt-1 max-h-[300px] overflow-y-auto rounded border border-zinc-800 bg-zinc-950 p-2 shadow-xl space-y-2">
                  <div className="flex flex-col gap-1">
                    {!buildId && (
                      <button
                        onClick={() => {
                          handleSaveBuildWithPrompt();
                          setShowBuildDropdown(false);
                        }}
                        className="rounded bg-amber-600 py-1 text-[11px] font-bold text-zinc-950 hover:bg-amber-500"
                      >
                        Save Build
                      </button>
                    )}
                    <button
                      onClick={handleNewBuildClick}
                      className="rounded bg-zinc-850 py-1 text-[11px] font-semibold text-zinc-300 hover:bg-zinc-700"
                    >
                      + New Build
                    </button>
                  </div>

                  <div className="border-t border-zinc-900 pt-2">
                    <span className="text-[10px] text-zinc-500 uppercase font-semibold block mb-1">
                      Load Build
                    </span>
                    {savedBuilds.length === 0 ? (
                      <span className="text-[10px] text-zinc-600 block">No saved builds</span>
                    ) : (
                      savedBuilds.map((b) => (
                        <button
                          key={b.id}
                          onClick={() => {
                            handleLoadBuild(b.id);
                            setShowBuildDropdown(false);
                          }}
                          className={`w-full text-left px-1.5 py-1 text-[11px] rounded truncate block ${
                            buildId === b.id
                              ? "bg-amber-600/10 text-amber-500 font-semibold"
                              : "text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200"
                          }`}
                        >
                          {b.name} (Lvl {b.level})
                        </button>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Sidebar Global Configurations */}
            <div className="mt-3 space-y-2 border-t border-zinc-900/60 pt-3">
              <div className="flex flex-col gap-1">
                <span className="text-[10px] text-zinc-500 uppercase font-semibold">League</span>
                <select
                  value={activeLeague}
                  onChange={(e) => setActiveLeague(e.target.value)}
                  className="rounded border border-zinc-850 bg-zinc-950 px-1.5 py-1 text-[11px] text-zinc-300 focus:outline-none"
                >
                  <option value="Standard">Standard</option>
                  <option value="Hardcore">Hardcore</option>
                </select>
              </div>

              <div className="flex flex-col gap-1">
                <span className="text-[10px] text-zinc-500 uppercase font-semibold">
                  Character Class
                </span>
                <select
                  value={charClass}
                  onChange={(e) => setCharClass(e.target.value)}
                  className="rounded border border-zinc-850 bg-zinc-950 px-1.5 py-1 text-[11px] text-zinc-300 focus:outline-none"
                >
                  {classes.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-1">
                <span className="text-[10px] text-zinc-500 uppercase font-semibold">Level</span>
                <input
                  type="number"
                  min="1"
                  max="100"
                  value={charLevel}
                  onChange={(e) => setCharLevel(Number(e.target.value))}
                  className="rounded border border-zinc-850 bg-zinc-950 px-1.5 py-1 text-[11px] text-zinc-300 focus:outline-none"
                />
              </div>
            </div>
          </div>

          <nav className="space-y-1">
            <button
              onClick={() => setActiveTab("skills")}
              className={`flex w-full items-center gap-2.5 rounded px-3.5 py-2.5 text-sm font-semibold transition-colors ${
                activeTab === "skills"
                  ? "bg-amber-600/10 text-amber-500"
                  : "text-zinc-400 hover:bg-zinc-900/60"
              }`}
            >
              <Sword className="h-4 w-4" /> Skills & Links
            </button>
            <button
              onClick={() => setActiveTab("gear")}
              className={`flex w-full items-center gap-2.5 rounded px-3.5 py-2.5 text-sm font-semibold transition-colors ${
                activeTab === "gear"
                  ? "bg-amber-600/10 text-amber-500"
                  : "text-zinc-400 hover:bg-zinc-900/60"
              }`}
            >
              <Shield className="h-4 w-4" /> Crafting & Gear
            </button>
            <button
              onClick={() => setActiveTab("tree")}
              className={`flex w-full items-center gap-2.5 rounded px-3.5 py-2.5 text-sm font-semibold transition-colors ${
                activeTab === "tree"
                  ? "bg-amber-600/10 text-amber-500"
                  : "text-zinc-400 hover:bg-zinc-900/60"
              }`}
            >
              <Activity className="h-4 w-4" /> Passive Skill Tree
            </button>
          </nav>
        </div>

        <div className="space-y-2 border-t border-zinc-900 pt-4">
          <button
            onClick={handleRefreshCache}
            disabled={refreshing}
            className="flex w-full items-center justify-center gap-2 rounded bg-zinc-900 py-2 text-xs font-semibold border border-zinc-800 text-zinc-300 hover:bg-zinc-850 disabled:opacity-50"
          >
            {refreshing ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5" />
            )}
            Sync GGG Data
          </button>
        </div>
      </div>

      <div className="flex-1 flex flex-col min-w-0 bg-zinc-900/10">
        <header className="h-14 border-b border-zinc-900 flex items-center justify-between px-6 bg-zinc-950/20">
          <div className="text-sm font-semibold text-zinc-350">
            {activeTab === "skills"
              ? "Skills Tab"
              : activeTab === "gear"
                ? "Gear & Crafting Tab"
                : "Passive Skill Tree"}
          </div>
          {loading && <Loader2 className="h-4 w-4 animate-spin text-amber-500" />}
        </header>

        <main className="flex-1 overflow-y-auto p-6">
          {activeTab === "skills"
            ? renderSkillsTab()
            : activeTab === "gear"
              ? renderGearTab()
              : renderTreeTab()}
        </main>
      </div>

      <div className="w-80 border-l border-zinc-900 bg-zinc-950 p-6 space-y-6">
        <h2 className="text-sm font-bold text-zinc-100 uppercase tracking-wider">
          Character Stats
        </h2>

        <div className="space-y-4">
          <div className="rounded border border-zinc-900 bg-zinc-900/20 p-3 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs text-zinc-400">Effective Hit Pool (EHP)</span>
              <span className="text-sm font-bold text-green-500">{calculatedStats.ehp || 500}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-xs text-zinc-400">Total DPS</span>
              <span className="text-sm font-bold text-red-500">{calculatedStats.dps || 100}</span>
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex justify-between text-xs text-zinc-400">
              <span className="flex items-center gap-1">
                <Heart className="h-3 w-3 text-red-500" /> Life
              </span>
              <span className="font-semibold text-zinc-200">{calculatedStats.life || 500}</span>
            </div>
            <div className="flex justify-between text-xs text-zinc-400">
              <span className="flex items-center gap-1">
                <Shield className="h-3 w-3 text-blue-500" /> Energy Shield
              </span>
              <span className="font-semibold text-zinc-200">
                {calculatedStats.energy_shield || 0}
              </span>
            </div>
            <div className="flex justify-between text-xs text-zinc-400">
              <span className="flex items-center gap-1">
                <Activity className="h-3 w-3 text-yellow-500" /> Mana
              </span>
              <span className="font-semibold text-zinc-200">{calculatedStats.mana || 200}</span>
            </div>
          </div>

          <div className="border-t border-zinc-900 pt-4 space-y-2">
            <h3 className="text-xs font-bold text-zinc-400 uppercase">Resistances</h3>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="flex justify-between bg-red-950/20 border border-red-900/25 rounded p-2 text-red-400">
                <span>Fire</span>
                <span>{calculatedStats.fire_res || 0}%</span>
              </div>
              <div className="flex justify-between bg-blue-950/20 border border-blue-900/25 rounded p-2 text-blue-400">
                <span>Cold</span>
                <span>{calculatedStats.cold_res || 0}%</span>
              </div>
              <div className="flex justify-between bg-yellow-950/20 border border-yellow-900/25 rounded p-2 text-yellow-400">
                <span>Light</span>
                <span>{calculatedStats.lightning_res || 0}%</span>
              </div>
              <div className="flex justify-between bg-purple-950/20 border border-purple-900/25 rounded p-2 text-purple-400">
                <span>Chaos</span>
                <span>{calculatedStats.chaos_res || 0}%</span>
              </div>
            </div>
          </div>

          <div className="border-t border-zinc-900 pt-4 space-y-2 text-xs">
            <h3 className="text-xs font-bold text-zinc-400 uppercase">Core Attributes</h3>
            <div className="flex justify-between text-zinc-400">
              <span>Strength</span>
              <span className="text-zinc-200">{calculatedStats.strength || 50}</span>
            </div>
            <div className="flex justify-between text-zinc-400">
              <span>Dexterity</span>
              <span className="text-zinc-200">{calculatedStats.dexterity || 50}</span>
            </div>
            <div className="flex justify-between text-zinc-400">
              <span>Intelligence</span>
              <span className="text-zinc-200">{calculatedStats.intelligence || 50}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
