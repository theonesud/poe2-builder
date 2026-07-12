"use client";

import { useEffect, useState } from "react";

interface Item {
  baseType: string;
  inventoryId: string;
  explicitMods: string[];
  implicitMods: string[];
}

export default function BuildPlannerPage() {
  const [userId] = useState(() => "33333333-3333-3333-3333-333333333333");
  const [charClass, setCharClass] = useState("Mercenary");
  const [charLevel, setCharLevel] = useState(42);
  const [charName, setCharName] = useState("Level42Mercenary");

  // Real GGG Metadata states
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
  ]);
  const [baseTypes, setBaseTypes] = useState<Record<string, string[]>>({});
  const [modifiers, setModifiers] = useState<string[]>([]);
  const [loadingMetadata, setLoadingMetadata] = useState(true);

  const [equippedItems, setEquippedItems] = useState<Item[]>([
    {
      baseType: "Steel Crossbow",
      inventoryId: "Weapon",
      explicitMods: ["Adds 100 to Physical Damage", "10% increased Critical Strike Chance"],
      implicitMods: [],
    },
    {
      baseType: "Crossbow 2",
      inventoryId: "Offhand",
      explicitMods: [
        "Adds 50 to Physical Damage",
        "Adds 20 to Cold Damage",
        "38% increased Elemental Damage",
      ],
      implicitMods: [],
    },
    {
      baseType: "Heavy Armor",
      inventoryId: "Chest",
      explicitMods: ["+492 to Armour", "+15% to Fire Resistance", "+15% to maximum Life"],
      implicitMods: [],
    },
  ]);

  const [passives, setPassives] = useState<string[]>([
    "+104 to maximum Life",
    "+25% to Attack Speed",
    "30% increased Physical Damage",
  ]);

  const [newPassive, setNewPassive] = useState("");
  const [selectedSlot, setSelectedSlot] = useState<string>("Helmet");
  const [selectedBaseType, setSelectedBaseType] = useState<string>("");
  const [newMod, setNewMod] = useState<string>("");
  const [currentItemMods, setCurrentItemMods] = useState<string[]>([]);

  const [stats, setStats] = useState<any>(null);
  const [recommendations, setRecommendations] = useState<any>(null);
  const [isSyncing, setIsSyncing] = useState(false);

  const activeBases = baseTypes[selectedSlot] || [];

  // Fetch live GGG options
  useEffect(() => {
    async function fetchMetadata() {
      try {
        const r = await fetch("http://127.0.0.1:8000/api/v1/build/options");
        if (r.ok) {
          const data = await r.json();
          if (data.classes) setClasses(data.classes);
          if (data.slots) setSlots(data.slots);
          if (data.base_types) setBaseTypes(data.base_types);
          if (data.modifiers) setModifiers(data.modifiers);
        }
      } catch (e) {
        console.error("Failed fetching live metadata", e);
      } finally {
        setLoadingMetadata(false);
      }
    }
    fetchMetadata();
  }, []);

  useEffect(() => {
    if (activeBases.length > 0) {
      setSelectedBaseType(activeBases[0]);
    }
  }, [activeBases[0]]);

  const handleSync = async () => {
    setIsSyncing(true);
    try {
      const syncResp = await fetch("http://127.0.0.1:8000/api/v1/build/sync", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: userId,
          is_manual: true,
          character_name: charName,
          character_class: charClass,
          character_level: charLevel,
          equipped_items: equippedItems,
          passives: passives,
          stash_items: [],
        }),
      });
      const syncData = await syncResp.json();
      if (syncData.status === "success") {
        setStats(syncData.stats);
      }

      const recResp = await fetch("http://127.0.0.1:8000/api/v1/build/recommend", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: userId,
          is_manual: true,
          league: "Standard",
        }),
      });
      const recData = await recResp.json();
      setRecommendations(recData);
    } catch (err) {
      console.error(err);
    } finally {
      setIsSyncing(false);
    }
  };

  const addItemMod = () => {
    if (newMod && !currentItemMods.includes(newMod)) {
      setCurrentItemMods([...currentItemMods, newMod]);
      setNewMod("");
    }
  };

  const removeItemMod = (m: string) => {
    setCurrentItemMods(currentItemMods.filter((x) => x !== m));
  };

  const saveItem = () => {
    const existing = equippedItems.filter((i) => i.inventoryId !== selectedSlot);
    const newItem: Item = {
      baseType: selectedBaseType,
      inventoryId: selectedSlot,
      explicitMods: [...currentItemMods],
      implicitMods: [],
    };
    setEquippedItems([...existing, newItem]);
    setCurrentItemMods([]);
  };

  const removeItem = (slotToRemove: string) => {
    setEquippedItems(equippedItems.filter((i) => i.inventoryId !== slotToRemove));
  };

  const addPassive = () => {
    if (newPassive && !passives.includes(newPassive)) {
      setPassives([...passives, newPassive]);
      setNewPassive("");
    }
  };

  const removePassive = (p: string) => {
    setPassives(passives.filter((x) => x !== p));
  };

  return (
    <main className="min-h-screen bg-neutral-950 text-neutral-100 p-6 flex flex-col gap-6">
      <header className="flex justify-between items-center border-b border-neutral-800 pb-4">
        <div>
          <h1 className="text-2xl font-bold tracking-wider text-[#d4af37]">
            PATH OF EXILE 2 BUILD PLANNER
          </h1>
          <p className="text-sm text-neutral-400">
            {loadingMetadata
              ? "Loading live GGG trade & skilltree options..."
              : "Create, analyze, and optimize your manual builds"}
          </p>
        </div>
        <button
          onClick={handleSync}
          disabled={isSyncing}
          className="bg-[#d4af37] text-neutral-950 font-bold px-6 py-2 rounded shadow hover:bg-[#b8952b] transition disabled:opacity-50"
        >
          {isSyncing ? "Syncing..." : "Sync & Calculate"}
        </button>
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 flex-1">
        {/* Column 1: Character Info & Passives */}
        <section className="bg-neutral-900/60 border border-neutral-850 p-5 rounded-lg flex flex-col gap-5 backdrop-blur-md">
          <h2 className="text-lg font-bold border-b border-neutral-800 pb-2 text-[#d4af37]">
            Character Info & Passives
          </h2>
          <div className="flex flex-col gap-3">
            <div>
              <label className="text-xs uppercase tracking-wider text-neutral-400 block mb-1">
                Name
              </label>
              <input
                type="text"
                value={charName}
                onChange={(e) => setCharName(e.target.value)}
                className="w-full bg-neutral-950 border border-neutral-800 rounded p-2 text-sm focus:outline-none focus:border-[#d4af37]"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs uppercase tracking-wider text-neutral-400 block mb-1">
                  Class
                </label>
                <select
                  value={charClass}
                  onChange={(e) => setCharClass(e.target.value)}
                  className="w-full bg-neutral-950 border border-neutral-800 rounded p-2 text-sm focus:outline-none focus:border-[#d4af37]"
                >
                  {classes.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs uppercase tracking-wider text-neutral-400 block mb-1">
                  Level
                </label>
                <input
                  type="number"
                  value={charLevel}
                  onChange={(e) => setCharLevel(parseInt(e.target.value, 10) || 1)}
                  className="w-full bg-neutral-950 border border-neutral-800 rounded p-2 text-sm focus:outline-none focus:border-[#d4af37]"
                />
              </div>
            </div>
          </div>

          <div className="flex flex-col gap-3 flex-1">
            <h3 className="text-sm font-bold text-neutral-300">Passive Tree Modifiers</h3>
            <div className="flex gap-2">
              <input
                list="modifiers-list"
                type="text"
                value={newPassive}
                onChange={(e) => setNewPassive(e.target.value)}
                placeholder="Select or enter modifier..."
                className="flex-1 bg-neutral-950 border border-neutral-800 rounded p-2 text-sm focus:outline-none focus:border-[#d4af37]"
              />
              <datalist id="modifiers-list">
                {modifiers.map((m) => (
                  <option key={m} value={m} />
                ))}
              </datalist>
              <button
                onClick={addPassive}
                className="bg-neutral-800 border border-neutral-700 hover:bg-neutral-700 px-3 py-2 rounded text-sm transition"
              >
                Add
              </button>
            </div>
            <div className="flex-1 overflow-y-auto max-h-64 border border-neutral-800 bg-neutral-950 rounded p-3 flex flex-col gap-2">
              {passives.map((p, idx) => (
                <div
                  key={idx}
                  className="flex justify-between items-center text-xs bg-neutral-900 border border-neutral-850 p-2 rounded"
                >
                  <span className="text-neutral-300">{p}</span>
                  <button
                    onClick={() => removePassive(p)}
                    className="text-red-500 hover:text-red-400"
                  >
                    ✕
                  </button>
                </div>
              ))}
              {passives.length === 0 && (
                <div className="text-neutral-500 text-xs text-center my-auto">
                  No passives added yet.
                </div>
              )}
            </div>
          </div>
        </section>

        {/* Column 2: Equipment Grid & Item Creator */}
        <section className="bg-neutral-900/60 border border-neutral-850 p-5 rounded-lg flex flex-col gap-5 backdrop-blur-md">
          <h2 className="text-lg font-bold border-b border-neutral-800 pb-2 text-[#d4af37]">
            Equipment Planner
          </h2>
          <div className="flex flex-col gap-4">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs uppercase tracking-wider text-neutral-400 block mb-1">
                  Slot
                </label>
                <select
                  value={selectedSlot}
                  onChange={(e) => setSelectedSlot(e.target.value)}
                  className="w-full bg-neutral-950 border border-neutral-800 rounded p-2 text-sm focus:outline-none focus:border-[#d4af37]"
                >
                  {slots.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs uppercase tracking-wider text-neutral-400 block mb-1">
                  Base Type
                </label>
                <select
                  value={selectedBaseType}
                  onChange={(e) => setSelectedBaseType(e.target.value)}
                  className="w-full bg-neutral-950 border border-neutral-800 rounded p-2 text-sm focus:outline-none focus:border-[#d4af37]"
                >
                  {activeBases.map((b) => (
                    <option key={b} value={b}>
                      {b}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex flex-col gap-2">
              <label className="text-xs uppercase tracking-wider text-neutral-400">
                Item Modifiers
              </label>
              <div className="flex gap-2">
                <input
                  list="item-mods-list"
                  type="text"
                  value={newMod}
                  onChange={(e) => setNewMod(e.target.value)}
                  placeholder="Select or enter modifier..."
                  className="flex-1 bg-neutral-950 border border-neutral-800 rounded p-2 text-sm focus:outline-none focus:border-[#d4af37]"
                />
                <datalist id="item-mods-list">
                  {modifiers.map((m) => (
                    <option key={m} value={m} />
                  ))}
                </datalist>
                <button
                  onClick={addItemMod}
                  className="bg-neutral-800 border border-neutral-700 hover:bg-neutral-700 px-3 py-2 rounded text-sm transition"
                >
                  Add
                </button>
              </div>
              <div className="min-h-24 max-h-32 overflow-y-auto border border-neutral-800 bg-neutral-950 rounded p-2 flex flex-col gap-1.5">
                {currentItemMods.map((m, idx) => (
                  <div
                    key={idx}
                    className="flex justify-between items-center text-xs bg-neutral-900 border border-neutral-850 px-2 py-1 rounded"
                  >
                    <span className="text-[#d4af37]">{m}</span>
                    <button
                      onClick={() => removeItemMod(m)}
                      className="text-red-500 hover:text-red-400"
                    >
                      ✕
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <button
              onClick={saveItem}
              className="w-full bg-[#d4af37]/15 border border-[#d4af37] text-[#d4af37] py-2 rounded text-sm font-semibold hover:bg-[#d4af37]/25 transition"
            >
              Equip Item to {selectedSlot}
            </button>
          </div>

          <div className="flex-1 overflow-y-auto max-h-60 border border-neutral-800 bg-neutral-950 rounded p-3 flex flex-col gap-3">
            <h3 className="text-sm font-bold text-neutral-300">Equipped Gear</h3>
            {equippedItems.map((item, idx) => (
              <div
                key={idx}
                className="flex flex-col gap-1 bg-neutral-900 border border-neutral-850 p-2.5 rounded relative group"
              >
                <button
                  onClick={() => removeItem(item.inventoryId)}
                  className="absolute right-2 top-2 text-red-500 hover:text-red-400 text-xs hidden group-hover:block"
                >
                  Remove
                </button>
                <div className="text-xs uppercase tracking-wider text-[#d4af37]">
                  {item.inventoryId}
                </div>
                <div className="text-sm font-semibold text-neutral-100">{item.baseType}</div>
                <div className="flex flex-wrap gap-1 mt-1">
                  {item.explicitMods.map((m, i) => (
                    <span
                      key={i}
                      className="text-[10px] bg-neutral-950 text-neutral-300 border border-neutral-800 px-1.5 py-0.5 rounded"
                    >
                      {m}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Column 3: Live Stats & Upgrade Recommendations */}
        <section className="bg-neutral-900/60 border border-neutral-850 p-5 rounded-lg flex flex-col gap-5 backdrop-blur-md">
          <h2 className="text-lg font-bold border-b border-neutral-800 pb-2 text-[#d4af37]">
            Calculated Stats & Analysis
          </h2>
          {stats ? (
            <div className="grid grid-cols-2 gap-4">
              <div className="bg-neutral-950 border border-neutral-800 p-3 rounded text-center">
                <div className="text-xs uppercase text-neutral-400">Total EHP</div>
                <div className="text-2xl font-bold text-green-400">{stats.ehp}</div>
              </div>
              <div className="bg-neutral-950 border border-neutral-800 p-3 rounded text-center">
                <div className="text-xs uppercase text-neutral-400">Total DPS</div>
                <div className="text-2xl font-bold text-[#d4af37]">{stats.dps}</div>
              </div>
              <div className="bg-neutral-950 border border-neutral-800 p-3 rounded text-center col-span-2 grid grid-cols-3 gap-2">
                <div>
                  <div className="text-[10px] uppercase text-neutral-400">Fire Res</div>
                  <div
                    className={`text-base font-bold ${stats.fire_res >= 75 ? "text-green-400" : "text-red-400"}`}
                  >
                    {stats.fire_res}%
                  </div>
                </div>
                <div>
                  <div className="text-[10px] uppercase text-neutral-400">Cold Res</div>
                  <div
                    className={`text-base font-bold ${stats.cold_res >= 75 ? "text-green-400" : "text-red-400"}`}
                  >
                    {stats.cold_res}%
                  </div>
                </div>
                <div>
                  <div className="text-[10px] uppercase text-neutral-400">Lightning Res</div>
                  <div
                    className={`text-base font-bold ${stats.lightning_res >= 75 ? "text-green-400" : "text-red-400"}`}
                  >
                    {stats.lightning_res}%
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="text-neutral-500 text-sm text-center py-10 border border-neutral-800 rounded bg-neutral-950">
              Click "Sync & Calculate" to retrieve current character statistics.
            </div>
          )}

          <div className="flex-1 flex flex-col gap-4 overflow-y-auto max-h-[30rem]">
            <h3 className="text-sm font-bold text-neutral-300">Upgrade Recommendations</h3>
            {recommendations ? (
              <div className="flex flex-col gap-4">
                {/* Weaknesses */}
                {recommendations.weaknesses?.length > 0 && (
                  <div className="flex flex-col gap-2">
                    <div className="text-xs font-semibold text-red-400 uppercase tracking-wider">
                      Identified Weaknesses
                    </div>
                    {recommendations.weaknesses.map((w: any, idx: number) => (
                      <div
                        key={idx}
                        className="bg-red-950/20 border border-red-900/50 p-2 rounded text-xs flex justify-between"
                      >
                        <span>
                          {w.display} ({w.current}% / {w.target}%)
                        </span>
                        <span className="font-bold text-red-400">{w.priority} Priority</span>
                      </div>
                    ))}
                  </div>
                )}

                {/* Crafts */}
                {recommendations.recommendations?.craft?.length > 0 && (
                  <div className="flex flex-col gap-2">
                    <div className="text-xs font-semibold text-[#d4af37] uppercase tracking-wider">
                      Recommended Crafts
                    </div>
                    {recommendations.recommendations.craft.map((c: any, idx: number) => (
                      <div
                        key={idx}
                        className="bg-neutral-950 border border-neutral-850 p-2 rounded text-xs flex flex-col gap-1"
                      >
                        <div className="font-bold text-[#d4af37]">
                          {c.item} ({c.slot})
                        </div>
                        <div className="text-neutral-300">{c.action}</div>
                      </div>
                    ))}
                  </div>
                )}

                {/* Buy Upgrades */}
                {recommendations.recommendations?.buy?.length > 0 && (
                  <div className="flex flex-col gap-2">
                    <div className="text-xs font-semibold text-green-400 uppercase tracking-wider">
                      Market Upgrades
                    </div>
                    {recommendations.recommendations.buy.map((b: any, idx: number) => (
                      <a
                        key={idx}
                        href={b.link}
                        target="_blank"
                        rel="noreferrer"
                        className="bg-neutral-950 border border-neutral-850 p-2.5 rounded text-xs flex flex-col gap-1 hover:border-green-400/50 transition cursor-pointer"
                      >
                        <div className="flex justify-between font-bold text-neutral-200">
                          <span>{b.name}</span>
                          <span className="text-green-400">
                            {b.price?.amount} {b.price?.currency}
                          </span>
                        </div>
                        <div className="text-[10px] text-neutral-400">Fixes: {b.stat}</div>
                      </a>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="text-neutral-500 text-xs text-center py-6">
                Recommendations will load after syncing.
              </div>
            )}
          </div>
        </section>
      </div>
    </main>
  );
}
