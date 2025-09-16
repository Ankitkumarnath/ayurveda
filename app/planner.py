import json
import os
import random
import pandas as pd
from typing import Dict, List, Optional
from fastapi import FastAPI, HTTPException

# ----------------------------
# Forbidden combinations
# ----------------------------
forbidden_combinations = [
    ("milk", "curd"), ("milk", "yogurt"), ("milk", "fish"), ("milk", "meat"),
    ("milk", "salt"), ("milk", "sour fruits"), ("milk", "banana"), ("milk", "melon"),
    ("milk", "yeast"), ("milk", "radish"), ("milk", "onion"), ("milk", "garlic"),
    ("milk", "sprouts"),
    ("curd", "night"), ("curd", "milk"), ("curd", "fish"), ("curd", "meat"),
    ("curd", "heating"), ("yogurt", "night"), ("yogurt", "hot"),
    ("honey", "ghee"), ("honey", "hot water"), ("heated", "honey"),
    ("honey", "ghee", "equal_qty"),
    ("radish", "jaggery"), ("melon", "hot water"), ("fruit", "meal"),
    ("sour_fruits", "ghee"), ("fish", "buttermilk"), ("fish", "radish"),
    ("curd", "dinner"), ("yogurt", "dinner"),
]

# ----------------------------
# Dosha recommendations
# ----------------------------
DOSHA_FRUITS = {
    "vata": ["apple", "banana", "grapes", "mango", "papaya", "peach", "sweet fruits"],
    "pitta": ["apple", "coconut", "dates", "grapes", "mango", "pear", "pomegranate", "sweet fruits"],
    "kapha": ["apple", "berries", "cherries", "lemon", "pomegranate", "prunes", "raisins", "astringent fruits"],
}

DOSHA_SALADS = {
    "vata": ["cooked vegetables", "warm salads", "cucumber", "carrots", "sweet vegetables"],
    "pitta": ["cucumber", "lettuce", "beets", "celery", "parsley", "mint", "cooling vegetables"],
    "kapha": ["bitter greens", "arugula", "spinach", "radish", "cilantro", "sprouts"],
}

# ----------------------------
# FastAPI app
# ----------------------------
app = FastAPI(title="Dynamic Ayurvedic Diet Planner", version="3.0")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.abspath(os.path.join(BASE_DIR, "../data"))
RECIPE_FILE = os.path.join(DATA_DIR, "merged_recipes_dataset_cleaned.csv")

# ----------------------------
# Load dataset
# ----------------------------
recipes_df = pd.read_csv(RECIPE_FILE)

recipes_df.rename(columns={
    "TranslatedRecipeName": "Recipe",
    "calories": "Calories",
    "protein": "Protein_g",
    "carbs": "Carbs_g",
    "fat": "Fat_g",
    "fiber": "Fibre_g"
}, inplace=True)

for col in ["Calories", "Protein_g", "Carbs_g", "Fat_g", "Fibre_g"]:
    if col in recipes_df.columns:
        recipes_df[col] = pd.to_numeric(recipes_df[col], errors="coerce").fillna(0)

# ----------------------------
# Helper: forbidden check
# ----------------------------
def check_forbidden_combinations(foods: List[str], meal: str) -> bool:
    foods_lower = [f.lower() for f in foods]
    for combo in forbidden_combinations:
        if all(any(c in f for f in foods_lower) for c in combo if c not in ["dinner", "night", "equal_qty"]):
            if "dinner" in combo and meal != "dinner":
                continue
            if "night" in combo and meal != "dinner":
                continue
            return True
    return False

