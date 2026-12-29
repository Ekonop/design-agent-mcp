"""Predefined design knowledge base.

Everything here is static, offline reference data: default design rules,
style profiles (Apple HIG, Material Design 3, Bento Grids, ...), and
category profiles used to build design briefs and reference suggestions.
"""

from __future__ import annotations

from typing import Any

from .models import RuleEntry, ScreenSpec

# ---------------------------------------------------------------------------
# Default design rules (always active)
# ---------------------------------------------------------------------------

DEFAULT_RULES: list[RuleEntry] = [
    RuleEntry(
        id="LAYOUT-01",
        category="layout",
        rule="Use a 4/8 px spacing grid; keep 16-20 px screen side margins.",
        source="default",
        rationale="A consistent spacing rhythm reads as intentional and prevents cramped or floating layouts.",
    ),
    RuleEntry(
        id="LAYOUT-02",
        category="layout",
        rule="Do not wrap every section in a card; separate with spacing, surface tints, or hairline dividers.",
        source="default",
        rationale="Card-everything layouts look templated and add visual noise without structure.",
    ),
    RuleEntry(
        id="LAYOUT-03",
        category="layout",
        rule="Anchor the primary action in the bottom thumb zone; never hide it in the top-right corner.",
        source="default",
        rationale="Most phone use is one-handed; the lower third is the comfortable reach zone.",
    ),
    RuleEntry(
        id="TYPE-01",
        category="typography",
        rule="Use at most 2 type families, 4-5 size steps, and 2 weights.",
        source="default",
        rationale="A small, fixed type scale creates hierarchy without visual clutter.",
    ),
    RuleEntry(
        id="TYPE-02",
        category="typography",
        rule="Body text at least 15-16 px with line height 1.4-1.5 and contrast >= 4.5:1 (WCAG AA).",
        source="default",
        rationale="Readability is the foundation of usability on small screens.",
    ),
    RuleEntry(
        id="COLOR-01",
        category="color",
        rule="Dark-first palette: no pure #000 background; build depth from 2-3 surface tones plus 1 px borders.",
        source="default",
        rationale="Layered surfaces feel refined and keep boundaries visible without heavy shadows.",
    ),
    RuleEntry(
        id="COLOR-02",
        category="color",
        rule="One accent color used sparingly (<= 10% of visible area); semantic colors for success, warning, error.",
        source="default",
        rationale="A single accent directs attention; many competing colors destroy hierarchy.",
    ),
    RuleEntry(
        id="COLOR-03",
        category="color",
        rule="No decorative gradients or glows; never use default indigo/purple 'AI' gradients.",
        source="default",
        rationale="Purple-blue gradients, glassmorphism, and glow are the visual signature of generic generated UI.",
    ),
    RuleEntry(
        id="TOUCH-01",
        category="touch",
        rule="Touch targets at least 44x44 pt (iOS) or 48x48 dp (Android), with 8 px minimum spacing.",
        source="default",
        rationale="Small or crowded targets cause mis-taps and frustration.",
    ),
    RuleEntry(
        id="TOUCH-02",
        category="touch",
        rule="Keep key actions and navigation in the lower two thirds of the screen for one-handed use.",
        source="default",
        rationale="Top-edge controls are hard to reach on modern tall phones.",
    ),
    RuleEntry(
        id="HIER-01",
        category="hierarchy",
        rule="Each screen has exactly one visually dominant primary action.",
        source="default",
        rationale="A single primary action makes the next step obvious and lowers cognitive load.",
    ),
    RuleEntry(
        id="HIER-02",
        category="hierarchy",
        rule="Build hierarchy with size, weight, spacing and position, not by making everything bold or colorful.",
        source="default",
        rationale="When everything shouts, nothing is heard.",
    ),
    RuleEntry(
        id="CONTENT-01",
        category="content",
        rule="Use real, specific copy and data: no lorem ipsum, no vague 'Get Started' or marketing filler.",
        source="default",
        rationale="Specific content makes the interface believable and exposes layout problems early.",
    ),
    RuleEntry(
        id="STATE-01",
        category="states",
        rule="Design loading, empty, error and success states; never leave a blank screen.",
        source="default",
        rationale="States are where real products feel finished; missing states look like a demo.",
    ),
    RuleEntry(
        id="MOTION-01",
        category="motion",
        rule="Functional transitions 150-300 ms, honor reduced-motion; no gratuitous animation.",
        source="default",
        rationale="Motion should explain change, not decorate it.",
    ),
    RuleEntry(
        id="SLOP-01",
        category="layout",
        rule="Avoid centered symmetric 'hero' compositions for utility screens; prefer content-led asymmetric layouts.",
        source="default",
        rationale="Perfect symmetry around a centered hero is a hallmark of AI-generated template design.",
    ),
    RuleEntry(
        id="SLOP-02",
        category="content",
        rule="No emoji-decorated UI labels, glassmorphism, or decorative shapes without function.",
        source="default",
        rationale="Decorative noise weakens trust and dates the interface quickly.",
    ),
]

