# Design System

**PoE2 Build Planner & Optimizer — V1.**  
Tokens and utilities are defined in `app/globals.css`. Fonts are loaded in `app/layout.tsx` via `next/font/google`. UI primitives follow shadcn "new-york" patterns with customized RPG overrides (slightly soft corners, gold gradients, dark stone surfaces).

---

### I. Philosophy

> **Atmospheric dark fantasy, forged in gold**  
> The planner reads as a premium dark canvas resembling traditional RPG interfaces. Panels are styled like dark slabs of iron/stone, bounded by subtle borders, and highlighted with shimmering amber/gold states. Contrast is carefully tuned to make stat numbers, gems, and item tiers pop.

- **Keywords:** Gothic, dark-fantasy, premium, tactical, immersive.

---

### II. Color

Tailwind variables use the HSL / CSS variables model in `globals.css` to integrate seamlessly with Tailwind CSS v4.

#### Canvas and structure

| Role (code) | Hex | HSL equivalent | Notes |
| --- | --- | --- | --- |
| App background | `#0b0c10` | `228 20% 5.3%` | Deep obsidian/stone. |
| Raised surfaces | `#12141c` | `228 22% 9.2%` | Widget frames, cards, panels. |
| Popovers / Modals | `#181a24` | `228 20% 11.8%` | Tooltips, dropdown overlays. |
| Primary text | `#f0f2f5` | `216 15% 95%` | High readability off-white. |
| Borders | `#222633` | `228 20% 16.9%` | Default frame border. |
| Raised borders | `#31374a` | `228 20% 24.3%` | Subtle border highlight for active widgets. |
| Muted text | `#8a92a6` | `220 12% 59.6%` | Subdued label/metadata text. |

#### Brand and accent

| Role | Hex | HSL equivalent | Notes |
| --- | --- | --- | --- |
| Primary / gold-400 | `#e5be58` | `43 75% 62%` | Primary action states, important stats. |
| Brand / gold-500 | `#d4af37` | `46 65% 52%` | Focus ring, active tabs, main accents. |
| Accent glow | `#aa8010` | `44 83% 36%` | Glow borders and hover state accents. |
| Active selection | `#f3e5ab` | `48 78% 81%` | Hover highlight on menu list items. |

#### State

| Role | Token | Hex |
| --- | --- | --- |
| Destructive | `--destructive` | `#a63a3a` |
| Success / Gem active | `--success` | `#2e8b57` |
| Mana / Intelligence | `--mana` | `#2f7ad3` |
| Life / Strength | `--life` | `#c83232` |
| Dexterity | `--dexterity` | `#4caf50` |

---

### III. Typography

#### Font families

- **Display / Headings (Serif):** **Cinzel** (RPG styling, wide spacing) via `--font-cinzel`.
- **UI / Body / Stats (Sans):** **Montserrat** (highly readable sans-serif, supports compact numbers) via `--font-montserrat`.
- **Numerical Data:** `monospace` fallback combined with Montserrat tabular-nums.

#### Typography Classes

- **Section Titles:** `.text-display` (Cinzel font, tracking-wide, gold color).
- **Stat Values:** `.text-stat` (Montserrat, tabular-nums, bold).
- **Labels:** `.text-label` (Montserrat, muted text, semi-bold, slightly tracked).

---

### IV. Shape & Elevation

- **Border Radius:** `0.375rem` (`6px` / `rounded-md`) for standard components. `0.5rem` (`8px` / `rounded-lg`) for large containers.
- **Card Styling:** Premium dark cards with thin borders and a subtle bottom shadow: `.card-rpg`.
- **Gold Glow Shadow:** A warm glow for active elements: `.shadow-gold-glow`.
- **Scrollbars:** Stylized ultra-thin gold/stone scrollbars (`::-webkit-scrollbar` overrides).
