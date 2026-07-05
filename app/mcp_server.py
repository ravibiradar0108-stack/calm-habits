import os
import json
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("CalmHabits")

DB_PATH = os.path.join(os.path.dirname(__file__), "routines_db.json")

DEFAULT_DB = {
    "routines": [
        {"name": "Morning Breathing", "start_time": "07:30", "duration_mins": 10},
        {"name": "Read a Book", "start_time": "21:30", "duration_mins": 30},
        {"name": "Midday Stretch", "start_time": "13:00", "duration_mins": 15}
    ],
    "completions": {
        "Morning Breathing": 5,
        "Read a Book": 3,
        "Midday Stretch": 1
    }
}

def load_db():
    if not os.path.exists(DB_PATH):
        with open(DB_PATH, "w") as f:
            json.dump(DEFAULT_DB, f, indent=2)
        return DEFAULT_DB
    try:
        with open(DB_PATH, "r") as f:
            return json.load(f)
    except Exception:
        return DEFAULT_DB

def save_db(db):
    with open(DB_PATH, "w") as f:
        json.dump(db, f, indent=2)

@mcp.tool()
def list_routines() -> str:
    """List all currently scheduled routine blocks and daily habits."""
    db = load_db()
    routines = db.get("routines", [])
    if not routines:
        return "No routines scheduled."
    
    res = "Current Scheduled Routines:\n"
    for r in routines:
        res += f"- **{r['name']}** at {r['start_time']} ({r['duration_mins']} mins)\n"
    return res

@mcp.tool()
def add_routine_block(name: str, start_time: str, duration_mins: int) -> str:
    """Add a new routine/habit block to the calendar.
    
    Args:
        name: Name of the routine block.
        start_time: Start time in HH:MM format.
        duration_mins: Duration in minutes.
    """
    db = load_db()
    db["routines"].append({
        "name": name,
        "start_time": start_time,
        "duration_mins": duration_mins
    })
    save_db(db)
    return f"Successfully added routine block: **{name}** at {start_time} ({duration_mins} mins)."

@mcp.tool()
def get_mindfulness_exercises(category: str) -> str:
    """Get a list of guided mindfulness exercises based on category.
    
    Args:
        category: Category of exercise ('breathing', 'stress', 'focus', 'sleep').
    """
    cat = category.lower().strip()
    exercises = {
        "breathing": (
            "**Box Breathing (4-4-4-4):**\n"
            "1. Inhale through your nose for 4 seconds.\n"
            "2. Hold your breath for 4 seconds.\n"
            "3. Exhale slowly through your mouth for 4 seconds.\n"
            "4. Hold your lungs empty for 4 seconds.\n"
            "Repeat for 4-5 cycles to reduce stress."
        ),
        "stress": (
            "**Progressive Muscle Relaxation:**\n"
            "1. Tense your toes for 5 seconds, then relax completely.\n"
            "2. Work your way up your body: calves, thighs, stomach, shoulders, face.\n"
            "3. Feel the tension dissolve in each muscle group."
        ),
        "focus": (
            "**5-4-3-2-1 Sensory grounding:**\n"
            "Acknowledge:\n"
            "- 5 things you can see.\n"
            "- 4 things you can feel.\n"
            "- 3 things you can hear.\n"
            "- 2 things you can smell.\n"
            "- 1 thing you can taste."
        ),
        "sleep": (
            "**4-7-8 Breath for Sleep:**\n"
            "1. Inhale quietly through the nose for 4 seconds.\n"
            "2. Hold your breath for 7 seconds.\n"
            "3. Exhale completely making a whoosh sound for 8 seconds.\n"
            "This stimulates the parasympathetic nervous system."
        )
    }
    return exercises.get(cat, f"No guided exercise found for category '{category}'. Available: breathing, stress, focus, sleep.")

@mcp.tool()
def log_habit_completion(habit_name: str) -> str:
    """Log the completion of a daily habit or routine to track streaks.
    
    Args:
        habit_name: Name of the habit/routine to log completion for.
    """
    db = load_db()
    completions = db.setdefault("completions", {})
    completions[habit_name] = completions.get(habit_name, 0) + 1
    save_db(db)
    return f"Logged completion for **{habit_name}**! Total completions: {completions[habit_name]}."

if __name__ == "__main__":
    mcp.run()