# ---------------------------------------------------------------------------
# Style profiles (knowledge base of common design systems)
# ---------------------------------------------------------------------------

STYLE_PROFILES: dict[str, dict[str, Any]] = {
    "Apple Human Interface Guidelines": {
        "description": "Clarity, deference, depth: generous whitespace, SF typography, grouped inset lists, restrained color.",
        "keywords": ["light mode", "minimal / lots of whitespace", "high contrast", "single accent color", "rounded corners"],
        "spacing": "Generous margins (16-20 pt), grouped list spacing, 8 pt grid",
        "typography": "SF Pro; large bold titles (34 pt large title, 17 pt body), 2 weights, tight tracking on headings",
        "color_usage": "Neutral surface hierarchy, one restrained accent (system blue replaced by brand color), semantic colors only for status",
        "button_placement": "Primary action as a full-width bottom button or bottom tab bar; secondary actions as text buttons",
        "constraints": [
            "44x44 pt minimum touch targets",
            "Grouped inset lists instead of card grids",
            "Generous whitespace; let content breathe",
            "Bottom tab bar for top-level navigation",
        ],
        "best_for": ["habits", "meditation", "health", "journal", "social"],
    },
    "Material Design 3": {
        "description": "Tonal palettes, dynamic color, rounded shapes, and elevation through surface tones.",
        "keywords": ["rounded corners", "bottom navigation", "card grid", "flat design", "bold typography"],
        "spacing": "4/8 dp grid, 16 dp screen margins, 12-16 dp gaps between cards",
        "typography": "Roboto / brand sans; expressive display styles, 15-16 sp body, clear tonal hierarchy",
        "color_usage": "Tonal palettes derived from one seed color; primary, container, and surface roles; dark theme via tonal surfaces",
        "button_placement": "Extended FAB or bottom-anchored primary button; bottom navigation bar for 3-5 destinations",
        "constraints": [
            "48x48 dp minimum touch targets",
            "Shapes 12-28 dp radius; consistent corner language",
            "Dynamic color roles instead of ad-hoc hex values",
            "Elevation via tonal surface + subtle shadow only when needed",
        ],
        "best_for": ["fitness", "learning", "food", "travel"],
    },
    "Bento Grids": {
        "description": "Modular dashboard tiles with varied spans, strong labels, and dense scannable information.",
        "keywords": ["asymmetric layout", "card grid", "bold typography", "dark mode", "high contrast"],
        "spacing": "8-12 px gutters, 16 px outer margins, tiles of 1x1 / 2x1 / 2x2 spans",
        "typography": "Bold numeric display (data tiles), compact 12-13 px uppercase labels, 16 px body",
        "color_usage": "Neutral tiles on a darker canvas, accent reserved for the single most important metric",
        "button_placement": "Tile tap for drill-down; primary create action in a bottom bar or floating button",
        "constraints": [
            "Vary tile sizes: no uniform grid of identical cards",
            "Numbers first: large tabular figures, muted labels",
            "Tight but consistent gutters",
            "Asymmetric composition (2:1 spans), never 50/50 everywhere",
        ],
        "best_for": ["finance", "travel", "fitness", "default"],
    },
    "Linear Dark Minimalism": {
        "description": "Dark-first surfaces, hairline borders, muted accents, dense but calm information density.",
        "keywords": ["dark mode", "minimal / lots of whitespace", "depth via borders", "single accent color", "high contrast"],
        "spacing": "8 px grid, 12-16 px paddings, 1 px borders, 24-32 px section gaps",
        "typography": "Inter / system sans; 13-14 px UI text, 20-24 px titles, medium weights only",
        "color_usage": "3-4 near-black surface levels (#0F1115 -> #1A1D24), one desaturated accent, semantic status dots",
        "button_placement": "Compact primary button in the top bar or bottom-right of the content pane; keyboard-friendly",
        "constraints": [
            "Depth from surface steps + 1 px borders, no glows",
            "One desaturated accent; color only for state",
            "Compact rows with clear hover/pressed feedback",
            "Avoid pure black and pure white",
        ],
        "best_for": ["tasks", "finance", "notes", "default"],
    },
    "Swiss / International Typographic": {
        "description": "Grid systems, strong type contrast, asymmetric layouts, black/white + one accent.",
        "keywords": ["asymmetric layout", "bold typography", "high contrast", "serif display", "minimal / lots of whitespace"],
        "spacing": "Strict 8 px column grid, generous whitespace, left-aligned everything",
        "typography": "Grotesk sans or editorial serif display; dramatic size contrast (48/20/14), flush-left headings",
        "color_usage": "Near-monochrome palette + one saturated accent; color used for emphasis, not decoration",
        "button_placement": "Left-aligned primary action below content or in a bottom bar; large ghost secondary buttons",
        "constraints": [
            "Left-aligned type; no centered paragraphs",
            "Strong typographic contrast creates hierarchy",
            "Asymmetric grid with intentional imbalance",
            "One accent, flat color, no gradients",
        ],
        "best_for": ["notes", "journal", "learning", "reading"],
    },
    "Neo-Brutalism": {
        "description": "Thick borders, hard offset shadows, raw typography, saturated accents.",
        "keywords": ["sharp corners", "high contrast", "bold typography", "neubrutalism"],
        "spacing": "8 px grid, chunky 24 px paddings, visible 2-3 px black borders",
        "typography": "Heavy display sans (Space Grotesk, Archivo Black), 16-18 px body, uppercase labels",
        "color_usage": "Bright flat blocks (yellow, lime, pink) on off-white or black, hard black outlines",
        "button_placement": "Large bottom full-width buttons with offset shadows; highly visible tap targets",
        "constraints": [
            "Thick 2-3 px borders and hard offset shadows (no blur)",
            "Saturated flat blocks, never soft gradients",
            "Oversized touch targets (56 px+)",
            "Use sparingly: strong personality, low information density",
        ],
        "best_for": ["social"],
    },
}

