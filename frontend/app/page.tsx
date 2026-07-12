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

  const getItemRarityClasses = (inventoryId: string) => {
    if (inventoryId === "Weapon" || inventoryId === "Chest") {
      return {
        card: "item-unique hover:shadow-[0_0_15px_rgba(175,96,37,0.3)]",
        text: "item-unique-text",
      };
    }
    if (inventoryId === "Offhand" || inventoryId === "Helmet" || inventoryId.startsWith("Ring")) {
      return {
        card: "item-rare hover:shadow-[0_0_15px_rgba(212,175,55,0.25)]",
        text: "item-rare-text",
      };
    }
    return {
      card: "item-magic hover:shadow-[0_0_15px_rgba(59,130,246,0.25)]",
      text: "item-magic-text",
    };
  };

  return (
    <main className="min-h-screen bg-background text-foreground p-6 flex flex-col gap-6 font-sans">
      <header className="flex justify-between items-center border-b border-border pb-4">
        <div>
          <h1 className="text-3xl tracking-widest text-gold-gradient font-serif font-bold">
            PATH OF EXILE 2 BUILD PLANNER
          </h1>
          <p className="text-sm text-label">
            {loadingMetadata
              ? "Loading live GGG trade & skilltree options..."
              : "Create, analyze, and optimize your manual builds"}
          </p>
        </div>
        <button
          onClick={handleSync}
          disabled={isSyncing}
          className="btn-rpg-primary px-6 py-2.5 cursor-pointer disabled:opacity-50 uppercase text-xs"
        >
          {isSyncing ? "Syncing..." : "Sync & Calculate"}
        </button>
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 flex-1">
        <section className="card-rpg p-5 flex flex-col gap-5 backdrop-blur-md">
          <h2 className="text-lg uppercase tracking-wide border-b border-border pb-2 text-display font-serif font-semibold">
            Character Info & Passives
          </h2>
          <div className="flex flex-col gap-3">
            <div>
              <label className="text-xs uppercase tracking-widest text-label block mb-1">
                Name
              </label>
              <input
                type="text"
                value={charName}
                onChange={(e) => setCharName(e.target.value)}
                className="w-full input-rpg p-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs uppercase tracking-widest text-label block mb-1">
                  Class
                </label>
                <select
                  value={charClass}
                  onChange={(e) => setCharClass(e.target.value)}
                  className="w-full input-rpg p-2 text-sm"
                >
                  {classes.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs uppercase tracking-widest text-label block mb-1">
                  Level
                </label>
                <input
                  type="number"
                  value={charLevel}
                  onChange={(e) => setCharLevel(parseInt(e.target.value, 10) || 1)}
                  className="w-full input-rpg p-2 text-sm"
                />
              </div>
            </div>
          </div>

          <div className="flex flex-col gap-3 flex-1">
            <h3 className="text-sm uppercase tracking-wide text-display font-serif">
              Passive Tree Modifiers
            </h3>
            <div className="flex gap-2">
              <input
                list="modifiers-list"
                type="text"
                value={newPassive}
                onChange={(e) => setNewPassive(e.target.value)}
                placeholder="Select or enter modifier..."
                className="flex-1 input-rpg p-2 text-sm"
              />
              <datalist id="modifiers-list">
                {modifiers.map((m) => (
                  <option key={m} value={m} />
                ))}
              </datalist>
              <button
                onClick={addPassive}
                className="btn-rpg-secondary px-4 py-2 text-xs cursor-pointer"
              >
                Add
              </button>
            </div>
            <div className="flex-1 overflow-y-auto max-h-64 border border-border bg-popover rounded-md p-3 flex flex-col gap-2">
              {passives.map((p, idx) => (
                <div
                  key={idx}
                  className="flex justify-between items-center text-xs bg-background border border-border px-3 py-2 rounded-md hover:border-primary/30 transition"
                >
                  <span className="text-foreground/90">{p}</span>
                  <button
                    onClick={() => removePassive(p)}
                    className="text-destructive hover:text-red-400 font-bold ml-2 cursor-pointer"
                  >
                    ✕
                  </button>
                </div>
              ))}
              {passives.length === 0 && (
                <div className="text-muted-foreground text-xs text-center my-auto">
                  No passives added yet.
                </div>
              )}
            </div>
          </div>
        </section>

        <section className="card-rpg p-5 flex flex-col gap-5 backdrop-blur-md">
          <h2 className="text-lg uppercase tracking-wide border-b border-border pb-2 text-display font-serif font-semibold">
            Equipment Planner
          </h2>
          <div className="flex flex-col gap-4">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs uppercase tracking-widest text-label block mb-1">
                  Slot
                </label>
                <select
                  value={selectedSlot}
                  onChange={(e) => setSelectedSlot(e.target.value)}
                  className="w-full input-rpg p-2 text-sm"
                >
                  {slots.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs uppercase tracking-widest text-label block mb-1">
                  Base Type
                </label>
                <select
                  value={selectedBaseType}
                  onChange={(e) => setSelectedBaseType(e.target.value)}
                  className="w-full input-rpg p-2 text-sm"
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
              <label className="text-xs uppercase tracking-widest text-label">Item Modifiers</label>
              <div className="flex gap-2">
                <input
                  list="item-mods-list"
                  type="text"
                  value={newMod}
                  onChange={(e) => setNewMod(e.target.value)}
                  placeholder="Select or enter modifier..."
                  className="flex-1 input-rpg p-2 text-sm"
                />
                <datalist id="item-mods-list">
                  {modifiers.map((m) => (
                    <option key={m} value={m} />
                  ))}
                </datalist>
                <button
                  onClick={addItemMod}
                  className="btn-rpg-secondary px-4 py-2 text-xs cursor-pointer"
                >
                  Add
                </button>
              </div>
              <div className="min-h-24 max-h-32 overflow-y-auto border border-border bg-popover rounded-md p-2 flex flex-col gap-1.5">
                {currentItemMods.map((m, idx) => (
                  <div
                    key={idx}
                    className="flex justify-between items-center text-xs bg-background border border-border px-2.5 py-1.5 rounded-md"
                  >
                    <span className="text-primary font-medium">{m}</span>
                    <button
                      onClick={() => removeItemMod(m)}
                      className="text-destructive hover:text-red-400 font-bold ml-2 cursor-pointer"
                    >
                      ✕
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <button
              onClick={saveItem}
              className="w-full btn-rpg-primary py-2.5 text-xs cursor-pointer"
            >
              Equip Item to {selectedSlot}
            </button>
          </div>

          <div className="flex-1 overflow-y-auto max-h-60 border border-border bg-popover rounded-md p-3 flex flex-col gap-3">
            <h3 className="text-sm uppercase tracking-wide text-display font-serif">
              Equipped Gear
            </h3>
            {equippedItems.map((item, idx) => {
              const rarity = getItemRarityClasses(item.inventoryId);
              return (
                <div
                  key={idx}
                  className={`flex flex-col gap-1 border p-3 rounded-md relative group transition ${rarity.card}`}
                >
                  <button
                    onClick={() => removeItem(item.inventoryId)}
                    className="absolute right-2 top-2 text-destructive hover:text-red-400 text-xs hidden group-hover:block cursor-pointer font-bold"
                  >
                    Remove
                  </button>
                  <div
                    className={`text-[10px] uppercase tracking-widest font-serif ${rarity.text}`}
                  >
                    {item.inventoryId}
                  </div>
                  <div className="text-sm font-semibold text-foreground">{item.baseType}</div>
                  <div className="flex flex-wrap gap-1 mt-1">
                    {item.explicitMods.map((m, i) => (
                      <span
                        key={i}
                        className="text-[10px] bg-popover/80 text-foreground/80 border border-border/50 px-2 py-0.5 rounded text-stat"
                      >
                        {m}
                      </span>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        <section className="card-rpg p-5 flex flex-col gap-5 backdrop-blur-md">
          <h2 className="text-lg uppercase tracking-wide border-b border-border pb-2 text-display font-serif font-semibold">
            Calculated Stats & Analysis
          </h2>
          {stats ? (
            <div className="grid grid-cols-2 gap-4">
              <div className="bg-popover border border-border p-3.5 rounded-md text-center hover:border-primary/45 transition">
                <div className="text-xs uppercase tracking-wider text-label">Total EHP</div>
                <div className="text-3xl font-bold text-green-400 text-stat">{stats.ehp}</div>
              </div>
              <div className="bg-popover border border-border p-3.5 rounded-md text-center hover:border-primary/45 transition">
                <div className="text-xs uppercase tracking-wider text-label">Total DPS</div>
                <div className="text-3xl font-bold text-primary text-stat">{stats.dps}</div>
              </div>
              <div className="bg-popover border border-border p-3.5 rounded-md text-center col-span-2 grid grid-cols-3 gap-2 hover:border-primary/45 transition">
                <div>
                  <div className="text-[10px] uppercase tracking-wider text-label">Fire Res</div>
                  <div
                    className={`text-base font-bold text-stat ${stats.fire_res >= 75 ? "text-green-400" : "text-red-400"}`}
                  >
                    {stats.fire_res}%
                  </div>
                </div>
                <div>
                  <div className="text-[10px] uppercase tracking-wider text-label">Cold Res</div>
                  <div
                    className={`text-base font-bold text-stat ${stats.cold_res >= 75 ? "text-green-400" : "text-red-400"}`}
                  >
                    {stats.cold_res}%
                  </div>
                </div>
                <div>
                  <div className="text-[10px] uppercase tracking-wider text-label">
                    Lightning Res
                  </div>
                  <div
                    className={`text-base font-bold text-stat ${stats.lightning_res >= 75 ? "text-green-400" : "text-red-400"}`}
                  >
                    {stats.lightning_res}%
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="text-muted-foreground text-sm text-center py-10 border border-border rounded-md bg-popover">
              Click "Sync & Calculate" to retrieve current character statistics.
            </div>
          )}

          <div className="flex-1 flex flex-col gap-4 overflow-y-auto max-h-[30rem]">
            <h3 className="text-sm uppercase tracking-wide text-display font-serif">
              Upgrade Recommendations
            </h3>
            {recommendations ? (
              <div className="flex flex-col gap-4">
                {recommendations.weaknesses?.length > 0 && (
                  <div className="flex flex-col gap-2">
                    <div className="text-xs font-semibold text-red-400 uppercase tracking-widest text-label">
                      Identified Weaknesses
                    </div>
                    {recommendations.weaknesses.map((w: any, idx: number) => (
                      <div
                        key={idx}
                        className="bg-red-950/20 border border-red-900/40 p-2.5 rounded-md text-xs flex justify-between"
                      >
                        <span className="text-foreground/90">
                          {w.display} ({w.current}% / {w.target}%)
                        </span>
                        <span className="font-bold text-red-400 uppercase text-[10px]">
                          {w.priority} Priority
                        </span>
                      </div>
                    ))}
                  </div>
                )}

                {recommendations.recommendations?.craft?.length > 0 && (
                  <div className="flex flex-col gap-2">
                    <div className="text-xs font-semibold text-primary uppercase tracking-widest text-label">
                      Recommended Crafts
                    </div>
                    {recommendations.recommendations.craft.map((c: any, idx: number) => (
                      <div
                        key={idx}
                        className="bg-popover border border-border p-3 rounded-md text-xs flex flex-col gap-1 hover:border-primary/30 transition"
                      >
                        <div className="font-bold text-primary font-serif uppercase tracking-wide">
                          {c.item} ({c.slot})
                        </div>
                        <div className="text-foreground/80">{c.action}</div>
                      </div>
                    ))}
                  </div>
                )}

                {recommendations.recommendations?.buy?.length > 0 && (
                  <div className="flex flex-col gap-2">
                    <div className="text-xs font-semibold text-green-400 uppercase tracking-widest text-label">
                      Market Upgrades
                    </div>
                    {recommendations.recommendations.buy.map((b: any, idx: number) => (
                      <a
                        key={idx}
                        href={b.link}
                        target="_blank"
                        rel="noreferrer"
                        className="bg-popover border border-border p-3 rounded-md text-xs flex flex-col gap-1 hover:border-green-400/50 transition cursor-pointer"
                      >
                        <div className="flex justify-between font-bold text-foreground">
                          <span className="font-serif uppercase tracking-wide">{b.name}</span>
                          <span className="text-green-400 text-stat">
                            {b.price?.amount} {b.price?.currency}
                          </span>
                        </div>
                        <div className="text-[10px] text-muted-foreground">Fixes: {b.stat}</div>
                      </a>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="text-muted-foreground text-xs text-center py-6">
                Recommendations will load after syncing.
              </div>
            )}
          </div>
        </section>
      </div>
    </main>
  );
}
