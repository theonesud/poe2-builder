# Product Requirement Document (PRD): Path of Exile 2 Build Planner UX

## 1. Executive Summary
This document defines the user experience, workflows, and system architecture to upgrade the Path of Exile 2 Build Planner. The application consists strictly of three main views accessible via a left sidebar, plus a universal build management modal.
* **Sidebar Views**:
  1. **Skills & Socketing** (`/skills`): Active/support gems configuration.
  2. **Gear Crafting & Trade** (`/gear`): Custom item creation, live GGG trade integration, and crafting recipes.
  3. **Passive Skill Tree** (`/tree`): Interactive node allocation and pathing.
* **Universal Build Management Modal**: A persistent button present across all three routes that triggers a modal to Create, Load, and Save builds.

---

## 2. Target User Journeys & UX Flow

```mermaid
graph TD
    A[Global Build Provider / State Store] -->|Sync State| B1[Skills Route: /skills]
    A -->|Sync State| B2[Gear Route: /gear]
    A -->|Sync State| B3[Passive Tree: /tree]
    A -->|Calculation Input| C[Stat Engine / Lua Calculator]
    C -->|Output Stats| D[State Store: Updated Stats & Recommendations]
    D -->|Reactive Re-render| B1 & B2 & B3
    D -->|Update Sidebar Panel| P[Persistent Stats Summary Panel]
```

### Left Sidebar Navigation
The application features a persistent left sidebar containing:
* **Logo / App Name**: PoE2 Build Planner
* **Navigation Links**:
  * **Skills**: Links to `/skills`
  * **Gear**: Links to `/gear`
  * **Passive Tree**: Links to `/tree`
* **Active Build Indicator**: Displays the currently loaded build name (e.g., *"Mercenary Level 40"*).

### Persistent Stats Summary Panel
Docked on the screen (collapsible right sidebar or pane) and visible across all routes:
* Displays calculated totals (Life, Mana, Energy Shield, EHP, DPS, and Resistances).
* Shows warning badges (e.g., *"Unmet Attribute Requirements"*).
* Highlights progress bars toward user-specified target preference goals.

### Universal Build Management Modal
* **Common Button**: Accessible in the top header/action bar of all three pages.
* **Modal Functions**:
  * **Create Build**: Input new build name, starting class, and baseline level.
  * **Load Build**: List all saved builds with an option to select one to load.
  * **Save/Rename**: Explicitly clone or rename the current build.
  * **Import/Export**: Copy a shareable base64 configuration string or generate a shareable URL to share or import builds.
  * **Dynamic Reset**: Creating or loading a build immediately refreshes the global state, resetting/updating all three pages instantly.

### Route 1: Skills & Socketing (`/skills`)
* **Objective**: Configure skill setups, levels, and links.
* **UX Capabilities**:
  * **Gem Search**: Filter active and support gems.
  * **Link Builder**: Assign active gems and socket valid support gems.
  * **Gem Tuning**: Provide inputs/controls to adjust individual Gem Level (1–20) and Quality (0%–20%), updating scaling and spirit reservation dynamically.
  * **Spirit Cost Tracker**: Dynamically display total Spirit reserved.
  * **Contextual Skill Recommendations**: Integrated sidebar panel recommending support gems that maximize active damage scaling based on target preferences (e.g., *"Equip Cold Penetration to boost Cold damage"*).

### Route 2: Gear Crafting, Trade, & Recipes (`/gear`)
* **Objective**: Create custom items, lookup live market prices, and find crafting guides.
* **UX Capabilities**:
  * **Item Creator**: Create items per slot (including Weapons, Armour, Accessories, Flasks, and **Weapon Set I & Set II Swaps**) and assign modifiers from GGG auto-complete lists.
  * **Validation Engine**: Check and display visual warnings if the build's current attributes (Strength, Dexterity, Intelligence) or level do not meet the item's requirements.
  * **Trade Market Search**: Query live GGG Trade API for matching affixes (configurable by active league/mode).
  * **Crafting Guides**: Detailed steps (e.g., runes and item level requirements) to craft the item.
  * **Contextual Gear Recommendations**: Embedded card list highlighting gear pieces with open crafting slots to bench-craft missing resistances/stats, or suggesting trade upgrades to cover stat targets.

### Route 3: Passive Skill Tree (`/tree`)
* **Objective**: Allocate nodes on the PoE2 passive grid.
* **UX Capabilities**:
  * **Interactive Grid**: Pan, zoom, and select nodes (including Ascendancy clusters).
  * **Dual Specialization Special Support**: Allocate weapon-specific passives to Weapon Set I and Set II independently, changing active trees based on the active set switch.
  * **Jewel Socketing**: Clicking an allocated Jewel Socket node opens a sub-socket interface to create or embed custom Jewels (adding jewel affixes directly to the build).
  * **Allocated Points Tracker**: Display a clear counter (e.g., *"Allocated: 78 / 112 points"*) restricting allocation past the maximum points allowed for the build's level.
  * **Search & Highlight**: Highlight matching modifiers on the tree.
  * **Contextual Tree Recommendations**: Visual highlight overlays or sidebar markers pointing to the nearest unallocated nodes matching the user's targeted preference stats (e.g., highlighting nearby Life nodes if current Life is below the target).