# ----------------------------
# Core planner
# ----------------------------
def generate_diet_plan(patient: dict, days: int = 7) -> Dict:
    df = recipes_df.copy()

    # Diet type filter
    diet_type = patient["dietary_constraints"].get("diet_type", "").lower()
    if diet_type and "DietType" in df:
        df["DietType_norm"] = df["DietType"].str.lower().fillna("")
        if diet_type in ["veg", "vegetarian", "jain", "satvik"]:
            df = df[df["DietType_norm"].str.contains("veg")]
            df = df[~df["DietType_norm"].str.contains("non")]
        elif diet_type in ["eggetarian"]:
            df = df[df["DietType_norm"].str.contains("egg")]
        elif diet_type in ["non-veg", "non vegetarian"]:
            df = df[df["DietType_norm"].str.contains("non")]

    # Remove allergies/intolerances/dislikes
    avoid = (
        patient["dietary_constraints"].get("allergies", []) +
        patient["dietary_constraints"].get("food_intolerances", []) +
        patient["dietary_constraints"].get("disliked_foods", [])
    )
    avoid = [a.lower() for a in avoid]
    if avoid:
        df = df[~df["Recipe"].str.lower().apply(lambda x: any(a in x for a in avoid))]

    # Dosha-based sorting
    dom_dosha = patient["dosha_constitution"]["dominant_dosha"].lower()
    if dom_dosha and f"Dosha_{dom_dosha.capitalize()}" in df:
        df = df.sort_values(by=f"Dosha_{dom_dosha.capitalize()}", ascending=False)

    # Calorie targets
    target_cal = patient["caloric_profile"]["target_daily_calories"]
    meal_targets = {
        "breakfast": (0.20 * target_cal, 0.30 * target_cal),
        "lunch": (0.35 * target_cal, 0.45 * target_cal),
        "snack": (0.08 * target_cal, 0.15 * target_cal),
        "dinner": (0.25 * target_cal, 0.35 * target_cal),
    }

    plan = {}
    for day in range(1, days + 1):
        day_plan = {"Totals": {"Calories": 0, "Protein_g": 0, "Carbs_g": 0, "Fat_g": 0, "Fibre_g": 0}}
        for meal, (min_cal, max_cal) in meal_targets.items():
            picks, total_cal = [], 0
            shuffled = df.sample(frac=1).reset_index(drop=True)

            # BREAKFAST: fruit + main
            if meal == "breakfast":
                fruits = DOSHA_FRUITS.get(dom_dosha, [])
                for fruit in fruits:
                    mask = shuffled["Recipe"].str.lower().str.contains(fruit.split()[0], na=False)
                    if mask.any():
                        row = shuffled[mask].iloc[0]
                        picks.append(make_item(row))
                        total_cal += row["Calories"]
                        break
                # Add main breakfast item
                keywords = ["idli", "dosa", "paratha", "upma", "poha", "oats", "toast"]
                for _, row in shuffled.iterrows():
                    if any(k in row["Recipe"].lower() for k in keywords):
                        if total_cal + row["Calories"] <= max_cal:
                            if not check_forbidden_combinations([p["Recipe"] for p in picks] + [row["Recipe"]], meal):
                                picks.append(make_item(row))
                                total_cal += row["Calories"]
                                break

            # LUNCH / DINNER: carbs + curry + salad
            elif meal in ["lunch", "dinner"]:
                for _, row in shuffled.iterrows():
                    if total_cal + row["Calories"] <= max_cal:
                        if not check_forbidden_combinations([p["Recipe"] for p in picks] + [row["Recipe"]], meal):
                            picks.append(make_item(row))
                            total_cal += row["Calories"]
                    if total_cal >= min_cal:
                        break
                # add curry if carbs
                if any(any(k in p["Recipe"].lower() for k in ["rice", "roti", "bread"]) for p in picks):
                    curry_candidates = shuffled[shuffled["Recipe"].str.lower().str.contains("curry|dal|sabzi|sambar", na=False)]
                    if not curry_candidates.empty:
                        picks.append(make_item(curry_candidates.sample(1).iloc[0]))
                # add dosha salad
                for salad in DOSHA_SALADS.get(dom_dosha, []):
                    mask = shuffled["Recipe"].str.lower().str.contains(salad.split()[0], na=False)
                    if mask.any():
                        picks.append(make_item(shuffled[mask].iloc[0]))
                        break

            # SNACK: light foods
            elif meal == "snack":
                for _, row in shuffled.iterrows():
                    if row["Calories"] <= 250 and total_cal + row["Calories"] <= max_cal:
                        if not check_forbidden_combinations([p["Recipe"] for p in picks] + [row["Recipe"]], meal):
                            picks.append(make_item(row))
                            total_cal += row["Calories"]
                    if total_cal >= min_cal:
                        break

            # meal totals
            meal_totals = {k: sum(p[k] for p in picks) for k in ["Calories", "Protein_g", "Carbs_g", "Fat_g", "Fibre_g"]}
            day_plan[meal.capitalize()] = {"Items": picks, "MealTotals": meal_totals}
            for k in day_plan["Totals"]:
                day_plan["Totals"][k] += meal_totals[k]

        plan[f"Day {day}"] = day_plan

    return plan

# ----------------------------
# Helper: make meal item
# ----------------------------
def make_item(row) -> Dict:
    return {
        "Recipe": str(row["Recipe"]),
        "Calories": float(row.get("Calories", 0)),
        "Protein_g": float(row.get("Protein_g", 0)),
        "Carbs_g": float(row.get("Carbs_g", 0)),
        "Fat_g": float(row.get("Fat_g", 0)),
        "Fibre_g": float(row.get("Fibre_g", 0)),
        "Cuisine": row.get("Cuisine", ""),
        "DietType": row.get("DietType", ""),
        "PreferredTime": row.get("PreferredTime", ""),
        "Amount_g": 100
    }

# ----------------------------
# API endpoint
# ----------------------------
@app.post("/plan")
def plan_diet(patient: dict):
    try:
        return generate_diet_plan(patient)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    input_path = os.path.join(DATA_DIR, "P001.json")
    output_path = os.path.join(DATA_DIR, "diet_plan.json")

    with open(input_path) as f:
        patient = json.load(f)

    plan = generate_diet_plan(patient, days=7)
    with open(output_path, "w") as f:
        json.dump(plan, f, indent=2)

    print(f"Diet plan generated -> {output_path}")