# ---------------------------------------------------------------------------
# Category profiles (brief generation, reference lists)
# ---------------------------------------------------------------------------

_SHARED_CONSTRAINTS = [
    "Spacing on a 4/8 px grid; 16 px side margins",
    "One accent color used on <= 10% of the screen; no indigo/purple AI defaults",
    "Touch targets >= 44 pt / 48 dp with a bottom thumb-zone primary action",
    "At most 2 type families and 4-5 size steps",
    "Design loading, empty, and error states",
]

CATEGORY_PROFILES: dict[str, dict[str, Any]] = {
    "finance": {
        "label": "Personal finance / expense tracking",
        "keywords": ["expense", "budget", "finance", "money", "spending", "spend", "wallet", "income", "receipt", "расход", "бюджет", "финанс", "трат"],
        "tagline": "Know where your money goes before the month ends.",
        "audience": "Busy freelancers and young professionals (25-40) who want to see where their money goes in under 30 seconds a day.",
        "user_goals": ["Log an expense in under 5 seconds", "See monthly spending by category at a glance", "Stay within a monthly budget"],
        "name_prefixes": ["Penny", "Spend", "Ledger", "Coin", "Mint"],
        "name_suffixes": ["Flow", "Pilot", "Wise", "Nest", "Trail"],
        "screens": [
            {
                "name": "Dashboard",
                "purpose": "Monthly overview: spent vs budget, top categories, recent transactions.",
                "primary_action": "Tap '+' to add an expense",
                "key_elements": ["Spent-this-month figure", "Budget progress bar", "Top-3 category breakdown", "Recent transactions list"],
            },
            {
                "name": "Add Expense",
                "purpose": "Quick-entry form for a new expense.",
                "primary_action": "Tap Save to log the expense",
                "key_elements": ["Amount field (first, auto-focused)", "Category chips", "Date picker", "Note field", "Save button pinned to bottom"],
            },
            {
                "name": "History",
                "purpose": "Chronological list of transactions with filters.",
                "primary_action": "Tap a transaction to edit it",
                "key_elements": ["Grouped-by-day list", "Category filter chips", "Search", "Swipe-to-delete"],
            },
            {
                "name": "Insights",
                "purpose": "Trends and category breakdown over time.",
                "primary_action": "Tap a category to open its transactions",
                "key_elements": ["Monthly trend chart", "Category share bars", "Month switcher"],
            },
        ],
        "constraints": [
            "Tabular figures for all amounts; right-align numbers in lists",
            "Category colors only as small dots/chips, never large fills",
            "Amount field is the first and largest input in the Add flow",
            "Dark-first palette with one warm accent; avoid default indigo/purple",
        ],
        "recommended_style": "Linear Dark Minimalism",
        "reference_apps": ["YNAB", "Copilot Money", "Monzo", "Spendee", "Revolut"],
    },
    "habits": {
        "label": "Habit tracking",
        "keywords": ["habit", "streak", "routine", "daily", "привычк", "трекер"],
        "tagline": "Small daily wins, visible at a glance.",
        "audience": "People building daily routines who want low-friction tracking, visible streaks, and zero guilt-tripping.",
        "user_goals": ["Check off a habit in one tap", "See streaks and weekly consistency", "Create a new habit in under a minute"],
        "name_prefixes": ["Streak", "Habit", "Daily", "Routine", "Loop"],
        "name_suffixes": ["Loop", "Flow", "Path", "Nest", "Trail"],
        "screens": [
            {
                "name": "Today",
                "purpose": "Today's habit checklist with check-off state.",
                "primary_action": "Tap a habit row to check it off",
                "key_elements": ["Date header", "Habit rows with large tap areas", "Progress ring", "Streak count per habit"],
            },
            {
                "name": "Create Habit",
                "purpose": "Create a habit with name, frequency and reminder.",
                "primary_action": "Tap Save to start tracking",
                "key_elements": ["Name field", "Frequency selector", "Reminder time", "Icon/color choice", "Save button"],
            },
            {
                "name": "Habit Detail",
                "purpose": "One habit's history, streak and stats.",
                "primary_action": "Tap 'Mark done' to log today",
                "key_elements": ["Calendar heatmap", "Current and best streak", "Completion rate"],
            },
            {
                "name": "Progress",
                "purpose": "Weekly and monthly consistency overview.",
                "primary_action": "Tap a week to inspect it",
                "key_elements": ["Weekly bars", "Completion percentage", "Per-habit breakdown"],
            },
        ],
        "constraints": [
            "One-tap check-off; no confirmation dialogs for completing a habit",
            "Large circular check control (>= 44 pt) on the trailing edge of each row",
            "Progress shown with restrained color (accent only for completed state)",
            "Calm typography: no red shaming for missed days",
        ],
        "recommended_style": "Apple Human Interface Guidelines",
        "reference_apps": ["Streaks", "Habitica", "Done", "Way of Life", "Productive"],
    },
    "fitness": {
        "label": "Fitness & workout tracking",
        "keywords": ["fitness", "workout", "gym", "exercise", "run", "running", "training", "run", "спорт", "трениров", "фитнес"],
        "tagline": "Log every set without breaking your rest timer.",
        "audience": "Gym-goers and home exercisers (20-45) who log sets between reps and want fast entry plus visible progress trends.",
        "user_goals": ["Log a set in under 3 taps", "Follow a workout plan without losing place", "See strength or volume progress over weeks"],
        "name_prefixes": ["Rep", "Lift", "Pace", "Form", "Iron"],
        "name_suffixes": ["Flow", "Deck", "Loop", "Log", "Path"],
        "screens": [
            {
                "name": "Today's Workout",
                "purpose": "Active workout with exercise list and rest timer.",
                "primary_action": "Tap 'Log set' to record a set",
                "key_elements": ["Exercise cards with last-set values", "Set/rep/weight steppers", "Rest timer", "Finish workout button at bottom"],
            },
            {
                "name": "Exercise Library",
                "purpose": "Browse and pick exercises by muscle group.",
                "primary_action": "Tap an exercise to add it to the workout",
                "key_elements": ["Search", "Muscle-group filters", "Exercise rows with thumbnails"],
            },
            {
                "name": "Progress",
                "purpose": "Strength and volume trends per exercise.",
                "primary_action": "Tap an exercise to open its chart",
                "key_elements": ["Volume chart", "Personal bests", "Weekly streak"],
            },
            {
                "name": "Workout History",
                "purpose": "Past workouts with summary stats.",
                "primary_action": "Tap a workout to view its details",
                "key_elements": ["Date-grouped list", "Duration and volume summary", "Repeat-workout action"],
            },
        ],
        "constraints": [
            "Thumb-first logging: big steppers and a bottom 'Log set' button",
            "High-contrast numeric typography for weight/reps; tabular figures",
            "Rest timer stays visible (sticky bar) without blocking the list",
            "One accent for active state; neutral surfaces behind large numbers",
        ],
        "recommended_style": "Material Design 3",
        "reference_apps": ["Strong", "Hevy", "Apple Fitness", "Nike Training Club", "Strava"],
    },
    "tasks": {
        "label": "Tasks & productivity",
        "keywords": ["task", "todo", "to-do", "productivity", "project", "planner", "schedule", "задач", "дел", "план"],
        "tagline": "A calm inbox that turns intentions into next actions.",
        "audience": "Knowledge workers juggling several projects who need a fast inbox, clear due dates, and a calm view of the next action.",
        "user_goals": ["Capture a task in one line", "See today's priorities without noise", "Organize into projects and due dates"],
        "name_prefixes": ["Task", "Plan", "Focus", "Flow", "Done"],
        "name_suffixes": ["Flow", "Deck", "Pilot", "List", "Loop"],
        "screens": [
            {
                "name": "Today",
                "purpose": "Today's tasks and overdue items in priority order.",
                "primary_action": "Tap the checkbox to complete a task",
                "key_elements": ["Date header", "Task rows with checkbox", "Quick-add field", "Project tag per row"],
            },
            {
                "name": "Quick Add",
                "purpose": "One-line task capture with natural-language date parsing.",
                "primary_action": "Tap Save to add the task",
                "key_elements": ["Single input field", "Parsed date/project chips", "Save button pinned above keyboard"],
            },
            {
                "name": "Project",
                "purpose": "Tasks grouped under a project with sections.",
                "primary_action": "Tap '+' to add a task to the project",
                "key_elements": ["Section headers", "Task list", "Progress summary"],
            },
            {
                "name": "Upcoming",
                "purpose": "Calendar view of scheduled tasks.",
                "primary_action": "Tap a day to see its tasks",
                "key_elements": ["Week strip", "Agenda list per day", "Overdue banner"],
            },
        ],
        "constraints": [
            "Quick-add input pinned at the bottom above the keyboard",
            "Checkbox is the largest target in each row; row height >= 56 px",
            "Priority conveyed by position and a small label, not by color alone",
            "Calm neutral surfaces; accent only for the active list and primary action",
        ],
        "recommended_style": "Linear Dark Minimalism",
        "reference_apps": ["Things 3", "Todoist", "TickTick", "Apple Reminders", "Linear"],
    },
    "notes": {
        "label": "Notes & writing",
        "keywords": ["note", "notes", "writing", "writer", "memo", "markdown", "заметк", "запис"],
        "tagline": "Capture fast, find later, read comfortably.",
        "audience": "Students, researchers, and writers who capture ideas quickly and need fast retrieval and comfortable long-form reading.",
        "user_goals": ["Open a blank note with one tap", "Find any note by search or tag", "Read and edit long text comfortably"],
        "name_prefixes": ["Note", "Ink", "Quill", "Memo", "Margin"],
        "name_suffixes": ["Pad", "Deck", "Flow", "Book", "Nest"],
        "screens": [
            {
                "name": "Notes List",
                "purpose": "All notes with search, tags and pinning.",
                "primary_action": "Tap a note to open it, or '+' to create a new note",
                "key_elements": ["Search bar", "Pinned section", "Note rows with title and snippet", "Tag filter"],
            },
            {
                "name": "Editor",
                "purpose": "Distraction-free writing surface.",
                "primary_action": "Type to edit; Done saves automatically",
                "key_elements": ["Title field", "Body editor", "Formatting toolbar", "Auto-save indicator"],
            },
            {
                "name": "Tags & Filters",
                "purpose": "Organize notes by tag and folder.",
                "primary_action": "Tap a tag to filter the list",
                "key_elements": ["Tag list with counts", "Create tag action"],
            },
            {
                "name": "Search",
                "purpose": "Full-text search across notes.",
                "primary_action": "Type to search; tap a result to open",
                "key_elements": ["Search input", "Recent searches", "Result snippets with highlights"],
            },
        ],
        "constraints": [
            "Editor is edge-to-edge with no card wrappers; 16-20 px side margins",
            "Serif or high-quality sans at 17-18 px for body text; 1.5 line height",
            "'+' create action stays bottom-right in the thumb zone",
            "Monochrome palette + one accent; paper-like surface contrast",
        ],
        "recommended_style": "Swiss / International Typographic",
        "reference_apps": ["Bear", "Obsidian", "Apple Notes", "Notion", "Craft"],
    },
    "meditation": {
        "label": "Meditation & mindfulness",
        "keywords": ["meditat", "mindful", "breath", "calm", "anxiety", "sleep", "медитац", "дыхан"],
        "tagline": "A quiet minute that fits your day.",
        "audience": "Stressed professionals and beginners who want short guided sessions and gentle progress cues without pressure.",
        "user_goals": ["Start a session in two taps", "Pick a session by mood or length", "Build a gentle daily streak"],
        "name_prefixes": ["Calm", "Breath", "Still", "Hush", "Quiet"],
        "name_suffixes": ["Flow", "Path", "Space", "Bloom", "Drift"],
        "screens": [
            {
                "name": "Home",
                "purpose": "Suggested session for right now plus quick picks.",
                "primary_action": "Tap 'Start' to begin the suggested session",
                "key_elements": ["Greeting with time of day", "Suggested session card", "Length chips (3/5/10 min)", "Daily streak"],
            },
            {
                "name": "Session Player",
                "purpose": "Guided audio with breathing visual and timer.",
                "primary_action": "Tap pause/play to control the session",
                "key_elements": ["Large play/pause button at bottom", "Remaining-time ring", "Calm breathing animation", "Close button"],
            },
            {
                "name": "Library",
                "purpose": "Browse sessions by goal, length and teacher.",
                "primary_action": "Tap a session to open its detail",
                "key_elements": ["Goal tabs (Sleep, Focus, Stress)", "Session rows", "Duration labels"],
            },
            {
                "name": "Progress",
                "purpose": "Mindful minutes and session history.",
                "primary_action": "Tap a day to see its sessions",
                "key_elements": ["Weekly minutes chart", "Streak calendar", "Total sessions"],
            },
        ],
        "constraints": [
            "Low-stimulation palette: muted surfaces, one soft accent, no gradients",
            "Play/pause control large and bottom-centered in the thumb zone",
            "Generous whitespace and slow transitions (300-400 ms, ease-out)",
            "No gamified pressure: streak shown gently, no red states",
        ],
        "recommended_style": "Apple Human Interface Guidelines",
        "reference_apps": ["Headspace", "Calm", "Balance", "Oak", "Insight Timer"],
    },
    "food": {
        "label": "Food, recipes & meal planning",
        "keywords": ["recipe", "cook", "meal", "food", "kitchen", "grocery", "diet", "рецепт", "ед", "кухн"],
        "tagline": "Plan the week, cook tonight, shop once.",
        "audience": "Home cooks who want to plan meals, shop smarter, and cook without switching between apps.",
        "user_goals": ["Find a recipe that fits the time and pantry", "Plan meals for the week", "Turn a meal plan into a shopping list"],
        "name_prefixes": ["Pantry", "Plate", "Skillet", "Crumb", "Spoon"],
        "name_suffixes": ["Flow", "Plan", "Deck", "Box", "Nest"],
        "screens": [
            {
                "name": "Discover",
                "purpose": "Recipe ideas by time, cuisine and what's in the pantry.",
                "primary_action": "Tap a recipe to open it",
                "key_elements": ["Search", "Time/ingredient filter chips", "Recipe tiles with photo", "Cook-time badge"],
            },
            {
                "name": "Recipe",
                "purpose": "Ingredients and step-by-step cooking instructions.",
                "primary_action": "Tap 'Start cooking' to enter step mode",
                "key_elements": ["Hero photo", "Ingredients list with checkboxes", "Step-by-step view", "Servings stepper"],
            },
            {
                "name": "Meal Plan",
                "purpose": "Weekly calendar of planned meals.",
                "primary_action": "Tap an empty slot to add a meal",
                "key_elements": ["Week strip", "Breakfast/Lunch/Dinner slots", "Add-to-plan action"],
            },
            {
                "name": "Shopping List",
                "purpose": "Aggregated grocery list from the meal plan.",
                "primary_action": "Tap an item to check it off",
                "key_elements": ["Grouped by aisle", "Check-off rows", "Add item field at bottom"],
            },
        ],
        "constraints": [
            "Recipe photos are the hero; keep overlays and text scrims minimal",
            "Step mode uses one instruction per screen with huge type (22-24 px)",
            "Check-off rows >= 56 px; ingredient checkboxes on the leading edge",
            "Warm neutral palette + one appetizing accent; no purple/blue gradients",
        ],
        "recommended_style": "Bento Grids",
        "reference_apps": ["Paprika", "Kitchen Stories", "Yazio", "Whisk", "Mealime"],
    },
    "travel": {
        "label": "Travel planning",
        "keywords": ["travel", "trip", "itinerary", "flight", "hotel", "vacation", "путешеств", "поездк", "отпуск"],
        "tagline": "Every booking and every day of the trip in one place.",
        "audience": "Independent travelers who plan itineraries across several tabs and want bookings and daily plans in one place.",
        "user_goals": ["See the day's itinerary at a glance", "Keep bookings and documents together", "Split expenses with travel companions"],
        "name_prefixes": ["Trip", "Wander", "Voyage", "Roam", "Atlas"],
        "name_suffixes": ["Deck", "Plan", "Trail", "Book", "Compass"],
        "screens": [
            {
                "name": "Trip Overview",
                "purpose": "Trip countdown, dates, travelers and next event.",
                "primary_action": "Tap the day card to open the itinerary",
                "key_elements": ["Cover photo with trip title", "Countdown", "Day cards", "Next booking card"],
            },
            {
                "name": "Itinerary",
                "purpose": "Day-by-day timeline of events and bookings.",
                "primary_action": "Tap '+' to add an event to the day",
                "key_elements": ["Day selector", "Timeline with times", "Event cards with type icons", "Add-event button in thumb zone"],
            },
            {
                "name": "Bookings",
                "purpose": "All flights, hotels and reservations with references.",
                "primary_action": "Tap a booking to view its confirmation details",
                "key_elements": ["Grouped by type", "Confirmation number with copy action", "Offline badge"],
            },
            {
                "name": "Map",
                "purpose": "Trip stops and bookings on a map.",
                "primary_action": "Tap a pin to open the place details",
                "key_elements": ["Full-bleed map", "Numbered pins in day order", "Bottom sheet with place info"],
            },
        ],
        "constraints": [
            "Photo-led headers with a single readable text scrim; no busy gradients",
            "Timeline layout: left-aligned times, events stacked in an asymmetric column",
            "Booking reference copyable in one tap; works offline",
            "One accent for active day and primary action; neutral map/photo palette",
        ],
        "recommended_style": "Bento Grids",
        "reference_apps": ["Wanderlog", "TripIt", "Airbnb", "Google Travel", "Citymapper"],
    },
    "learning": {
        "label": "Learning & education",
        "keywords": ["learn", "study", "flashcard", "language", "course", "quiz", "school", "учёб", "обуч", "язык", "курс"],
        "tagline": "Short daily practice with visible progress.",
        "audience": "Self-directed learners who want short daily sessions, clear progress feedback, and no overwhelming menus.",
        "user_goals": ["Complete a 5-minute daily session", "See what to review next", "Track progress toward a clear goal"],
        "name_prefixes": ["Learn", "Study", "Spark", "Bright", "Drill"],
        "name_suffixes": ["Flow", "Deck", "Path", "Loop", "Lab"],
        "screens": [
            {
                "name": "Home",
                "purpose": "Today's goal, due reviews and continue-where-you-left-off.",
                "primary_action": "Tap 'Continue' to resume the current lesson",
                "key_elements": ["Daily goal ring", "Continue card", "Due-review count", "Course list"],
            },
            {
                "name": "Lesson",
                "purpose": "One question at a time with immediate feedback.",
                "primary_action": "Tap 'Check' to submit the answer",
                "key_elements": ["Progress bar at top", "Question card", "Answer options", "Check button pinned bottom"],
            },
            {
                "name": "Review",
                "purpose": "Spaced-repetition queue of cards due today.",
                "primary_action": "Tap 'Show answer', then rate recall",
                "key_elements": ["Card front/back", "Again / Good / Easy buttons", "Remaining count"],
            },
            {
                "name": "Progress",
                "purpose": "Streak, accuracy and course completion.",
                "primary_action": "Tap a course to see its breakdown",
                "key_elements": ["Streak calendar", "Accuracy chart", "Course completion bars"],
            },
        ],
        "constraints": [
            "One question per screen; the answer area never scrolls out of view",
            "Feedback uses color + icon + text (not color alone)",
            "Primary action button pinned above the bottom safe area, full width",
            "Celebratory states are short and calm; no confetti overload",
        ],
        "recommended_style": "Material Design 3",
        "reference_apps": ["Duolingo", "Anki", "Khan Academy", "Coursera", "Brilliant"],
    },
    "health": {
        "label": "Health & wellbeing",
        "keywords": ["health", "symptom", "medication", "pill", "sleep", "mood", "water", "health", "здоров", "сон", "настроен", "вод"],
        "tagline": "A clear daily picture of how you feel and why.",
        "audience": "People managing a chronic condition or building health awareness who need fast logging and trustworthy, calm data presentation.",
        "user_goals": ["Log a symptom or measurement in seconds", "Spot trends across weeks", "Share a clean summary with a doctor"],
        "name_prefixes": ["Vital", "Pulse", "Well", "Tally", "Trace"],
        "name_suffixes": ["Log", "Flow", "Track", "Diary", "Deck"],
        "screens": [
            {
                "name": "Today",
                "purpose": "Today's logs and quick-add shortcuts.",
                "primary_action": "Tap a log type to record today's value",
                "key_elements": ["Date header", "Log tiles (sleep, mood, meds)", "Quick-add row", "Daily summary strip"],
            },
            {
                "name": "Log Entry",
                "purpose": "Record a symptom, measurement or medication.",
                "primary_action": "Tap Save to record the entry",
                "key_elements": ["Severity slider/stepper", "Time picker", "Notes field", "Save button at bottom"],
            },
            {
                "name": "Trends",
                "purpose": "Charts of logged values over time.",
                "primary_action": "Tap a metric to open its chart",
                "key_elements": ["Metric selector", "Line/bar chart", "Range switcher (week/month)"],
            },
            {
                "name": "Summary",
                "purpose": "Shareable report for a doctor's visit.",
                "primary_action": "Tap Export to share the PDF",
                "key_elements": ["Date range picker", "Key metrics table", "Medication list", "Export button"],
            },
        ],
        "constraints": [
            "Large sliders and steppers (>= 44 pt) for symptom severity",
            "Color semantics reserved for status; charts use one accent + grays",
            "Never show alarming red states without a plain-language explanation",
            "Big readable numbers; tabular figures for measurements",
        ],
        "recommended_style": "Apple Human Interface Guidelines",
        "reference_apps": ["Apple Health", "Bearable", "MyTherapy", "Flo", "Exist"],
    },
    "journal": {
        "label": "Journaling & mood diary",
        "keywords": ["journal", "diary", "mood", "gratitude", "reflect", "дневник", "настроен"],
        "tagline": "A private page a day, with patterns you can see.",
        "audience": "People who want a private daily writing habit and gentle mood tracking without a social feed.",
        "user_goals": ["Write today's entry in under a minute", "Pick a mood and see patterns over time", "Look back at past entries"],
        "name_prefixes": ["Day", "Dear", "Reflect", "Page", "Mood"],
        "name_suffixes": ["One", "Book", "Flow", "Log", "Diary"],
        "screens": [
            {
                "name": "Today",
                "purpose": "Prompt and editor for today's entry.",
                "primary_action": "Tap 'Done' to save today's entry",
                "key_elements": ["Date header", "Mood selector", "Writing prompt", "Editor area", "Done button"],
            },
            {
                "name": "Timeline",
                "purpose": "Chronological list of past entries.",
                "primary_action": "Tap an entry to read it",
                "key_elements": ["Month groups", "Entry rows with mood dot and snippet", "Search"],
            },
            {
                "name": "Mood Insights",
                "purpose": "Mood averages and trends over time.",
                "primary_action": "Tap a week to see its entries",
                "key_elements": ["Mood line/heatmap", "Weekly average", "Mood distribution bars"],
            },
            {
                "name": "Entry Detail",
                "purpose": "Read and edit a past entry.",
                "primary_action": "Tap Edit to change the entry",
                "key_elements": ["Full entry text", "Mood and date", "Edit / delete actions"],
            },
        ],
        "constraints": [
            "Editor-first layout: prompt and mood above, large text area, Done pinned bottom",
            "Editorial serif or refined sans at 17-18 px; generous line height",
            "One quiet accent; no emoji-heavy mood labels (use shapes + words)",
            "Private-by-default cues (lock icon, no social actions)",
        ],
        "recommended_style": "Swiss / International Typographic",
        "reference_apps": ["Day One", "Journey", "Stoic", "Rosebud", "Grid Diary"],
    },
    "social": {
        "label": "Social & messaging",
        "keywords": ["chat", "message", "messaging", "social", "community", "friend", "dating", "мессендж", "чат", "соцсет", "друз"],
        "tagline": "Fast conversations with a clear sense of place.",
        "audience": "Mobile-first users who message daily and value speed, reliable delivery states, and a calm, uncluttered conversation view.",
        "user_goals": ["Reply in one tap", "Find a conversation fast", "Know whether a message was delivered"],
        "name_prefixes": ["Chat", "Ping", "Echo", "Circle", "Tide"],
        "name_suffixes": ["Flow", "Line", "Room", "Deck", "Nest"],
        "screens": [
            {
                "name": "Conversations",
                "purpose": "List of chats with unread states and search.",
                "primary_action": "Tap a conversation to open it",
                "key_elements": ["Search bar", "Chat rows with avatar, preview, time", "Unread badge", "New-chat button in thumb zone"],
            },
            {
                "name": "Chat",
                "purpose": "Message thread with composer.",
                "primary_action": "Type and tap Send",
                "key_elements": ["Message bubbles", "Date separators", "Composer pinned above the keyboard", "Send button >= 44 pt"],
            },
            {
                "name": "New Chat",
                "purpose": "Pick a contact or group to start a conversation.",
                "primary_action": "Tap a contact to start the chat",
                "key_elements": ["Search", "Recent contacts", "Group creation option"],
            },
            {
                "name": "Profile / Settings",
                "purpose": "Account, notifications and privacy controls.",
                "primary_action": "Tap a setting to change it",
                "key_elements": ["Avatar and name header", "Grouped settings list", "Notification and privacy toggles"],
            },
        ],
        "constraints": [
            "Composer pinned to bottom, expands with keyboard; send button >= 44 pt",
            "Message bubbles with clear alignment and one accent for own messages",
            "Unread count as a small badge, not a full-row color fill",
            "Avoid glass effects; opaque surfaces for readability over media",
        ],
        "recommended_style": "Apple Human Interface Guidelines",
        "reference_apps": ["WhatsApp", "Telegram", "Signal", "Discord", "Slack"],
    },
    "default": {
        "label": "Mobile app (general)",
        "keywords": [],
        "tagline": "Clarity first: one job per screen, done fast.",
        "audience": "Mobile-first users who value speed, clarity, and low-friction daily use; comfortable with one-handed use and sessions of 1-3 minutes.",
        "user_goals": ["Complete the core task in under a minute", "Understand the app at first glance", "Pick up where they left off"],
        "name_prefixes": ["Nova", "Pulse", "Loop", "Atlas", "Orbit", "Spark", "Slate", "Tempo"],
        "name_suffixes": ["Flow", "Deck", "Pilot", "Mate", "Pad"],
        "screens": [
            {
                "name": "Home",
                "purpose": "Core content and the most frequent action.",
                "primary_action": "Tap the primary button to start the main task",
                "key_elements": ["Header with title", "Primary content list/cards", "Primary action in thumb zone"],
            },
            {
                "name": "Create / Add",
                "purpose": "Form for creating a new item.",
                "primary_action": "Tap Save to create the item",
                "key_elements": ["Focused first field", "Minimal form fields", "Save button pinned to bottom"],
            },
            {
                "name": "Detail",
                "purpose": "Full view of one item with its actions.",
                "primary_action": "Tap the main action to act on the item",
                "key_elements": ["Title and key metadata", "Content sections", "Primary and secondary actions"],
            },
            {
                "name": "Profile / Settings",
                "purpose": "Account info and preferences.",
                "primary_action": "Tap a setting to change it",
                "key_elements": ["Profile header", "Grouped settings rows", "Toggles"],
            },
        ],
        "constraints": [
            "One job per screen with a single primary action",
            "Bottom-anchored navigation and primary action",
            "Neutral surfaces with one distinctive accent",
        ],
        "recommended_style": "Linear Dark Minimalism",
        "reference_apps": ["Things 3", "Linear", "Spotify", "Airbnb", "Notion"],
    },
}


def category_label(key: str) -> str:
    """Human-readable label for a category key."""
    return CATEGORY_PROFILES.get(key, CATEGORY_PROFILES["default"])["label"]


def screens_for(key: str) -> list[ScreenSpec]:
    """Build ScreenSpec objects for a category."""
    profile = CATEGORY_PROFILES.get(key, CATEGORY_PROFILES["default"])
    return [ScreenSpec(**screen) for screen in profile["screens"]]


def shared_constraints() -> list[str]:
    return list(_SHARED_CONSTRAINTS)