---

## 3. Preference-Based Recommendation System

Instead of relying on third-party popularity or reference builds, the engine provides custom recommendations optimized for the user's specific target thresholds.

### Target Preference Generation
To generate the target preferences, the system will offer two pathways:
1. **Archetype-Based Presets (Default)**:
   * Based on the selected starting class (e.g., Warrior, Witch, Ranger), the system automatically loads a standard target profile tailored to that style:
     * *Melee / Tank (Warrior/Monk)*: Targets high Life (2500+), high Armour/Evasion, and 75% Elemental Resistances.
     * *Spellcaster / Minion (Witch/Sorcerer)*: Targets high Energy Shield/Mana, Spirit pool, and Spell/Elemental damage scaling.
     * *Ranged / Speed (Mercenary/Ranger)*: Targets high Evasion, Spell Suppression, and Attack/Projectile speed.
2. **Custom Target Editor**:
   * A configuration panel (available in a toggle drawer or panel on all pages) where users can manually adjust target metrics:
     * Target minimum values for defensive stats (Life, Mana, Energy Shield, Fire/Cold/Lightning/Chaos resistances).
     * Offensive focus switches (Physical, Fire, Cold, Lightning, Chaos, Poison, Bleed) to recommend matching damage modifiers.

---

## 4. Real-time Calculation & Global Reactivity

To provide a fully reactive experience where every change propagates instantly:
1. **Global Build Store**: A centralized frontend state manager (Zustand or React Context) will track the active build config (equipped gear, socketed gems, allocated passive node IDs, character level, class, active league, active weapon set, and preference goals).
2. **Base Attributes & Scaling**: The store initializes default level-1 base stats (Strength, Dexterity, Intelligence, Life, Mana, Evasion) per starting class, automatically scaling attributes, life, and mana bases per character level.
3. **Dynamic Propagations**:
   * Allocating a node in `/tree` that provides `+20 Strength` immediately updates `/gear` to show that high-strength gear requirements are met.
   * Crafting `+30% Cold Resistance` on a ring in `/gear` instantly reduces the highlighted recommendations on `/tree` and `/skills` for Cold Resistance, as the global goal has been satisfied.
4. **Calculation Pipeline**: Any mutation of the build state triggers an asynchronous call to the backend calculation endpoint (`POST /api/build/sync`), which re-runs the Lua simulation and returns updated stats. The UI subscribes to this response, updating all pages' meters and recommendations in real-time.

---

## 5. Technical Specifications & Data Sources

### Data Sources
1. **Official GGG Passive Skill Tree Export**
   * **Source URL**: `https://raw.githubusercontent.com/grindinggear/poe2-skilltree-export/main/data.json`
   * **Use Case**: Populates all passive nodes, connection graphs, and node stats.
2. **Official GGG Trade Items API**
   * **Source URL**: `https://www.pathofexile.com/api/trade2/data/items`
   * **Use Case**: Fetches the list of all valid base items in PoE2 (Weapons, Armour, Accessories, Gems, Flasks, Jewels).
3. **Official GGG Trade Stats API**
   * **Source URL**: `https://www.pathofexile.com/api/trade2/data/stats`
   * **Use Case**: Fetches all available item modifiers (prefixes, suffixes, implicits).
4. **GGG Trade Search API (Live Market)**
   * **Source URL**: `https://www.pathofexile.com/api/trade2/search/{league}`
   * **Use Case**: Live query execution to fetch player-listed items.

### Core Libraries & Utilities
* **Backend Framework**: FastAPI (Python 3.11)
* **Database**: SQLite with `aiosqlite` and `sqlalchemy` for storing build snapshots, local caches, and profiles.
* **Lua Runtime (`lupa`)**: Executes Path of Building (PoB) style calculation code directly in Python to generate exact EHP, DPS, and resistance stats.
* **HTTP Client**: `httpx` (async) for making caching-wrapped requests to GGG endpoints.
* **Frontend**: Next.js with React & TypeScript.

### Data Sync & Caching Policy
* **Cache on Installation**: On initial launch, the backend fetches files from the GGG sources and caches them locally (`backend/data/cached_items.json`, `cached_stats.json`, and `skill_tree.json`).
* **Offline First**: Autocomplete lists and passive tree rendering operate directly on the cached JSON datasets to prevent rate-limiting or latency.
* **Autosave Debouncing**: Every UI state mutation triggers an autosave dispatched with a `500ms` debounce window.
